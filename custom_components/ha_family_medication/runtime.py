# SPDX-License-Identifier: GPL-3.0-or-later
"""Async bridge to the existing transactional runtime; no public transport."""
import asyncio
import logging
from copy import deepcopy
from datetime import datetime, timedelta
import json
from functools import partial
from zoneinfo import ZoneInfo
from homeassistant.core import callback
from homeassistant.config_entries import ConfigEntryState
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.util.dt import utcnow
from .const import CONF_SYNTHETIC_ONLY

from .runtime_coordinator import reconcile
from .actionable_transport import async_dispatch_payload
from .notification_payloads import (
    reminder_payload, escalation_payload, caregiver_update_payload,
    correction_payload, clear_payload,
)
from .identity import profile_policies
from .mobile_actions import has_loaded_target
from .freshness import fresh
from .schedule_reference import schedule
from .state_engine import instant
from .profile_store import ProfileStore
from .sensor_projection import public_view
from .profile_config import runtime_schedule, validate_profile, recover_committed_schedule
from .notification_preferences import preferences
from .location_presence import location_inputs, zone_labels
from .command_policy import location_action
from pathlib import Path


_LOGGER = logging.getLogger(__name__)
REFRESH_INTERVAL = timedelta(seconds=30)
DISPATCH_TIMEOUT_SECONDS = 10


def staged_replacement(profile):
    pending = profile["pending_schedule"]
    if not isinstance(pending, dict) or set(pending) - {"profile_id", "periods", "weekend_periods"}:
        raise ValueError("Invalid staged schedule")
    replacement = {k: v for k, v in profile.items()
                   if k not in ("periods", "weekend_periods", "pending_schedule")}
    replacement.update(validate_profile(pending))
    if replacement["profile_id"] != profile["profile_id"]:
        raise ValueError("Staged profile mismatch")
    return replacement


