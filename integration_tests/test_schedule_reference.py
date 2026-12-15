# SPDX-License-Identifier: GPL-3.0-or-later
import base64, json, sys, tempfile, unittest
from datetime import date, datetime, time, timezone
from pathlib import Path
from zoneinfo import ZoneInfo
from custom_components.ha_family_medication.schedule_reference import due_at, schedule

class PreviewTests(unittest.TestCase):
    def test_dst(self):
        z=ZoneInfo('America/New_York')
        self.assertEqual(due_at(date(2026,3,8),time(2,30),z).hour,3)
        self.assertEqual(due_at(date(2026,11,1),time(1,30),z).fold,0)
    def test_weekend_and_overlap(self):
        z=ZoneInfo('America/New_York')
        periods={'morning':(time(7),time(9))}
        self.assertEqual(schedule(date(2026,11,29),periods,z)[0][1].hour,9)
        with self.assertRaises(ValueError): schedule(date(2026,11,29),dict(periods,evening=(time(7),time(9))),z)
