# SPDX-License-Identifier: GPL-3.0-or-later
import json
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from threading import Barrier
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'home-assistant'))
from reconcile_bridge import run
from profile_store import ProfileStore
from command_policy import action_id


class SoftwareRegressionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.config = Path(tmp.name)
        self.root = self.config / 'state'
        self.now = datetime.now(timezone.utc).replace(hour=7, minute=30, second=0, microsecond=0)

    def configure(self, profile, periods=None, start=None):
        data = dict(schema_version=1, synthetic_only=True, timezone='UTC',
                    periods=periods or {'morning': ['07:00', '07:00'], 'afternoon': ['08:00', '08:00']},
                    trusted_start=(start or self.now.replace(hour=6, minute=0)).isoformat(),
                    early_minutes=60)
        (self.config / (profile + '.local.json')).write_text(json.dumps(data))

    def invoke(self, profile='p1', now=None, **kwargs):
        return run(profile, root=self.root, config_dir=self.config, now=now or self.now,
                   include_actions=True, member_ids=[str(profile[-1])*32], **kwargs)

    def test_five_profiles_concurrent_acknowledgments(self):
        profiles = ['p1', 'p2', 'p3', 'p4', 'p5']
        commands = {}
        for profile in profiles:
            self.configure(profile)
            commands[profile] = self.invoke(profile)['reminder']['action']
        barrier = Barrier(len(profiles))
        def confirm(profile):
            barrier.wait(timeout=10)
            return self.invoke(profile, request=commands[profile], user=profile[-1]*32)
        with ThreadPoolExecutor(max_workers=5) as executor:
            results = list(executor.map(confirm, profiles))
        self.assertTrue(all(result['accepted'] for result in results))
        records = [json.loads(line) for line in ProfileStore(self.root, 'p1').archive.read_text().splitlines()]
        taken = [r for r in records if r['action'] == 'taken']
        self.assertEqual({r['profile'] for r in taken}, set(profiles))
        self.assertEqual(len(taken), 5)
        for profile, result in zip(profiles, results):
            self.assertEqual(result['view']['profile'], profile)
            self.assertEqual(len(result['history']['rows']), 1)
            self.assertEqual(result['history']['rows'][0]['action'], 'taken')

    def test_simultaneous_same_occurrence_replay(self):
        self.configure('p1')
        command = self.invoke()['reminder']['action']
        barrier = Barrier(2)
        def confirm(_):
            barrier.wait(timeout=10)
            return self.invoke(request=command, user='1'*32)['accepted']
        with ThreadPoolExecutor(max_workers=2) as executor:
            results = list(executor.map(confirm, range(2)))
        self.assertEqual(sorted(results), [False, True])
        self.assertEqual(sum(r['action']=='taken' for r in self.invoke()['history']['rows']), 1)

    def test_explicit_overlap_and_wrong_profile(self):
        self.configure('p1')
        self.configure('p2')
        first = self.invoke()
        choices = first['dashboard_actions']
        self.assertEqual(set(choices), {'morning', 'afternoon'})
        self.invoke('p2')
        choice = choices['afternoon'][0]
        occurrence = json.dumps(['p1', choice['period'], choice['due']], separators=(',', ':'))
        command = action_id('acknowledge', occurrence, choice['generation'])
        with self.assertRaises(ValueError):
            self.invoke('p2', request=command, user='2'*32)
        accepted = self.invoke(dashboard_selection=choice, user='1'*32)
        self.assertTrue(accepted['accepted'])
        self.assertEqual(accepted['view']['periods']['morning']['status'], 'due')
        self.assertEqual(accepted['view']['periods']['afternoon']['status'], 'taken')
        self.assertEqual(self.invoke('p2')['view']['periods']['afternoon']['status'], 'scheduled')

    def test_next_day_early_selection_after_prior_acknowledgment(self):
        self.configure('p1', periods={'morning': ['07:00', '07:00']})
        first = self.invoke()
        self.invoke(request=first['reminder']['action'], user='1'*32)
        tomorrow = self.now+timedelta(days=1, hours=-1)
        early = self.invoke(now=tomorrow)
        self.assertEqual(early['view']['periods']['morning'],
                         dict(status='scheduled', due=tomorrow.replace(hour=7, minute=0).isoformat()))
        self.assertEqual(early['view']['previous_active'], [])
        choice = early['dashboard_actions']['morning'][0]
        self.assertEqual(choice['due'], tomorrow.replace(hour=7, minute=0).isoformat())
        self.assertEqual(choice['action'], 'acknowledge')
        accepted = self.invoke(now=tomorrow, dashboard_selection=choice, user='1'*32)
        self.assertTrue(accepted['accepted'])
        self.assertEqual(accepted['view']['periods']['morning']['status'], 'taken')
        self.assertEqual(accepted['view']['periods']['morning']['due'], choice['due'])
        self.assertEqual(accepted['dashboard_actions']['morning'][0]['action'], 'undo')
        self.assertEqual(accepted['dashboard_actions']['morning'][0]['due'], choice['due'])

    def test_acknowledgment_interrupted_after_archive_append(self):
        self.configure('p1')
        command = self.invoke()['reminder']['action']
        with patch('profile_store.ProfileStore._persist', side_effect=OSError('synthetic snapshot failure')):
            with self.assertRaises(OSError):
                self.invoke(request=command, user='1'*32)
        store = ProfileStore(self.root, 'p1')
        self.assertTrue(store.journal.path.exists())
        recovered = self.invoke()
        self.assertEqual(recovered['view']['periods']['morning']['status'], 'taken')
        self.assertFalse(store.journal.path.exists())
        self.assertFalse(self.invoke(request=command, user='1'*32)['accepted'])
        self.assertEqual(sum(r['action']=='taken' for r in recovered['history']['rows']), 1)

    def test_all_native_notification_actions_continue_on_error(self):
        blueprint = Path(__file__).resolve().parents[1] / 'home-assistant/blueprints/automation/ha_family_medication/medication_reminder.yaml'
        lines = blueprint.read_text().splitlines()
        actions = [i for i, line in enumerate(lines) if '- action: "{{ notification_action }}"' in line or '- action: "{{ repeat.item }}"' in line]
        self.assertTrue(actions)
        for i in actions:
            self.assertEqual(lines[i+1].strip(), 'continue_on_error: true')

    def test_midnight_separates_old_active_from_today_and_exposes_both(self):
        self.configure('p1', periods={'morning': ['07:00', '07:00']})
        first = self.invoke()
        next_day = self.now + timedelta(days=1, hours=-1)
        result = self.invoke(now=next_day)
        old_due = first['view']['periods']['morning']['due']
        new_due = next_day.replace(hour=7, minute=0).isoformat()
        self.assertEqual(result['view']['periods']['morning'], dict(status='scheduled', due=new_due))
        self.assertEqual(result['view']['previous_active'], [dict(period='morning', status='due', due=old_due)])
        self.assertEqual(result['view']['state'], 'due')
        choices = result['dashboard_actions']['morning']
        self.assertEqual([c['due'] for c in choices], [old_due, new_due])
        accepted = self.invoke(now=next_day, dashboard_selection=choices[1], user='1'*32)
        self.assertTrue(accepted['accepted'])
        self.assertEqual(accepted['view']['periods']['morning']['status'], 'taken')
        self.assertEqual(accepted['view']['previous_active'][0]['due'], old_due)
        self.assertEqual(accepted['view']['previous_active'][0]['status'], 'due')
        self.assertEqual([c['action'] for c in accepted['dashboard_actions']['morning']], ['acknowledge', 'undo'])
        later = self.invoke(now=next_day.replace(hour=7, minute=0))
        self.assertEqual(later['view']['previous_active'], [])
        self.assertEqual(later['view']['periods']['morning']['status'], 'taken')
        self.assertTrue(any(r['action'] == 'missed' and r['scheduled_at'] == old_due for r in later['history']['rows']))
