# SPDX-License-Identifier: GPL-3.0-or-later
"""Record direct authenticated medication service activity separately from dose history."""
import argparse
import base64
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sys

from archive_lock import locked_update
from sensor_projection import profile_id

ROOT = Path('/config/medication_history/security')


def record_event(event, *, root=ROOT, now=None):
    if not isinstance(event, dict) or set(event) != {'profile', 'actor', 'context_id', 'recorded_at', 'role'}:
        raise ValueError('Invalid security event fields')
    profile_id(event['profile'])
    if not isinstance(event['actor'], str) or not re.fullmatch(r'[0-9a-f]{32}', event['actor']):
        raise ValueError('Invalid account ID')
    if not isinstance(event['context_id'], str) or not re.fullmatch(r'[0-9a-z]{26,32}', event['context_id']):
        raise ValueError('Invalid context ID')
    if event['role'] not in ('profile member', 'configured caregiver', 'not assigned to profile'):
        raise ValueError('Invalid role')
    stamp = datetime.fromisoformat(event['recorded_at'])
    now = now or datetime.now(timezone.utc)
    if stamp.utcoffset() is None or stamp > now:
        raise ValueError('Invalid security event time')
    row = dict(event, schema_version=1, event_id=event['profile'] + ':' + event['context_id'],
               kind='direct_service_attempt', recorded_at=stamp.astimezone(timezone.utc).isoformat())
    # Use existing locked atomic archive writer with 90-day retention.
    # Only alert events invoke this path; no writes from normal heartbeats.
    return locked_update(Path(root) / 'security.jsonl', [row], now=now)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('event')
    args = parser.parse_args(argv)
    try:
        if len(args.event) > 2048 or not re.fullmatch(r'[A-Za-z0-9+/=]+', args.event):
            raise ValueError('Invalid encoded event')
        record_event(json.loads(base64.b64decode(args.event, validate=True)))
        return 0
    except Exception:
        print('Security audit write failed', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
