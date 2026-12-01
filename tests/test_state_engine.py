# SPDX-License-Identifier: GPL-3.0-or-later
import sys
from pathlib import Path
from datetime import datetime, timedelta, timezone
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'home-assistant'))
from state_engine import Engine


class StateTests(unittest.TestCase):
    def setUp(self):
        self.e = Engine()
        self.t = datetime(2026, 1, 1, 8, tzinfo=timezone.utc)
        self.a = self.e.add('a', 'morning', self.t)
        self.b = self.e.add('a', 'evening', self.t + timedelta(hours=12))
        self.c = self.e.add('b', 'morning', self.t)

    def test_early_and_duplicate(self):
        self.assertFalse(self.e.acknowledge('a', self.a, self.t-timedelta(minutes=61), 'a', 'phone', 60))
        self.assertTrue(self.e.acknowledge('a', self.a, self.t-timedelta(minutes=60), 'a', 'phone', 60))
        self.assertFalse(self.e.acknowledge('a', self.a, self.t, 'a', 'phone'))
        self.assertEqual(self.e.doses[self.c].status, 'scheduled')

    def test_rollover_and_stale(self):
        self.e.defer('a', self.a, self.t, 900)
        later = self.t + timedelta(hours=12)
        self.e.reconcile('a', later)
        self.assertEqual(self.e.doses[self.a].status, 'missed')
        self.assertFalse(self.e.acknowledge('a', self.a, later, 'a', 'phone'))
        self.assertEqual(self.e.doses[self.b].status, 'due')

    def test_hold_and_ambiguity(self):
        self.assertFalse(self.e.physical('a', self.t, .9))
        self.assertFalse(self.e.physical('a', self.t+timedelta(hours=11), 1, 60))
        self.assertTrue(self.e.physical('a', self.t, 1))

    def test_escalation_survives_restore_and_undo(self):
        self.e.defer('a', self.a, self.t, 120, 'work')
        later = self.t + timedelta(minutes=30)
        self.assertEqual(self.e.escalation('a', later, True), self.a)
        self.e = Engine.loads(self.e.dumps())
        self.assertIsNone(self.e.escalation('a', later, True))
        self.assertTrue(self.e.acknowledge('a', self.a, later, 'parent', 'phone'))
        self.assertTrue(self.e.undo('a', self.a, later, 'parent', 'dashboard', 15))
        self.assertIsNone(self.e.escalation('a', later, True))
        self.assertEqual(self.e.doses[self.a].history[-2]['actor'], 'parent')

    def test_location_and_timeout(self):
        self.e.defer('a', self.a, self.t, 60, 'work')
        self.assertFalse(self.e.arrive('b', 'work', self.t))
        self.assertFalse(self.e.arrive('a', 'school', self.t))
        self.assertTrue(self.e.arrive('a', 'work', self.t))
        self.e.defer('a', self.a, self.t, 60, 'work')
        self.e = Engine.loads(self.e.dumps())
        self.e.reconcile('a', self.t+timedelta(minutes=60))
        self.assertEqual(self.e.doses[self.a].status, 'due')

    def test_skip_and_wrong_profile(self):
        self.assertFalse(self.e.acknowledge('b', self.a, self.t, 'b', 'phone'))
        self.assertTrue(self.e.skip('a', self.a, self.t, 'a', 'dashboard'))
        self.e.reconcile('a', self.t+timedelta(hours=12))
        self.assertEqual(self.e.doses[self.a].status, 'skipped')

    def test_stale_undo(self):
        self.e.acknowledge('a', self.a, self.t, 'a', 'phone')
        self.assertFalse(self.e.undo('a', self.a, self.t+timedelta(hours=12), 'a', 'phone', 999))


if __name__ == '__main__':
    unittest.main()
