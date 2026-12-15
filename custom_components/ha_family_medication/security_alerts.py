# SPDX-License-Identifier: GPL-3.0-or-later
"""Bounded, privacy-preserving security issue for the native preview."""
import asyncio
from copy import deepcopy
import logging

from homeassistant.config_entries import ConfigEntryState
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import device_registry as dr

from homeassistant.helpers import issue_registry as ir

from .const import DOMAIN, CONF_SYNTHETIC_ONLY
from .notification_targets import async_validate_notification_target
from .command_policy import Denied

_LOGGER = logging.getLogger(__name__)
ISSUE_ID = "unauthorized_command"


def report_denied_identity(hass, principal):
    """Keep the verified actor in logs, not in the shared repairs payload."""
    _LOGGER.warning("Rejected unauthorized medication command from HA user %s",
                    principal or "anonymous")
    try:
        ir.async_create_issue(
            hass, DOMAIN, ISSUE_ID, is_fixable=False, is_persistent=True,
            severity=ir.IssueSeverity.WARNING, translation_key=ISSUE_ID,
        )
    except Exception:
        # Alert delivery must never turn a rejected action into an accepted one.
        _LOGGER.exception("Unable to create medication security repair issue")

    try:
        dispatcher = getattr(hass, "data", {}).get(DISPATCHER_KEY)
        if dispatcher is not None:
            dispatcher.schedule()
    except Exception:
        # Scheduling a notification must not interfere with the denial.
        _LOGGER.warning("Unable to schedule medication security notification")


DISPATCHER_KEY = DOMAIN + "_security_dispatcher"
COOLDOWN_SECONDS = 300


class SecurityAlertDispatcher:
    """Bound generic security push attempts, without delaying command rejection."""

    def __init__(self, hass, entry):
        self.hass = hass
        self.entry = entry
        self._task = None
        self._closed = False
        self._last_attempt = float("-inf")

    def _active(self):
        return (not self._closed and self.entry.state is ConfigEntryState.LOADED
                and self.entry.data.get(CONF_SYNTHETIC_ONLY) is True)

    def schedule(self):
        if not self._active():
            return
        now = self.hass.loop.time()
        if (now - self._last_attempt < COOLDOWN_SECONDS
                or (self._task is not None and not self._task.done())):
            return
        self._last_attempt = now
        self._task = self.hass.async_create_task(self._send())

    async def _send(self):
        try:
            await self._send_to_admins()
        except Exception:
            # No exception or transport payload is returned to the caller.
            _LOGGER.warning("Medication security notification dispatch failed")

    async def _send_to_admins(self):
        hass, entry = self.hass, self.entry
        profiles = deepcopy(entry.options.get("profiles", []))
        if not hass.services.has_service("notify", "send_message"):
            return
        sent = set()
        for profile in profiles:
            principal = profile.get("ha_user_id")
            user = await hass.auth.async_get_user(principal) if principal else None
            if user is None or not user.is_active or user.system_generated or not user.is_admin:
                continue
            target = profile.get("notification_target", {})
            ids = target.get("device_id", []) if isinstance(target, dict) else []
            if not isinstance(ids, list):
                continue
            for device_id in ids:
                if not isinstance(device_id, str):
                    continue
                try:
                    await async_validate_notification_target(hass, profile, {"device_id": [device_id]})
                except Denied:
                    continue
                if not self._active() or entry.options.get("profiles", []) != profiles:
                    return
                # Re-resolve the admin after the device validation await.
                user = await hass.auth.async_get_user(principal)
                if user is None or not user.is_active or user.system_generated or not user.is_admin:
                    continue
                # The final target resolution below is synchronous: never
                # dispatch to a broad device target or a renamed legacy service.
                if not self._active() or entry.options.get("profiles", []) != profiles:
                    return
                device = dr.async_get(hass).async_get(device_id)
                if device is None or device.disabled_by is not None:
                    continue
                mobile = [hass.config_entries.async_get_entry(i) for i in device.config_entries]
                mobile = [e for e in mobile if e is not None and e.domain == "mobile_app"]
                if not mobile or any(e.disabled_by is not None or e.data.get("user_id") != principal
                                     for e in mobile):
                    continue
                loaded = {e.entry_id for e in mobile if e.state is ConfigEntryState.LOADED}
                registry = er.async_get(hass)
                entities = [e for e in er.async_entries_for_device(registry, device_id)
                            if e.device_id == device_id and e.platform == "mobile_app"
                            and e.entity_id.startswith("notify.")
                            and e.config_entry_id in loaded and e.disabled_by is None]
                # Ambiguous or missing recipients fail closed.
                if len(entities) != 1:
                    continue
                entity_id = entities[0].entity_id
                if entity_id in sent:
                    continue
                sent.add(entity_id)
                try:
                    await hass.services.async_call(
                        "notify", "send_message",
                        {"title": "Family Medication security warning",
                         "message": "An unauthorized request was rejected. Review Home Assistant Repairs and system logs."},
                        target={"entity_id": entity_id}, blocking=True,
                    )
                except Exception:
                    _LOGGER.warning("Medication security notification delivery failed")

    async def async_close(self):
        self._closed = True
        if self._task is not None and not self._task.done():
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        self._task = None
