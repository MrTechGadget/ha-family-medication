# SPDX-License-Identifier: GPL-3.0-or-later
"""Exercise registry-backed routing using a fictional native transport object."""
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
import pytest_asyncio
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import EVENT_HOMEASSISTANT_FINAL_WRITE
from homeassistant.helpers import device_registry as dr
from pytest_homeassistant.common import MockConfigEntry

from custom_components.ha_family_medication.actionable_transport import async_dispatch_payload
from custom_components.ha_family_medication.command_policy import Denied, action_id
from custom_components.ha_family_medication.const import DOMAIN
from custom_components.ha_family_medication.notification_payloads import escalation_payload

OCCURRENCE = '["child","morning","2026-01-03T07:00:00+00:00"]'


@pytest_asyncio.fixture
async def household(hass, hass_admin_user, hass_read_only_user):
    profiles, registrations, devices = [], {}, {}
    transport = SimpleNamespace(registered_targets={}, async_send_message=AsyncMock())
    for name, user in (("parent", hass_admin_user), ("child", hass_read_only_user)):
        key = "fictional-registration-" + name
        mobile = MockConfigEntry(domain="mobile_app", state=ConfigEntryState.LOADED,
                                 data={"user_id": user.id, "webhook_id": key,
                                       "app_data": {"push_websocket_channel": True}})
        mobile.add_to_hass(hass)
        device = dr.async_get(hass).async_get_or_create(
            config_entry_id=mobile.entry_id, identifiers={("mobile_app", name)})
        registrations[key], devices[key] = mobile, device
        transport.registered_targets["mobile_app_" + name] = key
        profiles.append({"profile_id": name, "ha_user_id": user.id,
                         "periods": {"morning": "07:00", "evening": "20:00"},
                         "notification_target": {"device_id": [device.id]}})
    profiles[1]["caregiver_profiles"] = ["parent"]
    entry = MockConfigEntry(domain=DOMAIN, data={"synthetic_only": True},
                            options={"profiles": profiles})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    hass.data["mobile_app"] = {"config_entries": registrations,
                               "devices": devices, "notify": transport}
    try:
        yield entry, profiles, transport, devices
    finally:
        hass.data.pop("mobile_app")
        assert await hass.config_entries.async_unload(entry.entry_id)
        for mobile in registrations.values():
            mobile._async_set_state(hass, ConfigEntryState.NOT_LOADED, None)
        await hass.async_block_till_done()
        hass.bus.async_fire(EVENT_HOMEASSISTANT_FINAL_WRITE)
        await hass.async_block_till_done()


def escalation():
    return escalation_payload({"occurrence": OCCURRENCE,
                               "action": action_id("parent_ack", OCCURRENCE, 0)})


async def test_actionable_caregiver_routing(hass, household):
    entry, _, transport, _ = household
    events = []
    unsub = hass.bus.async_listen("call_service", lambda event: events.append(event.data))
    try:
        payload = escalation()
        result = await async_dispatch_payload(hass, entry, "child", "caregivers", payload)
        assert result == {"submitted": 1, "failed": 0, "configuration_changed": False}
        transport.async_send_message.assert_awaited_once_with(
            **payload, target=["fictional-registration-parent"])
        await hass.async_block_till_done()
        assert not any("fictional-registration" in str(event) for event in events)
    finally:
        unsub()


async def test_actionable_rejects_wrong_audience(hass, household):
    entry, _, transport, _ = household
    with pytest.raises(Denied):
        await async_dispatch_payload(hass, entry, "child", "member", escalation())
    transport.async_send_message.assert_not_awaited()


async def test_actionable_rejects_foreign_device(hass, household):
    entry, profiles, transport, devices = household
    parent = {**profiles[0], "notification_target": {
        "device_id": [devices["fictional-registration-child"].id]}}
    hass.config_entries.async_update_entry(entry, options={"profiles": [parent, profiles[1]]})
    result = await async_dispatch_payload(hass, entry, "child", "caregivers", escalation())
    assert result["failed"] == 1 and result["submitted"] == 0
    transport.async_send_message.assert_not_awaited()


