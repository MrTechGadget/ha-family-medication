# SPDX-License-Identifier: GPL-3.0-or-later
"""Native generic security push routing with fictional registered devices."""
from homeassistant.config_entries import ConfigEntryState
from homeassistant.helpers import device_registry as dr, entity_registry as er
from pytest_homeassistant.common import MockConfigEntry

from custom_components.ha_family_medication.const import DOMAIN
from custom_components.ha_family_medication.security_alerts import DISPATCHER_KEY, report_denied_identity


def registered_device(hass, owner, name):
    mobile = MockConfigEntry(domain="mobile_app", data={"user_id": owner.id},
                             state=ConfigEntryState.LOADED)
    mobile.add_to_hass(hass)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=mobile.entry_id, identifiers={("mobile_app", name)})
    entity = er.async_get(hass).async_get_or_create(
        "notify", "mobile_app", name, suggested_object_id=name,
        config_entry=mobile, device_id=device.id)
    return device.id, entity.entity_id


async def test_security_push_only_to_admin_and_rate_limited(hass, hass_admin_user, hass_read_only_user):
    admin_device, admin_entity = registered_device(hass, hass_admin_user, "admin_test")
    child_device, _ = registered_device(hass, hass_read_only_user, "child_test")
    profiles = [{"profile_id": name, "ha_user_id": user.id,
                 "periods": {"morning": "07:00", "evening": "20:00"},
                 "notification_target": {"device_id": ids}}
                for name, user, ids in [
                    ("p1", hass_admin_user, [child_device, admin_device]),
                    ("p2", hass_read_only_user, [child_device])]]
    entry = MockConfigEntry(domain=DOMAIN, data={"synthetic_only": True}, options={"profiles": profiles})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    calls = []

    async def capture(call):
        calls.append(dict(call.data))

    hass.services.async_register("notify", "send_message", capture)
    try:
        for _ in range(10):
            report_denied_identity(hass, "fictional-actor")
        await hass.async_block_till_done()
        assert len(calls) == 1
        assert calls[0] == {
            "entity_id": admin_entity,
            "title": "Family Medication security warning",
            "message": "An unauthorized request was rejected. Review Home Assistant Repairs and system logs.",
        }
        report_denied_identity(hass, "another-actor")
        await hass.async_block_till_done()
        assert len(calls) == 1
    finally:
        assert await hass.config_entries.async_unload(entry.entry_id)
        hass.services.async_remove("notify", "send_message")
    assert DISPATCHER_KEY not in hass.data


async def test_security_push_revalidates_admin_role(hass, hass_admin_user):
    device, _ = registered_device(hass, hass_admin_user, "admin_test")
    profile = {"profile_id": "p1", "ha_user_id": hass_admin_user.id,
               "periods": {"morning": "07:00", "evening": "20:00"},
               "notification_target": {"device_id": [device]}}
    entry = MockConfigEntry(domain=DOMAIN, data={"synthetic_only": True}, options={"profiles": [profile]})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    calls = []

    async def capture(call):
        calls.append(dict(call.data))

    hass.services.async_register("notify", "send_message", capture)
    try:
        # Revoke the role before a queued alert gets a chance to resolve it.
        report_denied_identity(hass, "fictional-actor")
        hass_admin_user.groups = []
        assert not hass_admin_user.is_admin
        await hass.async_block_till_done()
        assert not calls
    finally:
        assert await hass.config_entries.async_unload(entry.entry_id)
        hass.services.async_remove("notify", "send_message")


async def test_security_push_failure_keeps_repairs_and_log(hass, hass_admin_user, caplog):
    from homeassistant.helpers import issue_registry as ir
    from custom_components.ha_family_medication.security_alerts import ISSUE_ID

    device, _ = registered_device(hass, hass_admin_user, "admin_test")
    profile = {"profile_id": "p1", "ha_user_id": hass_admin_user.id,
               "periods": {"morning": "07:00", "evening": "20:00"},
               "notification_target": {"device_id": [device]}}
    entry = MockConfigEntry(domain=DOMAIN, data={"synthetic_only": True}, options={"profiles": [profile]})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    calls = []

    async def fail(call):
        calls.append(dict(call.data))
        raise RuntimeError("fictional failure")

    hass.services.async_register("notify", "send_message", fail)
    try:
        report_denied_identity(hass, "fictional-actor")
        await hass.async_block_till_done()
        assert len(calls) == 1
        assert ir.async_get(hass).async_get_issue(DOMAIN, ISSUE_ID) is not None
        assert "fictional-actor" in caplog.text
        assert "notification delivery failed" in caplog.text
    finally:
        assert await hass.config_entries.async_unload(entry.entry_id)
        hass.services.async_remove("notify", "send_message")


async def test_security_push_rejects_ambiguous_notify_entities(hass, hass_admin_user):
    device_id, _ = registered_device(hass, hass_admin_user, "admin_test")
    device = dr.async_get(hass).async_get(device_id)
    mobile = hass.config_entries.async_get_entry(next(iter(device.config_entries)))
    er.async_get(hass).async_get_or_create(
        "notify", "mobile_app", "duplicate_test", suggested_object_id="duplicate_test",
        config_entry=mobile, device_id=device_id)
    profile = {"profile_id": "p1", "ha_user_id": hass_admin_user.id,
               "periods": {"morning": "07:00", "evening": "20:00"},
               "notification_target": {"device_id": [device_id]}}
    entry = MockConfigEntry(domain=DOMAIN, data={"synthetic_only": True},
                            options={"profiles": [profile]})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    calls = []

    async def capture(call):
        calls.append(dict(call.data))

    hass.services.async_register("notify", "send_message", capture)
    try:
        report_denied_identity(hass, "fictional-actor")
        await hass.async_block_till_done()
        assert not calls
    finally:
        assert await hass.config_entries.async_unload(entry.entry_id)
        hass.services.async_remove("notify", "send_message")
