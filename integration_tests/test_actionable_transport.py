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
from homeassistant.core import Context, EventOrigin
from custom_components.ha_family_medication.mobile_actions import EVENT_ACTION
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


async def test_caregiver_escalation_once_and_parent_confirmation(hass, household, hass_admin_user):
    entry, _, transport, _ = household
    runtime = entry.runtime_data
    now = datetime(2026, 1, 3, 7, tzinfo=ZoneInfo(hass.config.time_zone))
    module = "custom_components.ha_family_medication.runtime"
    with patch(module + ".utcnow", return_value=now):
        await runtime.async_refresh_profile(entry, "child", dispatch=True)
    with patch(module + ".utcnow", return_value=now + timedelta(minutes=29)):
        before = await runtime.async_refresh_profile(entry, "child", dispatch=True)
        assert before["escalation"] is None
    with patch(module + ".utcnow", return_value=now + timedelta(minutes=30)):
        due = await runtime.async_refresh_profile(entry, "child", dispatch=True)
        assert due["escalation"]
        notices = [c.kwargs for c in transport.async_send_message.await_args_list
                   if c.kwargs.get("title") == "Synthetic caregiver test"]
        assert len(notices) == 1
        assert notices[0]["target"] == ["fictional-registration-parent"]
        command = notices[0]["data"]["actions"][0]["action"]
        # A reload must not send another escalation for the same occurrence.
        assert await hass.config_entries.async_reload(entry.entry_id)
        runtime = entry.runtime_data
        again = await runtime.async_refresh_profile(entry, "child", dispatch=True)
        assert again["escalation"] is None
        hass.bus.async_fire(EVENT_ACTION, {"action": command}, EventOrigin.remote,
                            Context(user_id=hass_admin_user.id))
        await hass.async_block_till_done()
        taken = await runtime.async_refresh_profile(entry, "child")
        assert taken["view"]["periods"]["morning"]["status"] == "taken"
        assert len([c for c in transport.async_send_message.await_args_list
                    if c.kwargs.get("title") == "Synthetic caregiver test"]) == 1


async def test_caregiver_escalates_snoozed_without_child_target(hass, household, hass_read_only_user):
    entry, profiles, transport, _ = household
    runtime = entry.runtime_data
    now = datetime(2026, 1, 3, 7, tzinfo=ZoneInfo(hass.config.time_zone))
    module = "custom_components.ha_family_medication.runtime"
    with patch(module + ".utcnow", return_value=now):
        first = await runtime.async_refresh_profile(entry, "child")
        hass.bus.async_fire(EVENT_ACTION, {"action": first["reminder"]["snooze"]["snooze60"]},
                            EventOrigin.remote, Context(user_id=hass_read_only_user.id))
        await hass.async_block_till_done()
        snoozed = await runtime.async_refresh_profile(entry, "child")
        assert snoozed["view"]["periods"]["morning"]["status"] == "snoozed"
    # The accepted snooze may have cleared the prior personal notification.
    # Inspect only subsequent submissions after removing the target.
    transport.async_send_message.reset_mock()
    hass.config_entries.async_update_entry(entry, options={"profiles": [
        profiles[0], {**profiles[1], "notification_target": {"device_id": []}}]})
    with patch(module + ".utcnow", return_value=now + timedelta(minutes=30)):
        # A child with no personal device must still be eligible for caregiver notices.
        await runtime._async_refresh_profiles(entry)
        notices = [c.kwargs for c in transport.async_send_message.await_args_list
                   if c.kwargs.get("title") == "Synthetic caregiver test"]
        assert len(notices) == 1
        assert notices[0]["target"] == ["fictional-registration-parent"]
        assert not any(c.kwargs["target"] == ["fictional-registration-child"]
                       for c in transport.async_send_message.await_args_list)


async def test_no_caregiver_device_does_not_consume_escalation(hass, household):
    entry, profiles, transport, _ = household
    runtime = entry.runtime_data
    now = datetime(2026, 1, 3, 7, tzinfo=ZoneInfo(hass.config.time_zone))
    module = "custom_components.ha_family_medication.runtime"
    hass.config_entries.async_update_entry(entry, options={"profiles": [
        {**profiles[0], "notification_target": {"device_id": []}}, profiles[1]]})
    with patch(module + ".utcnow", return_value=now):
        await runtime.async_refresh_profile(entry, "child", dispatch=True)
    with patch(module + ".utcnow", return_value=now + timedelta(minutes=30)):
        assert (await runtime.async_refresh_profile(entry, "child", dispatch=True))["escalation"] is None
        hass.config_entries.async_update_entry(entry, options={"profiles": profiles})
        assert (await runtime.async_refresh_profile(entry, "child", dispatch=True))["escalation"]
        assert len([c for c in transport.async_send_message.await_args_list
                    if c.kwargs.get("title") == "Synthetic caregiver test"]) == 1


