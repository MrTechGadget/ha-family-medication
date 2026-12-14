# SPDX-License-Identifier: GPL-3.0-or-later
"""Native setup flow for the inactive synthetic preview."""

from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.config_entries import ConfigFlowResult

from .const import CONF_SYNTHETIC_ONLY, DOMAIN


class FamilyMedicationConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Create a single household entry, without enabling medication reminders."""

    VERSION = 1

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
