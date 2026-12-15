# SPDX-License-Identifier: GPL-3.0-or-later
"""Validate registration of the single public, data-free dashboard resource."""
from unittest.mock import AsyncMock, patch

from pytest_homeassistant.common import MockConfigEntry

from custom_components.ha_family_medication.const import DOMAIN
from custom_components.ha_family_medication.frontend import CARD_URL


async def test_frontend_resource_is_registered_once(hass):
    entry = MockConfigEntry(domain=DOMAIN, data={"synthetic_only": True})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    # Real HTTP registration occurs on initial setup; reload must not duplicate it.
    with patch.object(hass.http, "async_register_static_paths", new_callable=AsyncMock) as register:
        assert await hass.config_entries.async_reload(entry.entry_id)
        register.assert_not_awaited()
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_frontend_resource_contains_no_runtime_data(hass, hass_client):
    entry = MockConfigEntry(domain=DOMAIN, data={"synthetic_only": True})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    client = await hass_client()
    response = await client.get(CARD_URL)
    assert response.status == 200
    body = await response.text()
    assert "ha-family-medication-card" in body
    assert "dashboard_profiles" in body
    assert "dashboard_status" in body
    assert "history.jsonl" not in body
    assert await hass.config_entries.async_unload(entry.entry_id)
