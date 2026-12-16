# SPDX-License-Identifier: GPL-3.0-or-later
"""Validated per-profile notification preferences, separate from schedule identity."""
PERIODS = ("morning", "afternoon", "evening")
DEFAULTS = {
    "repeat_minutes": 15,
    "early_minutes": 60,
    "undo_minutes": 15,
    "location_minutes": 120,
    "escalation_enabled": True,
    "escalation_morning": 30,
    "escalation_afternoon": 30,
    "escalation_evening": 30,
    "critical_alerts": True,
    "notify_parents_on_skip": True,
    "notify_parents_on_resolution": True,
}
RANGES = {"repeat_minutes": (0, 120), "early_minutes": (0, 240), "undo_minutes": (0, 120), "location_minutes": (1, 720),
          **{"escalation_" + period: (1, 720) for period in PERIODS}}


def preferences(profile):
    """Apply approved defaults to older profiles; reject malformed stored values."""
    supplied = profile.get("notification_preferences", {})
    if not isinstance(supplied, dict) or set(supplied) - set(DEFAULTS):
        raise ValueError("Invalid notification preferences")
    values = {**DEFAULTS, **supplied}
    for key, value in values.items():
        if key in RANGES:
            low, high = RANGES[key]
            if type(value) is not int or not low <= value <= high:
                raise ValueError("Invalid notification interval")
        elif type(value) is not bool:
            raise ValueError("Invalid notification preference")
    return values
