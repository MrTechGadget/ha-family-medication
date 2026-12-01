# SPDX-License-Identifier: GPL-3.0-or-later
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'home-assistant'))
from transition_journal import Journal


class JournalTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / 'pending.json'
        self.j = Journal(self.path, 'p1')
        self.record = dict(profile='p1', schema_version=1, event_id='event-1')
        self.history = {}
        self.helpers = {}

    def archive(self, records):
        for record in records:
            self.history[record['event_id']] = record

    def project(self, projection):
        self.helpers.update(projection)

    def test_recovery_after_prepare(self):
        self.j.prepare({'status': 'taken'}, [self.record])
        self.assertTrue(Journal(self.path, 'p1').recover(self.archive, self.project))
        self.assertEqual(self.helpers['status'], 'taken')
        self.assertEqual(len(self.history), 1)
        self.assertFalse(self.j.recover(self.archive, self.project))

    def test_replay_after_partial_projection(self):
        self.j.prepare({'status': 'taken', 'checkpoint': 'new'}, [self.record])
        def fail(projection):
            self.helpers['status'] = projection['status']
            raise OSError('interrupted')
        with self.assertRaises(OSError):
            self.j.recover(self.archive, fail)
        self.assertTrue(self.path.exists())
        self.assertNotIn('checkpoint', self.helpers)
        self.j.recover(self.archive, self.project)
        self.assertEqual(len(self.history), 1)
        self.assertEqual(self.helpers['checkpoint'], 'new')

    def test_archive_failure_blocks_projection(self):
        self.j.prepare({'status': 'taken'}, [self.record])
        def fail(records):
            raise OSError('archive unavailable')
        with self.assertRaises(OSError):
            self.j.recover(fail, self.project)
        self.assertEqual(self.helpers, {})
        self.assertTrue(self.path.exists())

    def test_reject_overwrite_and_wrong_profile(self):
        self.j.prepare({}, [self.record])
        with self.assertRaises(RuntimeError):
            self.j.prepare({}, [])
        with self.assertRaises(ValueError):
            Journal(self.path, 'p2').pending()

    def test_corrupt_intent_preserved(self):
        self.path.write_text('broken')
        with self.assertRaises(ValueError):
            self.j.recover(self.archive, self.project)
        self.assertEqual(self.path.read_text(), 'broken')

    def test_duplicate_event_rejected(self):
        with self.assertRaises(ValueError):
            self.j.prepare({}, [self.record, self.record])
        self.assertFalse(self.path.exists())
