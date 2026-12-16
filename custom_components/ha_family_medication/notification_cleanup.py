# SPDX-License-Identifier: GPL-3.0-or-later
"""Bounded private ledger of attempted notification tags, not delivery receipts."""
from datetime import datetime, timedelta
import json

from .command_policy import action_id, generation
from .sensor_projection import PERIODS, timestamp

MAX_TAGS = 32
ACTIONS = {"reminder": "acknowledge", "caregiver": "parent_ack", "correction": "undo"}


def validate_cleanup(markers, profile):
    if not isinstance(markers, list) or len(markers) > MAX_TAGS:
        raise ValueError("Invalid notification cleanup ledger")
    keys = set()
    try:
        for item in markers:
            if not isinstance(item, dict) or set(item) != {"kind", "command", "principal", "expires_at"}:
                raise ValueError()
            kind, command, principal, expires = (item[k] for k in ("kind", "command", "principal", "expires_at"))
            _, action, version, occurrence = command.split(":", 3)
            subject, period, due = json.loads(occurrence)
            if (subject != profile or period not in PERIODS or timestamp(due) != due
                    or occurrence != json.dumps([subject, period, due], separators=(",", ":"))
                    or action != ACTIONS[kind] or command != action_id(action, occurrence, int(version))):
                raise ValueError()
            if kind == "correction":
                if not isinstance(principal, str) or not principal or len(principal) > 256 or timestamp(expires) != expires:
                    raise ValueError()
            elif principal is not None or expires is not None:
                raise ValueError()
            key = (kind, occurrence, principal)
            if key in keys:
                raise ValueError()
            keys.add(key)
    except (ValueError, TypeError, KeyError, AttributeError, OverflowError):
        raise ValueError("Invalid notification cleanup ledger") from None
    return markers


def advance_cleanup(previous, engine, profile, now, *, track, claim, accepted, command,
                    context, correction, escalation, resolution, skipped, reminder_claimed,
                    undo_minutes):
    """Keep outstanding tags through reads; only a timer can claim expired clears.

    The marker is committed before sending or clearing. Failed/interrupted
    clears are best effort, and never retried endlessly. At most MAX_TAGS
    are retained; overflow discards the oldest cleanup candidates, not state.
    """
    markers = list(validate_cleanup(previous, profile))
    active = engine.current(profile, now)

    def occurrence(item):
        return item["command"].split(":", 3)[3]

    def obsolete(item):
        dose = engine.doses.get(occurrence(item))
        kind = item["kind"]
        if dose is None:
            return True
        if kind == "reminder":
            return dose is not active or dose.status != "due"
        if kind == "caregiver":
            return dose is not active
        return (dose.status != "taken" or (dose.due_at <= now and dose is not active)
                or undo_minutes == 0 or now >= datetime.fromisoformat(item["expires_at"])
                or now > datetime.fromisoformat(dose.history[-1]["at"]) + timedelta(minutes=undo_minutes))

    clears = []
    if claim:
        clears = [item for item in markers if obsolete(item)]
        markers = [item for item in markers if item not in clears]

    def remember(kind, cmd, principal=None, expires=None):
        key = cmd.split(":", 3)[3]
        markers[:] = [m for m in markers if not
                      (m["kind"] == kind and occurrence(m) == key and m["principal"] == principal)]
        markers.append(dict(kind=kind, command=cmd, principal=principal, expires_at=expires))

    if track:
        if accepted:
            action = command.split(":", 3)[1]
            key = command.split(":", 3)[3]
            # Accepted commands already clear these exact tags synchronously.
            if action in ("acknowledge", "parent_ack", "skip", "snooze15", "snooze30", "snooze60") or action.startswith("arrive@"):
                markers = [m for m in markers if not (m["kind"] == "reminder" and occurrence(m) == key)]
            elif action == "undo":
                markers = [m for m in markers if not (m["kind"] == "correction" and occurrence(m) == key)]
            if correction and context.channel == "phone":
                remember("correction", correction["action"], context.principal, correction["expires_at"])
        if reminder_claimed and active is not None:
            remember("reminder", action_id("acknowledge", active.id, generation(active)))
        for notice in (escalation, resolution, skipped):
            if notice:
                remember("caregiver", action_id("parent_ack", notice["occurrence"], 0))
    return validate_cleanup(markers[-MAX_TAGS:], profile), clears
