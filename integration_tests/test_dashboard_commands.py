# SPDX-License-Identifier: GPL-3.0-or-later
from types import SimpleNamespace
from unittest.mock import AsyncMock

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
        return_value=SimpleNamespace(is_active=True))))
    with pytest.raises(Denied):
        await async_dashboard_command(hass, entry, SimpleNamespace(user_id=principal),
                                      "child", {}, None, None)
    runtime.async_reconcile.assert_not_awaited()
    assert (principal or "anonymous") in caplog.text
