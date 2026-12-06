# SPDX-License-Identifier: GPL-3.0-or-later
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'home-assistant'))
from security_audit import record_event


class SecurityAuditTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 6, 12, tzinfo=timezone.utc)
        self.event = dict(profile='ci_one', actor='a' * 32, context_id='b' * 26,
                          recorded_at=self.now.isoformat(), role='not assigned to profile')

    def test_separate_minimal_idempotent_archive(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / 'security'
            path = root / 'security.jsonl'
            self.assertEqual(record_event(self.event, root=root, now=self.now), 1)
            self.assertEqual(record_event(self.event, root=root, now=self.now), 1)
            row = json.loads(path.read_text())
            self.assertEqual(row['actor'], self.event['actor'])
            self.assertEqual(row['kind'], 'direct_service_attempt')
            self.assertEqual(row['event_id'], 'ci_one:' + self.event['context_id'])
            self.assertEqual(set(row), set(self.event) | {'kind', 'schema_version', 'event_id'})
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            self.assertFalse((root / 'history.jsonl').exists())

    def test_invalid_metadata_never_changes_existing_archive(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            record_event(self.event, root=root, now=self.now)
            path = root / 'security.jsonl'
            original = path.read_bytes()
            for change in ({'actor': 'untrusted'}, {'profile': '../other'}, {'context_id': 'bad'},
                           {'role': 'administrator'}, {'payload': 'private'},
                           {'recorded_at': '2026-12-06T12:00:00'},
                           {'recorded_at': (self.now + timedelta(seconds=1)).isoformat()},
                           {'actor': 'c' * 32}):
                with self.subTest(change=change), self.assertRaises(ValueError):
                    record_event(dict(self.event, **change), root=root, now=self.now)
                self.assertEqual(path.read_bytes(), original)

    def test_retention_and_distinct_contexts(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            old = self.now - timedelta(days=91)
            record_event(dict(self.event, recorded_at=old.isoformat()), root=root, now=old)
            current = dict(self.event, context_id='d' * 26)
            self.assertEqual(record_event(current, root=root, now=self.now), 1)
            self.assertEqual(record_event(dict(current, context_id='e' * 26), root=root, now=self.now), 2)
            rows = [json.loads(line) for line in (root / 'security.jsonl').read_text().splitlines()]
            self.assertEqual({row['context_id'] for row in rows}, {'d' * 26, 'e' * 26})


if __name__ == '__main__':
    unittest.main()
