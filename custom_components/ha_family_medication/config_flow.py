# SPDX-License-Identifier: GPL-3.0-or-later
"""Native setup flow for the inactive synthetic preview."""

from typing import Any
from pathlib import Path

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.config_entries import ConfigFlowResult

from .const import CONF_SYNTHETIC_ONLY, DOMAIN
from .profile_config import validate_profile, runtime_schedule
from .notification_preferences import preferences, DEFAULTS, RANGES
from .location_presence import configured_zones
from zoneinfo import ZoneInfo
from .command_policy import Denied
from .notification_targets import async_validate_notification_target
from homeassistant.helpers import selector

CONF_PROFILES = "profiles"
CONF_RETIRED = "retired_profile_ids"
PERIODS = ("morning", "afternoon", "evening")


def _schedule_input(user_input):
    periods = {k: user_input[k] for k in PERIODS if user_input.get(k)}
    weekend = {k: user_input["weekend_" + k] for k in PERIODS if user_input.get("weekend_" + k)}
    return {"periods": periods, "weekend_periods": weekend}


def _weekend_fields(existing=None):
    existing = existing or {}
    return {vol.Optional("weekend_" + k, default=existing.get(k, "")): str for k in PERIODS}


class FamilyMedicationConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Create a single household entry, without enabling medication reminders."""

    VERSION = 1

    @staticmethod
    def async_get_options_flow(config_entry):
        return ProfileOptionsFlow()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Require explicit fictional-data consent before creating an entry."""
        await self.async_set_unique_id(DOMAIN)
        self._abort_if_unique_id_configured()
        errors: dict[str, str] = {}
        if user_input is not None:
            if user_input.get(CONF_SYNTHETIC_ONLY) is True:
                return self.async_create_entry(
                    title="Family Medication (inactive preview)",
                    data={CONF_SYNTHETIC_ONLY: True},
                )
            errors["base"] = "synthetic_only_required"

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {vol.Required(CONF_SYNTHETIC_ONLY, default=False): bool}
            ),
            errors=errors,
        )


