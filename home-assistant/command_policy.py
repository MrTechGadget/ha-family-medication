# SPDX-License-Identifier: GPL-3.0-or-later
"""Reference command policy. Trusted context must come from an authenticated adapter.

No HA event listener, credential validation, or command endpoint is enabled.
"""
from dataclasses import dataclass
from datetime import datetime, timedelta
import json
import re
from state_engine import instant
from sensor_projection import profile_id, PERIODS, timestamp

COMMAND_TTL = timedelta(minutes=15)
STATION_TTL = timedelta(seconds=30)
MAX_RECEIPTS = 4096


class Denied(ValueError):
    """A command was rejected without an acknowledgment."""


@dataclass(frozen=True)
class Context:
    principal: str
    channel: str


@dataclass(frozen=True)
class Policy:
    # Each policy is scoped to exactly one profile; IDs are opaque.
    profile: str
    members: frozenset
    caregivers: frozenset
    stations: frozenset


def parse(request, policy, context, now):
    """Validate command and trusted context; never accept identity from request."""
    now = instant(now)
    profile_id(policy.profile)
    if not isinstance(request, dict) or set(request) != {
        'schema_version', 'request_id', 'profile', 'action', 'occurrence',
        'issued_at', 'hold_seconds'
    }:
        raise Denied('Invalid command fields')
    if type(request['schema_version']) is not int or request['schema_version'] != 1:
        raise Denied('Unsupported command version')
    if request['profile'] != policy.profile:
        raise Denied('Wrong profile')
    key = request['request_id']
    if not isinstance(key, str) or not re.fullmatch(r'[A-Za-z0-9_-]{16,64}', key):
        raise Denied('Invalid request identity')
    if not isinstance(context, Context) or not isinstance(context.principal, str) or not context.principal:
        raise Denied('Missing trusted principal')
    if context.channel not in ('phone', 'dashboard', 'station'):
        raise Denied('Unknown channel')
    action = request['action']
    if context.channel == 'station':
        if context.principal not in policy.stations or action != 'acknowledge':
            raise Denied('Station not authorized')
        hold = request['hold_seconds']
        if type(hold) not in (int, float) or not 1 <= hold <= 60 or request['occurrence'] is not None:
            raise Denied('Invalid station hold or target')
        ttl = STATION_TTL
    else:
        if context.principal not in policy.members and context.principal not in policy.caregivers:
            raise Denied('Principal not authorized')
        if action not in ('acknowledge', 'skip', 'undo') or request['hold_seconds'] is not None:
            raise Denied('Invalid action or hold')
        occurrence = request['occurrence']
        try:
            if not isinstance(occurrence, str) or len(occurrence) > 256:
                raise ValueError()
            parts = json.loads(occurrence)
            if not isinstance(parts, list) or len(parts) != 3:
                raise ValueError()
            profile, period, due = parts
            if profile != policy.profile or period not in PERIODS or due != timestamp(due):
                raise ValueError()
            if occurrence != json.dumps(parts, separators=(',', ':')):
                raise ValueError()
        except (ValueError, TypeError, OverflowError):
            raise Denied('Invalid occurrence') from None
        ttl = COMMAND_TTL
    try:
        issued = datetime.fromisoformat(request['issued_at'])
        issued = instant(issued)
    except (ValueError, TypeError, AttributeError, OverflowError):
        raise Denied('Invalid issue time') from None
    if not timedelta(0) <= now - issued < ttl:
        raise Denied('Expired or future command')
    return issued + ttl


def consume(engine, request, policy, context, now, receipts, *, early_minutes=60, undo_minutes=15):
    """Apply to a staged engine under the profile lock.

    Caller MUST commit receipts and engine atomically, including rejected
    eligible requests, before returning any result. Never dispatch effects here.
    """
    now = instant(now)
    expires = parse(request, policy, context, now)
    if type(early_minutes) is not int or not 0 <= early_minutes <= 240:
        raise Denied('Invalid early window')
    if type(undo_minutes) is not int or not 0 <= undo_minutes <= 240:
        raise Denied('Invalid undo window')
    if not isinstance(receipts, dict) or len(receipts) > MAX_RECEIPTS:
        raise Denied('Invalid receipt ledger')
    active = {}
    for key, value in receipts.items():
        if not isinstance(key, str) or not re.fullmatch(r'[A-Za-z0-9_-]{16,64}', key):
            raise Denied('Invalid receipt identity')
        if instant(datetime.fromisoformat(value)) > now:
            active[key] = value
    key = request['request_id']
    if key in active:
        raise Denied('Replay')
    if len(active) >= MAX_RECEIPTS:
        raise Denied('Receipt capacity exceeded')
    if any(d.profile != policy.profile for d in engine.doses.values()):
        raise Denied('Cross-profile engine')
    profile = policy.profile
    action = request['action']
    target = request['occurrence']
    if context.channel == 'station':
        eligible = engine.eligible(profile, now, early_minutes)
        target = eligible[0] if len(eligible) == 1 else None
    actor = profile if context.channel == 'station' else context.principal
    accepted = False
    if target is not None:
        if action == 'acknowledge':
            accepted = engine.acknowledge(profile, target, now, actor, context.channel, early_minutes)
        elif action == 'skip':
            accepted = engine.skip(profile, target, now, actor, context.channel)
        elif action == 'undo':
            accepted = engine.undo(profile, target, now, actor, context.channel, undo_minutes)
    active[key] = expires.isoformat()
    return accepted, active