async def test_failed_caregiver_attempt_not_reissued(hass, household):
    entry, _, transport, _ = household
    runtime = entry.runtime_data
    now = datetime(2026, 1, 3, 7, tzinfo=ZoneInfo(hass.config.time_zone))
    module = "custom_components.ha_family_medication.runtime"
    with patch(module + ".utcnow", return_value=now):
        await runtime.async_refresh_profile(entry, "child", dispatch=True)
    transport.async_send_message.side_effect = RuntimeError("fictional failure")
    with patch(module + ".utcnow", return_value=now + timedelta(minutes=30)):
        assert (await runtime.async_refresh_profile(entry, "child", dispatch=True))["escalation"]
    transport.async_send_message.side_effect = None
    with patch(module + ".utcnow", return_value=now + timedelta(minutes=45)):
        assert (await runtime.async_refresh_profile(entry, "child", dispatch=True))["escalation"] is None
    assert len([c for c in transport.async_send_message.await_args_list
                if c.kwargs.get("title") == "Synthetic caregiver test"]) == 1


async def test_acknowledged_before_deadline_suppresses_escalation(hass, household, hass_read_only_user):
    entry, _, transport, _ = household
    runtime = entry.runtime_data
    now = datetime(2026, 1, 3, 7, tzinfo=ZoneInfo(hass.config.time_zone))
    module = "custom_components.ha_family_medication.runtime"
    with patch(module + ".utcnow", return_value=now):
        first = await runtime.async_refresh_profile(entry, "child", dispatch=True)
        hass.bus.async_fire(EVENT_ACTION, {"action": first["reminder"]["action"]},
                            EventOrigin.remote, Context(user_id=hass_read_only_user.id))
        await hass.async_block_till_done()
    with patch(module + ".utcnow", return_value=now + timedelta(minutes=30)):
        taken = await runtime.async_refresh_profile(entry, "child", dispatch=True)
        assert taken["view"]["periods"]["morning"]["status"] == "taken"
        assert taken["escalation"] is None
    assert not any(c.kwargs.get("title") == "Synthetic caregiver test"
                   for c in transport.async_send_message.await_args_list)


def caregiver_updates(transport):
    return [c.kwargs for c in transport.async_send_message.await_args_list
            if c.kwargs.get("title") == "Synthetic caregiver update"]


async def test_child_skip_immediately_notifies_caregiver_once(hass, household, hass_read_only_user):
    entry, _, transport, _ = household
    runtime = entry.runtime_data
    now = datetime(2026, 1, 3, 7, tzinfo=ZoneInfo(hass.config.time_zone))
    with patch("custom_components.ha_family_medication.runtime.utcnow", return_value=now):
        first = await runtime.async_refresh_profile(entry, "child", dispatch=True)
        command = first["reminder"]["skip"]
        for _ in range(2):
            hass.bus.async_fire(EVENT_ACTION, {"action": command}, EventOrigin.remote,
                                Context(user_id=hass_read_only_user.id))
            await hass.async_block_till_done()
        view = await runtime.async_refresh_profile(entry, "child")
        assert view["view"]["periods"]["morning"]["status"] == "skipped"
        notices = caregiver_updates(transport)
        assert len(notices) == 1
        assert notices[0]["target"] == ["fictional-registration-parent"]
        assert "skipped" in notices[0]["message"]
        assert notices[0]["data"]["actions"] == []
        assert notices[0]["data"]["push"]["interruption-level"] == "critical"
        assert await hass.config_entries.async_reload(entry.entry_id)
        await entry.runtime_data.async_refresh_profile(entry, "child", dispatch=True)
        assert len(caregiver_updates(transport)) == 1


@pytest.mark.parametrize("channel", ["phone", "dashboard", "parent"])
async def test_overdue_acknowledgment_replaces_caregiver_notice(hass, household, hass_read_only_user, hass_admin_user, channel):
    from custom_components.ha_family_medication.dashboard_commands import async_dashboard_command
    entry, _, transport, _ = household
    runtime = entry.runtime_data
    zone = ZoneInfo(hass.config.time_zone)
    now = datetime(2026, 1, 3, 7, tzinfo=zone)
    module = "custom_components.ha_family_medication.runtime"
    with patch(module + ".utcnow", return_value=now):
        await runtime.async_refresh_profile(entry, "child", dispatch=True)
    later = now + timedelta(minutes=30)
    with patch(module + ".utcnow", return_value=later):
        due = await runtime.async_refresh_profile(entry, "child", dispatch=True)
        escalation_notice = next(c.kwargs for c in transport.async_send_message.await_args_list
                                 if c.kwargs.get("title") == "Synthetic caregiver test")
        if channel == "dashboard":
            choice = due["dashboard_actions"]["morning"][0]
            result = await async_dashboard_command(hass, entry,
                Context(user_id=hass_read_only_user.id), "child", choice, later, zone)
            assert result["accepted"]
        else:
            command = due["escalation"]["action"] if channel == "parent" else due["reminder"]["action"]
            actor = hass_admin_user.id if channel == "parent" else hass_read_only_user.id
            hass.bus.async_fire(EVENT_ACTION, {"action": command}, EventOrigin.remote,
                                Context(user_id=actor))
            await hass.async_block_till_done()
        notices = caregiver_updates(transport)
        assert len(notices) == 1
        assert notices[0]["target"] == ["fictional-registration-parent"]
        assert notices[0]["data"]["tag"] == escalation_notice["data"]["tag"]
        assert notices[0]["data"]["actions"] == []
        assert notices[0]["data"]["push"]["interruption-level"] == "active"
        result = await runtime.async_refresh_profile(entry, "child")
        assert result["view"]["periods"]["morning"]["status"] == "taken"