class ProfileOptionsFlow(config_entries.OptionsFlow):
    """Add fictional household profiles without activating the runtime."""

    async def async_step_init(self, user_input=None):
        if self.config_entry.data.get(CONF_SYNTHETIC_ONLY) is not True:
            return self.async_abort(reason="synthetic_only_required")
        profiles = list(self.config_entry.options.get(CONF_PROFILES, []))
        if profiles and user_input is None:
            return self.async_show_menu(step_id="init", menu_options=["add", "edit", "caregivers", "notifications", "preferences", "locations", "identity", "remove"])
        return await self.async_step_add(user_input)

    async def async_step_add(self, user_input=None):
        profiles = list(self.config_entry.options.get(CONF_PROFILES, []))
        errors = {}
        if user_input is not None:
            try:
                profile = validate_profile({"profile_id": user_input["profile_id"], **_schedule_input(user_input)})
                if any(p["profile_id"] == profile["profile_id"] for p in profiles):
                    errors["base"] = "duplicate_profile"
                elif profile["profile_id"] in self.config_entry.options.get(CONF_RETIRED, []):
                    errors["base"] = "retired_profile"
                elif len(profiles) >= 5:
                    errors["base"] = "profile_limit"
                else:
                    return self.async_create_entry(
                        title="", data={**self.config_entry.options, CONF_PROFILES: [*profiles, profile]}
                    )
            except (ValueError, TypeError, KeyError):
                errors["base"] = "invalid_profile"
        return self.async_show_form(
            step_id="add",
            data_schema=vol.Schema({
                vol.Required("profile_id"): str,
                vol.Required("morning", default="07:00"): str,
                vol.Optional("afternoon"): str,
                vol.Required("evening", default="20:00"): str,
                **_weekend_fields(),
            }),
            errors=errors,
        )


    def _profiles(self):
        return list(self.config_entry.options.get(CONF_PROFILES, []))

    def _save(self, profiles):
        return self.async_create_entry(
            title="", data={**self.config_entry.options, CONF_PROFILES: profiles}
        )

    async def async_step_edit(self, user_input=None):
        profiles = self._profiles()
        if user_input is not None:
            self._selected = user_input["profile_id"]
            return await self.async_step_schedule()
        return self.async_show_form(step_id="edit", data_schema=vol.Schema({
            vol.Required("profile_id"): vol.In([p["profile_id"] for p in profiles])
        }))

    async def async_step_schedule(self, user_input=None):
        profiles = self._profiles()
        existing = next((p for p in profiles if p["profile_id"] == self._selected), None)
        if existing is None:
            return self.async_abort(reason="profile_missing")
        errors = {}
        if user_input is not None:
            try:
                if "pending_schedule" in existing:
                    return self.async_abort(reason="schedule_already_staged")
                updated = dict(existing)
                updated.pop("weekend_periods", None)
                updated.update(validate_profile({"profile_id": self._selected, **_schedule_input(user_input)}))
                zone = ZoneInfo(self.hass.config.time_zone)
                if runtime_schedule(updated, zone)[1] != runtime_schedule(existing, zone)[1]:
                    # Until native cutover is wired, refuse changes to any
                    # profile with durable or pending history, even unloaded.
                    root = Path(self.hass.config.path(".storage", DOMAIN + "_preview", self.config_entry.entry_id))
                    def has_history():
                        return any((root / (self._selected + suffix)).exists()
                                   for suffix in (".state.json", ".pending.json"))
                    if await self.hass.async_add_executor_job(has_history):
                        if self._profiles() != profiles:
                            return self.async_abort(reason="configuration_changed")
                        if user_input.get("stage_cutover") is not True:
                            errors["base"] = "schedule_cutover_required"
                        else:
                            staged = {**existing, "pending_schedule": validate_profile(updated)}
                            return self._save([staged if p["profile_id"] == self._selected else p for p in profiles])
                    elif self._profiles() != profiles:
                        return self.async_abort(reason="configuration_changed")
                    else:
                        return self._save([updated if p["profile_id"] == self._selected else p for p in profiles])
                else:
                    return self._save([updated if p["profile_id"] == self._selected else p for p in profiles])
            except (ValueError, TypeError, KeyError):
                errors["base"] = "invalid_profile"
        periods = existing["periods"]
        return self.async_show_form(step_id="schedule", errors=errors, data_schema=vol.Schema({
            vol.Required("morning", default=periods["morning"]): str,
            vol.Optional("afternoon", default=periods.get("afternoon", "")): str,
            vol.Required("evening", default=periods["evening"]): str,
            **_weekend_fields(existing.get("weekend_periods")),
            vol.Optional("stage_cutover", default=False): bool,
        }))

    async def async_step_remove(self, user_input=None):
        profiles = self._profiles()
        errors = {}
        if user_input is not None:
            if user_input.get("confirm") is True:
                removed = user_input["profile_id"]
                if any(p["profile_id"] == removed and "pending_schedule" in p for p in profiles):
                    return self.async_abort(reason="schedule_already_staged")
                remaining = []
                for p in profiles:
                    if p["profile_id"] == removed:
                        continue
                    if "caregiver_profiles" in p:
                        p = {**p, "caregiver_profiles": [x for x in p["caregiver_profiles"] if x != removed]}
                    remaining.append(p)
                retired = sorted(set(self.config_entry.options.get(CONF_RETIRED, [])) | {removed})
                return self.async_create_entry(title="", data={**self.config_entry.options,
                    CONF_PROFILES: remaining, CONF_RETIRED: retired})
            errors["base"] = "confirmation_required"
        return self.async_show_form(step_id="remove", errors=errors, data_schema=vol.Schema({
            vol.Required("profile_id"): vol.In([p["profile_id"] for p in profiles]),
            vol.Required("confirm", default=False): bool,
        }))


    async def async_step_caregivers(self, user_input=None):
        profiles = self._profiles()
        if user_input is not None:
            self._selected = user_input["profile_id"]
            return await self.async_step_assign_caregivers()
        return self.async_show_form(step_id="caregivers", data_schema=vol.Schema({
            vol.Required("profile_id"): vol.In([p["profile_id"] for p in profiles])
        }))

    async def async_step_assign_caregivers(self, user_input=None):
        profiles = self._profiles()
        existing = next((p for p in profiles if p["profile_id"] == self._selected), None)
        if existing is None:
            return self.async_abort(reason="profile_missing")
        choices = [p["profile_id"] for p in profiles if p["profile_id"] != self._selected]
        errors = {}
        if user_input is not None:
            caregivers = user_input.get("caregiver_profiles", [])
            if (not isinstance(caregivers, list) or
                    any(not isinstance(p, str) or p not in choices for p in caregivers) or
                    len(set(caregivers)) != len(caregivers)):
                errors["base"] = "invalid_caregivers"
            else:
                updated = {**existing, "caregiver_profiles": caregivers}
                return self._save([updated if p["profile_id"] == self._selected else p for p in profiles])
        return self.async_show_form(step_id="assign_caregivers", errors=errors, data_schema=vol.Schema({
            vol.Optional("caregiver_profiles", default=existing.get("caregiver_profiles", [])):
                selector.SelectSelector(selector.SelectSelectorConfig(options=choices, multiple=True))
        }))


    async def async_step_notifications(self, user_input=None):
        profiles = self._profiles()
        if user_input is not None:
            self._selected = user_input["profile_id"]
            return await self.async_step_notification_target()
        return self.async_show_form(step_id="notifications", data_schema=vol.Schema({
            vol.Required("profile_id"): vol.In([p["profile_id"] for p in profiles])
        }))

    async def async_step_notification_target(self, user_input=None):
        profiles = self._profiles()
        existing = next((p for p in profiles if p["profile_id"] == self._selected), None)
        if existing is None:
            return self.async_abort(reason="profile_missing")
        errors = {}
        if user_input is not None:
            target = user_input.get("notification_target", {})
            try:
                validated = await async_validate_notification_target(self.hass, existing, target)
            except Denied:
                errors["base"] = "invalid_notification_target"
            else:
                if self._profiles() != profiles:
                    return self.async_abort(reason="configuration_changed")
                updated = {**existing, "notification_target": validated}
                return self._save([updated if p["profile_id"] == self._selected else p for p in profiles])
        return self.async_show_form(step_id="notification_target", errors=errors, data_schema=vol.Schema({
            vol.Optional("notification_target", default=existing.get("notification_target", {})):
                selector.TargetSelector(selector.TargetSelectorConfig(device=[selector.DeviceFilterSelectorConfig(integration="mobile_app")]))
        }))


    async def async_step_preferences(self, user_input=None):
        profiles = self._profiles()
        if user_input is not None:
            self._selected = user_input["profile_id"]
            return await self.async_step_notification_preferences()
        return self.async_show_form(step_id="preferences", data_schema=vol.Schema({
            vol.Required("profile_id"): vol.In([p["profile_id"] for p in profiles])
        }))

    async def async_step_notification_preferences(self, user_input=None):
        profiles = self._profiles()
        existing = next((p for p in profiles if p["profile_id"] == self._selected), None)
        if existing is None:
            return self.async_abort(reason="profile_missing")
        errors = {}
        if user_input is not None:
            try:
                values = preferences({"notification_preferences": user_input})
                updated = {**existing, "notification_preferences": values}
                return self._save([updated if p["profile_id"] == self._selected else p for p in profiles])
            except (ValueError, TypeError):
                errors["base"] = "invalid_notification_preferences"
        values = preferences(existing)
        fields = {}
        for key in DEFAULTS:
            validator = vol.All(int, vol.Range(min=RANGES[key][0], max=RANGES[key][1])) if key in RANGES else bool
            fields[vol.Required(key, default=values[key])] = validator
        return self.async_show_form(step_id="notification_preferences", errors=errors,
                                    data_schema=vol.Schema(fields))


    async def async_step_locations(self, user_input=None):
        profiles = self._profiles()
        if user_input is not None:
            self._selected = user_input["profile_id"]
            return await self.async_step_location_zones()
        return self.async_show_form(step_id="locations", data_schema=vol.Schema({
            vol.Required("profile_id"): vol.In([p["profile_id"] for p in profiles])
        }))

    async def async_step_location_zones(self, user_input=None):
        profiles = self._profiles()
        existing = next((p for p in profiles if p["profile_id"] == self._selected), None)
        if existing is None:
            return self.async_abort(reason="profile_missing")
        errors = {}
        if user_input is not None:
            try:
                zones = configured_zones(user_input)
                if any(self.hass.states.get(z) is None or
                       self.hass.states.get(z).attributes.get("passive", False) for z in zones):
                    raise ValueError("Unavailable location destination")
                updated = {**existing, "location_zones": list(zones)}
                return self._save([updated if p["profile_id"] == self._selected else p for p in profiles])
            except (ValueError, TypeError):
                errors["base"] = "invalid_location_zones"
        return self.async_show_form(step_id="location_zones", errors=errors, data_schema=vol.Schema({
            vol.Optional("location_zones", default=existing.get("location_zones", [])):
                selector.EntitySelector(selector.EntitySelectorConfig(domain="zone", multiple=True))
        }))


    async def async_step_identity(self, user_input=None):
        profiles = self._profiles()
        if user_input is not None:
            self._selected = user_input["profile_id"]
            return await self.async_step_assign_identity()
        return self.async_show_form(step_id="identity", data_schema=vol.Schema({
            vol.Required("profile_id"): vol.In([p["profile_id"] for p in profiles])
        }))

    async def async_step_assign_identity(self, user_input=None):
        profiles = self._profiles()
        existing = next((p for p in profiles if p["profile_id"] == self._selected), None)
        if existing is None:
            return self.async_abort(reason="profile_missing")
        users = await self.hass.auth.async_get_users()
        assigned = {p.get("ha_user_id") for p in profiles if p["profile_id"] != self._selected}
        choices = {u.id: u.name or u.id for u in users
                   if u.is_active and not u.system_generated and u.id not in assigned}
        errors = {}
        if user_input is not None:
            principal = user_input.get("ha_user_id", "")
            if principal and principal not in choices:
                errors["base"] = "invalid_identity"
            else:
                updated = dict(existing)
                if principal != existing.get("ha_user_id", ""):
                    updated.pop("notification_target", None)
                updated.pop("ha_user_id", None)
                if principal:
                    updated["ha_user_id"] = principal
                return self._save([updated if p["profile_id"] == self._selected else p for p in profiles])
        return self.async_show_form(step_id="assign_identity", errors=errors, data_schema=vol.Schema({
            vol.Optional("ha_user_id", default=existing.get("ha_user_id", "") if existing.get("ha_user_id") in choices else ""):
                selector.SelectSelector(selector.SelectSelectorConfig(options=[
                    {"value": "", "label": "Unassigned"},
                    *[{"value": k, "label": v} for k, v in choices.items()]
                ]))
        }))
