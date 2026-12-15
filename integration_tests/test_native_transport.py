# SPDX-License-Identifier: GPL-3.0-or-later
"""Verify native HA configuration and fictional medication command boundaries."""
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


async def test_preview_medication_service_rest_and_websocket(hass, hass_client, hass_ws_client,
                                                        hass_admin_user, hass_read_only_user):
    from datetime import datetime, timedelta
    from unittest.mock import patch
    from zoneinfo import ZoneInfo
    from custom_components.ha_family_medication.const import SERVICE_PREVIEW_COMMAND
    from custom_components.ha_family_medication.profile_config import runtime_schedule

    assert await async_setup_component(hass, "api", {})
    assert await async_setup_component(hass, "websocket_api", {})
    profile = {"profile_id": "p1", "ha_user_id": hass_admin_user.id,
               "periods": {"morning": "07:00", "evening": "20:00"}}
    entry = MockConfigEntry(domain=DOMAIN, data={"synthetic_only": True}, options={"profiles": [profile]})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    zone = ZoneInfo(hass.config.time_zone)
    now = datetime(2026, 1, 3, 7, tzinfo=zone)
    periods, identity = runtime_schedule(profile, zone)
    runtime = entry.runtime_data
    initial = await runtime.async_reconcile("p1", now, periods, zone,
        trusted_start=now-timedelta(hours=1), schedule_identity=identity, include_actions=True)
    data = {"profile_id": "p1", **initial["dashboard_actions"]["morning"][0]}
    client = await hass_client()
    ws = await hass_ws_client(hass)
    url = f"/api/services/{DOMAIN}/{SERVICE_PREVIEW_COMMAND}"

    with patch("custom_components.ha_family_medication.services.utcnow", return_value=now):
        # Actual REST positive control.
        response = await client.post(url, json=data)
        assert response.status == HTTPStatus.OK
        taken = await runtime.async_reconcile("p1", now, periods, zone,
            schedule_identity=identity, include_actions=True)
        assert taken["view"]["periods"]["morning"]["status"] == "taken"
        undo = {"profile_id": "p1", **taken["dashboard_actions"]["morning"][0]}
        hass.config_entries.async_update_entry(entry, options={"profiles": [
            {**profile, "ha_user_id": hass_read_only_user.id}]})
        # Unmapped admin is denied through the actual WebSocket service path.
        await ws.send_json({"id": 1, "type": "call_service", "domain": DOMAIN,
                            "service": SERVICE_PREVIEW_COMMAND, "service_data": undo})
        assert not (await ws.receive_json())["success"]
        # REST denial is independent; a supplied identity must not be accepted.
        response = await client.post(url, json=undo)
        assert response.status != HTTPStatus.OK
        response = await client.post(url, json={**undo, "user_id": hass_read_only_user.id})
        assert response.status != HTTPStatus.OK
        unchanged = await runtime.async_reconcile("p1", now, periods, zone,
            schedule_identity=identity, include_actions=True)
        assert unchanged["view"] == taken["view"]
        assert unchanged["history"] == taken["history"]
        hass.config_entries.async_update_entry(entry, options={"profiles": [profile]})
        await ws.send_json({"id": 2, "type": "call_service", "domain": DOMAIN,
                            "service": SERVICE_PREVIEW_COMMAND, "service_data": undo})
        assert (await ws.receive_json())["success"]
        corrected = await runtime.async_reconcile("p1", now, periods, zone,
            schedule_identity=identity, include_actions=True)
        assert corrected["view"]["periods"]["morning"]["status"] == "due"
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert not hass.services.has_service(DOMAIN, SERVICE_PREVIEW_COMMAND)


async def test_default_preview_registers_and_unloads_command_service(hass):
    from custom_components.ha_family_medication.const import SERVICE_PREVIEW_COMMAND
    entry = MockConfigEntry(domain=DOMAIN, data={"synthetic_only": True})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    assert hass.services.has_service(DOMAIN, SERVICE_PREVIEW_COMMAND)
    assert await hass.config_entries.async_reload(entry.entry_id)
    assert hass.services.has_service(DOMAIN, SERVICE_PREVIEW_COMMAND)
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert not hass.services.has_service(DOMAIN, SERVICE_PREVIEW_COMMAND)


async def test_no_synthetic_consent_no_command_service(hass):
    from custom_components.ha_family_medication.const import SERVICE_PREVIEW_COMMAND
    entry = MockConfigEntry(domain=DOMAIN, data={"synthetic_only": False})
    entry.add_to_hass(hass)
    assert not await hass.config_entries.async_setup(entry.entry_id)
    assert not hass.services.has_service(DOMAIN, SERVICE_PREVIEW_COMMAND)


async def test_uninitialized_profile_cannot_be_acknowledged(hass, hass_admin_user):
    import pytest
    from homeassistant.core import Context
    from homeassistant.exceptions import ServiceValidationError
    from custom_components.ha_family_medication.const import SERVICE_PREVIEW_COMMAND
    profile = {"profile_id": "p1", "ha_user_id": hass_admin_user.id,
               "periods": {"morning": "07:00", "evening": "20:00"}}
    entry = MockConfigEntry(domain=DOMAIN, data={"synthetic_only": True}, options={"profiles": [profile]})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(DOMAIN, SERVICE_PREVIEW_COMMAND, {
            "profile_id": "p1", "period": "morning", "action": "acknowledge",
            "due": "2026-01-03T07:00:00+00:00", "generation": 0,
        }, blocking=True, context=Context(user_id=hass_admin_user.id))
    assert await hass.config_entries.async_unload(entry.entry_id)
