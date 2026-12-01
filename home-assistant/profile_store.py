# SPDX-License-Identifier: GPL-3.0-or-later
"""Linux reference persistence adapter; not a live HA automation.

The durable snapshot is the authority for the helper projection. A pending
intent is replayed under a per-profile lock before reading or accepting state.
The shared archive lock is always acquired after the profile lock.
"""
from contextlib import contextmanager
from pathlib import Path
import fcntl
import json
import re
from transition_journal import Journal, _write
from history_archive import update


class Conflict(RuntimeError):
    """Caller computed a transition from a stale revision."""


class ProfileStore:
    def __init__(self, root, profile):
        if not re.fullmatch(r'[a-z][a-z0-9_]{0,23}', profile):
            raise ValueError('Invalid profile ID')
        self.root = Path(root)
        self.profile = profile
        self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.state = self.root / (profile + '.state.json')
        self.journal = Journal(self.root / (profile + '.pending.json'), profile)
        self.lock = self.root / (profile + '.lock')
        self.archive = self.root / 'history.jsonl'

    @contextmanager
    def _locked(self):
        with self.lock.open('a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            yield

    def _snapshot(self):
        if not self.state.exists():
            return dict(version=1, profile=self.profile, revision=0, projection={})
        with self.state.open(encoding='utf-8') as f:
            data = json.load(f)
        if (data['version'] != 1 or data['profile'] != self.profile
                or type(data['revision']) is not int or data['revision'] < 1
                or not isinstance(data['projection'], dict)):
            raise ValueError('Invalid profile snapshot')
        return data

    def _archive(self, records):
        with self.archive.with_suffix('.lock').open('a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            update(self.archive, records)

    def _persist(self, snapshot):
        current = self._snapshot()
        if current == snapshot:
            return
        if (snapshot['version'] != 1 or snapshot['profile'] != self.profile
                or snapshot['revision'] != current['revision'] + 1
                or not isinstance(snapshot['projection'], dict)):
            raise Conflict('Unexpected pending revision')
        _write(self.state, snapshot)

    def _recover(self):
        # Validate the pending revision before allowing any archive mutation.
        pending = self.journal.pending()
        if pending is None:
            return
        current = self._snapshot()
        target = pending['projection']
        if (target['version'] != 1 or target['profile'] != self.profile
                or type(target['revision']) is not int
                or not isinstance(target['projection'], dict)
                or (target != current and target['revision'] != current['revision'] + 1)):
            raise Conflict('Invalid pending snapshot')
        self.journal.recover(self._archive, self._persist)

    def read(self):
        with self._locked():
            self._recover()
            return self._snapshot()

    def commit(self, expected_revision, projection, records):
        """Accept a complete projection with optimistic revision validation.

        Return the durable snapshot, not a claim about HA helper persistence.
        Callers must recover/read and reconcile helpers on startup.
        """
        if type(expected_revision) is not int or not isinstance(projection, dict):
            raise ValueError('Invalid revision or projection')
        with self._locked():
            self._recover()
            current = self._snapshot()
            if current['revision'] != expected_revision:
                raise Conflict('Stale profile revision')
            target = dict(version=1, profile=self.profile,
                          revision=expected_revision + 1, projection=projection)
            self.journal.prepare(target, records)
            self._recover()
            return self._snapshot()
