# SPDX-License-Identifier: GPL-3.0-or-later
import json
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'home-assistant'))
from reconcile_bridge import run, configuration
from reconcile_package import package, native_shell_package
from profile_store import ProfileStore


class TransportTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / 'state'
        self.cfg = Path(temp.name) / 'p1.local.json'
        self.now = datetime.now(timezone.utc).replace(hour=14, minute=0, second=0, microsecond=0)
        self.data = dict(schema_version=1, synthetic_only=True, timezone='UTC',
                         periods={'morning': ['07:00', '07:00']},
                         trusted_start=self.now.replace(hour=6).isoformat(), early_minutes=60)
        self.write()

    def write(self):
        self.cfg.write_text(json.dumps(self.data))

    def invoke(self):
        return run('p1', root=self.root, config_dir=self.cfg.parent, now=self.now)

    def test_roundtrip(self):
        view = self.invoke()
        self.assertEqual(view['periods']['morning']['status'], 'due')
        self.assertNotIn('schedule_identity', view)
        self.assertEqual(view, self.invoke())

    def test_changed_schedule_rejected(self):
        self.invoke()
        self.data['periods']['morning'] = ['08:00', '08:00']
        self.write()
        with self.assertRaises(ValueError):
            self.invoke()
        self.assertEqual(ProfileStore(self.root, 'p1').read()['revision'], 1)

    def test_unknown_history_gap_rejected(self):
        self.data['trusted_start'] = (self.now - timedelta(days=8)).isoformat()
        self.write()
        with self.assertRaises(ValueError):
            self.invoke()
        self.assertEqual(ProfileStore(self.root, 'p1').read()['revision'], 0)

    def test_synthetic_opt_in_required(self):
        self.data['synthetic_only'] = False
        self.write()
        with self.assertRaises(ValueError):
            self.invoke()

    def test_invalid_profile_and_schedule(self):
        with self.assertRaises(ValueError):
            package('../p')
        self.data['periods']['morning'] = ['07:00; touch x', '07:00']
        self.write()
        with self.assertRaises(ValueError):
            configuration(self.cfg)

    def test_fixed_command_and_serial_automation(self):
        config = package('p1')
        self.assertEqual(config['shell_command']['family_medication_preview_p1'],
                         'python3 /config/medication_tools/reconcile_bridge.py p1')
        automation = config['automation'][0]
        self.assertEqual(automation['mode'], 'single')
        self.assertIn(dict(trigger='time_pattern', seconds='/30', id='heartbeat'), automation['triggers'])
        self.assertEqual(automation['actions'][-1]['else'][0]['event'], 'family_medication_profile_invalidated')
        self.assertEqual(automation['actions'][-1]['then'][0]['event_data']['profile'], 'p1')
        self.assertNotIn('engine', automation['actions'][-1]['then'][0]['event_data'])

    def test_native_reminder_and_acknowledgment(self):
        args = dict(root=self.root, config_dir=self.cfg.parent, now=self.now, include_actions=True)
        first = run('p1', **args)
        self.assertEqual(first['reminder']['period'], 'morning')
        action = first['reminder']['action']
        result = run('p1', request=action, user='a'*32, **args)
        self.assertTrue(result['accepted'])
        self.assertIsNone(result['reminder'])
        self.assertFalse(run('p1', request=action, user='a'*32, **args)['accepted'])

    def test_native_command_requires_context(self):
        args = dict(root=self.root, config_dir=self.cfg.parent, now=self.now, include_actions=True)
        action = run('p1', **args)['reminder']['action']
        with self.assertRaises(ValueError):
            run('p1', request=action, **args)

    def test_blueprint_schedule_override(self):
        result = run('p1', root=self.root, config_dir=self.cfg.parent, now=self.now,
                     override={'periods': {'afternoon': ['13:00', '13:00']}, 'early_minutes': 60},
                     include_actions=True)
        self.assertEqual(result['reminder']['period'], 'afternoon')
        self.assertEqual(result['view']['periods']['morning']['status'], 'uninitialized')

    def test_native_shell_has_no_duplicate_publisher(self):
        self.assertEqual(set(native_shell_package()), {'shell_command'})

    def test_all_snooze_durations_and_resume(self):
        for minutes in (15, 30, 60):
            with self.subTest(minutes=minutes):
                args = dict(root=self.root / str(minutes), config_dir=self.cfg.parent, include_actions=True)
                first = run('p1', now=self.now, **args)
                request = first['reminder']['snooze']['snooze' + str(minutes)]
                result = run('p1', now=self.now, request=request, user='a'*32, **args)
                self.assertTrue(result['accepted'])
                self.assertIsNone(result['reminder'])
                period = result['view']['periods']['morning']
                deadline = self.now + timedelta(minutes=minutes)
                self.assertEqual(period['status'], 'snoozed')
                self.assertEqual(period['resume'], deadline.isoformat())
                self.assertFalse(run('p1', now=self.now, request=request, user='a'*32, **args)['accepted'])
                before = run('p1', now=deadline-timedelta(seconds=1), **args)
                self.assertIsNone(before['reminder'])
                after = run('p1', now=deadline, **args)
                self.assertEqual(after['reminder']['anchor'], deadline.isoformat())
                self.assertNotEqual(after['reminder']['action'], first['reminder']['action'])
                self.assertFalse(run('p1', now=deadline, request=first['reminder']['action'], user='a'*32, **args)['accepted'])
                self.assertTrue(run('p1', now=deadline, request=after['reminder']['action'], user='a'*32, **args)['accepted'])

    def test_snooze_rollover_does_not_resume_old_dose(self):
        self.data['periods']['afternoon'] = ['14:15', '14:15']
        self.write()
        args = dict(root=self.root, config_dir=self.cfg.parent, include_actions=True)
        first = run('p1', now=self.now, **args)
        result = run('p1', now=self.now, request=first['reminder']['snooze']['snooze60'], user='a'*32, **args)
        self.assertTrue(result['accepted'])
        later = run('p1', now=self.now+timedelta(minutes=60), **args)
        self.assertEqual(later['view']['periods']['morning']['status'], 'missed')
        self.assertEqual(later['reminder']['period'], 'afternoon')

    def test_unsupported_snooze_rejected(self):
        args = dict(root=self.root, config_dir=self.cfg.parent, include_actions=True, now=self.now)
        first = run('p1', **args)
        with self.assertRaises(ValueError):
            run('p1', request=first['reminder']['snooze']['snooze30'].replace('snooze30', 'snooze45'), user='a'*32, **args)

    def test_location_arrival_and_restart(self):
        args = dict(root=self.root, config_dir=self.cfg.parent, include_actions=True,
                    destinations=['zone.home', 'zone.work'])
        first = run('p1', now=self.now, **args)
        action = first['reminder']['locations']['zone.work']
        selected = run('p1', now=self.now, request=action, user='a'*32, **args)
        self.assertTrue(selected['accepted'])
        self.assertEqual(selected['view']['periods']['morning']['status'], 'waiting_for_location')
        self.assertIsNone(selected['reminder'])
        self.assertNotIn('destination', selected['view']['periods']['morning'])
        later = self.now + timedelta(minutes=20)
        wrong = run('p1', now=later, present_zones=['zone.home'], **args)
        self.assertIsNone(wrong['reminder'])
        arrived = run('p1', now=later, present_zones=['zone.work'], **args)
        self.assertEqual(arrived['reminder']['anchor'], later.isoformat())
        self.assertNotEqual(arrived['reminder']['action'], first['reminder']['action'])
        self.assertFalse(run('p1', now=later, request=action, user='a'*32, **args)['accepted'])

    def test_location_fallback_without_presence(self):
        args = dict(root=self.root, config_dir=self.cfg.parent, include_actions=True,
                    destinations=['zone.work'])
        first = run('p1', now=self.now, **args)
        selected = run('p1', now=self.now, request=first['reminder']['locations']['zone.work'], user='a'*32, **args)
        deadline = self.now + timedelta(minutes=120)
        self.assertEqual(selected['view']['periods']['morning']['resume'], deadline.isoformat())
        self.assertIsNone(run('p1', now=deadline-timedelta(seconds=1), **args)['reminder'])
        self.assertEqual(run('p1', now=deadline, **args)['reminder']['anchor'], deadline.isoformat())

    def test_arrival_race_and_unconfigured_zone(self):
        args = dict(root=self.root, config_dir=self.cfg.parent, include_actions=True,
                    destinations=['zone.work'])
        first = run('p1', now=self.now, **args)
        action = first['reminder']['locations']['zone.work']
        with self.assertRaises(ValueError):
            run('p1', now=self.now, request=action.replace('zone.work', 'zone.school'), user='a'*32, **args)
        arrived = run('p1', now=self.now, request=action, user='a'*32, present_zones=['zone.work'], **args)
        self.assertTrue(arrived['accepted'])
        self.assertEqual(arrived['view']['periods']['morning']['status'], 'due')
        self.assertEqual(arrived['reminder']['locations'], {})

    def test_location_rollover(self):
        self.data['periods']['afternoon'] = ['14:15', '14:15']
        self.write()
        args = dict(root=self.root, config_dir=self.cfg.parent, include_actions=True,
                    destinations=['zone.work'])
        first = run('p1', now=self.now, **args)
        run('p1', now=self.now, request=first['reminder']['locations']['zone.work'], user='a'*32, **args)
        later = run('p1', now=self.now+timedelta(minutes=20), present_zones=['zone.work'], **args)
        self.assertEqual(later['view']['periods']['morning']['status'], 'missed')
        self.assertEqual(later['reminder']['period'], 'afternoon')
