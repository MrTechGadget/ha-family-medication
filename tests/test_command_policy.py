# SPDX-License-Identifier: GPL-3.0-or-later
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, time, timezone
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'home-assistant'))
from command_policy import Context, Policy, Denied
from runtime_coordinator import reconcile
from profile_store import ProfileStore
from state_engine import Engine


class CommandTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = temp.name
        self.now = datetime.now(timezone.utc).replace(hour=12, minute=30, second=0, microsecond=0)
        self.periods = {'morning': (time(7), time(7)), 'afternoon': (time(13), time(13))}
        self.policy = Policy('p1', frozenset({'member'}), frozenset({'parent'}), frozenset({'station1'}))
        self.ctx = Context('parent', 'phone')
        self.call(trusted_start=self.now.replace(hour=6))
        engine = Engine.loads(ProfileStore(self.root, 'p1').read()['projection']['engine'])
        self.morning = next(d.id for d in engine.doses.values() if d.period == 'morning')
        self.afternoon = next(d.id for d in engine.doses.values() if d.period == 'afternoon')

    def call(self, now=None, **kwargs):
        return reconcile(self.root, 'p1', now or self.now, self.periods, timezone.utc, **kwargs)

    def request(self, **kw):
        return dict(dict(schema_version=1, request_id='request_00000001', profile='p1',
                         action='acknowledge', occurrence=self.morning,
                         issued_at=self.now.isoformat(), hold_seconds=None), **kw)

    def submit(self, request=None, context=None, now=None):
        return self.call(now, command=request or self.request(), policy=self.policy,
                         context=context or self.ctx)

    def test_parent_acknowledgment_and_persisted_replay(self):
        result = self.submit()
        self.assertTrue(result['accepted'])
        self.assertEqual(result['view']['periods']['morning']['status'], 'taken')
        self.assertNotIn('receipts', result['view'])
        self.assertIn('request_00000001', ProfileStore(self.root, 'p1').read()['projection']['receipts'])
        with self.assertRaises(Denied):
            self.submit()

    def test_unauthorized_and_forged_context(self):
        for context in (Context('stranger', 'phone'), Context('', 'dashboard')):
            with self.assertRaises(Denied):
                self.submit(context=context)
        with self.assertRaises(Denied):
            self.submit(self.request(actor='parent'))

    def test_wrong_profile_and_expired(self):
        with self.assertRaises(Denied):
            self.submit(self.request(profile='p2'))
        with self.assertRaises(Denied):
            self.submit(self.request(issued_at=(self.now-timedelta(minutes=15)).isoformat()))

    def test_station_ambiguity_consumed(self):
        request = self.request(hold_seconds=1)
        result = self.submit(request, Context('station1', 'station'))
        self.assertFalse(result['accepted'])
        with self.assertRaises(Denied):
            self.submit(request, Context('station1', 'station'))

    def test_station_wrong_target(self):
        later = self.now.replace(hour=13, minute=0)
        request = self.request(hold_seconds=1, issued_at=later.isoformat())
        self.assertFalse(self.submit(request, Context('station1', 'station'), later)['accepted'])

    def test_station_valid_target(self):
        later = self.now.replace(hour=13, minute=0)
        request = self.request(hold_seconds=1, occurrence=self.afternoon, issued_at=later.isoformat())
        self.assertTrue(self.submit(request, Context('station1', 'station'), later)['accepted'])

    def test_undo_does_not_enable_replay(self):
        self.assertTrue(self.submit()['accepted'])
        self.assertTrue(self.submit(self.request(request_id='request_00000002', action='undo'))['accepted'])
        with self.assertRaises(Denied):
            self.submit()

    def test_failed_archive_no_success_and_replay_after_recovery(self):
        with patch('profile_store.locked_update', side_effect=OSError('synthetic')):
            with self.assertRaises(OSError):
                self.submit()
        with self.assertRaises(Denied):
            self.submit()
        self.assertEqual(self.call()['periods']['morning']['status'], 'taken')

    def test_receipt_survives_heartbeat(self):
        self.submit()
        self.call(self.now + timedelta(seconds=10))
        with self.assertRaises(Denied):
            self.submit(now=self.now + timedelta(seconds=10))
