# SPDX-License-Identifier: GPL-3.0-or-later
"""Validate fictional profile configuration before runtime activation."""
from datetime import time
import json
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
    result = {"profile_id": profile, "periods": {k: v.isoformat(timespec="minutes") for k, v in normalized.items()}}
    weekend = data.get("weekend_periods", {})
    if not isinstance(weekend, dict) or not weekend.keys() <= periods.keys():
        raise ValueError("Invalid weekend periods")
    if weekend:
        combined = {**result["periods"], **weekend}
        checked = validate_profile({"profile_id": profile, "periods": combined})["periods"]
        result["weekend_periods"] = {k: checked[k] for k in weekend}
    return result


def runtime_schedule(profile, zone, early_minutes=60):
    """Canonical schedule identity and two day-type times per enabled period."""
    validated = validate_profile(profile)
    weekday = validated["periods"]
    weekend = {**weekday, **validated.get("weekend_periods", {})}
    periods = {k: (time.fromisoformat(v), time.fromisoformat(weekend[k]))
               for k, v in weekday.items()}
    identity = json.dumps({
        "timezone": zone.key,
        "periods": {k: [t.isoformat(timespec="minutes") for t in times]
                    for k, times in periods.items()},
        "early_minutes": early_minutes,
    }, sort_keys=True, separators=(",", ":"))
    return periods, identity



def recover_committed_schedule(profile, zone, identity):
    """Reconstruct only schedule fields from an already committed identity."""
    data = json.loads(identity)
    if set(data) != {"timezone", "periods", "early_minutes"} or data["timezone"] != zone.key or data["early_minutes"] != 60:
        raise ValueError("Unrecognized committed schedule")
    weekday = {}
    weekend = {}
    for period, times in data["periods"].items():
        if not isinstance(times, list) or len(times) != 2:
            raise ValueError("Invalid committed schedule times")
        weekday[period] = times[0]
        if times[1] != times[0]:
            weekend[period] = times[1]
    replacement = {k: v for k, v in profile.items()
                   if k not in ("periods", "weekend_periods", "pending_schedule")}
    replacement.update(validate_profile({"profile_id": profile["profile_id"],
                                        "periods": weekday, "weekend_periods": weekend}))
    if runtime_schedule(replacement, zone)[1] != identity:
        raise ValueError("Committed schedule identity is not canonical")
    return replacement
