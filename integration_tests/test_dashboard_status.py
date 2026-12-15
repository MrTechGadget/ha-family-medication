# SPDX-License-Identifier: GPL-3.0-or-later
"""Exercise scoped status through real HA WebSocket transport."""
from datetime import datetime
from unittest.mock import patch
from zoneinfo import ZoneInfo

from homeassistant.setup import async_setup_component
from pytest_homeassistant.common import MockConfigEntry

from custom_components.ha_family_medication.const import DOMAIN

COMMAND = DOMAIN + "/dashboard_status"
CLOCK = "custom_components.ha_family_medication.runtime.utcnow"


async def test_status_scope_and_unload(hass, hass_ws_client, hass_admin_user, hass_read_only_user):
    assert await async_setup_component(hass, "websocket_api", {})
    profiles = [
        {"profile_id": "p1", "ha_user_id": hass_admin_user.id,
         "periods": {"morning": "07:00", "evening": "20:00"}},
        {"profile_id": "p2", "ha_user_id": hass_read_only_user.id,
         "periods": {"morning": "08:00", "evening": "21:00"}},
    ]
    entry = MockConfigEntry(domain=DOMAIN, data={"synthetic_only": True},
                            options={"profiles": profiles})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    now = datetime(2026, 1, 3, 7, tzinfo=ZoneInfo(hass.config.time_zone))
    ws = await hass_ws_client(hass)

    async def request(ident, profile, **extra):
        await ws.send_json({"id": ident, "type": COMMAND, "profile_id": profile, **extra})
        return await ws.receive_json()

    with patch(CLOCK, return_value=now):
        assert (await request(1, "p1"))["error"]["code"] == "not_available"
        for profile in profiles:
            await entry.runtime_data.async_refresh_profile(entry, profile["profile_id"])
        allowed = await request(2, "p1")
        assert allowed["success"]
        assert set(allowed["result"]) == {"view", "dashboard_actions"}
        assert allowed["result"]["view"]["profile"] == "p1"
        assert allowed["result"]["view"]["periods"]["morning"]["status"] == "due"
        assert (await request(3, "p2"))["error"]["code"] == "unauthorized"
        assert (await request(4, "unknown"))["error"]["code"] == "unauthorized"
        assert not (await request(5, "p2", user_id=hass_read_only_user.id))["success"]
        updated = [profiles[0], {**profiles[1], "caregiver_profiles": ["p1"]}]
        hass.config_entries.async_update_entry(entry, options={"profiles": updated})
        allowed = await request(6, "p2")
        assert allowed["success"] and allowed["result"]["view"]["profile"] == "p2"
        hass.config_entries.async_update_entry(entry, options={"profiles": profiles})
        assert (await request(7, "p2"))["error"]["code"] == "unauthorized"
        assert not hass.states.async_entity_ids(DOMAIN)
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert (await request(8, "p1"))["error"]["code"] == "not_available"


async def test_status_rechecks_access_before_response(hass, hass_ws_client, hass_admin_user):
    assert await async_setup_component(hass, "websocket_api", {})
    profile = {"profile_id": "p1", "ha_user_id": hass_admin_user.id,
               "periods": {"morning": "07:00", "evening": "20:00"}}
    entry = MockConfigEntry(domain=DOMAIN, data={"synthetic_only": True},
                            options={"profiles": [profile]})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    runtime = entry.runtime_data
    now = datetime(2026, 1, 3, 7, tzinfo=ZoneInfo(hass.config.time_zone))
    original = runtime.async_refresh_profile

    async def revoke_after_read(*args, **kwargs):
        result = await original(*args, **kwargs)
        hass.config_entries.async_update_entry(entry, options={"profiles": [
            {k: v for k, v in profile.items() if k != "ha_user_id"}]})
        return result

    with patch(CLOCK, return_value=now):
        await original(entry, "p1")
        ws = await hass_ws_client(hass)
        with patch.object(runtime, "async_refresh_profile", side_effect=revoke_after_read):
            await ws.send_json({"id": 1, "type": COMMAND, "profile_id": "p1"})
            response = await ws.receive_json()
        assert not response["success"]
        assert response["error"]["code"] == "unauthorized"
        assert "result" not in response
    assert await hass.config_entries.async_unload(entry.entry_id)
