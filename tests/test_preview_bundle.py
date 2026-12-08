# SPDX-License-Identifier: GPL-3.0-or-later
import json
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'home-assistant'))
from build_preview_bundle import build, MODULES, BLUEPRINT
from reconcile_bridge import configuration


class PreviewBundleTests(unittest.TestCase):
    def test_five_profile_bundle(self):
        now = datetime(2026, 1, 1, 12, tzinfo=timezone.utc)
        profiles = ['p1', 'p2', 'p3', 'p4', 'p5']
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp) / 'preview'
            build(out, profiles, 'America/New_York', now.isoformat(), now=now)
            config = out / 'config'
            package = json.loads((config / 'packages/family_medication_preview.yaml').read_text())
            self.assertEqual(set(package), {'shell_command', 'script', 'template', 'family_medication_notify'})
            self.assertEqual(package['family_medication_notify'], {})
            for filename in ('__init__.py', 'manifest.json', 'services.yaml'):
                self.assertTrue((config / 'custom_components' / 'family_medication_notify' / filename).is_file())
            self.assertEqual(len(package['template']), 5)
            self.assertEqual(set(package['shell_command']), {'family_medication_native_preview', 'family_medication_security_audit'})
            self.assertNotIn('automation', package)
            self.assertEqual({s['sensor'][0]['unique_id'] for s in package['template']},
                             {f'family_medication_{p}_v1' for p in profiles})
            tools = config / 'medication_tools'
            for profile in profiles:
                self.assertTrue(json.loads((tools / (profile + '.local.json')).read_text())['synthetic_only'])
                self.assertEqual(configuration(tools / (profile + '.local.json'))[2], now)
            self.assertTrue(all((tools / name).is_file() for name in MODULES))
            self.assertTrue((config / BLUEPRINT).is_file())
            self.assertFalse((config / 'configuration.yaml').exists())
            self.assertFalse((config / 'medication_history').exists())
            dashboard = json.loads((out / 'dashboard.yaml').read_text())
            self.assertEqual([v['path'] for v in dashboard['views']], ['family-status', 'history', 'other-dates'])
            self.assertEqual(json.loads((out / 'manifest.json').read_text())['profiles'], profiles)

    def test_refuses_existing_output(self):
        now = datetime(2026, 1, 1, 12, tzinfo=timezone.utc)
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp) / 'existing'
            out.mkdir()
            marker = out / 'keep.txt'
            marker.write_text('untouched')
            with self.assertRaises(FileExistsError):
                build(out, ['p1'], 'UTC', now.isoformat(), now=now)
            self.assertEqual(marker.read_text(), 'untouched')

    def test_invalid_inputs_do_not_create_bundle(self):
        now = datetime(2026, 1, 1, 12, tzinfo=timezone.utc)
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp) / 'preview'
            for profiles, start in [([], now.isoformat()), (['p1', 'p1'], now.isoformat()),
                                    (['../p'], now.isoformat()), (['p1'], '2026-01-01T12:00:00'),
                                    (['p1'], '2025-12-01T12:00:00+00:00'),
                                    (['p1'], '2026-01-02T12:00:00+00:00')]:
                with self.subTest(profiles=profiles, start=start), self.assertRaises(ValueError):
                    build(out, profiles, 'UTC', start, now=now)
                self.assertFalse(out.exists())


    def test_automatic_timezone_bundle_needs_no_timezone_database(self):
        from unittest.mock import patch
        now = datetime(2026, 1, 1, 12, tzinfo=timezone.utc)
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp) / 'preview'
            with patch('zoneinfo.ZoneInfo', side_effect=AssertionError('Staging must not resolve timezones')):
                build(out, ['p1'], trusted_start=now.isoformat(), now=now)
            config = json.loads((out / 'config/medication_tools/p1.local.json').read_text())
            self.assertIsNone(config['timezone'])
            self.assertIsNone(json.loads((out / 'manifest.json').read_text())['timezone'])
            with self.assertRaises(ValueError):
                configuration(out / 'config/medication_tools/p1.local.json')
            self.assertEqual(configuration(out / 'config/medication_tools/p1.local.json',
                                           ha_timezone='America/New_York')[1].key,
                             'America/New_York')
