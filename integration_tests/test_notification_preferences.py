# SPDX-License-Identifier: GPL-3.0-or-later
import pytest
from custom_components.ha_family_medication.notification_preferences import preferences, DEFAULTS


def test_defaults_are_backward_compatible():
    assert preferences({}) == DEFAULTS
    assert preferences({"notification_preferences": {"repeat_minutes": 0}})["repeat_minutes"] == 0


@pytest.mark.parametrize("invalid", [
    {"repeat_minutes": -1}, {"repeat_minutes": 121}, {"repeat_minutes": True},
    {"escalation_morning": 0}, {"escalation_evening": 721},
    {"critical_alerts": "false"}, {"unknown": True}, None,
    {"early_minutes": 241}, {"undo_minutes": 121}, {"undo_minutes": True},
])
def test_invalid_preferences_fail_closed(invalid):
    with pytest.raises(ValueError):
        preferences({"notification_preferences": invalid})