async def test_skip_delivery_failure_preserves_committed_action(hass, household, hass_read_only_user):
    entry, _, transport, _ = household
    runtime = entry.runtime_data
    now = datetime(2026, 1, 3, 7, tzinfo=ZoneInfo(hass.config.time_zone))
    with patch("custom_components.ha_family_medication.runtime.utcnow", return_value=now):
        first = await runtime.async_refresh_profile(entry, "child", dispatch=True)
        transport.async_send_message.side_effect = RuntimeError("fictional failure")
        command = first["reminder"]["skip"]
        hass.bus.async_fire(EVENT_ACTION, {"action": command}, EventOrigin.remote,
                            Context(user_id=hass_read_only_user.id))
        await hass.async_block_till_done()
        transport.async_send_message.side_effect = None
        assert (await runtime.async_refresh_profile(entry, "child"))["view"]["periods"]["morning"]["status"] == "skipped"
        hass.bus.async_fire(EVENT_ACTION, {"action": command}, EventOrigin.remote,
                            Context(user_id=hass_read_only_user.id))
        await hass.async_block_till_done()
        assert len(caregiver_updates(transport)) == 1


def clear_calls(transport):
    return [c.kwargs for c in transport.async_send_message.await_args_list
            if c.kwargs.get("message") == "clear_notification"]


@pytest.mark.parametrize("action", ["skip", "snooze15", "acknowledge"])
async def test_accepted_phone_action_clears_exact_reminder(hass, household, hass_read_only_user, action):
    entry, _, transport, _ = household
    runtime = entry.runtime_data
    now = datetime(2026, 1, 3, 7, tzinfo=ZoneInfo(hass.config.time_zone))
    with patch("custom_components.ha_family_medication.runtime.utcnow", return_value=now):
        first = await runtime.async_refresh_profile(entry, "child", dispatch=True)
        sent = transport.async_send_message.await_args.kwargs
        command = first["reminder"]["snooze"]["snooze15"] if action == "snooze15" else first["reminder"]["skip" if action == "skip" else "action"]
        for _ in range(2):
            hass.bus.async_fire(EVENT_ACTION, {"action": command}, EventOrigin.remote,
                                Context(user_id=hass_read_only_user.id))
            await hass.async_block_till_done()
        assert clear_calls(transport) == [{"message": "clear_notification",
                    "target": ["fictional-registration-child"],
                    "data": {"tag": sent["data"]["tag"]}}]


async def test_phone_correction_and_undo_clear(hass, household, hass_read_only_user, hass_admin_user):
    from custom_components.ha_family_medication.dashboard_commands import async_dashboard_command
    entry, _, transport, _ = household
    runtime = entry.runtime_data
    zone = ZoneInfo(hass.config.time_zone)
    now = datetime(2026, 1, 3, 7, tzinfo=zone)
    module = "custom_components.ha_family_medication.runtime"
    with patch(module + ".utcnow", return_value=now):
        first = await runtime.async_refresh_profile(entry, "child", dispatch=True)
        hass.bus.async_fire(EVENT_ACTION, {"action": first["reminder"]["action"]},
                            EventOrigin.remote, Context(user_id=hass_read_only_user.id))
        await hass.async_block_till_done()
        corrections = [c.kwargs for c in transport.async_send_message.await_args_list
                       if c.kwargs.get("title") == "Synthetic acknowledgment recorded"]
        assert len(corrections) == 1
        assert corrections[0]["target"] == ["fictional-registration-child"]
        assert corrections[0]["data"]["push"]["interruption-level"] == "active"
        taken = await runtime.async_refresh_profile(entry, "child")
        undo = taken["dashboard_actions"]["morning"][0]
        assert undo["action"] == "undo"
    # A different authorized caregiver undoes via dashboard. Cleanup belongs
    # to the original phone acknowledger, not the caregiver's device.
    later = now + timedelta(minutes=1)
    with patch(module + ".utcnow", return_value=later):
        result = await async_dashboard_command(hass, entry, Context(user_id=hass_admin_user.id),
                                               "child", undo, later, zone)
        assert result["accepted"]
        assert result["view"]["periods"]["morning"]["status"] == "due"
        assert clear_calls(transport)[-1]["data"]["tag"] == corrections[0]["data"]["tag"]
        assert clear_calls(transport)[-1]["target"] == ["fictional-registration-child"]
        refreshed = await runtime.async_refresh_profile(entry, "child", dispatch=True)
        assert refreshed["reminder_claimed"]
        assert transport.async_send_message.await_args.kwargs["title"] == "Synthetic medication test"
        hass.bus.async_fire(EVENT_ACTION, {"action": corrections[0]["data"]["actions"][0]["action"]},
                            EventOrigin.remote, Context(user_id=hass_read_only_user.id))
        await hass.async_block_till_done()
        assert (await runtime.async_refresh_profile(entry, "child"))["view"]["periods"]["morning"]["status"] == "due"


