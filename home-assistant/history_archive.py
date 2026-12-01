# SPDX-License-Identifier: GPL-3.0-or-later
"""Local reference JSONL archive. Single writer; not an HA integration."""
import argparse
import json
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


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Prune a local JSONL archive (exclusive access required)')
    parser.add_argument('path')
    parser.add_argument('--days', type=int, default=90)
    args = parser.parse_args()
    print(update(args.path, days=args.days))
