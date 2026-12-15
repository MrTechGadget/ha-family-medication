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
from .identity import (IdentityDenied, async_dashboard_identity,
                       async_active_principal, profile_policies)
from .security_alerts import report_denied_identity

STATUS_COMMAND = DOMAIN + "/dashboard_status"
PROFILES_COMMAND = DOMAIN + "/dashboard_profiles"


def loaded_preview(hass):
    entries = [entry for entry in hass.config_entries.async_entries(DOMAIN)
               if entry.state is ConfigEntryState.LOADED
               and entry.data.get(CONF_SYNTHETIC_ONLY) is True]
    return entries[0] if len(entries) == 1 else None


def unchanged(hass, entry, runtime, profiles):
    return (loaded_preview(hass) is entry and entry.runtime_data is runtime
            and entry.options.get("profiles", []) == profiles)


@websocket_api.websocket_command({
    Required("type"): PROFILES_COMMAND,
})
@websocket_api.async_response
async def websocket_dashboard_profiles(hass, connection, msg):
    """Discover only profile IDs the authenticated account can access."""
    entry = loaded_preview(hass)
    if entry is None:
        connection.send_error(msg["id"], "not_available", "Preview unavailable")
        return
    runtime = entry.runtime_data
    profiles = deepcopy(entry.options.get("profiles", []))
    try:
        principal = await async_active_principal(hass, Context(user_id=connection.user.id))
        policies = profile_policies(profiles)
        if not unchanged(hass, entry, runtime, profiles):
            raise IdentityDenied("Configuration changed during read")
        allowed = [profile_id for profile_id, policy in policies.items()
                   if principal in policy.members | policy.caregivers]
    except IdentityDenied:
        report_denied_identity(hass, connection.user.id)
        connection.send_error(msg["id"], "unauthorized", "Profile access denied")
        return
    except (ValueError, KeyError, TypeError):
        connection.send_error(msg["id"], "not_available", "Profile list unavailable")
        return
    # An active user with no mapped access receives an empty list, not a
    # household directory or a security alert for opening the dashboard.
    connection.send_result(msg["id"], {"profiles": allowed})


@websocket_api.websocket_command({
    Required("type"): STATUS_COMMAND,
    Required("profile_id"): str,
})
@websocket_api.async_response
async def websocket_dashboard_status(hass, connection, msg):
    """Return a fresh, authorized view and dashboard selections for one profile."""
    entry = loaded_preview(hass)
    if entry is None:
        connection.send_error(msg["id"], "not_available", "Preview unavailable")
        return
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

    # recent() already scopes and redacts the archive, and caps display at
    # ten relevant rows. Never return raw archive records or engine data.
    connection.send_result(msg["id"], {
        "view": result["view"], "dashboard_actions": result["dashboard_actions"],
        "history": result["history"],
    })
