# SPDX-License-Identifier: GPL-3.0-or-later
import sys
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from datetime import datetime, timedelta, timezone
import json
from custom_components.ha_family_medication.history_archive import records, update
from custom_components.ha_family_medication.state_engine import Engine

class HistoryTests(unittest.TestCase):
    def test_replay_undo_escalation_and_retention(self):
        now = datetime(2026, 11, 29, 12, tzinfo=timezone.utc)
        e = Engine()
        old = e.add('p1', 'morning', now-timedelta(days=91))
        e.acknowledge('p1', old, now-timedelta(days=91), 'p1', 'phone')
        dose = e.add('p1', 'morning', now-timedelta(hours=1))
        e.escalation('p1', now, True)
        e.acknowledge('p1', dose, now, 'parent', 'phone')
        e.undo('p1', dose, now+timedelta(minutes=1), 'parent', 'phone', 15)
        events = list(records(e))
        self.assertEqual(events, list(records(Engine.loads(e.dumps()))))
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/'events.jsonl'
            self.assertEqual(update(p, events, now), 4)
            self.assertEqual(update(p, events, now), 4)
            rows = [json.loads(x) for x in p.read_text().splitlines()]
            self.assertEqual({r['action'] for r in rows}, {'due','taken','undo','escalation_issued'})
            self.assertEqual(update(p, now=now+timedelta(days=91)), 0)
    def test_empty_maintenance_skips_unchanged_archive_but_prunes_expired(self):
        now = datetime(2026, 11, 29, 12, tzinfo=timezone.utc)
        engine = Engine()
        dose = engine.add('p1', 'morning', now)
        engine.acknowledge('p1', dose, now, 'p1', 'phone')
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'events.jsonl'
            count = update(path, records(engine), now)
            self.assertGreater(count, 0)
            original = path.read_bytes()
            with patch('custom_components.ha_family_medication.history_archive.tempfile.mkstemp') as create:
                self.assertEqual(update(path, now=now+timedelta(seconds=30)), count)
                create.assert_not_called()
            self.assertEqual(path.read_bytes(), original)
            self.assertEqual(update(path, now=now+timedelta(days=91)), 0)
            self.assertEqual(path.read_bytes(), b'')

    def test_invalid_archive_preserved(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/'events.jsonl'
            p.write_text('{bad\n')
            with self.assertRaises(ValueError):
                update(p)
            self.assertEqual(p.read_text(), '{bad\n')