async def test_parent_phone_correction_targets_only_acknowledger(hass, household, hass_admin_user):
    entry, _, transport, _ = household
    runtime = entry.runtime_data
    now = datetime(2026, 1, 3, 7, tzinfo=ZoneInfo(hass.config.time_zone))
    module = "custom_components.ha_family_medication.runtime"
    with patch(module + ".utcnow", return_value=now):
        await runtime.async_refresh_profile(entry, "child", dispatch=True)
    with patch(module + ".utcnow", return_value=now+timedelta(minutes=30)):
        due = await runtime.async_refresh_profile(entry, "child", dispatch=True)
        hass.bus.async_fire(EVENT_ACTION, {"action": due["escalation"]["action"]},
                            EventOrigin.remote, Context(user_id=hass_admin_user.id))
        await hass.async_block_till_done()
        correction = next(c.kwargs for c in transport.async_send_message.await_args_list
                          if c.kwargs.get("title") == "Synthetic acknowledgment recorded")
        assert correction["target"] == ["fictional-registration-parent"]
        assert clear_calls(transport)[-1]["target"] == ["fictional-registration-child"]
        hass.bus.async_fire(EVENT_ACTION, {"action": correction["data"]["actions"][0]["action"]},
                            EventOrigin.remote, Context(user_id=hass_admin_user.id))
        await hass.async_block_till_done()
        assert clear_calls(transport)[-1]["target"] == ["fictional-registration-parent"]
        assert (await runtime.async_refresh_profile(entry, "child"))["view"]["periods"]["morning"]["status"] == "due"


async def test_early_phone_ack_correction_before_due(hass, household, hass_read_only_user):
    entry, _, transport, _ = household
    runtime = entry.runtime_data
    now = datetime(2026, 1, 3, 6, 30, tzinfo=ZoneInfo(hass.config.time_zone))
    with patch("custom_components.ha_family_medication.runtime.utcnow", return_value=now):
        first = await runtime.async_refresh_profile(entry, "child")
        action = first["dashboard_actions"]["morning"][0]
        command = next(a["acknowledge"] for a in first["actions"].values() if a["acknowledge"].endswith(action["due"] + '"]'))
        hass.bus.async_fire(EVENT_ACTION, {"action": command}, EventOrigin.remote,
                            Context(user_id=hass_read_only_user.id))
        await hass.async_block_till_done()
        assert (await runtime.async_refresh_profile(entry, "child"))["view"]["periods"]["morning"]["status"] == "taken"
        assert any(c.kwargs.get("title") == "Synthetic acknowledgment recorded"
                   for c in transport.async_send_message.await_args_list)


async def test_custom_repeat_escalation_and_critical_preferences(hass, household):
    entry, profiles, transport, _ = household
    runtime = entry.runtime_data
    child = {**profiles[1], "notification_preferences": {
        "repeat_minutes": 20, "escalation_morning": 45, "escalation_evening": 60,
        "critical_alerts": False}}
    hass.config_entries.async_update_entry(entry, options={"profiles": [profiles[0], child]})
    now = datetime(2026, 1, 3, 7, tzinfo=ZoneInfo(hass.config.time_zone))
    module = "custom_components.ha_family_medication.runtime"
    for minute, claimed, escalated in [(0, True, False), (15, False, False),
                                        (20, True, False), (40, True, False), (45, False, True)]:
        with patch(module + ".utcnow", return_value=now + timedelta(minutes=minute)):
            result = await runtime.async_refresh_profile(entry, "child", dispatch=True)
            assert result["reminder_claimed"] is claimed
            assert bool(result["escalation"]) is escalated
    assert transport.async_send_message.await_count == 4
    assert all(c.kwargs["data"]["push"]["interruption-level"] == "active"
               for c in transport.async_send_message.await_args_list)


