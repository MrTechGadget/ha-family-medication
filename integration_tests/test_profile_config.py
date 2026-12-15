# SPDX-License-Identifier: GPL-3.0-or-later
import pytest

from custom_components.ha_family_medication.profile_config import validate_profile


def test_normalize():
    assert validate_profile({"profile_id": "p1", "periods": {"morning": "07:00", "evening": "20:00"}}) == {
        "profile_id": "p1", "periods": {"morning": "07:00", "evening": "20:00"}
    }


@pytest.mark.parametrize("periods", [
    {"morning": "07:00"},
    {"morning": "20:00", "evening": "07:00"},
    {"morning": "07:00", "evening": "07:00"},
    {"morning": "07:00+00:00", "evening": "20:00"},
    {"morning": "07:00", "evening": "20:00", "night": "23:00"},
])
def test_invalid_schedule(periods):
    with pytest.raises(ValueError):
        validate_profile({"profile_id": "p1", "periods": periods})


def test_invalid_profile():
    with pytest.raises(ValueError):
        validate_profile({"profile_id": "../p1", "periods": {"morning": "07:00", "evening": "20:00"}})


def test_weekend_schedule():
    from zoneinfo import ZoneInfo
    from datetime import time
    from custom_components.ha_family_medication.profile_config import runtime_schedule
    profile = validate_profile({"profile_id": "p1", "periods": {"morning": "07:00", "evening": "20:00"},
                                "weekend_periods": {"morning": "09:00"}})
    periods, identity = runtime_schedule(profile, ZoneInfo("America/New_York"))
    assert periods["morning"] == (time(7), time(9))
    assert periods["evening"] == (time(20), time(20))
    assert runtime_schedule(profile, ZoneInfo("America/New_York"))[1] == identity
    assert runtime_schedule({"profile_id": "p1", "periods": profile["periods"]}, ZoneInfo("America/New_York"))[1] != identity


def test_invalid_weekend_order():
    with pytest.raises(ValueError):
        validate_profile({"profile_id": "p1", "periods": {"morning": "07:00", "evening": "20:00"},
                          "weekend_periods": {"morning": "21:00"}})
