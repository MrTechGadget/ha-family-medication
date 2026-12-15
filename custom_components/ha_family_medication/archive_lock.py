# SPDX-License-Identifier: GPL-3.0-or-later
"""Shared archive locking contract for state commits and maintenance."""
from pathlib import Path
import fcntl
from .history_archive import update

ARCHIVE_NAME = 'history.jsonl'


def locked_update(path, records=(), now=None):
    path = Path(path)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with path.with_suffix('.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        return update(path, records, now=now, days=90)
