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
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"next_step_id": "add"})
    result = await hass.config_entries.options.async_configure(result["flow_id"], data)
    assert result["type"] is FlowResultType.FORM
    assert result["errors"]["base"] == "duplicate_profile"


async def test_edit_and_remove(hass):
    entry = MockConfigEntry(domain=DOMAIN, data={CONF_SYNTHETIC_ONLY: True}, options={
        "profiles": [{"profile_id": "p1", "periods": {"morning": "07:00", "evening": "20:00"}}]
    })
    entry.add_to_hass(hass)
    manager = hass.config_entries.options
    result = await manager.async_init(entry.entry_id)
    result = await manager.async_configure(result["flow_id"], {"next_step_id": "edit"})
    result = await manager.async_configure(result["flow_id"], {"profile_id": "p1"})
    result = await manager.async_configure(result["flow_id"], {"morning": "08:00", "afternoon": "13:00", "evening": "21:00"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options["profiles"][0]["periods"]["afternoon"] == "13:00"
    result = await manager.async_init(entry.entry_id)
    result = await manager.async_configure(result["flow_id"], {"next_step_id": "remove"})
    result = await manager.async_configure(result["flow_id"], {"profile_id": "p1", "confirm": False})
    assert result["errors"]["base"] == "confirmation_required"
    result = await manager.async_configure(result["flow_id"], {"profile_id": "p1", "confirm": True})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options["profiles"] == []


async def test_caregiver_assignment_and_cleanup(hass):
    entry = MockConfigEntry(domain=DOMAIN, data={CONF_SYNTHETIC_ONLY: True}, options={
        "profiles": [
            {"profile_id": p, "periods": {"morning": "07:00", "evening": "20:00"}}
            for p in ("child", "parent")
        ]
    })
    entry.add_to_hass(hass)
    manager = hass.config_entries.options
    result = await manager.async_init(entry.entry_id)
    result = await manager.async_configure(result["flow_id"], {"next_step_id": "caregivers"})
    result = await manager.async_configure(result["flow_id"], {"profile_id": "child"})
    result = await manager.async_configure(result["flow_id"], {"caregiver_profiles": ["parent"]})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options["profiles"][0]["caregiver_profiles"] == ["parent"]
    result = await manager.async_init(entry.entry_id)
    result = await manager.async_configure(result["flow_id"], {"next_step_id": "remove"})
    result = await manager.async_configure(result["flow_id"], {"profile_id": "parent", "confirm": True})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options["profiles"][0]["caregiver_profiles"] == []


async def test_notification_target_preview(hass, hass_admin_user):
    from homeassistant.helpers import device_registry as dr
    mobile = MockConfigEntry(domain="mobile_app", data={"user_id": hass_admin_user.id})
    mobile.add_to_hass(hass)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=mobile.entry_id, identifiers={("mobile_app", "fictional_phone")}
    )
    entry = MockConfigEntry(domain=DOMAIN, data={CONF_SYNTHETIC_ONLY: True}, options={
        "profiles": [{"profile_id": "p1", "ha_user_id": hass_admin_user.id,
                      "periods": {"morning": "07:00", "evening": "20:00"}}]
    })
    entry.add_to_hass(hass)
    manager = hass.config_entries.options
    result = await manager.async_init(entry.entry_id)
    result = await manager.async_configure(result["flow_id"], {"next_step_id": "notifications"})
    result = await manager.async_configure(result["flow_id"], {"profile_id": "p1"})
    result = await manager.async_configure(result["flow_id"], {"notification_target": {"device_id": ["fictional_device"]}})
    assert result["type"] is FlowResultType.FORM
    assert result["errors"]["base"] == "invalid_notification_target"
    result = await manager.async_configure(result["flow_id"], {"notification_target": {"device_id": [device.id, device.id]}})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options["profiles"][0]["notification_target"] == {"device_id": [device.id]}


async def test_identity_mapping(hass, hass_admin_user):
    entry = MockConfigEntry(domain=DOMAIN, data={CONF_SYNTHETIC_ONLY: True}, options={
        "profiles": [{"profile_id": "p1", "periods": {"morning": "07:00", "evening": "20:00"}}]
    })
    entry.add_to_hass(hass)
    manager = hass.config_entries.options
    result = await manager.async_init(entry.entry_id)
    result = await manager.async_configure(result["flow_id"], {"next_step_id": "identity"})
    result = await manager.async_configure(result["flow_id"], {"profile_id": "p1"})
    result = await manager.async_configure(result["flow_id"], {"ha_user_id": hass_admin_user.id})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options["profiles"][0]["ha_user_id"] == hass_admin_user.id


async def test_retired_profile_cannot_be_reused(hass):
    entry = MockConfigEntry(domain=DOMAIN, data={CONF_SYNTHETIC_ONLY: True}, options={
        "profiles": [{"profile_id": "p1", "periods": {"morning": "07:00", "evening": "20:00"}}]
    })
    entry.add_to_hass(hass)
    manager = hass.config_entries.options
    result = await manager.async_init(entry.entry_id)
    result = await manager.async_configure(result["flow_id"], {"next_step_id": "remove"})
    result = await manager.async_configure(result["flow_id"], {"profile_id": "p1", "confirm": True})
    assert entry.options["retired_profile_ids"] == ["p1"]
    result = await manager.async_init(entry.entry_id)
    result = await manager.async_configure(result["flow_id"], {"profile_id": "p1", "morning": "07:00", "evening": "20:00"})
    assert result["type"] is FlowResultType.FORM
    assert result["errors"]["base"] == "retired_profile"


async def test_initialized_schedule_change_blocked(hass):
    from datetime import datetime, timedelta
    from zoneinfo import ZoneInfo
    from custom_components.ha_family_medication.profile_config import runtime_schedule

    profile = {"profile_id": "p1", "periods": {"morning": "07:00", "evening": "20:00"}}
    entry = MockConfigEntry(domain=DOMAIN, data={CONF_SYNTHETIC_ONLY: True}, options={"profiles": [profile]})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    zone = ZoneInfo(hass.config.time_zone)
    now = datetime(2026, 1, 3, 9, tzinfo=zone)
    periods, identity = runtime_schedule(profile, zone)
    await entry.runtime_data.async_reconcile("p1", now, periods, zone,
        trusted_start=now-timedelta(hours=3), schedule_identity=identity)
    assert await hass.config_entries.async_unload(entry.entry_id)
    manager = hass.config_entries.options
    result = await manager.async_init(entry.entry_id)
    result = await manager.async_configure(result["flow_id"], {"next_step_id": "edit"})
    result = await manager.async_configure(result["flow_id"], {"profile_id": "p1"})
    result = await manager.async_configure(result["flow_id"], {"morning": "08:00", "evening": "20:00"})
    assert result["type"] is FlowResultType.FORM
    assert result["errors"]["base"] == "schedule_cutover_required"
    assert entry.options["profiles"] == [profile]


import pytest


@pytest.mark.parametrize("lost_staging", [False, True])
async def test_stage_schedule_and_apply_internal_cutover(hass, lost_staging):
    from datetime import datetime, timedelta
    from zoneinfo import ZoneInfo
    from unittest.mock import patch
    from custom_components.ha_family_medication.profile_config import runtime_schedule
    from custom_components.ha_family_medication.command_policy import Policy, Context

    profile = {"profile_id": "p1", "periods": {"morning": "07:00", "evening": "20:00"}}
    entry = MockConfigEntry(domain=DOMAIN, data={CONF_SYNTHETIC_ONLY: True}, options={"profiles": [profile]})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    runtime = entry.runtime_data
    zone = ZoneInfo(hass.config.time_zone)
    now = datetime(2026, 1, 3, 21, tzinfo=zone)
    periods, identity = runtime_schedule(profile, zone)
    initial = await runtime.async_reconcile("p1", now, periods, zone,
        trusted_start=now-timedelta(hours=15), schedule_identity=identity, include_actions=True)
    manager = hass.config_entries.options
    result = await manager.async_init(entry.entry_id)
    result = await manager.async_configure(result["flow_id"], {"next_step_id": "edit"})
    result = await manager.async_configure(result["flow_id"], {"profile_id": "p1"})
    result = await manager.async_configure(result["flow_id"], {"morning": "08:00", "evening": "20:00", "stage_cutover": True})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options["profiles"][0]["periods"] == profile["periods"]
    assert entry.options["profiles"][0]["pending_schedule"]["periods"]["morning"] == "08:00"
    import pytest
    with pytest.raises(ValueError, match="outstanding"):
        await runtime.async_apply_staged_schedule(entry, "p1", now, zone)
    await runtime.async_reconcile("p1", now, periods, zone, schedule_identity=identity,
        command=initial["reminder"]["action"], policy=Policy("p1", frozenset({"member"}), frozenset(), frozenset()),
        context=Context("member", "phone"))
    # Simulate interruption after durable cutover but before options promotion.
    with patch.object(hass.config_entries, "async_update_entry", side_effect=RuntimeError("interrupted")):
        with pytest.raises(RuntimeError, match="interrupted"):
            await runtime.async_apply_staged_schedule(entry, "p1", now, zone)
    assert "pending_schedule" in entry.options["profiles"][0]
    if lost_staging:
        # Simulate a power loss before HA flushed the original staged options.
        hass.config_entries.async_update_entry(entry, options={"profiles": [profile]})
    assert await hass.config_entries.async_reload(entry.entry_id)
    replacement = entry.options["profiles"][0]
    assert replacement["periods"]["morning"] == "08:00"
    assert "pending_schedule" not in entry.options["profiles"][0]
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_reload_does_not_apply_uncommitted_staged_schedule(hass):
    from datetime import datetime, timedelta
    from zoneinfo import ZoneInfo
    from custom_components.ha_family_medication.profile_config import runtime_schedule

    profile = {"profile_id": "p1", "periods": {"morning": "07:00", "evening": "20:00"}}
    entry = MockConfigEntry(domain=DOMAIN, data={CONF_SYNTHETIC_ONLY: True}, options={"profiles": [profile]})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    zone = ZoneInfo(hass.config.time_zone)
    now = datetime(2026, 1, 3, 9, tzinfo=zone)
    periods, identity = runtime_schedule(profile, zone)
    before = await entry.runtime_data.async_reconcile(
        "p1", now, periods, zone, trusted_start=now-timedelta(hours=3),
        schedule_identity=identity)
    staged = {**profile, "pending_schedule": {"profile_id": "p1",
              "periods": {"morning": "08:00", "evening": "20:00"}}}
    hass.config_entries.async_update_entry(entry, options={"profiles": [staged]})
    assert await hass.config_entries.async_reload(entry.entry_id)
    assert entry.options["profiles"] == [staged]
    assert await entry.runtime_data.async_reconcile("p1", now, periods, zone,
                                                     schedule_identity=identity) == before
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_reload_rejects_unrelated_schedule_mismatch(hass):
    from datetime import datetime, timedelta
    from zoneinfo import ZoneInfo
    from custom_components.ha_family_medication.profile_config import runtime_schedule

    profile = {"profile_id": "p1", "periods": {"morning": "07:00", "evening": "20:00"}}
    entry = MockConfigEntry(domain=DOMAIN, data={CONF_SYNTHETIC_ONLY: True}, options={"profiles": [profile]})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    zone = ZoneInfo(hass.config.time_zone)
    now = datetime(2026, 1, 3, 9, tzinfo=zone)
    periods, identity = runtime_schedule(profile, zone)
    await entry.runtime_data.async_reconcile("p1", now, periods, zone,
        trusted_start=now-timedelta(hours=3), schedule_identity=identity)
    unrelated = {**profile, "periods": {"morning": "10:00", "evening": "20:00"}}
    hass.config_entries.async_update_entry(entry, options={"profiles": [unrelated]})
    await hass.config_entries.async_reload(entry.entry_id)
    from homeassistant.config_entries import ConfigEntryState
    assert entry.state is ConfigEntryState.SETUP_ERROR
    assert entry.options["profiles"] == [unrelated]


async def test_notification_preferences_options_preserve_schedule_and_identity(hass):
    from zoneinfo import ZoneInfo
    from custom_components.ha_family_medication.profile_config import runtime_schedule
    from custom_components.ha_family_medication.notification_preferences import preferences, DEFAULTS

    profile = {"profile_id": "p1", "periods": {"morning": "07:00", "evening": "20:00"},
               "ha_user_id": "fictional-user"}
    entry = MockConfigEntry(domain=DOMAIN, data={CONF_SYNTHETIC_ONLY: True}, options={"profiles": [profile]})
    entry.add_to_hass(hass)
    manager = hass.config_entries.options
    result = await manager.async_init(entry.entry_id)
    result = await manager.async_configure(result["flow_id"], {"next_step_id": "preferences"})
    result = await manager.async_configure(result["flow_id"], {"profile_id": "p1"})
    assert result["step_id"] == "notification_preferences"
    values = {**DEFAULTS, "repeat_minutes": 0, "critical_alerts": False,
              "escalation_morning": 45, "escalation_evening": 60}
    result = await manager.async_configure(result["flow_id"], values)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    updated = entry.options["profiles"][0]
    assert preferences(updated) == values
    assert updated["ha_user_id"] == profile["ha_user_id"]
    zone = ZoneInfo(hass.config.time_zone)
    assert runtime_schedule(updated, zone) == runtime_schedule(profile, zone)


async def test_location_options_keep_native_zone_ids(hass):
    profile = {"profile_id": "p1", "periods": {"morning": "07:00", "evening": "20:00"}}
    entry = MockConfigEntry(domain=DOMAIN, data={CONF_SYNTHETIC_ONLY: True}, options={"profiles": [profile]})
    entry.add_to_hass(hass)
    hass.states.async_set("zone.fictional_home", "0", {"friendly_name": "Fictional home"})
    manager = hass.config_entries.options
    result = await manager.async_init(entry.entry_id)
    result = await manager.async_configure(result["flow_id"], {"next_step_id": "locations"})
    result = await manager.async_configure(result["flow_id"], {"profile_id": "p1"})
    result = await manager.async_configure(result["flow_id"], {"location_zones": ["zone.fictional_home"]})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options["profiles"][0] == {**profile, "location_zones": ["zone.fictional_home"]}
