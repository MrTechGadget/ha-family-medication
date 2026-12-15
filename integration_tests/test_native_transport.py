# SPDX-License-Identifier: GPL-3.0-or-later
"""Verify native HA transport boundaries while medication services remain inactive."""
from http import HTTPStatus

from homeassistant.components.config import config_entries
from homeassistant.setup import async_setup_component
from pytest_homeassistant.common import MockConfigEntry

from custom_components.ha_family_medication.const import DOMAIN


async def test_rest_options_flow_requires_admin(hass, hass_client, hass_admin_user):
    assert await async_setup_component(hass, "http", {})
    config_entries.async_setup(hass)
    entry = MockConfigEntry(domain=DOMAIN, data={"synthetic_only": True})
    entry.add_to_hass(hass)
    client = await hass_client()
    url = "/api/config/config_entries/options/flow"
    response = await client.post(url, json={"handler": entry.entry_id})
    assert response.status == HTTPStatus.OK
    flow = await response.json()
    assert flow["type"] == "form"
    assert flow["step_id"] == "add"

    # Same authenticated session, but administrative authorization was revoked.
    hass_admin_user.groups = []
    assert not hass_admin_user.is_admin
    response = await client.post(url, json={"handler": entry.entry_id})
    assert response.status == HTTPStatus.UNAUTHORIZED
    response = await client.post(url + "/" + flow["flow_id"], json={
        "profile_id": "fictional", "morning": "07:00", "evening": "20:00",
    })
    assert response.status == HTTPStatus.UNAUTHORIZED
    assert entry.options == {}
    hass.config_entries.options.async_abort(flow["flow_id"])


async def test_websocket_config_mutation_requires_admin(hass, hass_ws_client, hass_admin_user):
    assert await async_setup_component(hass, "config", {})
    entry = MockConfigEntry(domain=DOMAIN, data={"synthetic_only": True}, title="Preview")
    entry.add_to_hass(hass)
    ws = await hass_ws_client(hass)
    await ws.send_json({
        "id": 1, "type": "config_entries/update", "entry_id": entry.entry_id,
        "title": "Authorized preview",
    })
    result = await ws.receive_json()
    assert result["success"]
    assert entry.title == "Authorized preview"
    hass_admin_user.groups = []
    assert not hass_admin_user.is_admin
    await ws.send_json({
        "id": 2, "type": "config_entries/update", "entry_id": entry.entry_id,
        "title": "Unauthorized edit",
    })
    result = await ws.receive_json()
    assert not result["success"]
    assert result["error"]["code"] == "unauthorized"
    assert entry.title == "Authorized preview"
    assert entry.options == {}
