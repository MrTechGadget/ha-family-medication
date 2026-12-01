# SPDX-License-Identifier: GPL-3.0-or-later
import copy
import json
import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'home-assistant'))
from sensor_projection import public_view, publish


class SensorTests(unittest.TestCase):
    def setUp(self):
        self.due = '2026-11-30T13:00:00+00:00'
        self.slot = dict(status='taken', occurrence=json.dumps(['p1', 'morning', self.due], separators=(',', ':')),
                         due=self.due, resume=None, acknowledged=self.due,
                         destination='', actor='private_actor', source='phone',
                         escalation_issued=False, skip_notice_issued=False, resolution_notice_issued=False)
        self.snapshot = dict(version=1, profile='p1', revision=1,
                             projection=dict(checkpoint=self.due, slots={'morning': self.slot}))

    def test_public_fields(self):
        view = public_view(self.snapshot)
        self.assertEqual(view['periods']['morning'], dict(status='taken', due=self.due, acknowledged=self.due))
        self.assertEqual(view['periods']['afternoon'], {'status': 'uninitialized'})
        self.assertEqual(view['revision'], 1)

    def test_private_fields_not_exposed(self):
        data = json.dumps(public_view(self.snapshot))
        for key in ('private_actor', 'source', 'occurrence', 'destination', 'checkpoint', 'escalation_issued'):
            self.assertNotIn(key, data)

    def test_initial_unhealthy(self):
        view = public_view(dict(version=1, profile='p1', revision=0, projection={}))
        self.assertFalse(view['healthy'])
        self.assertEqual(view['state'], 'uninitialized')

    def test_wrong_profile(self):
        self.snapshot['profile'] = 'p2'
        with self.assertRaises(ValueError):
            public_view(self.snapshot)

    def test_invalid_slot(self):
        for field, value in [('resume', self.due), ('acknowledged', None), ('actor', ''), ('escalation_issued', 'false')]:
            snapshot = copy.deepcopy(self.snapshot)
            snapshot['projection']['slots']['morning'][field] = value
            with self.assertRaises(ValueError):
                public_view(snapshot)

    def test_aggregate_due(self):
        self.slot.update(status='due', acknowledged=None)
        self.assertEqual(public_view(self.snapshot)['state'], 'due')

    def test_publish_once(self):
        emitted = []
        self.assertEqual(publish(self.snapshot, emitted.append, lambda: 1), emitted[0])
        self.assertEqual(len(emitted), 1)

    def test_stale_rejected(self):
        emitted = []
        with self.assertRaises(RuntimeError):
            publish(self.snapshot, emitted.append, lambda: 2)
        self.assertEqual(emitted, [])
