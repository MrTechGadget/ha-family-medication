# SPDX-License-Identifier: GPL-3.0-or-later
"""Family Medication integration lifecycle (inactive synthetic preview)."""

from zoneinfo import ZoneInfo

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryError

from .const import CONF_PREVIEW_COMMANDS, CONF_SYNTHETIC_ONLY, DOMAIN
from .services import register_preview_service, unregister_preview_service
from .runtime import Runtime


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
    if entry.data.get(CONF_PREVIEW_COMMANDS) is True:
        try:
            register_preview_service(hass, entry)
        except RuntimeError as err:
            await runtime.async_close()
            raise ConfigEntryError("Unable to register preview command") from err
        entry.async_on_unload(lambda: unregister_preview_service(hass))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Drain pending work before unloading."""
    await entry.runtime_data.async_close()
    return True
