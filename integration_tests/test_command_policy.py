# SPDX-License-Identifier: GPL-3.0-or-later
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, time, timezone
from pathlib import Path
from unittest.mock import patch
from custom_components.ha_family_medication.command_policy import Context, Policy, Denied, action_id
from custom_components.ha_family_medication.runtime_coordinator import reconcile
from custom_components.ha_family_medication.profile_store import ProfileStore
from custom_components.ha_family_medication.state_engine import Engine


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

    def request(self, action='acknowledge', occurrence=None, generation=1):
        return action_id(action, occurrence or self.morning, generation)

    def submit(self, request=None, context=None, now=None):
        return self.call(now, command=request or self.request(), policy=self.policy,
                         context=context or self.ctx)

    def test_parent_acknowledgment_and_persisted_replay(self):
        result = self.submit()
        self.assertTrue(result['accepted'])
        self.assertEqual(result['view']['periods']['morning']['status'], 'taken')
        self.assertNotIn('receipts', result['view'])
        self.assertNotIn('receipts', ProfileStore(self.root, 'p1').read()['projection'])
        self.assertFalse(self.submit()['accepted'])

    def test_unauthorized_and_forged_context(self):
        for context in (Context('stranger', 'phone'), Context('', 'dashboard')):
            with self.assertRaises(Denied):
                self.submit(context=context)
        with self.assertRaises(Denied):
            self.submit('forged')

    def test_wrong_profile_and_stale_generation(self):
        with self.assertRaises(Denied):
            self.submit(self.request(occurrence=self.morning.replace('p1', 'p2')))
        self.assertFalse(self.submit(self.request(generation=0))['accepted'])

    def test_short_station_hold(self):
        with self.assertRaises(Denied):
            self.submit(context=Context('station1', 'station', 0.5))

    def test_private_action_ids(self):
        result = self.call(include_actions=True)
        self.assertEqual(result['actions'][self.morning]['acknowledge'], self.request())
        self.assertNotIn('actions', result['view'])
        self.assertTrue(self.submit(result['actions'][self.morning]['acknowledge'])['accepted'])

    def test_station_ambiguity(self):
        self.assertFalse(self.submit(context=Context('station1', 'station', 1))['accepted'])

    def test_station_wrong_target(self):
        later = self.now.replace(hour=13, minute=0)
        self.assertFalse(self.submit(self.request(), Context('station1', 'station', 1), later)['accepted'])

    def test_station_valid_target(self):
        later = self.now.replace(hour=13, minute=0)
        request = self.request(occurrence=self.afternoon, generation=1)
        self.assertTrue(self.submit(request, Context('station1', 'station', 1), later)['accepted'])

    def test_undo_does_not_enable_replay(self):
        self.assertTrue(self.submit()['accepted'])
        self.assertTrue(self.submit(self.request(action='undo', generation=2))['accepted'])
        self.assertFalse(self.submit()['accepted'])

    def test_failed_archive_no_success_and_replay_after_recovery(self):
        with patch('custom_components.ha_family_medication.profile_store.locked_update', side_effect=OSError('synthetic')):
            with self.assertRaises(OSError):
                self.submit()
        self.assertFalse(self.submit()['accepted'])
        self.assertEqual(self.call()['periods']['morning']['status'], 'taken')

    def test_generation_survives_heartbeat(self):
        self.submit()
        self.call(self.now + timedelta(seconds=10))
        self.assertFalse(self.submit(now=self.now + timedelta(seconds=10))['accepted'])
