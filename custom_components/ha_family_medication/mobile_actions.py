# SPDX-License-Identifier: GPL-3.0-or-later
"""Account-scoped Companion action boundary for fictional profiles."""
from copy import deepcopy
import json
import logging
from zoneinfo import ZoneInfo

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import EventOrigin
from homeassistant.helpers import device_registry as dr

from .command_policy import Context, Denied, SNOOZE_ACTIONS, action_id, location_action
from .const import CONF_SYNTHETIC_ONLY
from .identity import IdentityDenied, async_active_principal, profile_policies
from .notification_targets import mobile_registration
from .profile_config import runtime_schedule
from .notification_preferences import preferences
from .security_alerts import report_denied_identity
from .sensor_projection import PERIODS, profile_id as validate_id, timestamp

_LOGGER = logging.getLogger(__name__)
EVENT_ACTION = "mobile_app_notification_action"


def parse_action(command):
    """Accept only canonical, bounded identifiers for supported preview actions."""
    try:
        if not isinstance(command, str) or len(command) > 512:
            raise ValueError()
        prefix, action, generation, occurrence = command.split(":", 3)
        profile_id, period, due = json.loads(occurrence)
        validate_id(profile_id)
        if (prefix != "FM" or period not in PERIODS or timestamp(due) != due
                or (action not in ("acknowledge", "parent_ack", "undo", "skip") + SNOOZE_ACTIONS and not location_action(action))
                or occurrence != json.dumps([profile_id, period, due], separators=(",", ":"))
                or command != action_id(action, occurrence, int(generation))):
            raise ValueError()
        return profile_id, action
    except (ValueError, TypeError, OverflowError):
        raise Denied("Invalid mobile action") from None


def has_loaded_target(hass, profile, principal):
    """Require a current configured Companion registration for this account.

    This is not proof that a particular device originated the event.
    """
    target = profile.get("notification_target", {})
    if not isinstance(target, dict) or set(target) - {"device_id"}:
        return False
    ids = target.get("device_id", [])
    if not isinstance(ids, list) or not ids:
        return False
    registry = dr.async_get(hass)
    for device_id in ids:
        if not isinstance(device_id, str):
            continue
        try:
            mobile = mobile_registration(hass, registry.async_get(device_id), principal)
        except Denied:
            continue
        if mobile.state is ConfigEntryState.LOADED:
            return True
    return False


async def async_mobile_action(hass, entry, event):
    """Authorize an account-scoped event; use the durable generation as replay guard."""
    command = event.data.get("action")
    if not isinstance(command, str) or not command.startswith("FM:"):
        return None
    principal = event.context.user_id
    try:
        profile_id, action = parse_action(command)
        if (event.origin is not EventOrigin.remote or event.context.parent_id is not None
                or entry.state is not ConfigEntryState.LOADED
                or entry.data.get(CONF_SYNTHETIC_ONLY) is not True):
            raise IdentityDenied("Invalid mobile event context")
        runtime = entry.runtime_data
        profiles = deepcopy(entry.options.get("profiles", []))
        zone = ZoneInfo(hass.config.time_zone)

        async def authorize():
            actor = await async_active_principal(hass, event.context)
            if (entry.state is not ConfigEntryState.LOADED
                    or entry.runtime_data is not runtime
                    or entry.data.get(CONF_SYNTHETIC_ONLY) is not True
                    or entry.options.get("profiles", []) != profiles
                    or hass.config.time_zone != zone.key):
                raise IdentityDenied("Configuration changed during mobile action")
            policy = profile_policies(profiles).get(profile_id)
            if policy is None:
                raise IdentityDenied("Unknown profile")
            if action == "parent_ack":
                allowed = policy.caregivers
            elif action == "undo":
                allowed = policy.members | policy.caregivers
            else:
                allowed = policy.members
            if actor not in allowed:
                raise IdentityDenied("Mobile action not authorized")
            actor_profile = next((p for p in profiles if p.get("ha_user_id") == actor), None)
            if actor_profile is None or not has_loaded_target(hass, actor_profile, actor):
                raise IdentityDenied("No valid configured mobile registration")
            return policy, Context(actor, "phone")

        policy, context = await authorize()
        profile = next(p for p in profiles if p["profile_id"] == profile_id)
        periods, identity = runtime_schedule(profile, zone)
        prefs = preferences(profile)

        async def revalidate():
            if await authorize() != (policy, context):
                raise IdentityDenied("Authorization changed during mobile action")

        # Server time is acquired only after the serialized lock and final
        # authorization check. No first checkpoint may be supplied by a phone.
        async def notices(result):
            await runtime.async_command_notices(entry, profiles, profile_id, periods, zone, result, context)

        result = await runtime.async_reconcile(
            profile_id, None, periods, zone, schedule_identity=identity,
            command=command, policy=policy, context=context,
            before_job=revalidate, include_actions=True, after_job=notices,
            location_profile=profile,
            skip_notice_enabled=bool(policy.caregivers) and prefs['notify_parents_on_skip'],
            resolution_enabled=bool(policy.caregivers) and prefs['notify_parents_on_resolution'],
        )
        return result
    except IdentityDenied:
        report_denied_identity(hass, principal)
    except (Denied, ValueError, RuntimeError, OSError, TypeError, KeyError):
        _LOGGER.warning("Rejected or unavailable fictional mobile medication action")
    return None


def register_mobile_actions(hass, entry):
    """Listen to native action events only while the synthetic entry is loaded."""
    async def handle(event):
        await async_mobile_action(hass, entry, event)

    return hass.bus.async_listen(EVENT_ACTION, handle)
