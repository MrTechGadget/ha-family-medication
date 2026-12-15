# SPDX-License-Identifier: GPL-3.0-or-later
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant.common import MockConfigEntry

from custom_components.ha_family_medication.const import DOMAIN, CONF_SYNTHETIC_ONLY


async def test_add_profile_and_reject_duplicate(hass):
    entry = MockConfigEntry(domain=DOMAIN, data={CONF_SYNTHETIC_ONLY: True})
    entry.add_to_hass(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.FORM
    data = {"profile_id": "p1", "morning": "07:00", "evening": "20:00"}
    result = await hass.config_entries.options.async_configure(result["flow_id"], data)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options["profiles"] == [{"profile_id": "p1", "periods": {"morning": "07:00", "evening": "20:00"}}]
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(result["flow_id"], data)
    assert result["type"] is FlowResultType.FORM
    assert result["errors"]["base"] == "duplicate_profile"
