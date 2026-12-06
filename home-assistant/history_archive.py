# SPDX-License-Identifier: GPL-3.0-or-later
"""Local reference JSONL archive. Single writer; not an HA integration."""
import argparse
import json
import fcntl
import os
import tempfile
from pathlib import Path
from datetime import datetime, timedelta, timezone
from uuid import uuid5, NAMESPACE_URL


def records(engine):
    for dose in engine.doses.values():
        for index, event in enumerate(dose.history):
            yield dict(schema_version=1, event_id=str(uuid5(NAMESPACE_URL, f'{dose.id}:{index}')),
                       occurrence_id=dose.id, profile=dose.profile, period=dose.period,
                       scheduled_at=dose.due, recorded_at=event['at'],
                       action=event.get('action', 'undo' if event['previous']=='taken' else event['status']),
                       previous=event['previous'], status=event['status'],
                       actor=event['actor'], source=event['channel'])


def timestamp(value):
    dt = datetime.fromisoformat(value)
    if dt.utcoffset() is None:
        raise ValueError('Timezone required')
    return dt.astimezone(timezone.utc)


def update(path, incoming=(), now=None, days=90):
    """Merge and prune by recorded time, preserving original on invalid input.

    All callers must serialize access, including rotation. Backups are separate.
    """
    if days < 1:
        raise ValueError('Retention must be positive')
    path = Path(path)
    now = now or datetime.now(timezone.utc)
    cutoff = timestamp(now.isoformat()) - timedelta(days=days)
    merged = {}
    old = []
    if path.exists():
        with path.open(encoding='utf-8') as f:
            old = [json.loads(line) for line in f if line.strip()]
    incoming = list(incoming)
    for record in [*old, *incoming]:
        if record['schema_version'] != 1 or not record['event_id']:
            raise ValueError('Invalid event')
        stamp = timestamp(record['recorded_at'])
        key = record['event_id']
        if key in merged and merged[key] != record:
            raise ValueError('Conflicting event ID')
        if stamp >= cutoff:
            merged[key] = record
    ordered = sorted(merged.values(), key=lambda r: (timestamp(r['recorded_at']), r['event_id']))
    # A checkpoint-only/maintenance transaction need not rewrite an
    # unchanged existing archive. Keep actual event replay on the durable
    # write path, including its fsyncs, even if events already exist.
    if not incoming and path.exists() and ordered == old:
        return len(ordered)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix='.history-')
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            for record in ordered:
                f.write(json.dumps(record, ensure_ascii=False, allow_nan=False) + '\n')
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
        directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
    return len(ordered)


def recent(path, profile, now, limit=10):
    """Read a bounded, profile-scoped display from the existing committed archive.

    Caller holds the profile lock and has recovered its pending journal.
    The archive lock is acquired in the same order as the writer.
    """
    if type(limit) is not int or not 1 <= limit <= 10:
        raise ValueError('Invalid history display limit')
    path = Path(path)
    end = timestamp(now.isoformat())
    cutoff = end - timedelta(days=90)
    rows = []
    with path.with_suffix('.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_SH)
        with path.open(encoding='utf-8') as archive:
            for line in archive:
                if not line.strip():
                    continue
                record = json.loads(line)
                if record['schema_version'] != 1:
                    raise ValueError('Invalid history schema')
                if record['profile'] != profile:
                    continue
                stamp = timestamp(record['recorded_at'])
                if not cutoff <= stamp <= end:
                    continue
                action = record['action']
                if action not in ('taken', 'skipped', 'missed', 'undo', 'escalation_issued'):
                    continue
                if record['period'] not in ('morning', 'afternoon', 'evening'):
                    raise ValueError('Invalid history period')
                source = record['source']
                if source not in ('phone', 'dashboard', 'station', 'system', 'recovery', ''):
                    source = 'other'
                rows.append((stamp, dict(period=record['period'], action=action,
                    scheduled_at=timestamp(record['scheduled_at']).isoformat(),
                    recorded_at=stamp.isoformat(), source=source)))
    # Stable ordering for equal timestamps follows the archive order.
    rows.sort(key=lambda row: row[0], reverse=True)
    return dict(available=True, count=len(rows), rows=[row[1] for row in rows[:limit]])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Prune a local JSONL archive (exclusive access required)')
    parser.add_argument('path')
    parser.add_argument('--days', type=int, default=90)
    args = parser.parse_args()
    print(update(args.path, days=args.days))
