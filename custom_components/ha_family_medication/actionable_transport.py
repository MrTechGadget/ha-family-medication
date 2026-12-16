# SPDX-License-Identifier: GPL-3.0-or-later
"""Internal Companion delivery adapter; never register a public send service.

Core 2026.12.2's notify entity cannot carry actionable payload data. Use
the existing mobile_app notification object with one explicit target, not
a service call containing a webhook credential. This is an isolated,
version-sensitive adapter, not a new notification implementation.
"""
from copy import deepcopy
import logging

from homeassistant.config_entries import ConfigEntryState
from homeassistant.helpers import device_registry as dr

from .command_policy import Denied, SNOOZE_ACTIONS, location_action
from .const import CONF_SYNTHETIC_ONLY
from .identity import profile_policies
from .mobile_actions import parse_action
from .notification_targets import mobile_registration

_LOGGER = logging.getLogger(__name__)


def _resolve(hass, device_id, principal):
    """Resolve and cross-check the current registry and native runtime mapping."""
    device = dr.async_get(hass).async_get(device_id)
    registration = mobile_registration(hass, device, principal)
    if registration.state is not ConfigEntryState.LOADED:
        raise Denied("Mobile registration unavailable")
    webhook = registration.data.get("webhook_id")
    if not isinstance(webhook, str) or not webhook:
        raise Denied("Mobile registration unavailable")
    mobile = hass.data.get("mobile_app", {})
    if mobile.get("config_entries", {}).get(webhook) is not registration:
        raise Denied("Mobile registration changed")
    devices = mobile.get("devices", {})
    if getattr(devices.get(webhook), "id", None) != device_id:
        raise Denied("Mobile device mapping changed")
    if sum(getattr(d, "id", None) == device_id for d in devices.values()) != 1:
        raise Denied("Ambiguous mobile device mapping")
    app_data = registration.data.get("app_data", {})
    if not ("push_websocket_channel" in app_data or
            ("push_token" in app_data and "push_url" in app_data)):
        raise Denied("Mobile registration has no push support")
    service = mobile.get("notify")
    if not callable(getattr(service, "async_send_message", None)):
        raise Denied("Actionable notification transport unavailable")
    # The legacy service's own mapping must also identify this registration.
    if webhook not in getattr(service, "registered_targets", {}).values():
        raise Denied("Mobile notification target unavailable")
    return service, webhook


def _validate_payload(payload, profile_id, audience, recipient_principal=None):
    """Prevent routing buttons for a different subject or audience."""
    if not isinstance(payload, dict) or set(payload) - {"title", "message", "data"}:
        raise Denied("Invalid notification payload")
    if not isinstance(payload.get("message"), str) or not isinstance(payload.get("data"), dict):
        raise Denied("Invalid notification payload")
    if audience == "member":
        allowed = {"acknowledge", "skip", "undo", *SNOOZE_ACTIONS}
    elif audience == "caregivers":
        allowed = {"parent_ack"}
        if recipient_principal:
            allowed.add("undo")
    else:
        raise Denied("Invalid notification audience")
    actions = payload["data"].get("actions", [])
    if not isinstance(actions, list):
        raise Denied("Invalid notification actions")
    for button in actions:
        if not isinstance(button, dict):
            raise Denied("Invalid notification action")
        subject, action = parse_action(button.get("action"))
        if subject != profile_id or (action not in allowed and not (audience == 'member' and location_action(action))):
            raise Denied("Notification action scope mismatch")


async def async_dispatch_payload(hass, entry, profile_id, audience, payload, *, still_current=None, recipient_principal=None):
    """Submit a prepared fictional payload to currently authorized accounts.

    Return counts of submitted and failed device attempts, not proof of receipt.
    Internal only; the scheduler supplies a final synchronous freshness guard.
    """
    if (entry.state is not ConfigEntryState.LOADED
            or entry.data.get(CONF_SYNTHETIC_ONLY) is not True):
        raise Denied("Fictional preview required")
    _validate_payload(payload, profile_id, audience, recipient_principal)
    profiles = deepcopy(entry.options.get("profiles", []))
    policy = profile_policies(profiles).get(profile_id)
    if policy is None:
        raise Denied("Unknown notification profile")
    allowed = policy.members if audience == "member" else policy.caregivers
    submitted = failed = 0
    seen = set()
    for recipient in profiles:
        principal = recipient.get("ha_user_id")
        if principal not in allowed or (recipient_principal is not None and principal != recipient_principal):
            continue
        target = recipient.get("notification_target", {})
        ids = target.get("device_id", []) if isinstance(target, dict) and not set(target) - {"device_id"} else []
        if not isinstance(ids, list):
            continue
        for device_id in ids:
            if not isinstance(device_id, str) or device_id in seen:
                continue
            seen.add(device_id)
            user = await hass.auth.async_get_user(principal)
            if (entry.state is not ConfigEntryState.LOADED
                    or entry.data.get(CONF_SYNTHETIC_ONLY) is not True
                    or entry.options.get("profiles", []) != profiles):
                return {"submitted": submitted, "failed": failed, "configuration_changed": True}
            if user is None or not user.is_active or user.system_generated:
                failed += 1
                continue
            if still_current is not None and not still_current():
                return {"submitted": submitted, "failed": failed, "configuration_changed": True}
            try:
                service, webhook = _resolve(hass, device_id, principal)
                # No await between the final mapping check and invocation.
                # Do not expose webhook IDs via call_service events or logs.
                await service.async_send_message(**deepcopy(payload), target=[webhook])
            except Exception:
                failed += 1
                _LOGGER.warning("Fictional actionable notification submission failed")
            else:
                submitted += 1
    return {"submitted": submitted, "failed": failed, "configuration_changed": False}
