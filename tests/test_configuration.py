# SPDX-License-Identifier: GPL-3.0-or-later
import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'home-assistant'))
from sensor_package import package
from freshness import (HEARTBEAT_SECONDS, LEASE_SECONDS, EXPIRY_POLL_SECONDS,
                       STATION_API_REBOOT_TIMEOUT_SECONDS)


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

    def test_expiry_trigger_and_lease_fields(self):
        config = package('p1')['template'][0]
        self.assertIn(dict(trigger='time_pattern', seconds=f'/{EXPIRY_POLL_SECONDS}', id='tick'), config['triggers'])
        attrs = config['sensor'][0]['attributes']
        self.assertIn('published_at', attrs)
        self.assertIn('expires_at', attrs)
        self.assertIn('current < expires', attrs['healthy'])
        self.assertIn('issued <= current', attrs['healthy'])

    def test_expiry_cannot_renew_timestamp(self):
        sensor = package('p1')['template'][0]['sensor'][0]
        self.assertIn('else this.attributes.expires_at', sensor['attributes']['expires_at'])
        self.assertIn('else none', sensor['attributes']['expires_at'])
        self.assertIn("else 'unavailable'", sensor['state'])
        self.assertIn("trigger.id in ['view', 'tick']", sensor['state'])

    def test_approved_timing_defaults(self):
        self.assertEqual((HEARTBEAT_SECONDS, LEASE_SECONDS, EXPIRY_POLL_SECONDS,
                          STATION_API_REBOOT_TIMEOUT_SECONDS), (30, 90, 30, 30))
        self.assertEqual(60 % EXPIRY_POLL_SECONDS, 0)
        self.assertGreaterEqual(LEASE_SECONDS, 3 * HEARTBEAT_SECONDS)

    def test_native_mobile_notification_selectors(self):
        root = Path(__file__).resolve().parents[1] / 'home-assistant'
        blueprint = (root / 'blueprints' / 'automation' / 'ha_family_medication' /
                     'medication_reminder.yaml').read_text()
        for key, multiple in (('notify_device', 'false'), ('parent_notify_devices', 'true'),
                              ('security_notify_devices', 'true')):
            # Match the complete indented selector rather than a service-name text field.
            self.assertIn(f'              integration: mobile_app\n              multiple: {multiple}',
                          blueprint.split(f'        {key}:', 1)[1].split('          selector:', 1)[1])
            self.assertIn(f'!input {key}', blueprint)
        self.assertNotIn('!input notify_action', blueprint)
        self.assertNotIn('!input parent_notify_actions', blueprint)
        self.assertNotIn('!input security_notify_actions', blueprint)
        self.assertIn('security_targets if security_targets | length else parent_targets', blueprint)
        self.assertIn('action: family_medication_notify.send', blueprint)
        self.assertNotIn('action: "{{ notification_action }}"', blueprint)
        self.assertNotIn('action: "{{ repeat.item }}"', blueprint)

    def test_native_critical_alert_contract(self):
        blueprint = (Path(__file__).resolve().parents[1] / 'home-assistant' / 'blueprints' /
                     'automation' / 'ha_family_medication' / 'medication_reminder.yaml').read_text()
        self.assertIn('critical: !input critical_alerts', blueprint)
        self.assertIn("'interruption-level': 'critical' if critical else 'active'", blueprint)
        for tag in ("response.escalation.occurrence", "response.skipped.occurrence", "response.reminder.action"):
            lines = blueprint.splitlines()
            matches = [i for i, line in enumerate(lines) if 'tag:' in line and tag in line]
            self.assertTrue(matches)
            for i in matches:
                self.assertEqual(lines[i+1].strip(), 'push: "{{ reminder_push }}"')
        for tag in ("response.resolution.occurrence", "response.correction.action"):
            for i, line in enumerate(lines):
                if 'tag:' in line and tag in line:
                    self.assertNotIn('reminder_push', lines[i+1] if i+1 < len(lines) else '')

    def test_optional_names_are_local_to_personal_notification_template(self):
        blueprint = (Path(__file__).resolve().parents[1] / 'home-assistant' / 'blueprints' /
                     'automation' / 'ha_family_medication' / 'medication_reminder.yaml').read_text()
        setting = blueprint.split('        show_medication_names:', 1)[1].split('        notify_parents_on_skip:', 1)[0]
        self.assertIn('default: false', setting)
        for period in ('morning', 'afternoon', 'evening'):
            self.assertIn(f'{period}_names: !input {period}_medication_names', blueprint)
        self.assertIn("if show_names and response.reminder is mapping else ''", blueprint)
        self.assertIn("labels.get(response.reminder.period, '')", blueprint)
        self.assertEqual(blueprint.count('message: "{{ personal_reminder_message }}"'), 1)
        self.assertEqual(blueprint.count('message: "Test acknowledgment undone. {{ personal_reminder_message }}"'), 1)
        payload = next(line for line in blueprint.splitlines() if 'payload:' in line)
        self.assertNotIn('names', payload)
        event = blueprint.split('event: family_medication_profile_view', 1)[1].split('      - if:', 1)[0]
        self.assertNotIn('names', event)

    def test_native_family_dashboard(self):
        from dashboard_preview import dashboard
        config = dashboard(['p1', 'p2', 'p3', 'p4', 'p5'])
        cards = config['views'][0]['cards']
        self.assertEqual(len(cards), 6)
        for i, stack in enumerate(cards[1:], 1):
            self.assertEqual(stack['type'], 'vertical-stack')
            card, acknowledge, undo = stack['cards']
            self.assertEqual(card['entity_id'], [f'sensor.medication_p{i}'])
            self.assertIn('Unavailable — status not verified', card['content'])
            self.assertIn('expiry <= as_timestamp(now())', card['content'])
            self.assertIn("'taken': 'Acknowledged'", card['content'])
            self.assertNotIn('to_json', card['content'])
            self.assertIn("state_attr(e, 'local_date') != now().date().isoformat()", card['content'])
            self.assertIn('Earlier unresolved occurrence', card['content'])
            self.assertIn('for choice in options', card['content'])
            for row, operation in [(acknowledge, 'acknowledge'), (undo, 'undo')]:
                for button, period in zip(row['cards'], ('morning', 'afternoon', 'evening')):
                    action = button['tap_action']
                    self.assertEqual(action['perform_action'], 'script.family_medication_dashboard_command')
                    self.assertEqual(action['data'], dict(profile=f'p{i}', period=period, operation=operation, day='today'))
                    self.assertNotIn('confirmation', action)

    def test_dashboard_invalid_profiles(self):
        from dashboard_preview import dashboard
        for profiles in ([], ['p1', 'p1'], ['../p'], ['P1']):
            with self.subTest(profiles=profiles), self.assertRaises(ValueError):
                dashboard(profiles)

    def test_history_dashboard_uses_existing_sensor_and_lease(self):
        from dashboard_preview import dashboard
        config = dashboard(['p1', 'p2'])
        view = config['views'][1]
        self.assertEqual(view['path'], 'history')
        self.assertEqual(len(view['cards']), 2)
        for i, card in enumerate(view['cards'], 1):
            self.assertEqual(card['entity_id'], [f'sensor.medication_p{i}'])
            self.assertIn('h.rows[:10]', card['content'])
            self.assertIn('History unavailable', card['content'])
            self.assertIn('expires_at', card['content'])
            self.assertIn('\n| Period | Event | Scheduled | Recorded | Source |\n', card['content'])
        attr = package('p1')['template'][0]['sensor'][0]['attributes']['history']
        self.assertIn('if valid else {}', attr)

    def test_other_day_buttons_and_single_exact_action_script(self):
        from dashboard_preview import dashboard
        from reconcile_package import native_shell_package
        view = dashboard(['p1', 'p2'])['views'][2]
        self.assertEqual(view['path'], 'other-dates')
        for i, stack in enumerate(view['cards'][1:], 1):
            rows = [c for c in stack['cards'] if c['type'] == 'horizontal-stack']
            self.assertEqual(len(rows), 4)
            for row, (day, operation) in zip(rows, [('earlier', 'acknowledge'), ('earlier', 'undo'), ('tomorrow', 'acknowledge'), ('tomorrow', 'undo')]):
                for button, period in zip(row['cards'], ('morning', 'afternoon', 'evening')):
                    action = button['tap_action']
                    self.assertEqual(action['perform_action'], 'script.family_medication_dashboard_command')
                    self.assertEqual(action['data'], dict(profile=f'p{i}', period=period, operation=operation, day=day))
                    self.assertNotIn('confirmation', action)
        scripts = native_shell_package()['script']
        self.assertEqual(set(scripts), {'family_medication_dashboard_command'})
        script = scripts['family_medication_dashboard_command']
        self.assertEqual(set(script['fields']), {'profile', 'period', 'operation', 'day'})
        self.assertEqual(script['sequence'][-1]['event'], 'family_medication_dashboard_command')
        self.assertEqual(script['sequence'][-1]['event_data']['selection'], '{{ matches[0] }}')
        self.assertTrue(any('matches | length != 1' in str(step) for step in script['sequence']))
