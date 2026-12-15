# SPDX-License-Identifier: GPL-3.0-or-later
"""Native action identifiers and occurrence validation for trusted HA callers."""
from dataclasses import dataclass
import json
import re
from .state_engine import instant
from .sensor_projection import PERIODS, timestamp

class Denied(ValueError):
    """Command rejected."""

@dataclass(frozen=True)
class Context:
    principal: str
    channel: str
    hold_seconds: float = 0

@dataclass(frozen=True)
class Policy:
    profile: str
    members: frozenset
    caregivers: frozenset
    stations: frozenset

SNOOZE_MINUTES = (15, 30, 60)
SNOOZE_ACTIONS = tuple('snooze' + str(m) for m in SNOOZE_MINUTES)

def location_action(action):
    return isinstance(action, str) and re.fullmatch(r'arrive@zone\.[a-z0-9_]+', action) is not None


def generation(dose):
    return sum(e.get('action') != 'escalation_issued' for e in dose.history)


def action_id(action, occurrence, generation):
    """Plain native Companion action ID; generation is the dose history length."""
    if (action not in ('acknowledge', 'parent_ack', 'skip', 'undo') + SNOOZE_ACTIONS and not location_action(action)) or type(generation) is not int or generation < 0:
        raise Denied('Invalid action')
    return 'FM:' + action + ':' + str(generation) + ':' + occurrence

def consume(engine, request, policy, context, now, *, early_minutes=60, undo_minutes=15, destinations=(), location_minutes=120):
    """Use current occurrence/history generation as the durable replay guard."""
    now = instant(now)
    if not isinstance(request, str) or len(request) > 512 or not isinstance(context, Context):
        raise Denied('Invalid command')
    if not isinstance(context.principal, str) or not context.principal:
        raise Denied('Missing identity')
    try:
        prefix, action, version, occurrence = request.split(':', 3)
        parts = json.loads(occurrence)
        if not isinstance(parts, list) or len(parts) != 3:
            raise ValueError()
        profile, period, due = parts
        if prefix != 'FM' or profile != policy.profile or period not in PERIODS or timestamp(due) != due:
            raise ValueError()
        if occurrence != json.dumps(parts, separators=(',', ':')) or request != action_id(action, occurrence, int(version)):
            raise ValueError()
    except (ValueError, TypeError, OverflowError):
        raise Denied('Invalid action identifier') from None
    if type(early_minutes) is not int or not 0 <= early_minutes <= 240 or type(undo_minutes) is not int or not 0 <= undo_minutes <= 240:
        raise Denied('Invalid timing configuration')
    if context.channel == 'station':
        if context.principal not in policy.stations or action != 'acknowledge' or not 1 <= context.hold_seconds <= 60:
            raise Denied('Station not authorized')
    elif context.channel not in ('phone', 'dashboard') or context.principal not in (policy.members | policy.caregivers):
        raise Denied('User not authorized')
    if any(d.profile != profile for d in engine.doses.values()):
        raise Denied('Cross-profile engine')
    dose = engine.doses.get(occurrence)
    if dose is None:
        return False
    # Parent escalation actions remain valid through snooze and arrival but not
    # through an acknowledgment/undo cycle. Use the count of taken transitions.
    if action == 'parent_ack':
        if context.principal not in policy.caregivers or context.channel != 'phone':
            raise Denied('Caregiver required')
        if not dose.escalation_issued or sum(e['status'] == 'taken' for e in dose.history) != int(version):
            return False
        return engine.acknowledge(profile, occurrence, now, context.principal, 'phone', 0)
    if generation(dose) != int(version):
        return False
    if context.channel == 'station' and engine.eligible(profile, now, early_minutes) != [occurrence]:
        return False
    actor = profile if context.channel == 'station' else context.principal
    if action == 'acknowledge':
        return engine.acknowledge(profile, occurrence, now, actor, context.channel, early_minutes)
    if action == 'skip':
        return engine.skip(profile, occurrence, now, actor, context.channel)
    if action in SNOOZE_ACTIONS:
        return engine.defer(profile, occurrence, now, int(action[6:]), actor=actor, channel=context.channel)
    if location_action(action):
        destination = action.split('@', 1)[1]
        if destination not in destinations or type(location_minutes) is not int or not 1 <= location_minutes <= 720:
            raise Denied('Destination not configured or invalid fallback')
        return engine.defer(profile, occurrence, now, location_minutes, destination=destination, actor=actor, channel=context.channel)
    return undo_minutes > 0 and engine.undo(profile, occurrence, now, actor, context.channel, undo_minutes)
