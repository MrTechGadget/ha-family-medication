# SPDX-License-Identifier: GPL-3.0-or-later
import base64, json, sys, tempfile, unittest
from datetime import date, datetime, time, timezone
from pathlib import Path
from zoneinfo import ZoneInfo
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'home-assistant'))
from archive_bridge import run
from schedule_reference import due_at, schedule

class PreviewTests(unittest.TestCase):
    def test_archive_replay(self):
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder)/'events.jsonl'
            now = datetime.now(timezone.utc).isoformat()
            r = dict(schema_version=1,event_id='e1',occurrence_id='o1',profile='p1',period='morning',recorded_at=now,scheduled_at=now,action='taken')
            encoded = base64.b64encode(json.dumps(r).encode()).decode()
            self.assertEqual(run(p, encoded), 1)
            self.assertEqual(run(p, encoded), 1)
            self.assertEqual(run(p), 1)
            with self.assertRaises(ValueError): run(p, '!!!')
            self.assertEqual(json.loads(p.read_text()), r)
    def test_dst(self):
        z=ZoneInfo('America/New_York')
        self.assertEqual(due_at(date(2026,3,8),time(2,30),z).hour,3)
        self.assertEqual(due_at(date(2026,11,1),time(1,30),z).fold,0)
    def test_weekend_and_overlap(self):
        z=ZoneInfo('America/New_York')
        periods={'morning':(time(7),time(9))}
        self.assertEqual(schedule(date(2026,11,29),periods,z)[0][1].hour,9)
        with self.assertRaises(ValueError): schedule(date(2026,11,29),dict(periods,evening=(time(7),time(9))),z)
