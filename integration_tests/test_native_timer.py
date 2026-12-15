# SPDX-License-Identifier: GPL-3.0-or-later
"""Native timer registration, execution, overlap and unload regression tests."""
import asyncio
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import Mock, patch
from zoneinfo import ZoneInfo

from pytest_homeassistant.common import MockConfigEntry

from custom_components.ha_family_medication.const import DOMAIN
from custom_components.ha_family_medication.profile_store import ProfileStore

MODULE = "custom_components.ha_family_medication.runtime"


def make_entry(hass):
    profiles = [{"profile_id": p, "periods": {"morning": "07:00", "evening": "20:00"}}
                for p in ("p1", "p2")]
    entry = MockConfigEntry(domain=DOMAIN, data={"synthetic_only": True},
                            options={"profiles": profiles})
    entry.add_to_hass(hass)
    return entry


async def test_timer_refreshes_profiles_and_reload_replaces_timer(hass):
    entry = make_entry(hass)
    zone = ZoneInfo(hass.config.time_zone)
    now = datetime(2026, 1, 3, 7, tzinfo=zone)
    first_cancel, second_cancel = Mock(), Mock()
    root = Path(hass.config.path(".storage", DOMAIN + "_preview", entry.entry_id))
    with patch(MODULE + ".async_track_time_interval", side_effect=[first_cancel, second_cancel]) as track:
        assert await hass.config_entries.async_setup(entry.entry_id)
        _, tick, interval = track.call_args.args
        assert interval == timedelta(seconds=30)
        with patch(MODULE + ".utcnow", return_value=now):
            tick(now)
            await hass.async_block_till_done()
        for profile_id in ("p1", "p2"):
            snapshot = await hass.async_add_executor_job(ProfileStore(root, profile_id).read)
            assert snapshot["revision"] > 0
        assert await hass.config_entries.async_reload(entry.entry_id)
        first_cancel.assert_called_once()
        assert track.call_count == 2
        old_runtime_tick = tick
        with patch(MODULE + ".Runtime.async_refresh_profile") as refresh:
            old_runtime_tick(now)
            await hass.async_block_till_done()
            refresh.assert_not_called()
        assert await hass.config_entries.async_unload(entry.entry_id)
        second_cancel.assert_called_once()


async def test_timer_does_not_overlap_and_unload_drains_running_batch(hass):
    entry = make_entry(hass)
    cancel = Mock()
    with patch(MODULE + ".async_track_time_interval", return_value=cancel) as track:
        assert await hass.config_entries.async_setup(entry.entry_id)
        tick = track.call_args.args[1]
        runtime = entry.runtime_data
        entered, release = asyncio.Event(), asyncio.Event()
        calls = []

        async def slow_refresh(_entry, profile_id):
            calls.append(profile_id)
            entered.set()
            await release.wait()

        with patch.object(runtime, "async_refresh_profile", side_effect=slow_refresh):
            tick(None)
            await asyncio.wait_for(entered.wait(), timeout=5)
            for _ in range(10):
                tick(None)
            await asyncio.sleep(0)
            assert calls == ["p1"]
            closing = asyncio.create_task(hass.config_entries.async_unload(entry.entry_id))
            try:
                for _ in range(100):
                    if runtime._closed:
                        break
                    await asyncio.sleep(0)
                assert runtime._closed
                cancel.assert_called_once()
                assert not closing.done()
                tick(None)
            finally:
                release.set()
                assert await asyncio.wait_for(closing, timeout=5)
            assert calls == ["p1"]
            tick(None)
            await hass.async_block_till_done()
            assert calls == ["p1"]


async def test_timer_failure_does_not_block_other_profiles(hass, caplog):
    entry = make_entry(hass)
    with patch(MODULE + ".async_track_time_interval", return_value=Mock()) as track:
        assert await hass.config_entries.async_setup(entry.entry_id)
        tick = track.call_args.args[1]
        runtime = entry.runtime_data
        with patch.object(runtime, "async_refresh_profile",
                          side_effect=[OSError("synthetic failure"), None]) as refresh:
            tick(None)
            await hass.async_block_till_done()
            assert [call.args[1] for call in refresh.call_args_list] == ["p1", "p2"]
        assert "Synthetic medication lifecycle refresh failed" in caplog.text
        assert await hass.config_entries.async_unload(entry.entry_id)
