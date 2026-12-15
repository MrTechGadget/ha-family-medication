# SPDX-License-Identifier: GPL-3.0-or-later
"""Server-owned lifecycle checkpoint tests; no reminder delivery."""
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch
from zoneinfo import ZoneInfo

import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.ha_family_medication.const import DOMAIN
from custom_components.ha_family_medication.profile_store import ProfileStore


async def test_initial_refresh_and_offline_recovery(hass):
    profile = {"profile_id": "p1", "periods": {"morning": "07:00", "afternoon": "13:00", "evening": "20:00"}}
    entry = MockConfigEntry(domain=DOMAIN, data={"synthetic_only": True}, options={"profiles": [profile]})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    zone = ZoneInfo(hass.config.time_zone)
    now = datetime(2026, 1, 3, 12, 30, tzinfo=zone)
    root = Path(hass.config.path(".storage", DOMAIN + "_preview", entry.entry_id))
    with patch("custom_components.ha_family_medication.runtime.utcnow", return_value=now):
        first = await entry.runtime_data.async_refresh_profile(entry, "p1")
        assert first["view"]["periods"]["morning"]["status"] == "uninitialized"
        assert first["view"]["periods"]["afternoon"]["status"] == "scheduled"
        assert first["history"]["rows"] == []
        store = ProfileStore(root, "p1")
        before = await hass.async_add_executor_job(store.read)
        second = await entry.runtime_data.async_refresh_profile(entry, "p1")
        assert second["view"]["revision"] == first["view"]["revision"]
        assert await hass.async_add_executor_job(store.read) == before
    assert await hass.config_entries.async_reload(entry.entry_id)
    with patch("custom_components.ha_family_medication.runtime.utcnow", return_value=now+timedelta(hours=9)):
        recovered = await entry.runtime_data.async_refresh_profile(entry, "p1")
    assert recovered["view"]["periods"]["morning"]["status"] == "uninitialized"
    assert recovered["view"]["periods"]["afternoon"]["status"] == "missed"
    assert recovered["view"]["periods"]["evening"]["status"] == "due"
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_refresh_rejects_unknown_profile(hass):
    entry = MockConfigEntry(domain=DOMAIN, data={"synthetic_only": True})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    with pytest.raises(ValueError, match="configured profile"):
        await entry.runtime_data.async_refresh_profile(entry, "unknown")
    assert await hass.config_entries.async_unload(entry.entry_id)
