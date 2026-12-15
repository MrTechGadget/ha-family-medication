# SPDX-License-Identifier: GPL-3.0-or-later
"""Native setup flow for the inactive synthetic preview."""

from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.config_entries import ConfigFlowResult

from .const import CONF_SYNTHETIC_ONLY, DOMAIN
from .profile_config import validate_profile

CONF_PROFILES = "profiles"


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
            return self.async_show_menu(step_id="init", menu_options=["add", "edit", "remove"])
        return await self.async_step_add(user_input)

    async def async_step_add(self, user_input=None):
        profiles = list(self.config_entry.options.get(CONF_PROFILES, []))
        errors = {}
        if user_input is not None:
            try:
                periods = {k: user_input[k] for k in ("morning", "afternoon", "evening") if user_input.get(k)}
                profile = validate_profile({"profile_id": user_input["profile_id"], "periods": periods})
                if any(p["profile_id"] == profile["profile_id"] for p in profiles):
                    errors["base"] = "duplicate_profile"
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
                periods = {k: user_input[k] for k in ("morning", "afternoon", "evening") if user_input.get(k)}
                updated = validate_profile({"profile_id": self._selected, "periods": periods})
                return self._save([updated if p["profile_id"] == self._selected else p for p in profiles])
            except (ValueError, TypeError, KeyError):
                errors["base"] = "invalid_profile"
        periods = existing["periods"]
        return self.async_show_form(step_id="schedule", errors=errors, data_schema=vol.Schema({
            vol.Required("morning", default=periods["morning"]): str,
            vol.Optional("afternoon", default=periods.get("afternoon", "")): str,
            vol.Required("evening", default=periods["evening"]): str,
        }))

    async def async_step_remove(self, user_input=None):
        profiles = self._profiles()
        errors = {}
        if user_input is not None:
            if user_input.get("confirm") is True:
                return self._save([p for p in profiles if p["profile_id"] != user_input["profile_id"]])
            errors["base"] = "confirmation_required"
        return self.async_show_form(step_id="remove", errors=errors, data_schema=vol.Schema({
            vol.Required("profile_id"): vol.In([p["profile_id"] for p in profiles]),
            vol.Required("confirm", default=False): bool,
        }))
