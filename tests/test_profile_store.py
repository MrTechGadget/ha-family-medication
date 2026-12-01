# SPDX-License-Identifier: GPL-3.0-or-later
import json
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'home-assistant'))
from profile_store import ProfileStore, Conflict


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.store = ProfileStore(self.root, 'p1')
        self.event = dict(profile='p1', schema_version=1, event_id='synthetic-1',
                          recorded_at=datetime.now(timezone.utc).isoformat())

    def test_restart_retains_projection(self):
        self.assertEqual(self.store.read()['revision'], 0)
        self.store.commit(0, {'status': 'taken'}, [self.event])
        snapshot = ProfileStore(self.root, 'p1').read()
        self.assertEqual(snapshot['revision'], 1)
        self.assertEqual(snapshot['projection']['status'], 'taken')
        self.assertFalse(self.store.journal.path.exists())

    def test_stale_revision_rejected(self):
        self.store.commit(0, {}, [])
        with self.assertRaises(Conflict):
            self.store.commit(0, {'status': 'taken'}, [self.event])
        self.assertEqual(self.store.read()['revision'], 1)

    def test_archive_failure_recovered(self):
        with patch.object(self.store, '_archive', side_effect=OSError('failure')):
            with self.assertRaises(OSError):
                self.store.commit(0, {'status': 'taken'}, [self.event])
        self.assertFalse(self.store.state.exists())
        self.assertTrue(self.store.journal.path.exists())
        self.assertEqual(ProfileStore(self.root, 'p1').read()['revision'], 1)

    def test_snapshot_failure_replays_archive(self):
        with patch.object(self.store, '_persist', side_effect=OSError('failure')):
            with self.assertRaises(OSError):
                self.store.commit(0, {}, [self.event])
        self.assertEqual(ProfileStore(self.root, 'p1').read()['revision'], 1)
        self.assertEqual(len(self.store.archive.read_text().splitlines()), 1)

    def test_after_snapshot_before_cleanup(self):
        with patch.object(Path, 'unlink', side_effect=OSError('failure')):
            with self.assertRaises(OSError):
                self.store.commit(0, {}, [self.event])
        self.assertEqual(ProfileStore(self.root, 'p1').read()['revision'], 1)
        self.assertEqual(len(self.store.archive.read_text().splitlines()), 1)

    def test_profile_isolation(self):
        self.store.commit(0, {'status': 'taken'}, [self.event])
        other = ProfileStore(self.root, 'p2')
        self.assertEqual(other.read()['revision'], 0)
        with self.assertRaises(ValueError):
            other.commit(0, {}, [self.event])

    def test_invalid_id_and_corrupt_snapshot(self):
        with self.assertRaises(ValueError):
            ProfileStore(self.root, '../other')
        self.store.state.write_text('broken')
        with self.assertRaises(ValueError):
            self.store.read()
        self.assertEqual(self.store.state.read_text(), 'broken')

    def test_wrong_pending_revision_blocks_archive(self):
        self.store.journal.prepare(dict(version=1, profile='p1', revision=5,
                                        projection={}), [self.event])
        with self.assertRaises(Conflict):
            self.store.read()
        self.assertFalse(self.store.archive.exists())
