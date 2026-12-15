# SPDX-License-Identifier: GPL-3.0-or-later
"""Family Medication integration lifecycle (inactive synthetic preview)."""

from datetime import timedelta
import logging
from zoneinfo import ZoneInfo

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryError
from homeassistant.helpers.event import async_track_time_interval

from .const import CONF_SYNTHETIC_ONLY, DOMAIN
from .services import register_preview_service, unregister_preview_service
from .runtime import Runtime

_LOGGER = logging.getLogger(__name__)
REFRESH_INTERVAL = timedelta(seconds=30)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Attach an inactive runtime after explicit synthetic-preview consent."""
    if entry.data.get(CONF_SYNTHETIC_ONLY) is not True:
        raise ConfigEntryError("Only fictional-data preview setup is supported")
    runtime = Runtime(
        hass, hass.config.path(".storage", DOMAIN + "_preview", entry.entry_id)
    )
    try:
        await runtime.async_recover_schedule_promotions(entry, ZoneInfo(hass.config.time_zone))
    except (ValueError, OSError, RuntimeError, KeyError, TypeError) as err:
        await runtime.async_close()
        raise ConfigEntryError("Unable to recover staged schedule; review preview configuration") from err
    entry.runtime_data = runtime
    try:
        register_preview_service(hass, entry)
    except RuntimeError as err:
        await runtime.async_close()
        raise ConfigEntryError("Unable to register preview command") from err
    entry.async_on_unload(lambda: unregister_preview_service(hass))

    async def refresh_profiles(_now):
        # No notifications are delivered; this is synthetic-only state maintenance.
        for profile in entry.options.get("profiles", []):
            try:
                await runtime.async_refresh_profile(entry, profile["profile_id"])
            except (ValueError, RuntimeError, OSError, KeyError, TypeError):
                _LOGGER.exception("Synthetic medication lifecycle refresh failed")

    def schedule_refresh(now):
        hass.async_create_task(refresh_profiles(now))

    entry.async_on_unload(async_track_time_interval(hass, schedule_refresh, REFRESH_INTERVAL))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Drain pending work before unloading."""
    await entry.runtime_data.async_close()
    return True
