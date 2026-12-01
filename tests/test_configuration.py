# SPDX-License-Identifier: GPL-3.0-or-later
import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'home-assistant'))
from sensor_package import package


class PackageTests(unittest.TestCase):
    def test_one_sensor_per_profile(self):
        ids = set()
        for i in range(1, 6):
            config = package(f'p{i}')
            self.assertEqual(set(config), {'template'})
            sensors = config['template'][0]['sensor']
            self.assertEqual(len(sensors), 1)
            ids.add(sensors[0]['unique_id'])
        self.assertEqual(len(ids), 5)

    def test_startup_and_failure_invalidation(self):
        config = package('p1')['template'][0]
        self.assertTrue(any(t['trigger'] == 'homeassistant' and t['event'] == 'start' for t in config['triggers']))
        self.assertTrue(any(t.get('event_type') == 'family_medication_profile_invalidated' for t in config['triggers']))
        self.assertTrue(all(t.get('event_data', {}).get('profile') == 'p1' for t in config['triggers'] if t['trigger'] == 'event'))

    def test_invalid_ids(self):
        for invalid in ('', '../p', 'P1', 'a-b', 'a'*25):
            with self.assertRaises(ValueError):
                package(invalid)
