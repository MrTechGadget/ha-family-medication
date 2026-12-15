# SPDX-License-Identifier: GPL-3.0-or-later
"""Native generic security push routing with fictional registered devices."""
from unittest.mock import AsyncMock, patch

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
    hass.services.async_register("notify", "send_message", lambda call: None)
    with patch.object(hass.services, "async_call", new_callable=AsyncMock) as send:
        for _ in range(10):
            report_denied_identity(hass, "fictional-actor")
        await hass.async_block_till_done()
        send.assert_awaited_once()
        assert send.call_args.args[:2] == ("notify", "send_message")
        assert send.call_args.kwargs["target"] == {"entity_id": admin_entity}
        assert "fictional-actor" not in str(send.call_args.args[2])
        report_denied_identity(hass, "another-actor")
        await hass.async_block_till_done()
        send.assert_awaited_once()
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert DISPATCHER_KEY not in hass.data


async def test_security_push_revalidates_admin_role(hass, hass_admin_user):
    device, _ = registered_device(hass, hass_admin_user, "admin_test")
    profile = {"profile_id": "p1", "ha_user_id": hass_admin_user.id,
               "periods": {"morning": "07:00", "evening": "20:00"},
               "notification_target": {"device_id": [device]}}
    entry = MockConfigEntry(domain=DOMAIN, data={"synthetic_only": True}, options={"profiles": [profile]})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    hass.services.async_register("notify", "send_message", lambda call: None)
    # Revoke the role before a queued alert gets a chance to resolve it.
    with patch.object(hass.services, "async_call", new_callable=AsyncMock) as send:
        report_denied_identity(hass, "fictional-actor")
        hass_admin_user.groups = []
        await hass.async_block_till_done()
        send.assert_not_awaited()
    assert await hass.config_entries.async_unload(entry.entry_id)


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
    hass.services.async_register("notify", "send_message", lambda call: None)
    with patch.object(hass.services, "async_call", new_callable=AsyncMock,
                      side_effect=RuntimeError("fictional failure")) as send:
        report_denied_identity(hass, "fictional-actor")
        await hass.async_block_till_done()
        send.assert_awaited_once()
    assert ir.async_get(hass).async_get_issue(DOMAIN, ISSUE_ID) is not None
    assert "fictional-actor" in caplog.text
    assert "notification delivery failed" in caplog.text
    assert await hass.config_entries.async_unload(entry.entry_id)