async def test_disable_caregiver_escalation_and_skip_updates(hass, household, hass_read_only_user):
    entry, profiles, transport, _ = household
    runtime = entry.runtime_data
    child = {**profiles[1], "notification_preferences": {
        "escalation_enabled": False, "notify_parents_on_skip": False}}
    hass.config_entries.async_update_entry(entry, options={"profiles": [profiles[0], child]})
    now = datetime(2026, 1, 3, 7, tzinfo=ZoneInfo(hass.config.time_zone))
    module = "custom_components.ha_family_medication.runtime"
    with patch(module + ".utcnow", return_value=now):
        await runtime.async_refresh_profile(entry, "child", dispatch=True)
    with patch(module + ".utcnow", return_value=now + timedelta(minutes=60)):
        result = await runtime.async_refresh_profile(entry, "child", dispatch=True)
        assert result["escalation"] is None
        hass.bus.async_fire(EVENT_ACTION, {"action": result["reminder"]["skip"]},
                            EventOrigin.remote, Context(user_id=hass_read_only_user.id))
        await hass.async_block_till_done()
        assert (await runtime.async_refresh_profile(entry, "child"))["view"]["periods"]["morning"]["status"] == "skipped"
    assert not any(c.kwargs["target"] == ["fictional-registration-parent"]
                   for c in transport.async_send_message.await_args_list)


async def test_disable_resolution_update(hass, household, hass_read_only_user):
    entry, profiles, transport, _ = household
    runtime = entry.runtime_data
    child = {**profiles[1], "notification_preferences": {"notify_parents_on_resolution": False}}
    hass.config_entries.async_update_entry(entry, options={"profiles": [profiles[0], child]})
    now = datetime(2026, 1, 3, 7, tzinfo=ZoneInfo(hass.config.time_zone))
    module = "custom_components.ha_family_medication.runtime"
    with patch(module + ".utcnow", return_value=now):
        await runtime.async_refresh_profile(entry, "child", dispatch=True)
    with patch(module + ".utcnow", return_value=now + timedelta(minutes=30)):
        result = await runtime.async_refresh_profile(entry, "child", dispatch=True)
        assert result["escalation"]
        hass.bus.async_fire(EVENT_ACTION, {"action": result["reminder"]["action"]},
                            EventOrigin.remote, Context(user_id=hass_read_only_user.id))
        await hass.async_block_till_done()
        assert (await runtime.async_refresh_profile(entry, "child"))["view"]["periods"]["morning"]["status"] == "taken"
    assert not caregiver_updates(transport)


@pytest.mark.parametrize("resume_by", ["arrival", "timeout"])
async def test_location_deferral_uses_linked_person_and_fallback(hass, household, hass_read_only_user, resume_by):
    entry, profiles, transport, _ = household
    runtime = entry.runtime_data
    child = {**profiles[1], "location_zones": ["zone.fictional_home"]}
    hass.config_entries.async_update_entry(entry, options={"profiles": [profiles[0], child]})
    hass.states.async_set("zone.fictional_home", "0", {"friendly_name": "Fictional home"})
    attrs = {"user_id": hass_read_only_user.id, "source": "device_tracker.fictional",
             "in_zones": []}
    hass.states.async_set("person.fictional_child", "not_home", attrs)
    now = datetime(2026, 1, 3, 7, tzinfo=ZoneInfo(hass.config.time_zone))
    module = "custom_components.ha_family_medication.runtime"
    with patch(module + ".utcnow", return_value=now):
        first = await runtime.async_refresh_profile(entry, "child", dispatch=True)
        action = first["reminder"]["locations"]["zone.fictional_home"]
        assert {"action": action, "title": "Remind at Fictional home"} in transport.async_send_message.await_args.kwargs["data"]["actions"]
        hass.bus.async_fire(EVENT_ACTION, {"action": action, "in_zones": ["zone.fictional_home"]},
                            EventOrigin.remote, Context(user_id=hass_read_only_user.id))
        await hass.async_block_till_done()
        assert (await runtime.async_refresh_profile(entry, "child"))["view"]["periods"]["morning"]["status"] == "waiting_for_location"
    with patch(module + ".utcnow", return_value=now + timedelta(minutes=30)):
        still_waiting = await runtime.async_refresh_profile(entry, "child", dispatch=True)
        assert still_waiting["escalation"]
        assert still_waiting["view"]["periods"]["morning"]["status"] == "waiting_for_location"
    if resume_by == "arrival":
        hass.states.async_set("person.fictional_child", "Fictional home",
                             {**attrs, "in_zones": ["zone.fictional_home"]})
    else:
        hass.states.async_set("person.fictional_child", "unavailable", attrs)
    with patch(module + ".utcnow", return_value=now + timedelta(minutes=31 if resume_by == "arrival" else 120)):
        resumed = await runtime.async_refresh_profile(entry, "child", dispatch=True)
        assert resumed["reminder_claimed"]
        assert resumed["view"]["periods"]["morning"]["status"] == "due"
        assert resumed["escalation"] is None


