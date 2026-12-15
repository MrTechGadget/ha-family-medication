# SPDX-License-Identifier: GPL-3.0-or-later
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from custom_components.ha_family_medication.command_policy import Denied
from custom_components.ha_family_medication.identity import async_dashboard_identity


PROFILES = [
    {"profile_id": "child", "ha_user_id": "child-user", "caregiver_profiles": ["parent"]},
    {"profile_id": "parent", "ha_user_id": "parent-user"},
]


@pytest.mark.parametrize("principal", ["child-user", "parent-user"])
async def test_authorized(principal):
    hass = SimpleNamespace(auth=SimpleNamespace(async_get_user=AsyncMock(return_value=SimpleNamespace(is_active=True, system_generated=False))))
    policy, context = await async_dashboard_identity(hass, SimpleNamespace(user_id=principal), "child", PROFILES)
    assert context.principal == principal
    assert policy.members == {"child-user"}
    assert policy.caregivers == {"parent-user"}


@pytest.mark.parametrize("principal,active", [(None, True), ("stranger", True), ("child-user", False)])
async def test_denied(principal, active):
    hass = SimpleNamespace(auth=SimpleNamespace(async_get_user=AsyncMock(return_value=SimpleNamespace(is_active=active, system_generated=False))))
    with pytest.raises(Denied):
        await async_dashboard_identity(hass, SimpleNamespace(user_id=principal), "child", PROFILES)


async def test_duplicate_identity_rejected():
    hass = SimpleNamespace(auth=SimpleNamespace(async_get_user=AsyncMock(return_value=SimpleNamespace(is_active=True, system_generated=False))))
    profiles = [{"profile_id": "p1", "ha_user_id": "same"}, {"profile_id": "p2", "ha_user_id": "same"}]
    with pytest.raises(Denied, match="Duplicate"):
        await async_dashboard_identity(hass, SimpleNamespace(user_id="same"), "p1", profiles)
