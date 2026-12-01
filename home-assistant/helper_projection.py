# SPDX-License-Identifier: GPL-3.0-or-later
"""Pure helper projection and verified application contract, not a live HA adapter."""
from datetime import datetime, timezone
from helper_package import package, PERIODS

EMPTY_TIME = '2000-01-01T00:00:00+00:00'
STATUSES = {'scheduled', 'due', 'snoozed', 'waiting_for_location', 'taken', 'missed', 'skipped'}


def timestamp(value):
    if not isinstance(value, str):
        raise ValueError('Expected timestamp string')
    dt = datetime.fromisoformat(value)
    if dt.utcoffset() is None:
        raise ValueError('Timestamp must include timezone')
    return dt.astimezone(timezone.utc).isoformat()


def text(value, limit=255):
    if not isinstance(value, str) or len(value) > limit:
        raise ValueError('Invalid helper text')
    return value


def plan(snapshot):
    """Build complete desired helper state from a validated versioned projection.

    The projection contains checkpoint and slots keyed by period. Empty slots
    are explicitly reset. Datetime values use UTC ISO for the adapter; absent
    values have a sentinel and must never be interpreted without status/occurrence.
    """
    profile = snapshot['profile']
    schema = package(profile)
    if snapshot['version'] != 1 or type(snapshot['revision']) is not int or snapshot['revision'] < 0:
        raise ValueError('Invalid snapshot')
    projection = snapshot['projection']
    if not isinstance(projection, dict):
        raise ValueError('Invalid projection')
    if snapshot['revision'] == 0:
        if projection:
            raise ValueError('Unexpected initial projection')
        checkpoint, slots = '', {}
    else:
        if set(projection) != {'checkpoint', 'slots'}:
            raise ValueError('Invalid projection fields')
        checkpoint = timestamp(projection['checkpoint'])
        slots = projection['slots']
        if not isinstance(slots, dict) or not set(slots) <= set(PERIODS):
            raise ValueError('Invalid slots')
    desired = {}
    def put(domain, name, value):
        if name not in schema[domain]:
            raise ValueError('Unknown helper')
        desired[domain + '.' + name] = value
    import json
    for period in PERIODS:
        base = 'med_' + profile + '_' + period
        slot = slots.get(period)
        status = 'uninitialized'
        strings = dict(occurrence='', destination='', actor='', source='')
        times = dict(due=EMPTY_TIME, resume=EMPTY_TIME, acknowledged=EMPTY_TIME)
        flags = dict(escalation_issued=False, skip_notice_issued=False, resolution_notice_issued=False)
        if period in slots:
            if not isinstance(slot, dict) or set(slot) != {'status', 'occurrence', 'due', 'resume', 'acknowledged', 'destination', 'actor', 'source', *flags}:
                raise ValueError('Invalid slot fields')
            status = slot['status']
            if status not in STATUSES:
                raise ValueError('Invalid status')
            due = timestamp(slot['due'])
            occurrence = json.dumps([profile, period, due], separators=(',', ':'))
            if slot['occurrence'] != occurrence:
                raise ValueError('Occurrence identity mismatch')
            strings = {k: text(slot[k]) for k in strings}
            times = dict(due=due, resume=timestamp(slot['resume']) if slot['resume'] is not None else EMPTY_TIME,
                         acknowledged=timestamp(slot['acknowledged']) if slot['acknowledged'] is not None else EMPTY_TIME)
            if (slot['resume'] is not None) != (status in ('snoozed', 'waiting_for_location')):
                raise ValueError('Invalid resume state')
            if bool(strings['destination']) != (status == 'waiting_for_location'):
                raise ValueError('Invalid destination')
            if (slot['acknowledged'] is not None) != (status == 'taken'):
                raise ValueError('Invalid acknowledgment')
            if status == 'taken' and not (strings['actor'] and strings['source']):
                raise ValueError('Missing acknowledgment provenance')
            for k in flags:
                if type(slot[k]) is not bool:
                    raise ValueError('Invalid notice marker')
                flags[k] = slot[k]
        put('input_select', base+'_status', status)
        for k, v in strings.items():
            put('input_text', base+'_'+k, v)
        for k, v in times.items():
            put('input_datetime', base+'_'+k, v)
        for k, v in flags.items():
            put('input_boolean', base+'_'+k, v)
    put('input_text', 'med_'+profile+'_recovery_checkpoint', checkpoint)
    return desired


def apply(snapshot, write, read, current_revision):
    """Apply only through a serialized coordinator; return verified revision.

    Callbacks must use canonical UTC ISO datetime strings, actual booleans and
    exact strings. A mismatch raises; never report success on partial writes.
    Revision checks detect stale snapshots but are not a substitute for locking
    all projection writers and suppressing effects during application.
    """
    desired = plan(snapshot)
    revision = snapshot['revision']
    checkpoint = 'input_text.med_'+snapshot['profile']+'_recovery_checkpoint'
    if current_revision() != revision:
        raise RuntimeError('Stale projection')
    for entity, value in desired.items():
        if entity != checkpoint:
            write(entity, value)
    for entity, value in desired.items():
        if entity != checkpoint and read(entity) != value:
            raise RuntimeError('Helper readback mismatch')
    if current_revision() != revision:
        raise RuntimeError('Stale projection')
    write(checkpoint, desired[checkpoint])
    if any(read(entity) != value for entity, value in desired.items()) or current_revision() != revision:
        raise RuntimeError('Projection verification failed')
    return revision
