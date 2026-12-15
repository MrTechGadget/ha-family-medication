# SPDX-License-Identifier: GPL-3.0-or-later
"""Explicitly opted-in fictional command transport, not a reminder service."""
from zoneinfo import ZoneInfo

import voluptuous as vol

from homeassistant.exceptions import ServiceValidationError
from homeassistant.util.dt import utcnow

from .command_policy import Denied
from .const import CONF_PREVIEW_COMMANDS, CONF_SYNTHETIC_ONLY, DOMAIN, SERVICE_PREVIEW_COMMAND
from .dashboard_commands import async_dashboard_command
from .security_alerts import report_denied_identity

SCHEMA = vol.Schema({
    vol.Required("profile_id"): vol.All(str, vol.Match(r"^[a-z][a-z0-9_]{0,23}$")),
    vol.Required("period"): vol.In(("morning", "afternoon", "evening")),
    vol.Required("action"): vol.In(("acknowledge", "undo")),
    vol.Required("due"): vol.All(str, vol.Length(max=64)),
    vol.Required("generation"): vol.All(int, vol.Range(min=0)),
})


def register_preview_service(hass, entry):
    """Use HA's authenticated service context; accept no caller identity or clock."""
    async def handle(call):
        if (entry.data.get(CONF_SYNTHETIC_ONLY) is not True
                or entry.data.get(CONF_PREVIEW_COMMANDS) is not True):
            raise ServiceValidationError("Preview command unavailable")
        if call.context.parent_id is not None:
            report_denied_identity(hass, call.context.user_id)
            raise ServiceValidationError("Preview command rejected")
        selection = {k: call.data[k] for k in ("period", "action", "due", "generation")}
        try:
            result = await async_dashboard_command(
                hass, entry, call.context, call.data["profile_id"], selection,
                utcnow(), ZoneInfo(hass.config.time_zone))
        except (Denied, ValueError, RuntimeError) as err:
            raise ServiceValidationError("Preview command rejected") from err
        if result.get("accepted") is not True:
            raise ServiceValidationError("Preview command rejected")
        # No private history, action IDs, or profile state in service responses.

    if hass.services.has_service(DOMAIN, SERVICE_PREVIEW_COMMAND):
        raise RuntimeError("Preview service already registered")
    hass.services.async_register(DOMAIN, SERVICE_PREVIEW_COMMAND, handle, schema=SCHEMA)


def unregister_preview_service(hass):
    hass.services.async_remove(DOMAIN, SERVICE_PREVIEW_COMMAND)
