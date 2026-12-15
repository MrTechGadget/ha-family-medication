# SPDX-License-Identifier: GPL-3.0-or-later
"""Validate fictional profile configuration before runtime activation."""
from datetime import time
import re


def validate_profile(data):
    """Return normalized configuration; reject ambiguous schedules."""
    profile = data.get("profile_id")
    if not isinstance(profile, str) or not re.fullmatch(r"[a-z][a-z0-9_]{0,23}", profile):
        raise ValueError("Invalid profile ID")
    periods = data.get("periods")
    if not isinstance(periods, dict) or not {"morning", "evening"} <= periods.keys():
        raise ValueError("Morning and evening are required")
    if not periods.keys() <= {"morning", "afternoon", "evening"}:
        raise ValueError("Unknown period")
    normalized = {}
    for period in ("morning", "afternoon", "evening"):
        if period not in periods:
            continue
        value = time.fromisoformat(periods[period])
        if value.tzinfo is not None or value.second or value.microsecond:
            raise ValueError("Use local minute-resolution times")
        normalized[period] = value
    values = list(normalized.values())
    if any(a >= b for a, b in zip(values, values[1:])):
        raise ValueError("Periods must be in chronological order")
    return {"profile_id": profile, "periods": {k: v.isoformat(timespec="minutes") for k, v in normalized.items()}}
