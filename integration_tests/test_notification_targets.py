# SPDX-License-Identifier: GPL-3.0-or-later
import pytest

from homeassistant.helpers import device_registry as dr
from pytest_homeassistant.common import MockConfigEntry

from custom_components.ha_family_medication.command_policy import Denied
from custom_components.ha_family_medication.notification_targets import async_validate_notification_target


@pytest.mark.parametrize("domain,owner", [("mobile_app", "other"), ("switch", "mapped")])
async def test_reject_wrong_device(hass, hass_admin_user, domain, owner):
    entry = MockConfigEntry(domain=domain, data={
        "user_id": hass_admin_user.id if owner == "mapped" else "other-user"
    })
    entry.add_to_hass(hass)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id, identifiers={(domain, "fictional")}
    )
    with pytest.raises(Denied):
        await async_validate_notification_target(hass, {"ha_user_id": hass_admin_user.id},
                                                {"device_id": [device.id]})


async def test_clear_target_without_identity(hass):
    assert await async_validate_notification_target(hass, {}, {}) == {"device_id": []}
