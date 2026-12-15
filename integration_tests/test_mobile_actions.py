# SPDX-License-Identifier: GPL-3.0-or-later
"""Synthetic Companion actions through the HA event bus; no push delivery."""
from datetime import datetime, timedelta
from unittest.mock import patch
from zoneinfo import ZoneInfo

import pytest
from homeassistant.core import Context, EventOrigin
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import EVENT_HOMEASSISTANT_FINAL_WRITE
from homeassistant.helpers import device_registry as dr
from pytest_homeassistant.common import MockConfigEntry

from custom_components.ha_family_medication.const import DOMAIN
from custom_components.ha_family_medication.mobile_actions import EVENT_ACTION, parse_action
from custom_components.ha_family_medication.command_policy import Denied


@pytest.mark.parametrize("command", ["FM:skip:0:{}", "FM:skip:-1:[]", "FM:arrive@zone.home:0:[]",
                                      "FM:skip:0:" + "x"*513])
def test_invalid_mobile_action_identifier(command):
    with pytest.raises(Denied):
        parse_action(command)


async def test_mobile_event_scope_snooze_and_replay(hass, hass_admin_user, hass_read_only_user):
    registrations = []
    profiles = []
    for name, user in (("p1", hass_admin_user), ("p2", hass_read_only_user)):
        registration = MockConfigEntry(domain="mobile_app", data={"user_id": user.id},
                                       state=ConfigEntryState.LOADED)
        registration.add_to_hass(hass)
        registrations.append(registration)
        device = dr.async_get(hass).async_get_or_create(
            config_entry_id=registration.entry_id, identifiers={("mobile_app", name)})
        profiles.append({"profile_id": name, "ha_user_id": user.id,
                         "periods": {"morning": "07:00", "evening": "20:00"},
                         "notification_target": {"device_id": [device.id]}})
    entry = MockConfigEntry(domain=DOMAIN, data={"synthetic_only": True}, options={"profiles": profiles})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    now = datetime.now(ZoneInfo(hass.config.time_zone)).replace(hour=7, minute=0, second=0, microsecond=0)
    runtime = entry.runtime_data

    async def fire(command, user, origin=EventOrigin.remote, parent=None, **extra):
        hass.bus.async_fire(EVENT_ACTION, {"action": command, **extra},
                            origin, Context(user_id=user, parent_id=parent))
        await hass.async_block_till_done()

    try:
        with patch("custom_components.ha_family_medication.runtime.utcnow", return_value=now):
            first = await runtime.async_refresh_profile(entry, "p2")
            action = first["reminder"]["snooze"]["snooze15"]
            # Caller-supplied identity cannot authorize cross-profile actions.
            await fire(action, hass_admin_user.id, user_id=hass_read_only_user.id)
            await fire(action, hass_read_only_user.id, EventOrigin.local)
            await fire(action, hass_read_only_user.id, parent="automation")
            unchanged = await runtime.async_refresh_profile(entry, "p2")
            assert unchanged["view"] == first["view"]
            assert unchanged["history"] == first["history"]
            await fire(action, hass_read_only_user.id)
            snoozed = await runtime.async_refresh_profile(entry, "p2")
            assert snoozed["view"]["periods"]["morning"]["status"] == "snoozed"
            await fire(action, hass_read_only_user.id)
            replayed = await runtime.async_refresh_profile(entry, "p2")
            assert replayed["view"] == snoozed["view"]
            assert replayed["history"] == snoozed["history"]

        with patch("custom_components.ha_family_medication.runtime.utcnow", return_value=now+timedelta(minutes=15)):
            resumed = await runtime.async_refresh_profile(entry, "p2")
            assert resumed["view"]["periods"]["morning"]["status"] == "due"
            ack = resumed["reminder"]["action"]
            await fire(ack, hass_read_only_user.id)
            taken = await runtime.async_refresh_profile(entry, "p2")
            assert taken["view"]["periods"]["morning"]["status"] == "taken"
            assert taken["history"]["rows"][0]["source"] == "phone"
            undo = taken["actions"][next(iter(taken["actions"]))].get("undo")
            assert undo
            await fire(undo, hass_read_only_user.id)
            undone = await runtime.async_refresh_profile(entry, "p2")
            assert undone["view"]["periods"]["morning"]["status"] == "due"
    finally:
        assert await hass.config_entries.async_unload(entry.entry_id)
        for registration in registrations:
            registration._async_set_state(hass, ConfigEntryState.NOT_LOADED, None)
        await hass.async_block_till_done()
        hass.bus.async_fire(EVENT_HOMEASSISTANT_FINAL_WRITE)
        await hass.async_block_till_done()
