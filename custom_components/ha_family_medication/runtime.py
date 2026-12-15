# SPDX-License-Identifier: GPL-3.0-or-later
"""Async bridge to the existing transactional runtime; no public transport."""
import asyncio
import logging
from datetime import timedelta
from functools import partial
from zoneinfo import ZoneInfo
from homeassistant.core import callback
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.util.dt import utcnow
from .const import CONF_SYNTHETIC_ONLY

from .runtime_coordinator import reconcile
from .profile_store import ProfileStore
from .sensor_projection import public_view
from .profile_config import runtime_schedule, validate_profile, recover_committed_schedule
from pathlib import Path


_LOGGER = logging.getLogger(__name__)
REFRESH_INTERVAL = timedelta(seconds=30)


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
                await self.async_refresh_profile(entry, profile["profile_id"])
            except (ValueError, RuntimeError, OSError, KeyError, TypeError):
                if not self._closed:
                    _LOGGER.exception("Synthetic medication lifecycle refresh failed")

    async def async_reconcile(self, profile, now, periods, zone, *, before_job=None, **kwargs):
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
            job = partial(reconcile, self._root, profile, now, periods, zone, **kwargs)
            self._pending = self._hass.async_add_executor_job(job)
            try:
                return await asyncio.shield(self._pending)
            finally:
                if self._pending.done():
                    self._pending = None

    async def async_refresh_profile(self, entry, profile_id, *, before_job=None, initialize=True):
        """Reconcile from server time and configuration, never a client checkpoint.

        The first trusted checkpoint is now; subsequent refreshes use the
        durable checkpoint. This internal lifecycle entry point sends no notices.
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
            matches = [p for p in entry.options.get("profiles", [])
                       if p["profile_id"] == profile_id]
            if len(matches) != 1:
                raise ValueError("Expected one configured profile")
            zone = ZoneInfo(self._hass.config.time_zone)
            periods, identity = runtime_schedule(matches[0], zone)
            now = utcnow()
            job = partial(reconcile, self._root, profile_id, now, periods, zone,
                          trusted_start=now if initialize else None,
                          schedule_identity=identity, include_actions=True)
            self._pending = self._hass.async_add_executor_job(job)
            try:
                return await asyncio.shield(self._pending)
            finally:
                if self._pending.done():
                    self._pending = None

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
