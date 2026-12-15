# SPDX-License-Identifier: GPL-3.0-or-later
"""Public, privacy-minimized projection of a durable snapshot.

Never use a restored sensor or an event payload as medication authority.
The coordinator must serialize publication and verify the current revision.
"""
from datetime import datetime, timezone
import json
import re

PERIODS = ('morning', 'afternoon', 'evening')
STATUSES = ('scheduled', 'due', 'snoozed', 'waiting_for_location', 'taken', 'missed', 'skipped')


def profile_id(profile):
    if not isinstance(profile, str) or not re.fullmatch(r'[a-z][a-z0-9_]{0,23}', profile):
        raise ValueError('Invalid profile ID')
    return profile


def timestamp(value):
    if not isinstance(value, str):
        raise ValueError('Expected timestamp string')
    dt = datetime.fromisoformat(value)
    if dt.utcoffset() is None:
        raise ValueError('Timestamp must include timezone')
    return dt.astimezone(timezone.utc).isoformat()


def public_view(snapshot):
    profile = profile_id(snapshot['profile'])
    revision = snapshot['revision']
    if snapshot['version'] != 1 or type(revision) is not int or revision < 0:
        raise ValueError('Invalid snapshot')
    projection = snapshot['projection']
    if not isinstance(projection, dict):
        raise ValueError('Invalid projection')
    if revision == 0:
        if projection:
            raise ValueError('Unexpected initial projection')
        slots = {}
    else:
        fields = set(projection)
        if not {'checkpoint', 'slots'} <= fields or not fields <= {'checkpoint', 'slots', 'engine', 'schedule_identity', 'schedule_previous_identity', 'receipts', 'reminder_attempt', 'notification_cleanup'} or (fields - {'checkpoint', 'slots'} and 'engine' not in fields):
            raise ValueError('Invalid projection fields')
        timestamp(projection['checkpoint'])
        if 'engine' in projection and not isinstance(projection['engine'], str):
            raise ValueError('Invalid private engine state')
        if 'schedule_identity' in projection and not isinstance(projection['schedule_identity'], str):
            raise ValueError('Invalid private schedule identity')
        if 'schedule_previous_identity' in projection:
            previous = projection['schedule_previous_identity']
            if (not isinstance(previous, str) or not previous
                    or not projection.get('schedule_identity')
                    or previous == projection['schedule_identity']):
                raise ValueError('Invalid private previous schedule identity')
        if 'receipts' in projection and not isinstance(projection['receipts'], dict):
            raise ValueError('Invalid private receipts')
        if 'reminder_attempt' in projection:
            # Local import avoids coupling the pure projection to command policy at import time.
            from .reminder_cadence import validate_attempt
            validate_attempt(projection['reminder_attempt'], profile)
        if 'notification_cleanup' in projection:
            from .notification_cleanup import validate_cleanup
            validate_cleanup(projection['notification_cleanup'], profile)
        slots = projection['slots']
        if not isinstance(slots, dict) or not set(slots) <= set(PERIODS):
            raise ValueError('Invalid slots')
    periods = {}
    for period in PERIODS:
        if period not in slots:
            periods[period] = {'status': 'uninitialized'}
            continue
        slot = slots[period]
        status = slot['status']
        if status not in STATUSES:
            raise ValueError('Invalid status')
        due = timestamp(slot['due'])
        if slot['occurrence'] != json.dumps([profile, period, due], separators=(',', ':')):
            raise ValueError('Occurrence identity mismatch')
        resume, ack = slot['resume'], slot['acknowledged']
        if (resume is not None) != (status in ('snoozed', 'waiting_for_location')):
            raise ValueError('Invalid resume state')
        if (ack is not None) != (status == 'taken'):
            raise ValueError('Invalid acknowledgment')
        if not isinstance(slot['destination'], str) or bool(slot['destination']) != (status == 'waiting_for_location'):
            raise ValueError('Invalid destination')
        for key in ('actor', 'source'):
            if not isinstance(slot[key], str) or (status == 'taken' and not slot[key]):
                raise ValueError('Invalid provenance')
        for key in ('escalation_issued', 'skip_notice_issued', 'resolution_notice_issued'):
            if type(slot[key]) is not bool:
                raise ValueError('Invalid notice marker')
        item = {'status': status, 'due': due}
        if resume is not None:
            item['resume'] = timestamp(resume)
        if ack is not None:
            item['acknowledged'] = timestamp(ack)
        periods[period] = item
    # Aggregate is informational only. It never selects an acknowledgment target.
    active = [p for p in PERIODS if periods[p]['status'] in ('due', 'snoozed', 'waiting_for_location')]
    state = 'uninitialized'
    if revision:
        state = 'idle'
        for candidate in ('due', 'waiting_for_location', 'snoozed'):
            if any(periods[p]['status'] == candidate for p in active):
                state = candidate
                break
    return dict(schema_version=1, profile=profile, revision=revision,
                state=state, periods=periods, healthy=revision > 0)


def publish(snapshot, emit, current_revision):
    """Emit one sanitized view; the caller must hold the coordinator lock."""
    view = public_view(snapshot)
    if current_revision() != view['revision']:
        raise RuntimeError('Stale projection')
    emit(view)
    if current_revision() != view['revision']:
        raise RuntimeError('Projection changed during publication')
    return view