async def test_location_unconfigured_or_foreign_person_cannot_resume(hass, household, hass_read_only_user, hass_admin_user):
    from custom_components.ha_family_medication.location_presence import location_inputs
    entry, profiles, _, _ = household
    hass.states.async_set("zone.fictional_home", "1")
    hass.states.async_set("person.fictional_parent", "home", {"user_id": hass_admin_user.id,
                         "source": "device_tracker.parent", "in_zones": ["zone.fictional_home"]})
    child = {**profiles[1], "location_zones": ["zone.fictional_home"]}
    assert location_inputs(hass, child) == ((), ())
    hass.states.async_set("person.fictional_child", "not_home", {"user_id": hass_read_only_user.id,
                         "source": "device_tracker.child", "in_zones": []})
    assert location_inputs(hass, child) == (("zone.fictional_home",), ())
    assert location_inputs(hass, profiles[1]) == ((), ())


async def test_configurable_early_window_preserves_durable_schedule(hass, household, hass_read_only_user):
    from custom_components.ha_family_medication.dashboard_commands import async_dashboard_command
    from custom_components.ha_family_medication.profile_config import runtime_schedule
    entry, profiles, _, _ = household
    runtime = entry.runtime_data
    zone = ZoneInfo(hass.config.time_zone)
    now = datetime(2026, 1, 3, 5, tzinfo=zone)
    module = "custom_components.ha_family_medication.runtime"
    with patch(module + ".utcnow", return_value=now):
        before = await runtime.async_refresh_profile(entry, "child")
        assert not before["dashboard_actions"].get("morning")
        child = {**profiles[1], "notification_preferences": {"early_minutes": 120}}
        hass.config_entries.async_update_entry(entry, options={"profiles": [profiles[0], child]})
        assert runtime_schedule(child, zone) == runtime_schedule(profiles[1], zone)
        expanded = await runtime.async_refresh_profile(entry, "child")
        choice = expanded["dashboard_actions"]["morning"][0]
        # Shrinking the window invalidates the formerly offered selection.
        child = {**child, "notification_preferences": {"early_minutes": 0}}
        hass.config_entries.async_update_entry(entry, options={"profiles": [profiles[0], child]})
        rejected = await async_dashboard_command(hass, entry, Context(user_id=hass_read_only_user.id),
                                                  "child", choice, None, zone)
        assert rejected["accepted"] is False
        assert not (await runtime.async_refresh_profile(entry, "child"))["dashboard_actions"].get("morning")
        child["notification_preferences"] = {"early_minutes": 120}
        hass.config_entries.async_update_entry(entry, options={"profiles": [profiles[0], child]})
        accepted = await async_dashboard_command(hass, entry, Context(user_id=hass_read_only_user.id),
                                                  "child", choice, None, zone)
        assert accepted["accepted"]
        assert accepted["view"]["periods"]["morning"]["status"] == "taken"


async def test_custom_undo_window_and_disabled_undo(hass, household, hass_read_only_user):
    entry, profiles, transport, _ = household
    runtime = entry.runtime_data
    zone = ZoneInfo(hass.config.time_zone)
    now = datetime(2026, 1, 3, 7, tzinfo=zone)
    module = "custom_components.ha_family_medication.runtime"
    child = {**profiles[1], "notification_preferences": {"undo_minutes": 5}}
    hass.config_entries.async_update_entry(entry, options={"profiles": [profiles[0], child]})
    with patch(module + ".utcnow", return_value=now):
        first = await runtime.async_refresh_profile(entry, "child", dispatch=True)
        hass.bus.async_fire(EVENT_ACTION, {"action": first["reminder"]["action"]},
                            EventOrigin.remote, Context(user_id=hass_read_only_user.id))
        await hass.async_block_till_done()
        correction = next(c.kwargs for c in transport.async_send_message.await_args_list
                          if c.kwargs.get("title") == "Synthetic acknowledgment recorded")
        undo = correction["data"]["actions"][0]["action"]
    with patch(module + ".utcnow", return_value=now+timedelta(minutes=6)):
        hass.bus.async_fire(EVENT_ACTION, {"action": undo}, EventOrigin.remote,
                            Context(user_id=hass_read_only_user.id))
        await hass.async_block_till_done()
        taken = await runtime.async_refresh_profile(entry, "child")
        assert taken["view"]["periods"]["morning"]["status"] == "taken"
        assert not taken["dashboard_actions"].get("morning")
    child = {**child, "notification_preferences": {"undo_minutes": 0}}
    hass.config_entries.async_update_entry(entry, options={"profiles": [profiles[0], child]})
    with patch(module + ".utcnow", return_value=now.replace(hour=20)):
        evening = await runtime.async_refresh_profile(entry, "child", dispatch=True)
        hass.bus.async_fire(EVENT_ACTION, {"action": evening["reminder"]["action"]},
                            EventOrigin.remote, Context(user_id=hass_read_only_user.id))
        await hass.async_block_till_done()
        assert len([c for c in transport.async_send_message.await_args_list
                    if c.kwargs.get("title") == "Synthetic acknowledgment recorded"]) == 1
        assert not (await runtime.async_refresh_profile(entry, "child"))["dashboard_actions"].get("evening")


