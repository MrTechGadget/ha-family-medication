# SPDX-License-Identifier: GPL-3.0-or-later
"""Family Medication integration lifecycle (inactive synthetic preview)."""

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryError

from .const import CONF_SYNTHETIC_ONLY, DOMAIN
from .runtime import Runtime


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Attach an inactive runtime after explicit synthetic-preview consent."""
    if entry.data.get(CONF_SYNTHETIC_ONLY) is not True:
        raise ConfigEntryError("Only fictional-data preview setup is supported")
    entry.runtime_data = Runtime(
        hass, hass.config.path(".storage", DOMAIN + "_preview", entry.entry_id)
    )
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Drain pending work before unloading."""
    await entry.runtime_data.async_close()
    return True
