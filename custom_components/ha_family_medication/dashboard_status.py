# SPDX-License-Identifier: GPL-3.0-or-later
"""Scoped native dashboard reads, never published to shared HA entity state."""
from copy import deepcopy

from homeassistant.components import websocket_api
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import Context
try:
    from probatio import Required
except ImportError:
    # Earlier HA versions used voluptuous for WebSocket schemas.
    from voluptuous import Required

from .const import CONF_SYNTHETIC_ONLY, DOMAIN
from .identity import IdentityDenied, async_dashboard_identity
from .security_alerts import report_denied_identity

STATUS_COMMAND = DOMAIN + "/dashboard_status"


@websocket_api.websocket_command({
    Required("type"): STATUS_COMMAND,
    Required("profile_id"): str,
})
@websocket_api.async_response
async def websocket_dashboard_status(hass, connection, msg):
    """Return a fresh, authorized view and dashboard selections for one profile."""
    entries = [entry for entry in hass.config_entries.async_entries(DOMAIN)
               if entry.state is ConfigEntryState.LOADED
               and entry.data.get(CONF_SYNTHETIC_ONLY) is True]
    if len(entries) != 1:
        connection.send_error(msg["id"], "not_available", "Preview unavailable")
        return
    entry = entries[0]
    runtime = entry.runtime_data
    principal = connection.user.id
    context = Context(user_id=principal)
    profile_id = msg["profile_id"]
    profiles = deepcopy(entry.options.get("profiles", []))

    async def authorize():
        if (entry.state is not ConfigEntryState.LOADED
                or entry.runtime_data is not runtime
                or entry.data.get(CONF_SYNTHETIC_ONLY) is not True
                or entry.options.get("profiles", []) != profiles):
            raise IdentityDenied("Configuration changed during read")
        identity = await async_dashboard_identity(hass, context, profile_id, profiles)
        if (entry.state is not ConfigEntryState.LOADED
                or entry.runtime_data is not runtime
                or entry.data.get(CONF_SYNTHETIC_ONLY) is not True
                or entry.options.get("profiles", []) != profiles):
            raise IdentityDenied("Configuration changed during read")
        return identity

    try:
        await authorize()
        # Reconcile existing state under the runtime lock. A dashboard read
        # cannot establish the first trusted checkpoint.
        result = await runtime.async_refresh_profile(
            entry, profile_id, before_job=authorize, initialize=False)
        await authorize()
    except IdentityDenied:
        report_denied_identity(hass, principal)
        connection.send_error(msg["id"], "unauthorized", "Profile access denied")
        return
    except (ValueError, OSError, RuntimeError, KeyError, TypeError):
        connection.send_error(msg["id"], "not_available", "Profile status unavailable")
        return

    # Only the sanitized daily projection and dashboard selections leave
    # the runtime. Never include raw history, mobile action IDs or engine data.
    connection.send_result(msg["id"], {
        "view": result["view"], "dashboard_actions": result["dashboard_actions"],
    })