async def test_dashboard_queued_undo_checks_clock_after_lock(hass, household, hass_read_only_user):
    import asyncio
    from custom_components.ha_family_medication.dashboard_commands import async_dashboard_command
    entry, profiles, _, _ = household
    runtime = entry.runtime_data
    zone = ZoneInfo(hass.config.time_zone)
    now = datetime(2026, 1, 3, 7, tzinfo=zone)
    module = "custom_components.ha_family_medication.runtime"
    child = {**profiles[1], "notification_preferences": {"undo_minutes": 5}}
    hass.config_entries.async_update_entry(entry, options={"profiles": [profiles[0], child]})
    with patch(module + ".utcnow", return_value=now):
        initial = await runtime.async_refresh_profile(entry, "child")
        ack = await async_dashboard_command(hass, entry, Context(user_id=hass_read_only_user.id),
                     "child", initial["dashboard_actions"]["morning"][0], None, zone)
        undo = ack["dashboard_actions"]["morning"][0]
        async with runtime._lock:
            task = asyncio.create_task(async_dashboard_command(
                hass, entry, Context(user_id=hass_read_only_user.id), "child", undo, None, zone))
            await asyncio.sleep(0)
            assert not task.done()
        # No event-loop yield between releasing the lock and moving the clock.
    with patch(module + ".utcnow", return_value=now+timedelta(minutes=6)):
        result = await task
        assert result["accepted"] is False
        assert result["view"]["periods"]["morning"]["status"] == "taken"


async def test_rollover_clears_old_member_and_caregiver_tags_after_read_and_reload(hass, household):
    entry, _, transport, _ = household
    runtime = entry.runtime_data
    now = datetime(2026, 1, 3, 7, tzinfo=ZoneInfo(hass.config.time_zone))
    module = "custom_components.ha_family_medication.runtime"
    with patch(module + ".utcnow", return_value=now):
        await runtime.async_refresh_profile(entry, "child", dispatch=True)
        member = transport.async_send_message.await_args.kwargs["data"]["tag"]
    with patch(module + ".utcnow", return_value=now + timedelta(minutes=30)):
        await runtime.async_refresh_profile(entry, "child", dispatch=True)
        caregiver = next(c.kwargs["data"]["tag"] for c in transport.async_send_message.await_args_list
                         if c.kwargs.get("title") == "Synthetic caregiver test")
    with patch(module + ".utcnow", return_value=now.replace(hour=20)):
        read = await runtime.async_refresh_profile(entry, "child")
        assert not read["notification_clears"]
        assert not clear_calls(transport)
        assert await hass.config_entries.async_reload(entry.entry_id)
        runtime = entry.runtime_data
        result = await runtime.async_refresh_profile(entry, "child", dispatch=True)
        assert result["reminder_claimed"]
        assert len(result["notification_clears"]) == 2
        assert clear_calls(transport) == [
            {"message": "clear_notification", "data": {"tag": member},
             "target": ["fictional-registration-child"]},
            {"message": "clear_notification", "data": {"tag": caregiver},
             "target": ["fictional-registration-parent"]},
        ] or clear_calls(transport) == [
            {"message": "clear_notification", "data": {"tag": caregiver},
             "target": ["fictional-registration-parent"]},
            {"message": "clear_notification", "data": {"tag": member},
             "target": ["fictional-registration-child"]},
        ]
        assert transport.async_send_message.await_args.kwargs["title"] == "Synthetic medication test"
        assert transport.async_send_message.await_args.kwargs["data"]["tag"] != member
        await runtime.async_refresh_profile(entry, "child", dispatch=True)
        assert len(clear_calls(transport)) == 2


async def test_undo_expiry_clears_only_original_actor(hass, household, hass_read_only_user):
    entry, _, transport, _ = household
    runtime = entry.runtime_data
    now = datetime(2026, 1, 3, 7, tzinfo=ZoneInfo(hass.config.time_zone))
    module = "custom_components.ha_family_medication.runtime"
    with patch(module + ".utcnow", return_value=now):
        first = await runtime.async_refresh_profile(entry, "child", dispatch=True)
        hass.bus.async_fire(EVENT_ACTION, {"action": first["reminder"]["action"]},
                            EventOrigin.remote, Context(user_id=hass_read_only_user.id))
        await hass.async_block_till_done()
        correction = next(c.kwargs for c in transport.async_send_message.await_args_list
                          if c.kwargs.get("title") == "Synthetic acknowledgment recorded")
        assert len(clear_calls(transport)) == 1
    with patch(module + ".utcnow", return_value=now + timedelta(minutes=14)):
        await runtime.async_refresh_profile(entry, "child", dispatch=True)
        assert len(clear_calls(transport)) == 1
    with patch(module + ".utcnow", return_value=now + timedelta(minutes=16)):
        await runtime.async_refresh_profile(entry, "child")
        assert len(clear_calls(transport)) == 1
        await runtime.async_refresh_profile(entry, "child", dispatch=True)
        assert clear_calls(transport)[-1] == {
            "message": "clear_notification", "data": {"tag": correction["data"]["tag"]},
            "target": ["fictional-registration-child"]}
        await runtime.async_refresh_profile(entry, "child", dispatch=True)
        assert len(clear_calls(transport)) == 2


