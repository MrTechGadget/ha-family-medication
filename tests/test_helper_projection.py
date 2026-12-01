# SPDX-License-Identifier: GPL-3.0-or-later
import copy
import json
import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'home-assistant'))
from helper_projection import plan, apply, EMPTY_TIME
from helper_package import package


class ProjectionTests(unittest.TestCase):
    def setUp(self):
        self.due = '2026-11-30T13:00:00+00:00'
        self.slot = dict(status='taken', occurrence=json.dumps(['p1', 'morning', self.due], separators=(',', ':')),
                         due=self.due, resume=None, acknowledged=self.due,
                         destination='', actor='p1', source='phone',
                         escalation_issued=False, skip_notice_issued=False, resolution_notice_issued=False)
        self.snapshot = dict(version=1, profile='p1', revision=1,
                             projection=dict(checkpoint=self.due, slots={'morning': self.slot}))

    def test_complete_schema(self):
        self.assertEqual(set(plan(self.snapshot)), {d+'.'+n for d, entries in package('p1').items() for n in entries})
        self.assertEqual(plan(self.snapshot)['input_select.med_p1_morning_status'], 'taken')

    def test_initial_resets_all_slots(self):
        p = plan(dict(version=1, profile='p1', revision=0, projection={}))
        self.assertEqual(p['input_select.med_p1_morning_status'], 'uninitialized')
        self.assertEqual(p['input_text.med_p1_recovery_checkpoint'], '')
        self.assertEqual(p['input_datetime.med_p1_morning_due'], EMPTY_TIME)

    def test_cross_profile_identity_rejected(self):
        self.snapshot['profile'] = 'p2'
        with self.assertRaises(ValueError):
            plan(self.snapshot)

    def test_invalid_state_rejected(self):
        for field, value in [('resume', self.due), ('acknowledged', None), ('escalation_issued', 'false'), ('actor', '')]:
            s = copy.deepcopy(self.snapshot)
            s['projection']['slots']['morning'][field] = value
            with self.assertRaises(ValueError):
                plan(s)

    def test_checkpoint_last_and_idempotent(self):
        state, order = {}, []
        def write(k, v):
            state[k] = v
            order.append(k)
        for _ in range(2):
            self.assertEqual(apply(self.snapshot, write, state.get, lambda: 1), 1)
            self.assertEqual(order[-1], 'input_text.med_p1_recovery_checkpoint')
            self.assertEqual(state, plan(self.snapshot))

    def test_readback_failure_blocks_checkpoint(self):
        state = {}
        with self.assertRaises(RuntimeError):
            apply(self.snapshot, lambda k, v: state.update({k: v}), lambda k: None, lambda: 1)
        self.assertNotIn('input_text.med_p1_recovery_checkpoint', state)

    def test_stale_revision_blocks_writes(self):
        state = {}
        with self.assertRaises(RuntimeError):
            apply(self.snapshot, state.__setitem__, state.get, lambda: 2)
        self.assertEqual(state, {})

    def test_revision_changes_before_checkpoint(self):
        state = {}
        revisions = iter([1, 2])
        with self.assertRaises(RuntimeError):
            apply(self.snapshot, state.__setitem__, state.get, lambda: next(revisions))
        self.assertNotIn('input_text.med_p1_recovery_checkpoint', state)