class Runtime:
    """Serialize executor work and drain it before unloading."""

    def __init__(self, hass, root):
        self._hass = hass
        self._root = root
        self._lock = asyncio.Lock()
        self._closed = False
        self._pending = None
        self._cancel_refresh = None
        self._refresh_task = None

    @callback
    def async_start_refresh(self, entry):
        """Register one HA timer; never queue overlapping refresh batches."""
        if self._closed or self._cancel_refresh is not None:
            raise RuntimeError("Refresh timer unavailable")

        @callback
        def tick(_now):
            if self._closed or entry.data.get(CONF_SYNTHETIC_ONLY) is not True:
                return
            if self._refresh_task is not None and not self._refresh_task.done():
                return
            self._refresh_task = self._hass.async_create_task(self._async_refresh_profiles(entry))

        self._cancel_refresh = async_track_time_interval(
            self._hass, tick, REFRESH_INTERVAL, cancel_on_shutdown=True
        )

    async def _async_refresh_profiles(self, entry):
        for profile in entry.options.get("profiles", []):
            if self._closed or entry.data.get(CONF_SYNTHETIC_ONLY) is not True:
                return
            try:
                # Profiles without a mapped test device still reconcile, but
                # must not consume a reminder attempt just for a status poll.
                target = profile.get("notification_target", {})
                if (profile.get("caregiver_profiles") or
                        (profile.get("ha_user_id") and isinstance(target, dict) and target.get("device_id"))):
                    await self.async_refresh_profile(entry, profile["profile_id"], dispatch=True)
                else:
                    await self.async_refresh_profile(entry, profile["profile_id"])
            except (ValueError, RuntimeError, OSError, KeyError, TypeError):
                if not self._closed:
                    _LOGGER.exception("Synthetic medication lifecycle refresh failed")

    async def async_reconcile(self, profile, now, periods, zone, *, before_job=None, after_job=None, location_profile=None, **kwargs):
        """Run blocking journal operations outside the event loop."""
        async with self._lock:
            if self._closed:
                raise RuntimeError("Runtime is closed")
            if self._pending is not None:
                await asyncio.shield(self._pending)
            if before_job is not None:
                await before_job()
            if self._closed:
                raise RuntimeError("Runtime is closed")
            # Transport callers may request a fresh server clock after queueing.
            if now is None:
                now = utcnow()
            if after_job is not None:
                kwargs['track_cleanup'] = True
            if location_profile is not None:
                destinations, present = location_inputs(self._hass, location_profile)
                prefs = preferences(location_profile)
                kwargs.update(destinations=destinations, present_zones=present,
                              location_minutes=prefs["location_minutes"],
                              early_minutes=prefs["early_minutes"], undo_minutes=prefs["undo_minutes"])
            job = partial(reconcile, self._root, profile, now, periods, zone, **kwargs)
            self._pending = self._hass.async_add_executor_job(job)
            try:
                result = await asyncio.shield(self._pending)
            finally:
                if self._pending.done():
                    self._pending = None
            if after_job is not None and not self._closed:
                await after_job(result)
            return result

    async def async_command_notices(self, entry, profiles, profile_id, periods, zone, result, context):
        """Best-effort committed command effects, invoked under the runtime lock.

        Never turn a successfully recorded action into a failed command merely
        because its notification could not be submitted. The existing engine
        flags are once-per-occurrence attempt markers, not delivery receipts.
        """
        if result.get("accepted") is not True:
            return
        command = result["command"]
        action = command.split(":", 3)[1]
        policy = profile_policies(profiles)[profile_id]
        prefs = preferences(next(p for p in profiles if p["profile_id"] == profile_id))

        async def submit(audience, payload, *, principal=None, expires_at=None):
            try:
                await self._async_send_claim(
                    entry, profiles, profile_id, periods, zone, result,
                    command, audience, payload,
                    allow_early=True, recipient_principal=principal,
                    expires_at=expires_at)
            except (ValueError, RuntimeError, OSError, KeyError, TypeError):
                _LOGGER.warning("Committed fictional notification update unavailable")

        # Caregiver updates take priority over cleanup and correction.
        for kind in ("skipped", "resolution"):
            notice = result.get(kind)
            if notice is not None:
                await submit("caregivers", caregiver_update_payload(kind, notice, critical=prefs["critical_alerts"]))

        # Clear only the exact occurrence that was accepted, never a later
        # period or another household member's notification.
        if action in ("acknowledge", "parent_ack", "skip", "snooze15", "snooze30", "snooze60") or location_action(action):
            await submit("member", clear_payload("reminder", command))

        if action == "undo":
            # The prior phone acknowledger, not necessarily the undo caller,
            # owns the correction notice. Do not clear other caregivers' devices.
            previous = result.get("undo_recipient")
            if previous in policy.members:
                await submit("member", clear_payload("correction", command), principal=previous)
            elif previous in policy.caregivers:
                await submit("caregivers", clear_payload("correction", command), principal=previous)

        correction = result.get("correction")
        if correction is not None and context.channel == "phone":
            actor = context.principal
            if actor in policy.members or actor in policy.caregivers:
                audience = "member" if actor in policy.members else "caregivers"
                await submit(audience, correction_payload(correction), principal=actor,
                             expires_at=datetime.fromisoformat(correction["expires_at"]))

    async def async_refresh_profile(self, entry, profile_id, *, before_job=None, initialize=True, dispatch=False):
        """Reconcile from server time and configuration, never a client checkpoint.

        The first trusted checkpoint is now; subsequent refreshes use the
        durable checkpoint. Only the timer opts into fictional reminder dispatch;
        status reads and other callers never claim or send reminders.
        """
        async with self._lock:
            if self._closed or entry.data.get(CONF_SYNTHETIC_ONLY) is not True:
                raise RuntimeError("Inactive preview required")
            if self._pending is not None:
                await asyncio.shield(self._pending)
            if self._closed or entry.data.get(CONF_SYNTHETIC_ONLY) is not True:
                raise RuntimeError("Inactive preview required")
            if before_job is not None:
                await before_job()
            if self._closed or entry.data.get(CONF_SYNTHETIC_ONLY) is not True:
                raise RuntimeError("Inactive preview required")
            if dispatch and (not initialize or before_job is not None):
                raise ValueError("Dispatch requires internal timer refresh")
            profiles = deepcopy(entry.options.get("profiles", []))
            matches = [p for p in profiles if p["profile_id"] == profile_id]
            if len(matches) != 1:
                raise ValueError("Expected one configured profile")
            zone = ZoneInfo(self._hass.config.time_zone)
            periods, identity = runtime_schedule(matches[0], zone)
            prefs = preferences(matches[0])
            target = matches[0].get("notification_target", {})
            claim = bool(dispatch and matches[0].get("ha_user_id")
                         and isinstance(target, dict) and target.get("device_id"))
            escalation_delays = None
            if dispatch and prefs["escalation_enabled"] and matches[0].get("caregiver_profiles"):
                policy = profile_policies(profiles)[profile_id]
                # Do not consume the one-time escalation marker solely because
                # a caregiver link exists: require a mapped active account
                # with at least one currently loaded, owner-matched test device.
                for recipient in profiles:
                    principal = recipient.get("ha_user_id")
                    if principal not in policy.caregivers:
                        continue
                    user = await self._hass.auth.async_get_user(principal)
                    if (user is not None and user.is_active and not user.system_generated
                            and has_loaded_target(self._hass, recipient, principal)):
                        escalation_delays = {period: prefs['escalation_' + period] for period in periods}
                        break
                if (self._closed or entry.state is not ConfigEntryState.LOADED
                        or entry.runtime_data is not self
                        or entry.data.get(CONF_SYNTHETIC_ONLY) is not True
                        or entry.options.get("profiles", []) != profiles
                        or self._hass.config.time_zone != zone.key):
                    raise RuntimeError("Configuration changed during caregiver validation")
            now = utcnow()
            destinations, present = location_inputs(self._hass, matches[0])
            job = partial(reconcile, self._root, profile_id, now, periods, zone,
                          trusted_start=now if initialize else None,
                          schedule_identity=identity, include_actions=True,
                          claim_reminder=claim, escalation_delays=escalation_delays,
                          reminder_minutes=prefs['repeat_minutes'], destinations=destinations,
                          present_zones=present, location_minutes=prefs['location_minutes'],
                          early_minutes=prefs['early_minutes'], undo_minutes=prefs['undo_minutes'],
                          track_cleanup=dispatch, claim_cleanup=dispatch)
            self._pending = self._hass.async_add_executor_job(job)
            try:
                result = await asyncio.shield(self._pending)
            finally:
                if self._pending.done():
                    self._pending = None
            if dispatch and result['notification_clears']:
                await self._async_clear_expired(entry, profiles, profile_id, periods, zone, result)
            if dispatch and result["escalation"]:
                escalation = result["escalation"]
                await self._async_send_claim(
                    entry, profiles, profile_id, periods, zone, result,
                    escalation["action"], "caregivers", escalation_payload(escalation, critical=prefs["critical_alerts"]))
            if claim and result["reminder_claimed"] and result["reminder"]:
                reminder = result["reminder"]
                await self._async_send_claim(
                    entry, profiles, profile_id, periods, zone, result,
                    reminder["action"], "member", reminder_payload(reminder, critical=prefs["critical_alerts"],
                        location_labels=zone_labels(self._hass, destinations)))
            return result

    async def _async_clear_expired(self, entry, profiles, profile_id, periods, zone, result):
        """Clear expired occurrence tags only, before any replacement send."""
        policy = profile_policies(profiles)[profile_id]
        for item in result["notification_clears"]:
            kind, principal = item["kind"], item["principal"]
            if kind == "correction":
                if principal in policy.members:
                    audience = "member"
                elif principal in policy.caregivers:
                    audience = "caregivers"
                else:
                    continue
            else:
                audience = "member" if kind == "reminder" else "caregivers"
            await self._async_send_claim(
                entry, profiles, profile_id, periods, zone, result,
                item["command"], audience, clear_payload(kind, item["command"]),
                recipient_principal=principal, expired_clear=True)

    async def _async_send_claim(self, entry, profiles, profile_id, periods, zone, result,
                                command, audience, payload, *, allow_early=False,
                                recipient_principal=None, expires_at=None, expired_clear=False):
        """Submit a committed effect while holding the runtime lock.

        Bound time spent in transport so queued acknowledgments are not blocked
        indefinitely. Already submitted push delivery cannot be recalled.
        """
        due = datetime.fromisoformat(json.loads(command.split(":", 3)[3])[2])
        day = due.astimezone(zone).date()
        later = [instant(t) for d in (day, day + timedelta(days=1))
                 for _, t in schedule(d, periods, zone) if instant(t) > due]
        if not later and not expired_clear:
            return
        next_due = min(later) if later else due
        # Undo can concern an early acknowledgment even after the early window
        # was shortened. The committed undo deadline still governs eligibility.
        earliest = due - timedelta(minutes=240) if allow_early else due

        def still_current():
            clock = utcnow()
            return (not self._closed and entry.state is ConfigEntryState.LOADED
                    and entry.runtime_data is self
                    and entry.data.get(CONF_SYNTHETIC_ONLY) is True
                    and entry.options.get("profiles", []) == profiles
                    and self._hass.config.time_zone == zone.key
                    and fresh(result["view"], profile_id, clock)
                    and (expired_clear or earliest <= instant(clock) < next_due)
                    and (expires_at is None or instant(clock) < expires_at))

        if not still_current():
            return
        try:
            async with asyncio.timeout(DISPATCH_TIMEOUT_SECONDS):
                outcome = await async_dispatch_payload(
                    self._hass, entry, profile_id, audience,
                    payload, still_current=still_current,
                    recipient_principal=recipient_principal)
            if outcome["failed"] or not outcome["submitted"]:
                _LOGGER.warning("Fictional medication notice not fully submitted")
        except (TimeoutError, ValueError, RuntimeError, OSError, KeyError, TypeError):
            _LOGGER.warning("Fictional medication notice submission unavailable")

    async def async_apply_staged_schedule(self, entry, profile_id, now, zone):
        """Explicit internal cutover; retry safely after an interrupted promotion."""
        async with self._lock:
            if self._closed or entry.data.get("synthetic_only") is not True:
                raise RuntimeError("Inactive preview required")
            if self._pending is not None:
                await asyncio.shield(self._pending)
            profiles = entry.options.get("profiles", [])
            profile = next((p for p in profiles if p["profile_id"] == profile_id), None)
            if profile is None or "pending_schedule" not in profile:
                raise ValueError("No staged schedule")
            replacement = staged_replacement(profile)
            _, old_identity = runtime_schedule(profile, zone)
            periods, new_identity = runtime_schedule(replacement, zone)
            if old_identity == new_identity:
                raise ValueError("No schedule change")

            def cutover():
                snapshot = ProfileStore(self._root, profile_id).read()
                identity = snapshot["projection"].get("schedule_identity")
                if not snapshot["revision"] or identity not in (old_identity, new_identity):
                    raise ValueError("Unknown durable schedule")
                if identity == new_identity:
                    # A previous cutover committed before config promotion.
                    return
                reconcile(self._root, profile_id, now, periods, zone,
                          schedule_identity=new_identity, migrate_schedule=True)

            self._pending = self._hass.async_add_executor_job(cutover)
            try:
                await asyncio.shield(self._pending)
            finally:
                if self._pending.done():
                    self._pending = None
            if self._closed or entry.options.get("profiles", []) != profiles:
                raise RuntimeError("Configuration changed during cutover; review before retry")
            self._hass.config_entries.async_update_entry(
                entry, options={**entry.options, "profiles": [
                    replacement if p["profile_id"] == profile_id else p for p in profiles
                ]})
            return replacement

    async def async_recover_schedule_promotions(self, entry, zone):
        """Promote only already-durable replacements; never initiate a cutover."""
        async with self._lock:
            if self._closed or entry.data.get("synthetic_only") is not True:
                raise RuntimeError("Inactive preview required")
            if self._pending is not None:
                await asyncio.shield(self._pending)
            profiles = entry.options.get("profiles", [])
            if not profiles:
                return
            def recover():
                promoted = []
                for profile in profiles:
                    profile_id = validate_profile(profile)["profile_id"]
                    root = Path(self._root)
                    staged = "pending_schedule" in profile
                    if not any((root / (profile_id + suffix)).exists()
                               for suffix in (".state.json", ".pending.json")):
                        if staged:
                            raise ValueError("Missing staged schedule history")
                        promoted.append(profile)
                        continue
                    snapshot = ProfileStore(root, profile_id).read()
                    public_view(snapshot)
                    projection = snapshot["projection"]
                    identity = projection.get("schedule_identity")
                    _, old_identity = runtime_schedule(profile, zone)
                    if not snapshot["revision"]:
                        raise ValueError("Unknown durable schedule")
                    if staged:
                        replacement = staged_replacement(profile)
                        _, new_identity = runtime_schedule(replacement, zone)
                        if old_identity == new_identity or identity not in (old_identity, new_identity):
                            raise ValueError("Unknown durable schedule")
                        promoted.append(replacement if identity == new_identity else profile)
                    elif identity == old_identity:
                        promoted.append(profile)
                    elif projection.get("schedule_previous_identity") == old_identity:
                        # Options may have rolled back before the delayed HA save.
                        # Only the exact predecessor of a committed cutover qualifies.
                        promoted.append(recover_committed_schedule(profile, zone, identity))
                    else:
                        raise ValueError("Unknown durable schedule")
                return promoted

            self._pending = self._hass.async_add_executor_job(recover)
            try:
                promoted = await asyncio.shield(self._pending)
            finally:
                if self._pending.done():
                    self._pending = None
            if self._closed or entry.options.get("profiles", []) != profiles:
                raise RuntimeError("Configuration changed during recovery")
            if promoted != profiles:
                self._hass.config_entries.async_update_entry(
                    entry, options={**entry.options, "profiles": promoted})

    async def async_close(self):
        """Reject new work and wait for any in-flight durable transaction."""
        self._closed = True
        if self._cancel_refresh is not None:
            self._cancel_refresh()
            self._cancel_refresh = None
        if self._refresh_task is not None:
            try:
                await asyncio.shield(self._refresh_task)
            finally:
                if self._refresh_task.done():
                    self._refresh_task = None
        async with self._lock:
            if self._pending is not None:
                try:
                    await asyncio.shield(self._pending)
                finally:
                    if self._pending.done():
                        self._pending = None
