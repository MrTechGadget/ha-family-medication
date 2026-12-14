# SPDX-License-Identifier: GPL-3.0-or-later
"""Family Medication integration lifecycle (inactive synthetic scaffold)."""

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryError

from .const import CONF_SYNTHETIC_ONLY


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Load the scaffold only after explicit synthetic-preview consent."""
    if entry.data.get(CONF_SYNTHETIC_ONLY) is not True:
        raise ConfigEntryError("Only fictional-data preview setup is supported")
    # No services, entities, listeners, storage or reminders until runtime
    # migration is complete and tested. Do not touch legacy state.
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload the inactive scaffold; it owns no runtime resources yet."""
    return True
