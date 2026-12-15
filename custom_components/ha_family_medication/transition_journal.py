# SPDX-License-Identifier: GPL-3.0-or-later
"""Reference write-ahead journal for one profile, not an HA runtime adapter.

The caller must serialize operations per profile and supply a trusted snapshot.
A pending intent is persisted before updating helpers. History append and helper
projection must be idempotent. No notification delivery guarantees are implied.
"""
import json
import os
import tempfile
from pathlib import Path
from uuid import uuid4


def _sync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _write(path, data):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix='.transition-')
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            json.dump(data, f, sort_keys=True, allow_nan=False)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
        _sync_dir(path.parent)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


class Journal:
    def __init__(self, path, profile):
        self.path = Path(path)
        self.profile = profile

    def pending(self):
        if not self.path.exists():
            return None
        with self.path.open(encoding='utf-8') as f:
            intent = json.load(f)
        if (intent['version'] != 1 or intent['profile'] != self.profile
                or not intent['id'] or not isinstance(intent['projection'], dict)
                or not isinstance(intent['records'], list)):
            raise ValueError('Invalid journal intent')
        self._validate(intent['records'])
        return intent

    def _validate(self, records):
        ids = set()
        for record in records:
            if (record['profile'] != self.profile or record['schema_version'] != 1
                    or not record['event_id'] or record['event_id'] in ids):
                raise ValueError('Invalid or duplicate history record')
            ids.add(record['event_id'])

    def prepare(self, projection, records):
        if self.pending() is not None:
            raise RuntimeError('Recover pending transition first')
        if not isinstance(projection, dict):
            raise ValueError('Projection must be a mapping')
        records = list(records)
        self._validate(records)
        intent = dict(version=1, profile=self.profile, id=uuid4().hex,
                      projection=projection, records=records)
        _write(self.path, intent)
        return intent['id']

    def recover(self, append_history, project_helpers):
        """Replay the exact same intent; checkpoint belongs last in projection.

        Callbacks must raise on failure and return only after accepting the
        operation. A failed call leaves the journal intact for another attempt.
        """
        intent = self.pending()
        if intent is None:
            return False
        append_history(intent['records'])
        project_helpers(intent['projection'])
        self.path.unlink()
        _sync_dir(self.path.parent)
        return True
