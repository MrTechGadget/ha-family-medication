# SPDX-License-Identifier: GPL-3.0-or-later
"""Family Medication integration lifecycle (inactive synthetic preview)."""

from zoneinfo import ZoneInfo

from homeassistant.components import websocket_api
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryError

from .const import CONF_SYNTHETIC_ONLY, DOMAIN
from .services import register_preview_service, unregister_preview_service
from .runtime import Runtime
from .frontend import async_register_frontend
from .mobile_actions import register_mobile_actions
from .security_alerts import DISPATCHER_KEY, SecurityAlertDispatcher
from .dashboard_status import websocket_dashboard_status, websocket_dashboard_profiles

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
        await async_register_frontend(hass)
        register_preview_service(hass, entry)
    except (RuntimeError, OSError, ValueError) as err:
        await runtime.async_close()
        raise ConfigEntryError("Unable to register preview frontend or command") from err
    entry.async_on_unload(lambda: unregister_preview_service(hass))

    websocket_api.async_register_command(hass, websocket_dashboard_status)
    websocket_api.async_register_command(hass, websocket_dashboard_profiles)
    runtime.async_start_refresh(entry)
    hass.data[DISPATCHER_KEY] = SecurityAlertDispatcher(hass, entry)
    entry.async_on_unload(register_mobile_actions(hass, entry))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Drain pending work before unloading."""
    dispatcher = hass.data.get(DISPATCHER_KEY)
    if dispatcher is not None and dispatcher.entry is entry:
        hass.data.pop(DISPATCHER_KEY)
        await dispatcher.async_close()
    await entry.runtime_data.async_close()
    return True
