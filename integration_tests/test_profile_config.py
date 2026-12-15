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
