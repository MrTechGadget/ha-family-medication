# SPDX-License-Identifier: GPL-3.0-or-later
"""Private durable attempt marker, independent of actual push delivery."""
from datetime import datetime, timedelta
import json

from .command_policy import generation
from .sensor_projection import PERIODS, profile_id, timestamp
from .state_engine import instant


def validate_attempt(marker, profile=None):
    if not isinstance(marker, dict) or set(marker) != {"occurrence", "generation", "attempted_at"}:
        raise ValueError("Invalid reminder attempt")
    try:
        subject, period, due = json.loads(marker["occurrence"])
        profile_id(subject)
        if (profile is not None and subject != profile or period not in PERIODS
                or timestamp(due) != due
                or marker["occurrence"] != json.dumps([subject, period, due], separators=(",", ":"))
                or type(marker["generation"]) is not int or marker["generation"] < 1
                or timestamp(marker["attempted_at"]) != marker["attempted_at"]
                or datetime.fromisoformat(marker["attempted_at"]) < datetime.fromisoformat(due)):
            raise ValueError()
    except (ValueError, TypeError, OverflowError, KeyError):
        raise ValueError("Invalid reminder attempt") from None
    return marker


def next_attempt(previous, dose, now, *, claim, minutes):
    """Keep one marker per current due generation; claim at most once per interval.

    A claim persists before any network work. A crash before submission may
    lose that attempt, but restart does not immediately repeat it. A later
    regular reminder remains eligible. This is not a delivery receipt.
    """
    now = instant(now)
    if previous is not None:
        validate_attempt(previous, dose.profile if dose else None)
    if dose is None or dose.status != "due":
        return None, False
    current = previous if (previous is not None
                           and previous["occurrence"] == dose.id
                           and previous["generation"] == generation(dose)) else None
    if not claim:
        return current, False
    if current is not None:
        elapsed = now - datetime.fromisoformat(current["attempted_at"])
        if minutes == 0 or elapsed < timedelta(minutes=minutes):
            return current, False
    marker = {"occurrence": dose.id, "generation": generation(dose),
              "attempted_at": now.isoformat()}
    return validate_attempt(marker, dose.profile), True
