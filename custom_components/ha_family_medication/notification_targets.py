# SPDX-License-Identifier: GPL-3.0-or-later
"""Resolve configured devices against authoritative Companion App registration."""
from homeassistant.helpers import device_registry as dr

from .command_policy import Denied


async def async_validate_notification_target(hass, profile, target):
    """Accept only devices registered to the profile's active HA user."""
    if not isinstance(target, dict) or set(target) - {"device_id"}:
        raise Denied("Invalid notification target")
    ids = target.get("device_id", [])
    if isinstance(ids, str):
        ids = [ids]
    if not isinstance(ids, list) or any(not isinstance(x, str) or not x for x in ids):
        raise Denied("Invalid device identifiers")
    ids = list(dict.fromkeys(ids))
    if not ids:
        return {"device_id": []}
    principal = profile.get("ha_user_id")
    user = await hass.auth.async_get_user(principal) if principal else None
    if user is None or not user.is_active or user.system_generated:
        raise Denied("Active mapped user required")
    registry = dr.async_get(hass)
    for device_id in ids:
        device = registry.async_get(device_id)
        if device is None or device.disabled_by is not None:
            raise Denied("Unknown or disabled device")
        entries = [hass.config_entries.async_get_entry(e) for e in device.config_entries]
        mobile = [e for e in entries if e is not None and e.domain == "mobile_app"]
        if not mobile or any(e.disabled_by is not None or e.data.get("user_id") != principal for e in mobile):
            raise Denied("Device is not registered to mapped user")
    return {"device_id": ids}