async def test_actionable_rejects_stale_native_mapping(hass, household):
    entry, _, transport, devices = household
    devices["fictional-registration-parent"] = devices["fictional-registration-child"]
    result = await async_dispatch_payload(hass, entry, "child", "caregivers", escalation())
    assert result["failed"] == 1 and result["submitted"] == 0
    transport.async_send_message.assert_not_awaited()


async def test_actionable_transport_failure_is_not_success(hass, household):
    entry, _, transport, _ = household
    transport.async_send_message.side_effect = RuntimeError("fictional transport failure")
    result = await async_dispatch_payload(hass, entry, "child", "caregivers", escalation())
    assert result["failed"] == 1 and result["submitted"] == 0


async def test_actionable_no_caregiver_no_broadcast(hass, household):
    entry, profiles, transport, _ = household
    hass.config_entries.async_update_entry(entry, options={"profiles": [
        profiles[0], {**profiles[1], "caregiver_profiles": []}]})
    result = await async_dispatch_payload(hass, entry, "child", "caregivers", escalation())
    assert result["submitted"] == result["failed"] == 0
    transport.async_send_message.assert_not_awaited()


async def test_timer_dispatches_only_committed_current_reminders(hass, household):
    entry, _, transport, _ = household
    runtime = entry.runtime_data
    now = datetime(2026, 1, 3, 7, tzinfo=ZoneInfo(hass.config.time_zone))
    module = "custom_components.ha_family_medication.runtime"
    with patch(module + ".utcnow", return_value=now):
        # The same batch used by the actual HA 30-second timer.
        await runtime._async_refresh_profiles(entry)
        assert transport.async_send_message.await_count == 2
        for call in transport.async_send_message.await_args_list:
            assert call.kwargs["title"] == "Synthetic medication test"
            assert call.kwargs["data"]["actions"]
            assert len(call.kwargs["target"]) == 1
        await runtime.async_refresh_profile(entry, "child")
        await runtime._async_refresh_profiles(entry)
        assert transport.async_send_message.await_count == 2
    with patch(module + ".utcnow", return_value=now + timedelta(minutes=15)):
        await runtime._async_refresh_profiles(entry)
        assert transport.async_send_message.await_count == 4


async def test_status_read_never_dispatches(hass, household):
    entry, _, transport, _ = household
    now = datetime(2026, 1, 3, 7, tzinfo=ZoneInfo(hass.config.time_zone))
    with patch("custom_components.ha_family_medication.runtime.utcnow", return_value=now):
        result = await entry.runtime_data.async_refresh_profile(entry, "child")
        assert result["reminder"] and not result["reminder_claimed"]
        transport.async_send_message.assert_not_awaited()


async def test_failed_submission_waits_until_next_interval(hass, household):
    entry, _, transport, _ = household
    runtime = entry.runtime_data
    now = datetime(2026, 1, 3, 7, tzinfo=ZoneInfo(hass.config.time_zone))
    module = "custom_components.ha_family_medication.runtime"
    transport.async_send_message.side_effect = RuntimeError("fictional failure")
    with patch(module + ".utcnow", return_value=now):
        await runtime.async_refresh_profile(entry, "child", dispatch=True)
        await runtime.async_refresh_profile(entry, "child", dispatch=True)
        assert transport.async_send_message.await_count == 1
    transport.async_send_message.side_effect = None
    with patch(module + ".utcnow", return_value=now + timedelta(minutes=15)):
        await runtime.async_refresh_profile(entry, "child", dispatch=True)
        assert transport.async_send_message.await_count == 2


async def test_expired_claim_is_not_dispatched(hass, household):
    entry, _, transport, _ = household
    now = datetime(2026, 1, 3, 7, tzinfo=ZoneInfo(hass.config.time_zone))
    with patch("custom_components.ha_family_medication.runtime.utcnow",
               side_effect=[now, now + timedelta(seconds=91)]):
        result = await entry.runtime_data.async_refresh_profile(entry, "child", dispatch=True)
        assert result["reminder_claimed"]
        transport.async_send_message.assert_not_awaited()


async def test_final_transport_guard_rejects_stale_claim(hass, household):
    entry, _, transport, _ = household
    result = await async_dispatch_payload(hass, entry, "child", "caregivers", escalation(),
                                         still_current=lambda: False)
    assert result["configuration_changed"]
    transport.async_send_message.assert_not_awaited()
