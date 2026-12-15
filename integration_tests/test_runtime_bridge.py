# SPDX-License-Identifier: GPL-3.0-or-later
"""Exercise the executor bridge with fictional schedules."""
import asyncio
from datetime import datetime, time, timezone
from pathlib import Path

import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.ha_family_medication.const import DOMAIN, CONF_SYNTHETIC_ONLY


async def test_runtime_lifecycle(hass):
    entry = MockConfigEntry(domain=DOMAIN, data={CONF_SYNTHETIC_ONLY: True})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    runtime = entry.runtime_data
    root = Path(hass.config.path(".storage", DOMAIN + "_preview", entry.entry_id))
    assert not root.exists()
    now = datetime(2026, 1, 1, 8, tzinfo=timezone.utc)
    periods = {"morning": (time(7), time(7))}
    first, second = await asyncio.gather(
        runtime.async_reconcile("p1", now, periods, timezone.utc, trusted_start=now.replace(hour=6)),
        runtime.async_reconcile("p1", now, periods, timezone.utc, trusted_start=now.replace(hour=6)),
    )
    assert first == second
    assert first["revision"] == 1
    assert first["periods"]["morning"]["status"] == "due"
    assert await hass.config_entries.async_reload(entry.entry_id)
    with pytest.raises(RuntimeError, match="closed"):
        await runtime.async_reconcile("p1", now, periods, timezone.utc)
    restored = await entry.runtime_data.async_reconcile("p1", now, periods, timezone.utc)
    assert restored == first
    assert await hass.config_entries.async_unload(entry.entry_id)
