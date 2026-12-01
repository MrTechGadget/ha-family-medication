# SPDX-License-Identifier: GPL-3.0-or-later
"""HAOS archive entry point. All writers must use the same advisory lock."""
import argparse
import base64
import fcntl
import json
from pathlib import Path
from history_archive import update


def run(path, payload=None):
    path = Path(path)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    incoming = []
    if payload is not None:
        if len(payload) > 16384:
            raise ValueError('Event too large')
        record = json.loads(base64.b64decode(payload, validate=True))
        if not isinstance(record, dict):
            raise ValueError('Expected record mapping')
        required = {'schema_version','event_id','occurrence_id','profile','period','recorded_at','scheduled_at','action'}
        if not required <= record.keys() or record['period'] not in ('morning','afternoon','evening'):
            raise ValueError('Invalid event')
        incoming = [record]
    with path.with_suffix('.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        return update(path, incoming, days=90)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('path')
    parser.add_argument('--event')
    args = parser.parse_args()
    print(run(args.path, args.event))
