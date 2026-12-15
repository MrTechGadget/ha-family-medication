# SPDX-License-Identifier: GPL-3.0-or-later
"""Native generic security push routing with fictional registered devices."""
import asyncio
from unittest.mock import patch

import pytest_asyncio
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import EVENT_HOMEASSISTANT_FINAL_WRITE
from homeassistant.helpers import device_registry as dr, entity_registry as er
from pytest_homeassistant.common import MockConfigEntry

from custom_components.ha_family_medication.const import DOMAIN
from custom_components.ha_family_medication.security_alerts import DISPATCHER_KEY, report_denied_identity


@pytest_asyncio.fixture
async def registered_device(hass):
    """Model a loaded registration without initializing the Mobile App platform."""
    entries = []

    def register(owner, name):
        mobile = MockConfigEntry(domain="mobile_app", data={"user_id": owner.id},
                                 state=ConfigEntryState.LOADED)
        mobile.add_to_hass(hass)
        entries.append(mobile)
        device = dr.async_get(hass).async_get_or_create(
            config_entry_id=mobile.entry_id, identifiers={("mobile_app", name)})
        entity = er.async_get(hass).async_get_or_create(
            "notify", "mobile_app", name, suggested_object_id=name,
            config_entry=mobile, device_id=device.id)
        return device.id, entity.entity_id

    try:
        yield register
    finally:
        # The fake entries were never actually loaded. Restore their true
        # lifecycle state so HA does not import/unload an unstarted platform.
        for mobile in entries:
            mobile._async_set_state(hass, ConfigEntryState.NOT_LOADED, None)
        await hass.async_block_till_done()
        # Flush registry/authorization delayed writes in this disposable HA.
        hass.bus.async_fire(EVENT_HOMEASSISTANT_FINAL_WRITE)
        await hass.async_block_till_done()


async def test_security_push_only_to_admin_and_rate_limited(hass, hass_admin_user, hass_read_only_user, registered_device):
    admin_device, admin_entity = registered_device(hass_admin_user, "admin_test")
    child_device, _ = registered_device(hass_read_only_user, "child_test")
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


async def test_security_push_revalidates_admin_role(hass, hass_admin_user, registered_device):
    device, _ = registered_device(hass_admin_user, "admin_test")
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
        from custom_components.ha_family_medication.notification_targets import async_validate_notification_target

        validated, resume = asyncio.Event(), asyncio.Event()

        async def pause_after_validation(*args):
            result = await async_validate_notification_target(*args)
            validated.set()
            await resume.wait()
            return result

        with patch("custom_components.ha_family_medication.security_alerts.async_validate_notification_target",
                   side_effect=pause_after_validation):
            report_denied_identity(hass, "fictional-actor")
            try:
                await asyncio.wait_for(validated.wait(), timeout=5)
                # Revoke after initial authorization and before final dispatch.
                await hass.auth.async_update_user(hass_admin_user, group_ids=[])
                hass_admin_user.invalidate_cache()
                assert not hass_admin_user.is_admin
            finally:
                resume.set()
            await hass.async_block_till_done()
            assert not calls
    finally:
        assert await hass.config_entries.async_unload(entry.entry_id)
        hass.services.async_remove("notify", "send_message")


async def test_security_push_failure_keeps_repairs_and_log(hass, hass_admin_user, caplog, registered_device):
    from homeassistant.helpers import issue_registry as ir
    from custom_components.ha_family_medication.security_alerts import ISSUE_ID

    device, _ = registered_device(hass_admin_user, "admin_test")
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


async def test_security_push_rejects_ambiguous_notify_entities(hass, hass_admin_user, registered_device):
    device_id, _ = registered_device(hass_admin_user, "admin_test")
    device = dr.async_get(hass).async_get(device_id)
    mobile = hass.config_entries.async_get_entry(device.config_entry_id)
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



async def test_security_push_rejects_role_revoked_before_dispatch(hass, hass_admin_user, registered_device):
    device, _ = registered_device(hass_admin_user, "admin_test")
    profile = {"profile_id": "p1", "ha_user_id": hass_admin_user.id,
               "periods": {"morning": "07:00", "evening": "20:00"},
               "notification_target": {"device_id": [device]}}
    entry = MockConfigEntry(domain=DOMAIN, data={"synthetic_only": True},
                            options={"profiles": [profile]})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    calls = []

    async def capture(call):
        calls.append(dict(call.data))

    hass.services.async_register("notify", "send_message", capture)
    try:
        await hass.auth.async_update_user(hass_admin_user, group_ids=[])
        hass_admin_user.invalidate_cache()
        assert not hass_admin_user.is_admin
        report_denied_identity(hass, "fictional-actor")
        await hass.async_block_till_done()
        assert not calls
    finally:
        assert await hass.config_entries.async_unload(entry.entry_id)
        hass.services.async_remove("notify", "send_message")
