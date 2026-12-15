# SPDX-License-Identifier: GPL-3.0-or-later
import tempfile
import unittest
import json
from datetime import datetime, timedelta, time, timezone
from unittest.mock import patch
from custom_components.ha_family_medication.runtime_coordinator import reconcile, project
from custom_components.ha_family_medication.profile_store import ProfileStore
from custom_components.ha_family_medication.state_engine import Engine
from custom_components.ha_family_medication.freshness import fresh


class CoordinatorTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = self.temp.name
        self.now = datetime.now(timezone.utc).replace(hour=14, minute=0, second=0, microsecond=0)
        self.start = self.now.replace(hour=6)
        self.periods = {'morning': (time(7), time(7)), 'afternoon': (time(13), time(13))}

    def run_at(self, now, **kw):
        return reconcile(self.root, 'p1', now, self.periods, timezone.utc, **kw)

    def test_initial_recovery_and_privacy(self):
        view = self.run_at(self.now, trusted_start=self.start)
        self.assertEqual(view['periods']['morning']['status'], 'missed')
        self.assertEqual(view['periods']['afternoon']['status'], 'due')
        self.assertTrue(fresh(view, 'p1', self.now))
        self.assertNotIn('engine', view)
        self.assertNotIn('checkpoint', view)
        self.assertNotIn('actor', json.dumps(view))

    def test_no_checkpoint_no_fabrication(self):
        with self.assertRaises(ValueError):
            self.run_at(self.now)
        self.assertEqual(ProfileStore(self.root, 'p1').read()['revision'], 0)

    def test_restart_no_duplicate_history(self):
        first = self.run_at(self.now, trusted_start=self.start)
        store = ProfileStore(self.root, 'p1')
        before = store.archive.read_text()
        same = self.run_at(self.now)
        self.assertEqual(first, same)
        snapshot = store.read()
        # Simulate successive fresh coordinator processes during an idle window.
        with patch('custom_components.ha_family_medication.transition_journal.Journal.prepare') as prepare, \
                patch('custom_components.ha_family_medication.profile_store.locked_update') as archive, \
                patch('custom_components.ha_family_medication.profile_store.ProfileStore._persist') as persist:
            for index in range(1, 21):
                tick = self.now + timedelta(seconds=30 * index)
                next_view = self.run_at(tick)
                self.assertEqual(next_view['revision'], first['revision'])
                self.assertEqual(next_view['published_at'], tick.isoformat())
                self.assertTrue(fresh(next_view, 'p1', tick))
                self.assertFalse(fresh(first, 'p1', tick + timedelta(seconds=90)))
            prepare.assert_not_called()
            archive.assert_not_called()
            persist.assert_not_called()
        self.assertEqual(store.read(), snapshot)
        self.assertEqual(store.archive.read_text(), before)

    def test_transition_after_idle_heartbeats_commits_once(self):
        first = self.run_at(self.now, trusted_start=self.start)
        store = ProfileStore(self.root, 'p1')
        self.run_at(self.now + timedelta(hours=1))
        self.assertEqual(store.read()['revision'], first['revision'])
        # Next morning rolls the previous unresolved dose over and creates a new one.
        tomorrow = self.now + timedelta(days=1, hours=-7)
        view = self.run_at(tomorrow)
        self.assertEqual(view['revision'], first['revision'] + 1)
        self.assertEqual(view['periods']['morning']['status'], 'due')
        self.assertEqual(store.read()['projection']['checkpoint'], tomorrow.isoformat())
        rows = [json.loads(line) for line in store.archive.read_text().splitlines()]
        self.assertEqual(sum(r['action'] == 'missed' and r['period'] == 'afternoon' for r in rows), 1)
        self.assertEqual(self.run_at(tomorrow + timedelta(seconds=30))['revision'], view['revision'])

    def test_failed_archive_no_publication(self):
        with patch('custom_components.ha_family_medication.profile_store.locked_update', side_effect=OSError('synthetic failure')):
            with self.assertRaises(OSError):
                self.run_at(self.now, trusted_start=self.start)
        store = ProfileStore(self.root, 'p1')
        self.assertTrue(store.journal.path.exists())
        view = self.run_at(self.now)
        self.assertEqual(view['revision'], 1)
        self.assertFalse(store.journal.path.exists())

    def test_ack_provenance_and_future_slot(self):
        engine = Engine()
        earlier = engine.add('p1', 'morning', self.now - timedelta(hours=1))
        engine.acknowledge('p1', earlier, self.now, 'actor', 'phone')
        engine.add('p1', 'morning', self.now + timedelta(days=1))
        slot = project(engine, 'p1', self.now)['slots']['morning']
        self.assertEqual(slot['occurrence'], earlier)
        self.assertEqual(slot['acknowledged'], self.now.isoformat())
        self.assertEqual(slot['source'], 'phone')

    def test_cross_profile_rejected(self):
        engine = Engine()
        engine.add('p2', 'morning', self.now)
        with self.assertRaises(ValueError):
            project(engine, 'p1', self.now)

    def test_checkpoint_regression_rejected(self):
        self.run_at(self.now, trusted_start=self.start)
        with self.assertRaises(ValueError):
            self.run_at(self.now - timedelta(seconds=1))

    def test_local_calendar_projection_before_early_window(self):
        from zoneinfo import ZoneInfo
        zone = ZoneInfo('America/New_York')
        # UTC day changes five hours before local midnight in winter.
        now = datetime(2026, 1, 2, 3, tzinfo=timezone.utc)
        periods = {'morning': (time(7), time(7)), 'evening': (time(20), time(20))}
        first = reconcile(self.root, 'p1', now, periods, zone, trusted_start=now-timedelta(hours=16))
        self.assertEqual(first['local_date'], '2026-01-01')
        self.assertEqual(first['periods']['evening']['status'], 'due')
        next_day = now + timedelta(hours=2)
        view = reconcile(self.root, 'p1', next_day, periods, zone, include_actions=True)
        self.assertEqual(view['view']['local_date'], '2026-01-02')
        self.assertEqual(view['view']['periods']['morning'],
                         dict(status='scheduled', due='2026-01-02T12:00:00+00:00'))
        self.assertEqual(view['view']['periods']['evening'],
                         dict(status='scheduled', due='2026-01-03T01:00:00+00:00'))
        self.assertEqual(view['view']['previous_active'][0]['period'], 'evening')
        self.assertNotIn('morning', view['dashboard_actions'])
        self.assertNotIn('morning', [d.period for d in Engine.loads(
            ProfileStore(self.root, 'p1').read()['projection']['engine']).doses.values()
            if d.due_at > next_day])

    def test_no_invented_history_for_past_uninitialized_period(self):
        view = self.run_at(self.now, trusted_start=self.now)
        self.assertEqual(view['periods']['morning']['status'], 'uninitialized')
        self.assertEqual(view['periods']['afternoon']['status'], 'uninitialized')
        self.assertEqual(view['previous_active'], [])