async def test_expired_correction_does_not_clear_revoked_actor_device(hass, household, hass_read_only_user):
    entry, profiles, transport, _ = household
    runtime = entry.runtime_data
    now = datetime(2026, 1, 3, 7, tzinfo=ZoneInfo(hass.config.time_zone))
    module = "custom_components.ha_family_medication.runtime"
    with patch(module + ".utcnow", return_value=now):
        first = await runtime.async_refresh_profile(entry, "child", dispatch=True)
        hass.bus.async_fire(EVENT_ACTION, {"action": first["reminder"]["action"]},
                            EventOrigin.remote, Context(user_id=hass_read_only_user.id))
        await hass.async_block_till_done()
    child = {k: v for k, v in profiles[1].items() if k not in ("ha_user_id", "notification_target")}
    hass.config_entries.async_update_entry(entry, options={"profiles": [profiles[0], child]})
    with patch(module + ".utcnow", return_value=now + timedelta(minutes=16)):
        result = await runtime.async_refresh_profile(entry, "child", dispatch=True)
        assert len(result["notification_clears"]) == 1
        assert len(clear_calls(transport)) == 1
        assert not (await runtime.async_refresh_profile(entry, "child", dispatch=True))["notification_clears"]


@pytest.mark.parametrize("route", ["local", "cloud", "disconnected"])
async def test_pinned_core_native_notification_service(hass, household, route):
    """Exercise actual HA mobile_app service with no external network traffic.

    Do not mock async_send_message or the native service registration mapping.
    Only local socket delivery and the final remote HTTP helper are mocked.
    """
    from unittest.mock import Mock
    from homeassistant.components.mobile_app.const import (
        DATA_CONFIG_ENTRIES, DATA_NOTIFY, DATA_PUSH_CHANNEL,
        ATTR_APP_DATA, ATTR_DEVICE_NAME, ATTR_MANUFACTURER,
        ATTR_PUSH_TOKEN, ATTR_PUSH_URL, ATTR_PUSH_WEBSOCKET_CHANNEL,
    )
    from homeassistant.components.mobile_app.notify import async_get_service

    entry, _, _, _ = household
    mobile = hass.data["mobile_app"]
    registrations = mobile[DATA_CONFIG_ENTRIES]
    parent_key = "fictional-registration-parent"
    child_key = "fictional-registration-child"
    for key, registration in registrations.items():
        app_data = {ATTR_PUSH_WEBSOCKET_CHANNEL: True}
        if route == "cloud":
            app_data.update({ATTR_PUSH_TOKEN: "fictional-token",
                             ATTR_PUSH_URL: "https://example.invalid/fictional"})
        hass.config_entries.async_update_entry(registration, data={
            **registration.data, ATTR_DEVICE_NAME: key,
            ATTR_MANUFACTURER: "Fictional manufacturer", ATTR_APP_DATA: app_data})
    parent_channel, child_channel = Mock(), Mock()
    mobile[DATA_PUSH_CHANNEL] = ({parent_key: parent_channel, child_key: child_channel}
                                 if route == "local" else {})
    native = await async_get_service(hass, {})
    assert mobile[DATA_NOTIFY] is native
    await native.async_setup(hass, "fictional_mobile_app", "fictional_mobile_app")
    await native.async_register_services()
    try:
        assert set(native.registered_targets.values()) == {parent_key, child_key}
        payload = escalation()
        with patch("homeassistant.components.mobile_app.notify._send_message", new_callable=AsyncMock) as remote:
            outcome = await async_dispatch_payload(hass, entry, "child", "caregivers", payload)
            if route == "local":
                assert outcome["submitted"] == 1 and not outcome["failed"]
                parent_channel.async_send_notification.assert_called_once()
                assert parent_channel.async_send_notification.call_args.args[0] == payload
                child_channel.async_send_notification.assert_not_called()
                remote.assert_not_awaited()
            elif route == "cloud":
                assert outcome["submitted"] == 1 and not outcome["failed"]
                remote.assert_awaited_once()
                _, _, registration, data = remote.await_args.args
                assert registration["webhook_id"] == parent_key
                assert data == payload
            else:
                assert outcome["submitted"] == 0 and outcome["failed"] == 1
                remote.assert_not_awaited()
                parent_channel.async_send_notification.assert_not_called()
                child_channel.async_send_notification.assert_not_called()
    finally:
        await native.async_unregister_services()
