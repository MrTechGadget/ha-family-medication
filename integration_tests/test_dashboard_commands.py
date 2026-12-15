# SPDX-License-Identifier: GPL-3.0-or-later
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest

from custom_components.ha_family_medication.command_policy import Denied
from custom_components.ha_family_medication.dashboard_commands import async_dashboard_command


@pytest.mark.parametrize("principal", [None, "stranger"])
async def test_denial_never_reaches_runtime(principal, caplog):
    runtime = SimpleNamespace(async_reconcile=AsyncMock())
    entry = SimpleNamespace(data={"synthetic_only": True}, options={"profiles": [
        {"profile_id": "child", "ha_user_id": "child-user"}
    ]}, runtime_data=runtime)
    hass = SimpleNamespace(auth=SimpleNamespace(async_get_user=AsyncMock(
        return_value=SimpleNamespace(is_active=True, system_generated=False))))
    with patch("custom_components.ha_family_medication.security_alerts.ir.async_create_issue") as issue:
        with pytest.raises(Denied):
            await async_dashboard_command(hass, entry, SimpleNamespace(user_id=principal),
                                          "child", {"period": "morning", "action": "acknowledge", "due": "", "generation": 0}, None, None)
        issue.assert_called_once()
        assert issue.call_args.kwargs["translation_key"] == "unauthorized_command"
        assert "data" not in issue.call_args.kwargs
    runtime.async_reconcile.assert_not_awaited()
    assert (principal or "anonymous") in caplog.text


async def test_authorized_weekend_acknowledgment(hass, hass_admin_user):
    from datetime import datetime, timedelta
    from zoneinfo import ZoneInfo
    from homeassistant.core import Context
    from pytest_homeassistant.common import MockConfigEntry
    from custom_components.ha_family_medication.const import DOMAIN
    from custom_components.ha_family_medication.profile_config import runtime_schedule

    profile = {"profile_id": "p1", "ha_user_id": hass_admin_user.id,
               "periods": {"morning": "07:00", "evening": "20:00"},
               "weekend_periods": {"morning": "09:00"}}
    entry = MockConfigEntry(domain=DOMAIN, data={"synthetic_only": True}, options={"profiles": [profile]})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    zone = ZoneInfo("UTC")
    now = datetime(2026, 1, 3, 9, 0, tzinfo=zone)
    periods, identity = runtime_schedule(profile, zone)
    initial = await entry.runtime_data.async_reconcile(
        "p1", now, periods, zone, trusted_start=now-timedelta(hours=1),
        schedule_identity=identity, include_actions=True)
    selection = initial["dashboard_actions"]["morning"][0]
    context = Context(user_id=hass_admin_user.id)
    result = await async_dashboard_command(hass, entry, context, "p1", selection, now, zone)
    assert result["accepted"] is True
    assert result["view"]["periods"]["morning"]["status"] == "taken"
    with patch("custom_components.ha_family_medication.security_alerts.ir.async_create_issue") as issue:
        with pytest.raises(Denied, match="Stale"):
            await async_dashboard_command(hass, entry, context, "p1", selection, now, zone)
        issue.assert_not_called()
    assert await hass.config_entries.async_unload(entry.entry_id)
