# SPDX-License-Identifier: GPL-3.0-or-later
import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'home-assistant'))
from helper_package import package, PERIODS


class HelperTests(unittest.TestCase):
    def test_three_slots_and_isolation(self):
        sets = []
        for i in range(1, 6):
            p = package(f'p{i}')
            names = {k for domain in p.values() for k in domain}
            self.assertEqual(len(names), 34)
            self.assertIn(f'med_p{i}_recovery_checkpoint', p['input_text'])
            for period in PERIODS:
                self.assertIn(f'med_p{i}_{period}_status', p['input_select'])
            sets.append(names)
        self.assertEqual(len(set.union(*sets)), 170)

    def test_restoration_and_limits(self):
        for domain in package('p1').values():
            for config in domain.values():
                self.assertNotIn('initial', config)
        self.assertEqual(package('p1')['input_select']['med_p1_morning_status']['options'][0], 'uninitialized')
        for config in package('p1')['input_text'].values():
            self.assertLessEqual(config['max'], 255)

    def test_invalid_ids(self):
        for invalid in ('','../p','P1','a-b','a'*25):
            with self.assertRaises(ValueError):
                package(invalid)
