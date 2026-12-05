# SPDX-License-Identifier: GPL-3.0-or-later
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'home-assistant'))
from history_archive import recent, update


class HistoryPreviewTests(unittest.TestCase):
    def test_limit_filter_order_and_retention(self):
        now = datetime(2026, 1, 1, tzinfo=timezone.utc)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'history.jsonl'
            def record(i, profile, age, action='taken'):
                stamp = (now - timedelta(days=age)).isoformat()
                return dict(schema_version=1, event_id=str(i), profile=profile,
                            period='morning', action=action, recorded_at=stamp,
                            scheduled_at=stamp, source='phone', actor='private')
            rows = [record(i, 'p1', i) for i in range(15)]
            rows += [record(20, 'p2', 0), record(21, 'p1', 91),
                     record(22, 'p1', -1), record(23, 'p1', 0, 'due')]
            update(path, rows, now=now, days=120)
            original = path.read_bytes()
            result = recent(path, 'p1', now)
            self.assertTrue(result['available'])
            self.assertEqual(result['count'], 15)
            self.assertEqual(len(result['rows']), 10)
            self.assertEqual([r['recorded_at'] for r in result['rows']],
                             [r['recorded_at'] for r in rows[:10]])
            self.assertTrue(all('actor' not in r and 'profile' not in r for r in result['rows']))
            self.assertEqual(recent(path, 'p2', now)['count'], 1)
            self.assertEqual(recent(path, 'p3', now)['rows'], [])
            self.assertEqual(path.read_bytes(), original)
            with self.assertRaises(ValueError):
                recent(path, 'p1', now, limit=11)

    def test_missing_archive_not_reported_as_empty(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(FileNotFoundError):
                recent(Path(tmp) / 'history.jsonl', 'p1', datetime.now(timezone.utc))
