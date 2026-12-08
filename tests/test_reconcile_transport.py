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
        self.assertEqual(set(native_shell_package()), {'shell_command', 'script'})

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

    def test_escalation_deadline_and_no_duplicate_after_restart(self):
        self.data['periods']['morning'] = ['14:00', '14:00']
        self.write()
        args = dict(root=self.root, config_dir=self.cfg.parent, include_actions=True,
                    escalation_delays={'morning': 30})
        first = run('p1', now=self.now, **args)
        self.assertIsNone(first['escalation'])
        deadline = self.now + timedelta(minutes=30)
        self.assertIsNone(run('p1', now=deadline-timedelta(seconds=1), **args)['escalation'])
        issued = run('p1', now=deadline, **args)
        self.assertEqual(issued['escalation']['period'], 'morning')
        self.assertEqual(issued['reminder']['action'], first['reminder']['action'])
        self.assertEqual(issued['reminder']['anchor'], first['reminder']['anchor'])
        self.assertIsNone(run('p1', now=deadline, **args)['escalation'])
        self.assertTrue(run('p1', now=deadline, request=first['reminder']['action'], user='a'*32, **args)['accepted'])

    def test_escalation_independent_of_snooze_and_location(self):
        self.data['periods']['morning'] = ['14:00', '14:00']
        self.write()
        for mode in ('snooze', 'location'):
            with self.subTest(mode=mode):
                args = dict(root=self.root / mode, config_dir=self.cfg.parent, include_actions=True,
                            escalation_delays={'morning': 10}, destinations=['zone.work'])
                first = run('p1', now=self.now, **args)
                action = first['reminder']['snooze']['snooze60'] if mode == 'snooze' else first['reminder']['locations']['zone.work']
                self.assertTrue(run('p1', now=self.now, request=action, user='a'*32, **args)['accepted'])
                result = run('p1', now=self.now+timedelta(minutes=10), **args)
                self.assertEqual(result['escalation']['period'], 'morning')
                self.assertIsNone(result['reminder'])

    def test_acknowledgment_cancels_escalation(self):
        self.data['periods']['morning'] = ['14:00', '14:00']
        self.write()
        args = dict(root=self.root, config_dir=self.cfg.parent, include_actions=True,
                    escalation_delays={'morning': 30})
        first = run('p1', now=self.now, **args)
        result = run('p1', now=self.now+timedelta(minutes=30), request=first['reminder']['action'], user='a'*32, **args)
        self.assertTrue(result['accepted'])
        self.assertIsNone(result['escalation'])

    def test_per_period_delay_and_no_historical_alert(self):
        self.data['periods']['afternoon'] = ['14:10', '14:10']
        self.write()
        args = dict(root=self.root, config_dir=self.cfg.parent, include_actions=True,
                    escalation_delays={'morning': 30, 'afternoon': 60})
        result = run('p1', now=self.now+timedelta(minutes=30), **args)
        self.assertEqual(result['view']['periods']['morning']['status'], 'missed')
        self.assertIsNone(result['escalation'])
        result = run('p1', now=self.now+timedelta(minutes=70), **args)
        self.assertEqual(result['escalation']['period'], 'afternoon')

    def test_resolution_after_escalation_once(self):
        args = dict(root=self.root, config_dir=self.cfg.parent, include_actions=True,
                    escalation_delays={'morning': 30}, resolution_enabled=True)
        first = run('p1', now=self.now, **args)
        self.assertIsNotNone(first['escalation'])
        action = first['reminder']['action']
        result = run('p1', now=self.now, request=action, user='a'*32, **args)
        self.assertTrue(result['accepted'])
        self.assertEqual(result['resolution']['occurrence'], first['escalation']['occurrence'])
        self.assertIsNone(result['escalation'])
        self.assertIsNone(run('p1', now=self.now, **args)['resolution'])
        duplicate = run('p1', now=self.now, request=action, user='a'*32, **args)
        self.assertFalse(duplicate['accepted'])
        self.assertIsNone(duplicate['resolution'])
        self.assertTrue(ProfileStore(self.root, 'p1').read()['projection']['slots']['morning']['resolution_notice_issued'])

    def test_resolution_without_escalation_not_sent(self):
        args = dict(root=self.root, config_dir=self.cfg.parent, include_actions=True,
                    resolution_enabled=True)
        first = run('p1', now=self.now, **args)
        result = run('p1', now=self.now, request=first['reminder']['action'], user='a'*32, **args)
        self.assertTrue(result['accepted'])
        self.assertIsNone(result['resolution'])

    def test_resolution_disabled(self):
        args = dict(root=self.root, config_dir=self.cfg.parent, include_actions=True,
                    escalation_delays={'morning': 30}, resolution_enabled=False)
        first = run('p1', now=self.now, **args)
        self.assertIsNotNone(first['escalation'])
        result = run('p1', now=self.now, request=first['reminder']['action'], user='a'*32, **args)
        self.assertTrue(result['accepted'])
        self.assertIsNone(result['resolution'])
        self.assertIsNone(run('p1', now=self.now, **dict(args, resolution_enabled=True))['resolution'])

    def test_skip_notifies_once_and_stops_reminders(self):
        args = dict(root=self.root, config_dir=self.cfg.parent, include_actions=True,
                    skip_notice_enabled=True, escalation_delays={'morning': 30})
        first = run('p1', now=self.now, **args)
        action = first['reminder']['skip']
        result = run('p1', now=self.now, request=action, user='a'*32, **args)
        self.assertTrue(result['accepted'])
        self.assertEqual(result['view']['periods']['morning']['status'], 'skipped')
        self.assertEqual(result['skipped']['period'], 'morning')
        self.assertIsNone(result['reminder'])
        self.assertIsNone(result['correction'])
        duplicate = run('p1', now=self.now, request=action, user='a'*32, **args)
        self.assertFalse(duplicate['accepted'])
        self.assertIsNone(duplicate['skipped'])
        self.assertIsNone(run('p1', now=self.now+timedelta(minutes=10), **args)['escalation'])

    def test_skip_alert_disabled(self):
        args = dict(root=self.root, config_dir=self.cfg.parent, include_actions=True)
        first = run('p1', now=self.now, **args)
        result = run('p1', now=self.now, request=first['reminder']['skip'], user='a'*32, **args)
        self.assertTrue(result['accepted'])
        self.assertIsNone(result['skipped'])

    def test_undo_and_old_action_rejection(self):
        args = dict(root=self.root, config_dir=self.cfg.parent, include_actions=True)
        first = run('p1', now=self.now, **args)
        action = first['reminder']['action']
        accepted = run('p1', now=self.now, request=action, user='a'*32, **args)
        self.assertEqual(accepted['correction']['expires_at'], (self.now+timedelta(minutes=15)).isoformat())
        later = self.now+timedelta(minutes=5)
        undone = run('p1', now=later, request=accepted['correction']['action'], user='a'*32, **args)
        self.assertTrue(undone['accepted'])
        self.assertEqual(undone['view']['periods']['morning']['status'], 'due')
        self.assertNotEqual(undone['reminder']['action'], action)
        self.assertFalse(run('p1', now=later, request=action, user='a'*32, **args)['accepted'])
        self.assertFalse(run('p1', now=later, request=accepted['correction']['action'], user='a'*32, **args)['accepted'])

    def test_undo_expired_and_disabled(self):
        for window in (0, 15):
            with self.subTest(window=window):
                args = dict(root=self.root / str(window), config_dir=self.cfg.parent,
                            include_actions=True, undo_minutes=window)
                first = run('p1', now=self.now, **args)
                accepted = run('p1', now=self.now, request=first['reminder']['action'], user='a'*32, **args)
                if window == 0:
                    self.assertIsNone(accepted['correction'])
                else:
                    result = run('p1', now=self.now+timedelta(minutes=16),
                                 request=accepted['correction']['action'], user='a'*32, **args)
                    self.assertFalse(result['accepted'])
                    self.assertEqual(result['view']['periods']['morning']['status'], 'taken')

    def test_parent_confirmation_records_actor_and_resolves(self):
        args = dict(root=self.root, config_dir=self.cfg.parent, include_actions=True,
                    escalation_delays={'morning': 30}, resolution_enabled=True,
                    member_ids=['a'*32], caregiver_ids=['b'*32])
        first = run('p1', now=self.now, **args)
        result = run('p1', now=self.now, request=first['escalation']['action'], user='b'*32, **args)
        self.assertTrue(result['accepted'])
        self.assertEqual(result['clear_tag'], first['reminder']['action'])
        self.assertIsNotNone(result['resolution'])
        slot = ProfileStore(self.root, 'p1').read()['projection']['slots']['morning']
        self.assertEqual(slot['actor'], 'b'*32)
        self.assertEqual(slot['source'], 'phone')
        self.assertFalse(run('p1', now=self.now, request=first['escalation']['action'], user='b'*32, **args)['accepted'])

    def test_parent_confirmation_survives_deferral_but_not_undo(self):
        args = dict(root=self.root, config_dir=self.cfg.parent, include_actions=True,
                    escalation_delays={'morning': 30}, member_ids=['a'*32], caregiver_ids=['b'*32])
        first = run('p1', now=self.now, **args)
        run('p1', now=self.now, request=first['reminder']['snooze']['snooze15'], user='a'*32, **args)
        accepted = run('p1', now=self.now, request=first['escalation']['action'], user='b'*32, **args)
        self.assertTrue(accepted['accepted'])
        self.assertTrue(run('p1', now=self.now, request=accepted['correction']['action'], user='b'*32, **args)['accepted'])
        self.assertFalse(run('p1', now=self.now, request=first['escalation']['action'], user='b'*32, **args)['accepted'])

    def test_parent_confirmation_requires_configured_caregiver(self):
        args = dict(root=self.root, config_dir=self.cfg.parent, include_actions=True,
                    escalation_delays={'morning': 30}, member_ids=['a'*32], caregiver_ids=['b'*32])
        first = run('p1', now=self.now, **args)
        for user in ('a'*32, 'c'*32):
            with self.assertRaises(ValueError):
                run('p1', now=self.now, request=first['escalation']['action'], user=user, **args)
        with self.assertRaises(ValueError):
            run('p1', now=self.now, request=first['reminder']['action'], user='c'*32, **args)

    def test_parent_confirmation_rejects_unlinked_profile(self):
        args = dict(root=self.root, config_dir=self.cfg.parent, include_actions=True, member_ids=[])
        first = run('p1', now=self.now, **args)
        with self.assertRaises(ValueError):
            run('p1', now=self.now, request=first['reminder']['action'], user='a'*32, **args)

    def test_dashboard_acknowledge_undo_and_replay(self):
        args = dict(root=self.root, config_dir=self.cfg.parent, include_actions=True,
                    member_ids=['a'*32], caregiver_ids=['b'*32])
        first = run('p1', now=self.now, **args)
        selection = first['dashboard_actions']['morning'][0]
        accepted = run('p1', now=self.now, dashboard_selection=selection, user='b'*32, **args)
        self.assertTrue(accepted['accepted'])
        slot = ProfileStore(self.root, 'p1').read()['projection']['slots']['morning']
        self.assertEqual((slot['actor'], slot['source']), ('b'*32, 'dashboard'))
        undo = accepted['dashboard_actions']['morning'][0]
        self.assertEqual(undo['action'], 'undo')
        undone = run('p1', now=self.now+timedelta(minutes=5), dashboard_selection=undo, user='a'*32, **args)
        self.assertTrue(undone['accepted'])
        with self.assertRaises(ValueError):
            run('p1', now=self.now+timedelta(minutes=5), dashboard_selection=selection, user='a'*32, **args)

    def test_dashboard_denies_unauthorized_and_stale_occurrence(self):
        args = dict(root=self.root, config_dir=self.cfg.parent, include_actions=True, member_ids=['a'*32])
        first = run('p1', now=self.now, **args)
        choice = first['dashboard_actions']['morning'][0]
        with self.assertRaises(ValueError):
            run('p1', now=self.now, dashboard_selection=choice, user='c'*32, **args)
        with self.assertRaises(ValueError):
            run('p1', now=self.now+timedelta(days=1), dashboard_selection=choice, user='a'*32, **args)

    def test_dashboard_expired_undo(self):
        args = dict(root=self.root, config_dir=self.cfg.parent, include_actions=True, member_ids=['a'*32])
        first = run('p1', now=self.now, **args)
        accepted = run('p1', now=self.now, dashboard_selection=first['dashboard_actions']['morning'][0], user='a'*32, **args)
        later = run('p1', now=self.now+timedelta(minutes=16), dashboard_selection=accepted['dashboard_actions']['morning'][0], user='a'*32, **args)
        self.assertFalse(later['accepted'])
        self.assertNotIn('morning', later['dashboard_actions'])

    def test_history_acknowledge_and_undo(self):
        args = dict(root=self.root, config_dir=self.cfg.parent, include_actions=True)
        first = run('p1', now=self.now, **args)
        accepted = run('p1', now=self.now, request=first['reminder']['action'], user='a'*32, **args)
        self.assertTrue(accepted['history']['available'])
        row = accepted['history']['rows'][0]
        self.assertEqual((row['action'], row['source']), ('taken', 'phone'))
        self.assertNotIn('actor', row)
        undone = run('p1', now=self.now+timedelta(minutes=1), request=accepted['correction']['action'], user='a'*32, **args)
        self.assertEqual([r['action'] for r in undone['history']['rows']], ['undo', 'taken'])

    def test_history_read_failure_isolated_from_reminders(self):
        from unittest.mock import patch
        args = dict(root=self.root, config_dir=self.cfg.parent, now=self.now, include_actions=True)
        with patch('runtime_coordinator.recent', side_effect=OSError('synthetic read failure')):
            result = run('p1', **args)
        self.assertEqual(result['history'], dict(available=False, count=0, rows=[]))
        self.assertEqual(result['reminder']['period'], 'morning')

    def test_direct_dashboard_descriptor_does_not_retarget_after_undo(self):
        args = dict(root=self.root, config_dir=self.cfg.parent, include_actions=True, member_ids=['a'*32])
        first = run('p1', now=self.now, **args)
        choice = first['dashboard_actions']['morning'][0]
        self.assertIsNone(first['accepted'])
        accepted = run('p1', now=self.now, dashboard_selection=choice, user='a'*32, **args)
        self.assertTrue(accepted['accepted'])
        self.assertEqual(accepted['history']['rows'][0]['source'], 'dashboard')
        undo = accepted['dashboard_actions']['morning'][0]
        self.assertTrue(run('p1', now=self.now+timedelta(minutes=1), dashboard_selection=undo, user='a'*32, **args)['accepted'])
        with self.assertRaises(ValueError):
            run('p1', now=self.now+timedelta(minutes=1), dashboard_selection=choice, user='a'*32, **args)

    def test_direct_dashboard_descriptor_cannot_retarget_next_day(self):
        args = dict(root=self.root, config_dir=self.cfg.parent, include_actions=True, member_ids=['a'*32])
        first = run('p1', now=self.now, **args)
        choice = first['dashboard_actions']['morning'][0]
        with self.assertRaises(ValueError):
            run('p1', now=self.now+timedelta(days=1), dashboard_selection=choice, user='a'*32, **args)
        later = run('p1', now=self.now+timedelta(days=1), **args)
        self.assertEqual(later['view']['periods']['morning']['status'], 'due')
        self.assertNotEqual(later['dashboard_actions']['morning'][0]['due'], choice['due'])

    def test_explicit_schedule_cutover_preserves_history_and_rejects_old_action(self):
        args = dict(root=self.root, config_dir=self.cfg.parent, include_actions=True)
        first = run('p1', now=self.now, **args)
        old_action = first['reminder']['action']
        run('p1', now=self.now, request=old_action, user='a'*32, **args)
        store = ProfileStore(self.root, 'p1')
        before = store.archive.read_text()
        self.data['periods']['morning'] = ['08:00', '08:00']
        self.write()
        with self.assertRaises(ValueError):
            run('p1', now=self.now, **args)
        migrated = run('p1', now=self.now, migrate_schedule=True, **args)
        self.assertEqual(migrated['view']['periods']['morning']['status'], 'taken')
        self.assertEqual(store.archive.read_text(), before)
        later = run('p1', now=self.now+timedelta(days=1), request=old_action, user='a'*32, **args)
        self.assertFalse(later['accepted'])
        self.assertEqual(later['view']['periods']['morning']['status'], 'due')
        self.assertEqual(later['view']['periods']['morning']['due'],
                         (self.now+timedelta(days=1)).replace(hour=8).isoformat())

    def test_schedule_cutover_rejects_unsettled_occurrences(self):
        self.invoke()
        store = ProfileStore(self.root, 'p1')
        before = store.read()
        self.data['periods']['morning'] = ['08:00', '08:00']
        self.write()
        with self.assertRaises(ValueError):
            run('p1', root=self.root, config_dir=self.cfg.parent, now=self.now, migrate_schedule=True)
        self.assertEqual(store.read(), before)

    def test_schedule_cutover_rejects_remaining_today(self):
        args = dict(root=self.root, config_dir=self.cfg.parent, include_actions=True)
        first = run('p1', now=self.now, **args)
        run('p1', now=self.now, request=first['reminder']['action'], user='a'*32, **args)
        self.data['periods']['morning'] = ['16:00', '16:00']
        self.write()
        with self.assertRaises(ValueError):
            run('p1', now=self.now, migrate_schedule=True, **args)

    def test_initialized_profile_longer_known_recovery(self):
        self.invoke()
        args = dict(root=self.root, config_dir=self.cfg.parent, include_actions=True)
        later = run('p1', now=self.now+timedelta(days=10), **args)
        self.assertEqual(later['view']['periods']['morning']['status'], 'due')
        self.assertGreaterEqual(sum(r['action']=='missed' for r in later['history']['rows']), 1)
        with self.assertRaises(ValueError):
            run('p1', now=self.now+timedelta(days=101), **args)


    def test_automatic_timezone_requires_valid_core_zone(self):
        self.data['timezone'] = None
        self.write()
        for zone in (None, '', '../UTC', 'Not/A_Real_Zone', 123):
            with self.subTest(zone=zone), self.assertRaises((ValueError, KeyError)):
                run('p1', root=self.root, config_dir=self.cfg.parent, now=self.now,
                    ha_timezone=zone)
        self.assertEqual(ProfileStore(self.root, 'p1').read()['revision'], 0)

    def test_automatic_timezone_preserves_daylight_saving_and_durable_identity(self):
        self.data['timezone'] = None
        self.data['trusted_start'] = '2026-03-07T10:00:00+00:00'
        self.write()
        args = dict(root=self.root, config_dir=self.cfg.parent, include_actions=True,
                    ha_timezone='America/New_York')
        first = run('p1', now=datetime.fromisoformat('2026-03-07T13:00:00+00:00'), **args)
        self.assertEqual(first['view']['periods']['morning']['due'], '2026-03-07T12:00:00+00:00')
        second = run('p1', now=datetime.fromisoformat('2026-03-08T12:00:00+00:00'), **args)
        self.assertEqual(second['view']['periods']['morning']['due'], '2026-03-08T11:00:00+00:00')
        store = ProfileStore(self.root, 'p1')
        snapshot = store.read()
        identity = json.loads(snapshot['projection']['schedule_identity'])
        self.assertEqual(identity['timezone'], 'America/New_York')
        for migration in (False, True):
            with self.assertRaises(ValueError):
                run('p1', now=datetime.fromisoformat('2026-03-08T12:01:00+00:00'),
                    migrate_schedule=migration, **dict(args, ha_timezone='America/Chicago'))
        self.assertEqual(store.read(), snapshot)

    def test_legacy_explicit_timezone_mismatch_rejected(self):
        with self.assertRaises(ValueError):
            configuration(self.cfg, ha_timezone='America/New_York')
        self.assertEqual(configuration(self.cfg, ha_timezone='UTC')[1].key, 'UTC')

    def test_automatic_timezone_uses_local_calendar_day(self):
        self.data['timezone'] = None
        self.data['trusted_start'] = '2026-01-01T00:00:00+00:00'
        self.write()
        result = run('p1', root=self.root, config_dir=self.cfg.parent,
                     now=datetime.fromisoformat('2026-01-02T02:00:00+00:00'),
                     ha_timezone='America/New_York')
        self.assertEqual(result['local_date'], '2026-01-01')
