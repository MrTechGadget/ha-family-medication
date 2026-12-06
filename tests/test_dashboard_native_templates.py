# SPDX-License-Identifier: GPL-3.0-or-later
"""Render the generated script with Jinja; HA-specific execution remains a live test."""
from datetime import datetime, timedelta, timezone
from pathlib import Path
import re
import sys
import unittest
from zoneinfo import ZoneInfo
try:
    from jinja2 import StrictUndefined
    from jinja2.nativetypes import NativeEnvironment
except ImportError:
    NativeEnvironment = None
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'home-assistant'))
from reconcile_package import native_shell_package
from dashboard_preview import dashboard


@unittest.skipUnless(NativeEnvironment is not None, 'Jinja installed in repository validation job')
class DashboardTemplateTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 1, 2, 5, 30, tzinfo=timezone.utc).astimezone(ZoneInfo('America/New_York'))
        self.earlier = dict(period='morning', action='acknowledge', due='2026-01-01T12:00:00+00:00', generation=1)
        self.today = dict(period='morning', action='acknowledge', due='2026-01-02T05:45:00+00:00', generation=0)
        self.tomorrow = dict(period='morning', action='undo', due='2026-01-03T05:15:00+00:00', generation=1)
        self.attrs = dict(healthy=True, local_date='2026-01-02',
                          expires_at=(self.now + timedelta(seconds=90)).isoformat(),
                          dashboard_actions={'morning': [self.earlier, self.today, self.tomorrow]})
        self.env = NativeEnvironment(undefined=StrictUndefined)
        self.env.tests['match'] = lambda value, pattern: re.match(pattern, value) is not None
        self.env.globals.update(now=lambda: self.now, timedelta=timedelta,
                                states=lambda sensor: 'due', state_attr=lambda sensor, key: self.attrs.get(key),
                                as_timestamp=self.timestamp)
        self.env.filters['timestamp_custom'] = lambda stamp, fmt, local: datetime.fromtimestamp(
            stamp, self.now.tzinfo if local else timezone.utc).strftime(fmt)
        self.script = native_shell_package()['script']['family_medication_dashboard_command']

    @staticmethod
    def timestamp(value, default=None):
        try:
            return (value if isinstance(value, datetime) else datetime.fromisoformat(value)).timestamp()
        except (TypeError, ValueError):
            return default

    def select(self, day='today', operation='acknowledge', profile='p1', period='morning'):
        # Interpret only the small generated sequence, not HA runtime behavior.
        context = dict(profile=profile, period=period, operation=operation, day=day)
        for step in self.script['sequence']:
            if 'if' in step:
                if any(self.env.from_string(expr).render(**context) for expr in step['if']):
                    return None
            elif 'variables' in step:
                for key, expr in step['variables'].items():
                    context[key] = self.env.from_string(expr).render(**context)
            elif 'event' in step:
                return {key: self.env.from_string(expr).render(**context)
                        for key, expr in step['event_data'].items()}
        self.fail('No event or rejection')

    def test_explicit_local_day_and_operation(self):
        self.assertEqual(self.select()['selection'], self.today)
        self.assertEqual(self.select(day='earlier')['selection'], self.earlier)
        self.assertEqual(self.select(day='tomorrow', operation='undo')['selection'], self.tomorrow)
        self.assertIsNone(self.select(day='tomorrow'))
        self.assertIsNone(self.select(operation='undo'))
        self.assertIsNone(self.select(period='evening'))

    def test_reject_stale_or_unhealthy_sensor(self):
        self.attrs['local_date'] = '2026-01-01'
        self.assertIsNone(self.select())
        self.attrs['local_date'] = '2026-01-02'
        self.attrs['healthy'] = False
        self.assertIsNone(self.select())
        self.attrs['healthy'] = True
        self.attrs['expires_at'] = self.now.isoformat()
        self.assertIsNone(self.select())

    def test_reject_ambiguous_missing_or_invalid_inputs(self):
        self.attrs['dashboard_actions']['morning'].append(dict(self.today, generation=2))
        self.assertIsNone(self.select())
        self.attrs['dashboard_actions'] = None
        self.assertIsNone(self.select())
        self.assertIsNone(self.select(profile='../p'))
        self.assertIsNone(self.select(day='any'))

    def test_profile_selector_survives_package_merge(self):
        # HA packages discard empty mappings; keep a concrete selector option.
        self.assertEqual(self.script['fields']['profile']['selector'],
                         {'text': {'multiline': False}})

    def test_status_and_history_rows_are_contiguous_markdown_tables(self):
        self.attrs.update(morning={'status': 'due', 'due': self.today['due']},
                          afternoon={}, evening={}, previous_active=[],
                          history={'available': True, 'count': 2, 'rows': [
                              {'period': 'morning', 'action': 'taken',
                               'scheduled_at': self.today['due'], 'recorded_at': self.today['due'],
                               'source': 'dashboard'},
                              {'period': 'evening', 'action': 'undo',
                               'scheduled_at': self.earlier['due'], 'recorded_at': self.earlier['due'],
                               'source': 'dashboard'}]})
        views = dashboard(['p1'])['views']
        status = views[0]['cards'][1]['cards'][0]['content']
        history = views[1]['cards'][0]['content']
        for template, expected_rows in [(status, 3), (history, 2)]:
            with self.subTest(rows=expected_rows):
                rendered = self.env.from_string(template).render()
                lines = rendered.splitlines()
                header = next(i for i, line in enumerate(lines) if line.startswith('| Period'))
                self.assertTrue(lines[header + 1].startswith('| ---'))
                rows = lines[header + 2:header + 2 + expected_rows]
                self.assertEqual(len(rows), expected_rows)
                self.assertTrue(all(row.startswith('| ') and row.endswith(' |') for row in rows))
        self.assertIn('| Morning | Due |', self.env.from_string(status).render())
        self.assertIn('| Morning | Acknowledged |', self.env.from_string(history).render())
