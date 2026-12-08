# SPDX-License-Identifier: GPL-3.0-or-later
"""Run native Family Medication preview in a disposable HA container."""
import argparse
import base64
from datetime import datetime, timedelta, timezone
import json
import os
import re
import shutil
from pathlib import Path
import secrets
import subprocess
import sys
import tempfile
import time
from zoneinfo import ZoneInfo

from ha_testcontainer import HATestContainer
from ha_testcontainer.visual import inject_ha_token
from playwright.sync_api import sync_playwright
from capture_ha_docs import DocumentationScreenshots
import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'home-assistant'))
from build_preview_bundle import build, BLUEPRINT

VERSION = '2026.10.4'
PROFILES = ('ci_one', 'ci_two')
IOS_SERVICES = {'ci_one': 'mobile_app_ci_parent', 'ci_two': 'mobile_app_ci_child',
                'ci_extra': 'mobile_app_ci_caregiver_extra'}
IOS_PREFIX = 'CI payload: '


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def wait_for(label, predicate, timeout=150):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        value = predicate()
        if value:
            print('PASS:', label, flush=True)
            return value
        time.sleep(2)
    raise AssertionError('Timed out: ' + label)


def fixture(folder):
    now = datetime.now(timezone.utc)
    zone = 'America/New_York' if 2 <= now.astimezone(ZoneInfo('America/New_York')).hour < 22 else 'Pacific/Honolulu'
    local = now.astimezone(ZoneInfo(zone))
    due = (local - timedelta(minutes=2)).strftime('%H:%M')
    bundle = build(folder / 'bundle', PROFILES, None,
                   (now - timedelta(minutes=10)).isoformat(), now=now)
    config = bundle / 'config'
    # One-shot failure injection in the disposable copy only. The actual
    # Home Assistant shell_command invokes this bridge (including its real timeout).
    bridge = config / 'medication_tools' / 'reconcile_bridge.py'
    source = bridge.read_text()
    hook = """    import time as ci_time
    fault = Path('/config/medication_tools/ci_fault')
    if len(sys.argv) > 1 and sys.argv[1] == 'ci_one' and fault.is_file():
        mode = fault.read_text().strip()
        fault.unlink()
        if mode == 'nonzero':
            raise SystemExit(7)
        if mode == 'bad_json':
            print('not JSON')
            raise SystemExit(0)
        if mode == 'timeout':
            ci_time.sleep(70)
            raise SystemExit(8)
        if mode == 'delay':
            ci_time.sleep(35)
"""
    marker = '    raise SystemExit(main())'
    require(source.count(marker) == 1, 'Bridge fixture injection point changed')
    bridge.write_text(source.replace(marker, hook + marker))
    automations = []
    for profile in PROFILES:
        path = config / 'medication_tools' / (profile + '.local.json')
        data = json.loads(path.read_text())
        data['periods'] = {'morning': [due, due]}
        path.write_text(json.dumps(data), encoding='utf-8')
        automations.append({
            'id': 'live_' + profile,
            'alias': 'Live ' + profile,
            'use_blueprint': {'path': str(BLUEPRINT.relative_to('blueprints/automation')),
                              'input': {
                                  'profile_name': profile,
                                  'profile_id': profile,
                                  'profile_enabled': True,
                                  'person_entity': 'person.ci_parent' if profile == 'ci_one' else 'person.ci_child',
                                  'caregiver_people': ['person.ci_parent'] if profile == 'ci_two' else [],
                                  # Filled with real synthetic registry IDs after onboarding.
                                  'notify_device': '',
                                  'parent_notify_devices': [],
                                  'security_notify_devices': [],
                                  'escalation_enabled': profile == 'ci_two',
                                  'escalation_minutes': 4,
                                  'morning_medication_names': 'Fictional private label',
                                  'show_medication_names': False,
                                  'morning_weekday_time': due + ':00',
                                  'morning_weekend_time': due + ':00',
                                  'afternoon_enabled': False,
                                  'evening_enabled': False,
                                  'critical_alerts': False,
                                  'repeat_minutes': 1,
                              }},
        })
    # Observe the real notify service calls, not a reconstruction of the
    # coordinator output. A persistent notification stores each latest
    # recipient/category payload, including the clear command.
    automations.append({
        'id': 'ci_ios_capture', 'alias': 'CI synthetic iOS capture',
        'mode': 'queued', 'max': 100,
        'triggers': [{'trigger': 'event', 'event_type': 'call_service',
                      'event_data': {'domain': 'notify'}}],
        'conditions': [{'condition': 'template', 'value_template':
                        "{{ trigger.event.data.service in ['mobile_app_ci_parent', 'mobile_app_ci_child', 'mobile_app_ci_caregiver_extra'] }}"}],
        'actions': [
            {'variables': {'payload': "{{ dict(trigger.event.data.service_data.items() | rejectattr('0', 'eq', 'target')) }}",
                           'kind': ("{{ 'clear' if payload.message | default('') == 'clear_notification' "
                                    "else {'Synthetic medication test': 'reminder', "
                                    "'Synthetic acknowledgment recorded': 'correction', "
                                    "'Synthetic escalation test': 'escalation', "
                                    "'Synthetic resolution test': 'resolution', "
                                    "'Synthetic skip test': 'skip', 'Family Medication Security Alert': 'security'}.get(payload.title | default(''), 'other') }}")}},
            {'action': 'persistent_notification.create',
             'data': {'notification_id': "{{ 'ci_ios_' ~ trigger.event.data.service ~ '_' ~ kind }}",
                      'title': 'Synthetic iOS payload',
                      'message': IOS_PREFIX + '{{ payload | to_json }}'}},
        ],
    })
    # Persist invalidation observations, even if a queued heartbeat repairs
    # the view before the polling client can observe an unavailable sensor.
    automations.append({
        'id': 'ci_invalidation_capture', 'alias': 'CI invalidation capture',
        'triggers': [{'trigger': 'event', 'event_type': 'family_medication_profile_invalidated',
                      'event_data': {'profile': 'ci_one'}}],
        'actions': [{'action': 'persistent_notification.create', 'data': {
            'notification_id': 'ci_invalidated_ci_one', 'title': 'Synthetic invalidation',
            'message': '{{ trigger.event.time_fired.isoformat() }}'}}],
    })
    # A non-admin cannot directly POST arbitrary HA events. Use a fixture-only
    # native script so the real caller context propagates, as in the dashboard.
    (config / 'packages' / 'ci_ios_fixture.yaml').write_text(json.dumps({
        'script': {'ci_ios_action': {'alias': 'CI synthetic iOS action',
                                    'mode': 'queued',
                                    'fields': {'action_id': {'required': True,
                                                             'selector': {'text': {'multiline': False}}}},
                                    'sequence': [{'event': 'mobile_app_notification_action',
                                                  'event_data': {'action': '{{ action_id }}'}}]}}
    }), encoding='utf-8')
    # Register synthetic mobile_app devices after onboarding. Local push only,
    # with no external push URL or token, so no actual phone can be contacted.
    (config / 'configuration.yaml').write_text(
        'homeassistant:\n'
        '  name: Synthetic CI\n'
        '  latitude: 0\n  longitude: 0\n  elevation: 0\n'
        '  unit_system: metric\n  time_zone: ' + zone + '\n'
        '  packages: !include_dir_named packages\n'
        'frontend:\napi:\nconfig:\nperson:\nzone:\npersistent_notification:\n'
        'automation: !include automations.yaml\n'

        'lovelace:\n  dashboards:\n    medication-test:\n'
        '      mode: yaml\n      title: Synthetic medication\n'
        '      filename: dashboard.yaml\n      show_in_sidebar: true\n',
        encoding='utf-8')
    (config / 'automations.yaml').write_text(json.dumps(automations), encoding='utf-8')
    (config / 'dashboard.yaml').write_bytes((bundle / 'dashboard.yaml').read_bytes())
    return config


class FamilyUser:
    """A distinct, non-admin HA identity in the disposable test container."""
    # Reuse the same password-login/WebSocket implementation as the pinned
    # testcontainer dependency's non-admin fixture; never reuse the owner token.
    _password_login = HATestContainer._password_login
    _mint_long_lived_token = HATestContainer._mint_long_lived_token
    _ws_call = HATestContainer._ws_call

    def __init__(self, container, username, password):
        self.container = container
        self._username = username
        self._password = password
        self.token = self._password_login()

    def get_url(self):
        # Docker can allocate a different published port after restart.
        # Resolve it for every REST, WebSocket and password-login request.
        return self.container.get_url()

    def get_token(self):
        return self.token

    def api(self, method, path, **kwargs):
        return requests.request(method, self.get_url() + '/api/' + path.lstrip('/'),
                                headers={'Authorization': 'Bearer ' + self.token},
                                timeout=15, **kwargs)


def ws_result(client, kind, **fields):
    result = client._ws_call(dict(id=1, type=kind, **fields))
    # Never include auth response payloads (or credentials) in diagnostics.
    require(result.get('success') is True, 'HA WebSocket command failed: ' + kind)
    return result['result']


def create_family_user(ha, name):
    password = secrets.token_urlsafe(32)
    user = ws_result(ha, 'config/auth/create', name=name,
                     group_ids=['system-users'])['user']
    user_id = user['id']
    require('system-admin' not in user['group_ids'] and not user['is_owner'],
            'Family user unexpectedly has administrative privileges')
    ws_result(ha, 'config/auth_provider/homeassistant/create',
              user_id=user_id, username=name, password=password)
    ws_result(ha, 'person/create', name=name, user_id=user_id)
    client = FamilyUser(ha, name, password)
    require(ws_result(client, 'auth/current_user')['id'] == user_id,
            'Authenticated user differs from configured person')
    wait_for(name + ' has a real person mapping',
             lambda: get(ha, 'states/person.' + name).get('attributes', {}).get('user_id') == user_id)
    return client, user_id


def get(ha, path):
    response = ha.api('GET', path)
    if response.status_code in (404, 503):
        return {}
    response.raise_for_status()
    return response.json()


def service(ha, name, data):
    domain, action = name.split('.', 1)
    response = ha.api('POST', 'services/' + domain + '/' + action, json=data)
    response.raise_for_status()


def sensor(ha, profile):
    return get(ha, 'states/sensor.medication_' + profile)


def status(ha, profile, expected):
    state = sensor(ha, profile)
    attrs = state.get('attributes', {})
    if attrs.get('healthy') is True and attrs.get('morning', {}).get('status') == expected:
        return attrs
    return False


def dashboard_test(ha, artifacts, parent, screenshots=None):
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        try:
            page = browser.new_page(viewport={'width': 1280, 'height': 900})
            try:
                inject_ha_token(page, parent.get_url(), parent.get_token())
                page.goto(ha.get_url() + '/medication-test/family-status')
                card = page.locator('hui-vertical-stack-card').filter(
                    has_text='Test profile ci_one')
                card.get_by_text('Test profile ci_one', exact=True).wait_for(timeout=60000)
                card.get_by_role('row').filter(has=page.get_by_role('cell', name='Morning', exact=True)).get_by_role('cell', name='Due', exact=True).wait_for(timeout=60000)
                if screenshots:
                    screenshots.capture(page, '07-family-status-due.png',
                                        card.get_by_role('cell', name='Due', exact=True).first)
                card.get_by_text('Acknowledge morning', exact=True).click()
                wait_for('dashboard acknowledgment reaches coordinator',
                         lambda: status(ha, 'ci_one', 'taken'))
                card.get_by_role('row').filter(has=page.get_by_role('cell', name='Morning', exact=True)).get_by_role('cell', name='Acknowledged', exact=True).wait_for(timeout=60000)
                require(status(ha, 'ci_two', 'due'), 'Other profile changed on acknowledgment')
                # Keep the acknowledged state for duplicate and restart tests.
                print('PASS: native dashboard renders and acknowledges', flush=True)
                if screenshots:
                    screenshots.capture(page, '08-family-status-acknowledged.png',
                                        card.get_by_role('cell', name='Acknowledged', exact=True).first)
                    screenshots.dashboard_views(page, parent)
            except BaseException:
                page.screenshot(path=str(artifacts / 'dashboard-failure.png'))
                raise
        finally:
            browser.close()


def dashboard_command(client, profile, operation):
    return client.api('POST', 'services/script/family_medication_dashboard_command',
                      json={'profile': profile, 'period': 'morning',
                            'operation': operation, 'day': 'today'})


def exercise_family_authorization(ha, parent, child):
    # Both profiles start due; a child may not acknowledge the parent's dose.
    before = status(ha, 'ci_one', 'due')
    require(before, 'Parent must be due before negative authorization test')
    # Use the child's real HA token, never an injected/fabricated context.
    response = dashboard_command(child, 'ci_one', 'acknowledge')
    require(response.status_code < 300 or response.status_code in (400, 403, 500),
            'Unexpected unauthorized dashboard response')
    # Allow asynchronous event processing plus a full heartbeat. Require an
    # independently refreshed view and unchanged durable history, not just HTTP success.
    cutoff = (datetime.now(timezone.utc) + timedelta(seconds=30)).isoformat()
    fresh = wait_for('child cannot acknowledge parent medication',
                     lambda: a if (a := status(ha, 'ci_one', 'due')) and a['published_at'] >= cutoff else False,
                     timeout=100)
    require(fresh['history']['count'] == before['history']['count'],
            'Unauthorized action changed parent history')

    for client, label in ((child, 'child self-action'), (parent, 'parent caregiver action')):
        require(status(ha, 'ci_two', 'due'), 'Child must be due before authorization test')
        dashboard_command(client, 'ci_two', 'acknowledge').raise_for_status()
        wait_for(label + ' acknowledges child medication',
                 lambda: status(ha, 'ci_two', 'taken'))
        require(status(ha, 'ci_one', 'due'), 'Child action changed parent medication')
        dashboard_command(client, 'ci_two', 'undo').raise_for_status()
        wait_for(label + ' undoes child medication',
                 lambda: status(ha, 'ci_two', 'due'))


def captured(ha, profile, kind):
    name = 'ci_ios_' + IOS_SERVICES[profile] + '_' + kind
    for item in ws_result(ha, 'persistent_notification/get'):
        if item['notification_id'] == name:
            message = item['message']
            require(message.startswith(IOS_PREFIX), 'Malformed captured notification')
            return json.loads(message[len(IOS_PREFIX):])
    return {}


def action_ids(payload):
    actions = payload.get('data', {}).get('actions', [])
    ids = {item['action'].split(':', 2)[1]: item['action'] for item in actions}
    require(len(ids) == len(actions), 'Duplicate action types in captured payload')
    require(all(value.startswith('FM:') for value in ids.values()), 'Unexpected action identifier')
    return ids


def full_reminder(ha, profile, previous=None):
    def ready():
        payload = captured(ha, profile, 'reminder')
        ids = action_ids(payload)
        if {'acknowledge', 'skip', 'snooze15', 'snooze30', 'snooze60'} <= ids.keys():
            if ids['acknowledge'] != previous:
                return payload
        return False

    payload = wait_for(profile + ' receives complete synthetic reminder', ready, timeout=100)
    ids = action_ids(payload)
    require(payload['data']['tag'] == ids['acknowledge'], 'Reminder tag must match action')
    require(payload['data']['push']['interruption-level'] == 'active', 'Unexpected push preference')
    require('Fictional private label' not in json.dumps(payload), 'Private label exposed by default')
    return ids


def phone_action(client, action):
    service(client, 'script.ci_ios_action', {'action_id': action})


def expect_clear(ha, profile, tag):
    return wait_for(profile + ' clears the original notification tag',
                    lambda: (p if (p := captured(ha, profile, 'clear'))
                             and p.get('message') == 'clear_notification'
                             and p.get('data', {}).get('tag') == tag else False), timeout=65)


def exercise_ios(ha, parent, child):
    ids = full_reminder(ha, 'ci_two')
    phone_action(child, ids['snooze15'])
    snoozed = wait_for('synthetic iOS snooze reaches native coordinator',
                      lambda: status(ha, 'ci_two', 'snoozed'))
    require(snoozed['morning'].get('resume') or snoozed['morning'].get('resume_at'),
            'Snooze did not expose a resume deadline')
    expect_clear(ha, 'ci_two', ids['acknowledge'])

    # Parent escalation is independent of child snooze. Use the exact action
    # sent to the parent's notification target, not a fabricated ID.
    escalation = wait_for('parent receives escalation while child snoozed',
                          lambda: (p if (p := captured(ha, 'ci_one', 'escalation'))
                                   and 'parent_ack' in action_ids(p) else False), timeout=240)
    extra = wait_for('second caregiver receives identical escalation',
                     lambda: (p if (p := captured(ha, 'ci_extra', 'escalation'))
                              and p.get('data', {}).get('tag') == escalation['data']['tag'] else False), timeout=65)
    require(action_ids(extra) == action_ids(escalation), 'Caregiver action payload differs')
    require(status(ha, 'ci_two', 'snoozed'), 'Child no longer snoozed at escalation')
    parent_action = action_ids(escalation)['parent_ack']
    phone_action(parent, parent_action)
    wait_for('synthetic parent phone confirmation acknowledges child',
             lambda: status(ha, 'ci_two', 'taken'))
    wait_for('parent resolution replaces escalation tag',
             lambda: (p if (p := captured(ha, 'ci_one', 'resolution'))
                      and p.get('data', {}).get('tag') == escalation['data']['tag'] else False), timeout=65)

    # Reset to due for the child's phone acknowledgment/correction test.
    dashboard_command(parent, 'ci_two', 'undo').raise_for_status()
    wait_for('child returns to due for phone correction test',
             lambda: status(ha, 'ci_two', 'due'))
    ids = full_reminder(ha, 'ci_two', previous=ids['acknowledge'])
    phone_action(child, ids['acknowledge'])
    taken = wait_for('synthetic child phone acknowledgment',
                     lambda: status(ha, 'ci_two', 'taken'))
    require(any(row['action'] == 'taken' and row['source'] == 'phone'
                for row in taken['history']['rows']), 'Phone provenance absent from history')
    expect_clear(ha, 'ci_two', ids['acknowledge'])
    correction = wait_for('child receives synthetic undo action',
                          lambda: (p if (p := captured(ha, 'ci_two', 'correction'))
                                   and 'undo' in action_ids(p) else False), timeout=65)
    undo = action_ids(correction)['undo']
    require(correction['data']['tag'] == undo, 'Undo tag mismatch')
    phone_action(child, undo)
    wait_for('synthetic phone undo restores due',
             lambda: status(ha, 'ci_two', 'due'))
    expect_clear(ha, 'ci_two', undo)

    # Replaying the original acknowledgment after undo must not change history.
    before = status(ha, 'ci_two', 'due')
    phone_action(child, ids['acknowledge'])
    cutoff = (datetime.now(timezone.utc) + timedelta(seconds=30)).isoformat()
    after = wait_for('old phone acknowledgment rejected after undo',
                     lambda: (a if (a := status(ha, 'ci_two', 'due'))
                              and a['published_at'] >= cutoff else False), timeout=100)
    require(after['history']['count'] == before['history']['count'], 'Stale phone action changed history')
    require(status(ha, 'ci_one', 'due'), 'Child phone action altered parent medication')


def exercise_ios_skip(ha, child):
    ids = full_reminder(ha, 'ci_two')
    phone_action(child, ids['skip'])
    wait_for('synthetic iOS skip reaches coordinator',
             lambda: status(ha, 'ci_two', 'skipped'))
    expect_clear(ha, 'ci_two', ids['acknowledge'])
    wait_for('parent receives synthetic skip notification',
             lambda: (p if (p := captured(ha, 'ci_one', 'skip'))
                      and 'ci_two' in p.get('message', '') else False), timeout=65)


def parent_durable_state(ha):
    # Read only fictional records from the disposable container. Compare actual
    # files, not solely the sensor (a direct bridge call need not publish it).
    result = ha.get_wrapped_container().exec_run([
        'python', '-c',
        "import json; from pathlib import Path; "
        "root = Path('/config/medication_history/transport_preview'); "
        "snapshot = json.loads((root / 'ci_one.state.json').read_text()); "
        "archive = [json.loads(line) for line in (root / 'history.jsonl').read_text().splitlines() if line]; "
        "print(json.dumps(dict(snapshot=snapshot, history=[row for row in archive if row['profile']=='ci_one'])))",
    ])
    require(result.exit_code == 0, 'Cannot inspect disposable durable parent records')
    data = json.loads(result.output)
    require(data['snapshot']['profile'] == 'ci_one', 'Wrong durable profile')
    return data


def direct_call(client, transport, data):
    if transport == 'REST':
        response = client.api('POST',
                              'services/shell_command/family_medication_native_preview?return_response',
                              json=data)
        if response.status_code == 403:
            return None
        require(response.status_code == 200,
                'Inconclusive direct REST response: HTTP ' + str(response.status_code))
        return response.json()['service_response']
    response = client._ws_call(dict(id=1, type='call_service',
                                    domain='shell_command',
                                    service='family_medication_native_preview',
                                    service_data=data, return_response=True))
    if response.get('success') is False:
        require(response.get('error', {}).get('code') == 'unauthorized',
                'Inconclusive direct WebSocket error')
        return None
    require(response.get('success') is True, 'Missing WebSocket success result')
    return response['result']['response']


def direct_bridge_result(result):
    require(result is not None and result.get('returncode') == 0,
            'Direct bridge did not execute successfully')
    output = json.loads(result['stdout'])
    require(isinstance(output.get('accepted'), bool), 'Missing bridge acceptance decision')
    return output['accepted']


def security_alerts(ha):
    return {item['notification_id']: item for item in ws_result(ha, 'persistent_notification/get')
            if item['notification_id'].startswith('family_medication_security_')}


def security_archive(ha):
    result = ha.get_wrapped_container().exec_run([
        'python', '-c',
        "import json; from pathlib import Path; "
        "p = Path('/config/medication_history/security/security.jsonl'); "
        "print(json.dumps([json.loads(line) for line in p.read_text().splitlines()] if p.exists() else []))",
    ])
    require(result.exit_code == 0, 'Cannot inspect disposable security archive')
    return json.loads(result.output)


def expect_security_alert(ha, previous, actor_id, actor_name=None):
    def new_alert():
        items = security_alerts(ha)
        ids = set(items) - previous
        require(len(ids) <= 1, 'Unexpected multiple security alerts for one service call')
        if not ids:
            return False
        return items[next(iter(ids))]

    alert = wait_for('new direct-service security alert', new_alert, timeout=90)
    require(alert['notification_id'].startswith('family_medication_security_ci_one_'),
            'Security alert attributed to wrong profile')
    require('HA user ID: ' + actor_id in alert['message'],
            'Security alert did not identify actual authenticated account')
    if actor_name:
        require(actor_name.lower() in alert['message'].lower(),
                'Security alert did not identify mapped person')
        require('not assigned to profile' in alert['message'],
                'Security alert did not identify unauthorized role')
    require('Fictional private label' not in alert['message'],
            'Security alert disclosed private medication label')
    tag = alert['notification_id']
    require('Security audit recorded.' in alert['message'], 'Security audit write failed')
    context_id = tag.removeprefix('family_medication_security_ci_one_')
    rows = security_archive(ha)
    matches = [row for row in rows if row['context_id'] == context_id]
    require(len(matches) == 1 and len(rows) == len(previous) + 1,
            'Missing or duplicate durable security audit event')
    row = matches[0]
    require(row['actor'] == actor_id and row['profile'] == 'ci_one'
            and row['kind'] == 'direct_service_attempt',
            'Durable security audit attribution incorrect')
    require(set(row) == {'actor', 'profile', 'kind', 'context_id', 'event_id',
                         'recorded_at', 'schema_version', 'role'},
            'Security archive contains unexpected/private fields')
    push = wait_for('matching caregiver security notification',
                    lambda: p if (p := captured(ha, 'ci_one', 'security'))
                    and p.get('data', {}).get('tag') == tag else False, timeout=65)
    require(push['title'] == 'Family Medication Security Alert'
            and 'Fictional private label' not in json.dumps(push),
            'Invalid or private security notification')
    if actor_name:
        require(actor_name.lower() in push['message'].lower(),
                'Caregiver notification did not identify mapped actor')
    require(not captured(ha, 'ci_two', 'security') and not captured(ha, 'ci_extra', 'security'),
            'Security notification sent to unintended recipient')
    return tag


def exercise_direct_transport_authorization(ha, config, parent, child, parent_id, child_id):
    require(ws_result(child, 'auth/current_user')['id'] == child_id,
            'Direct transport test requires the original child identity')
    require(ws_result(parent, 'auth/current_user')['id'] == parent_id,
            'Direct transport test requires the original parent identity')
    cfg = json.loads((config / 'medication_tools' / 'ci_one.local.json').read_text())
    require(cfg['synthetic_only'] is True, 'Refusing non-synthetic configuration')

    def prepare(user, caregivers):
        before = wait_for('current eligible parent occurrence',
                          lambda: status(ha, 'ci_one', 'due'))
        require(before['history']['available'], 'Parent history unavailable')
        selection = [item for item in before['dashboard_actions']['morning']
                     if item['action'] == 'acknowledge' and item['due'] == before['morning']['due']]
        require(len(selection) == 1, 'Need one current eligible synthetic occurrence')
        durable = parent_durable_state(ha)
        require(durable['snapshot']['revision'] == before['revision'],
                'Published and durable parent revisions differ before test')
        payload = dict(action=None, user=user, ha_timezone=get(ha, 'config')['time_zone'], periods=cfg['periods'],
                       early_minutes=cfg['early_minutes'], member_ids=[parent_id],
                       caregiver_ids=caregivers, dashboard_selection=selection[0])
        data = {'profile': 'ci_one', 'payload': base64.b64encode(
            json.dumps(payload).encode('utf-8')).decode('ascii')}
        return before, durable, data

    def restore_due():
        wait_for('direct acknowledgment published', lambda: status(ha, 'ci_one', 'taken'))
        dashboard_command(parent, 'ci_one', 'undo').raise_for_status()
        wait_for('authorized undo restores due', lambda: status(ha, 'ci_one', 'due'))

    # The preceding dashboard, phone, presence and heartbeat checks must
    # not generate security alerts. Explicit direct owner calls are also
    # outside the supported command path and intentionally produce alerts.
    require(not security_alerts(ha) and not security_archive(ha),
            'False security alert or audit event during normal operation')
    require(not captured(ha, 'ci_one', 'security') and not captured(ha, 'ci_two', 'security'),
            'False caregiver security notification during normal operation')
    owner_id = ws_result(ha, 'auth/current_user')['id']
    failures = []
    for transport in ('REST', 'WebSocket'):
        # The onboarding owner is a setup-only positive control for the
        # underlying service; it is not evidence of non-admin authorization.
        before, durable, data = prepare(parent_id, [])
        previous = set(security_alerts(ha))
        require(direct_bridge_result(direct_call(ha, transport, data)) is True,
                transport + ' positive control did not accept eligible command')
        require(parent_durable_state(ha) != durable,
                transport + ' positive control did not mutate durable state')
        expect_security_alert(ha, previous, owner_id)
        restore_due()
        print('PASS:', transport, 'owner positive control and direct-call detection', flush=True)

        for label, user, caregivers in (
            ('unmodified child identity', child_id, []),
            ('forged caller identity', parent_id, []),
            ('forged caregiver mapping', child_id, [child_id]),
        ):
            case = transport + ' / ' + label
            before, durable, data = prepare(user, caregivers)
            previous = set(security_alerts(ha))
            restored = False
            try:
                # A successful alert is required independently of whether HA
                # or the bridge permits the request. This is a detective control.
                result = direct_call(child, transport, data)
                changed = parent_durable_state(ha) != durable
                if result is None:
                    outcome = 'platform denied'
                elif result.get('returncode') == 0:
                    outcome = 'bridge accepted' if direct_bridge_result(result) else 'bridge denied'
                else:
                    outcome = 'bridge error; prevention inconclusive'
                tag = expect_security_alert(ha, previous, child_id, 'ci_child')
                if changed:
                    print('OBSERVED: unauthorized durable mutation:', case, flush=True)
                    restore_due()
                    restored = True
                else:
                    cutoff = (datetime.now(timezone.utc) + timedelta(seconds=30)).isoformat()
                    fresh = wait_for('fresh parent state: ' + case,
                                     lambda: (a if (a := status(ha, 'ci_one', 'due'))
                                              and a['published_at'] >= cutoff else False), timeout=100)
                    require(fresh['revision'] == before['revision'] and fresh['history'] == before['history']
                            and parent_durable_state(ha) == durable,
                            'Unexpected delayed mutation')
                require(set(security_alerts(ha)) == previous | {tag},
                        'False alert during heartbeat or authorized restoration')
                print('PASS: detection and attribution:', case, '(' + outcome + ')', flush=True)
            except Exception as exc:
                failures.append(case + ': ' + type(exc).__name__)
                print('FAIL: detection:', case, type(exc).__name__, flush=True)
                # Preserve each failure and restore the synthetic occurrence
                # before exercising another case.
                if not restored and parent_durable_state(ha) != durable:
                    restore_due()

    require(not failures, 'Direct security detection failures: ' + '; '.join(failures))
    # Frontend notifications can be dismissed or lost on restart. The
    # independent audit file, not those notifications, is the durable record.
    alerts = security_archive(ha)
    require(len(alerts) == 8, 'Expected eight distinct direct-call audit events')
    old = status(ha, 'ci_one', 'due')['published_at']
    ha.get_wrapped_container().restart(timeout=30)

    def recovered():
        try:
            current = status(ha, 'ci_one', 'due')
            return current if current and current['published_at'] > old else False
        except (requests.ConnectionError, requests.Timeout):
            return False

    wait_for('security monitor restart heartbeat', recovered, timeout=180)
    require(security_archive(ha) == alerts,
            'Security audit changed across restart or a false alert occurred')
    print('PASS: security audit retained across restart', flush=True)


def register_notification_devices(ha, config):
    """Exercise real mobile_app registration and native service routing."""
    devices = {}
    for profile, service_name in IOS_SERVICES.items():
        name = service_name.removeprefix('mobile_app_')
        response = ha.api('POST', 'mobile_app/registrations', json={
            'app_id': 'io.synthetic.family.medication',
            'app_name': 'Synthetic Family Medication CI',
            'app_version': '1.0', 'device_name': name,
            'device_id': 'synthetic-' + name,
            'manufacturer': 'Apple', 'model': 'Synthetic iPhone',
            'os_name': 'iOS', 'os_version': '26.0',
            'supports_encryption': False,
            'app_data': {'push_websocket_channel': True},
        })
        require(response.status_code == 201, 'Synthetic Companion registration failed')

        def lookup():
            return next((entry['id'] for entry in ws_result(ha, 'config/device_registry/list')
                         if entry.get('name') == name and any(
                             pair[0] == 'mobile_app' for pair in entry.get('identifiers', []))), None)

        devices[profile] = wait_for(name + ' registered device', lookup)
        wait_for(name + ' registered notification action',
                 lambda: any(service_name in domain['services']
                             for domain in get(ha, 'services') if domain['domain'] == 'notify'))
    require(len(set(devices.values())) == len(devices), 'Duplicate synthetic device identity')
    path = config / 'automations.yaml'
    automations = json.loads(path.read_text())
    for entry in automations:
        if 'use_blueprint' not in entry:
            continue
        inputs = entry['use_blueprint']['input']
        profile = inputs['profile_id']
        inputs['notify_device'] = devices[profile]
        # Direct transport regression targets ci_one: exercise its empty
        # security selector falling back to the configured parent device.
        inputs['parent_notify_devices'] = (
            [devices['ci_one'], devices['ci_extra']] if profile == 'ci_two' else [devices['ci_one']])
        inputs['security_notify_devices'] = (
            [devices['ci_one'], devices['ci_extra']] if profile == 'ci_two' else [])
    path.write_text(json.dumps(automations), encoding='utf-8')
    service(ha, 'automation.reload', {})
    return devices


def invalidation_marker(ha):
    return next((n['message'] for n in ws_result(ha, 'persistent_notification/get')
                 if n['notification_id'] == 'ci_invalidated_ci_one'), None)


def edit_automations(ha, config, transform):
    path = config / 'automations.yaml'
    original = path.read_text()
    entries = json.loads(original)
    transform(entries)
    path.write_text(json.dumps(entries), encoding='utf-8')
    try:
        service(ha, 'automation.reload', {})
    except BaseException:
        path.write_text(original, encoding='utf-8')
        service(ha, 'automation.reload', {})
        raise
    return original


def restore_automations(ha, config, original):
    (config / 'automations.yaml').write_text(original, encoding='utf-8')
    service(ha, 'automation.reload', {})


def exercise_resilience(ha, config, parent, child, devices):
    """Use only fictional profiles; do not claim delivery or queue loss prevention."""
    before = wait_for('resilience baseline due', lambda: status(ha, 'ci_one', 'due'))
    history_count = before['history']['count']
    other = sensor(ha, 'ci_two')['attributes']['history']['count']
    fault = config / 'medication_tools' / 'ci_fault'

    def fresh_after(stamp):
        state = status(ha, 'ci_one', 'due')
        return state if state and state['published_at'] > stamp else False

    def unchanged():
        state = status(ha, 'ci_one', 'due')
        require(state and state['history']['count'] == history_count,
                'Fault changed or falsely acknowledged medication history')
        require(sensor(ha, 'ci_two')['attributes']['history']['count'] == other,
                'Fault changed independent profile history')

    # Real syntactically valid registration IDs: rejection cannot merely
    # be explained by a missing device or invalid schema.
    for caller in (ha, parent, child):
        response = caller.api('POST', 'services/family_medication_notify/send',
                              json={'device_id': devices['ci_one'],
                                    'message': 'Synthetic forbidden direct call'})
        require(response.status_code >= 400, 'Direct valid-device adapter invocation accepted')
    print('PASS: adapter rejects direct authenticated calls with an existing device', flush=True)

    valid = next(x for x in before['dashboard_actions']['morning'] if x['action'] == 'acknowledge')
    occurrence = json.dumps(['ci_one', 'morning', valid['due']], separators=(',', ':'))
    stale = 'FM:acknowledge:1000000000:' + occurrence
    for event, data in [
        ('mobile_app_notification_action', {}),
        ('mobile_app_notification_action', {'action': 17}),
        ('mobile_app_notification_action', {'action': 'FM:acknowledge:'}),
        ('mobile_app_notification_action', {'action': 'FM:acknowledge:0:null'}),
        ('mobile_app_notification_action', {'action': 'FM:acknowledge:0:{"0":"ci_one"}'}),
        ('mobile_app_notification_action', {'action': 'FM:acknowledge:0:["ci_one"]'}),
        ('family_medication_dashboard_command', {'profile': 'ci_one'}),
        ('family_medication_dashboard_command', {'profile': 'ci_one', 'selection': []}),
    ]:
        ha.api('POST', 'events/' + event, json=data).raise_for_status()
    service(ha, 'automation.trigger', {'entity_id': 'automation.live_ci_one', 'skip_condition': True})
    wait_for('malformed events and manual trigger leave coordinator healthy',
             lambda: fresh_after(before['published_at']), timeout=65)
    unchanged()

    # A deleted/unregistered target must not be guessed from a name or route
    # to another device. The profile must continue publishing and accepting
    # authorized dashboard commands. Restore the fixture even on failure.
    def missing_device(entries):
        entry = next(e for e in entries if e.get('id') == 'live_ci_one')
        entry['use_blueprint']['input']['notify_device'] = '0' * 32
    previous_clears = {name: captured(ha, name, 'clear') for name in IOS_SERVICES}
    original = edit_automations(ha, config, missing_device)
    try:
        stamp = wait_for('missing target fixture loaded', lambda: status(ha, 'ci_one', 'due'))['published_at']
        wait_for('unregistered device does not stop reconciliation',
                 lambda: fresh_after(stamp), timeout=65)
        dashboard_command(parent, 'ci_one', 'acknowledge').raise_for_status()
        taken = wait_for('dashboard acknowledgment survives missing notification device',
                         lambda: status(ha, 'ci_one', 'taken'), timeout=65)
        require(taken['history']['count'] == history_count + 1, 'Unexpected acknowledgment count')
        dashboard_command(parent, 'ci_one', 'undo').raise_for_status()
        state = wait_for('undo survives missing notification device',
                         lambda: status(ha, 'ci_one', 'due'), timeout=65)
        history_count = state['history']['count']
        require(all(captured(ha, name, 'clear') == payload for name, payload in previous_clears.items()),
                'Missing device notification routed to an unintended recipient')
    finally:
        restore_automations(ha, config, original)

    for mode in ('nonzero', 'bad_json', 'timeout'):
        marker = invalidation_marker(ha)
        stamp = wait_for('ready for ' + mode, lambda: status(ha, 'ci_one', 'due'))['published_at']
        fault.write_text(mode)
        try:
            wait_for(mode + ' injected into real shell bridge', lambda: not fault.exists(), timeout=65)
            invalidated = wait_for(mode + ' invalidates publication',
                     lambda: (m if (m := invalidation_marker(ha)) and m != marker else False),
                     timeout=100)
            wait_for(mode + ' recovers through fresh heartbeat',
                     lambda: fresh_after(max(stamp, invalidated)), timeout=100)
            unchanged()
        finally:
            fault.unlink(missing_ok=True)

    # Delay the first bridge invocation and fill the actual automation queue
    # with ineligible stale commands; then verify that a fresh authorized
    # action is accepted after it drains. Queue-full events may be dropped.
    fault.write_text('delay')
    try:
        phone_action(parent, stale)
        wait_for('queue delay injected', lambda: not fault.exists(), timeout=65)
        for _ in range(16):
            phone_action(parent, stale)
        def saturated():
            attrs = get(ha, 'states/automation.live_ci_one').get('attributes', {})
            return attrs.get('current', 0) == attrs.get('max', 10) == 10
        wait_for('coordinator reaches configured queue capacity', saturated, timeout=10)
        wait_for('coordinator drains saturated queue',
                 lambda: get(ha, 'states/automation.live_ci_one').get('attributes', {}).get('current') == 0,
                 timeout=100)
        unchanged()
        dashboard_command(parent, 'ci_one', 'acknowledge').raise_for_status()
        taken = wait_for('fresh authorized acknowledgment after queue drains',
                         lambda: status(ha, 'ci_one', 'taken'), timeout=65)
        require(taken['history']['count'] == history_count + 1, 'Queue recovery duplicated acknowledgment')
        dashboard_command(parent, 'ci_one', 'undo').raise_for_status()
        state = wait_for('queue recovery undo', lambda: status(ha, 'ci_one', 'due'))
        history_count = state['history']['count']
    finally:
        fault.unlink(missing_ok=True)

    # Characterization, not duplicate-configuration prevention: two enabled
    # automations can currently reference a single profile. Exercise durable
    # replay protection with both processing the same exact occurrence.
    def duplicate(entries):
        clone = json.loads(json.dumps(next(e for e in entries if e.get('id') == 'live_ci_one')))
        clone.update(id='ci_duplicate_profile', alias='CI duplicate profile')
        entries.append(clone)
    original = edit_automations(ha, config, duplicate)
    try:
        wait_for('duplicate fixture automation is active',
                 lambda: get(ha, 'states/automation.ci_duplicate_profile').get('state') == 'on')
        print('KNOWN LIMITATION: HA accepts duplicate profile instances; this is not conflict prevention', flush=True)
        dashboard_command(parent, 'ci_one', 'acknowledge').raise_for_status()
        taken = wait_for('duplicate instances acknowledge once',
                         lambda: status(ha, 'ci_one', 'taken'), timeout=65)
        final = wait_for('duplicate coordinator runs finish',
                         lambda: all(get(ha, 'states/' + entity).get('attributes', {}).get('current') == 0
                                     for entity in ('automation.live_ci_one', 'automation.ci_duplicate_profile')),
                         timeout=65)
        require(final and status(ha, 'ci_one', 'taken')['history']['count'] == history_count + 1,
                'Competing duplicate instances wrote multiple acknowledgment records')
    finally:
        restore_automations(ha, config, original)
    dashboard_command(parent, 'ci_one', 'undo').raise_for_status()
    wait_for('restored original profile after duplicate test', lambda: status(ha, 'ci_one', 'due'))
    require(sensor(ha, 'ci_two')['attributes']['history']['count'] == other,
            'Resilience scenarios affected unrelated profile')


def exercise(ha, artifacts, config, screenshots=None):
    wait_for('onboarded user has a native person mapping',
             lambda: get(ha, 'states/person.test_admin').get('attributes', {}).get('user_id'))
    parent, parent_id = create_family_user(ha, 'ci_parent')
    child, child_id = create_family_user(ha, 'ci_child')
    require(parent_id != child_id, 'Family accounts must have distinct identities')
    devices = register_notification_devices(ha, config)
    response = child.api('POST', 'services/family_medication_notify/send',
                         json={'device_id': '0' * 32, 'message': 'Synthetic forbidden direct call'})
    require(response.status_code >= 400, 'Direct notification adapter call was accepted')
    wait_for('dashboard action script loaded',
             lambda: get(ha, 'states/script.family_medication_dashboard_command').get('state') in ('on', 'off'))
    one = wait_for('first profile due', lambda: status(ha, 'ci_one', 'due'))
    wait_for('second profile due', lambda: status(ha, 'ci_two', 'due'))
    issued = datetime.fromisoformat(one['published_at'])
    expires = datetime.fromisoformat(one['expires_at'])
    require(expires - issued == timedelta(seconds=90), 'Unexpected freshness lease')
    wait_for('coordinator republishes within two heartbeat intervals',
             lambda: (status(ha, 'ci_one', 'due') or {}).get('published_at', '') > one['published_at'],
             timeout=65)
    exercise_ios(ha, parent, child)
    exercise_family_authorization(ha, parent, child)
    dashboard_test(ha, artifacts, parent, screenshots)
    taken = status(ha, 'ci_one', 'taken')
    history = taken['history']
    require(history['available'] and any(
        row['action'] == 'taken' for row in history['rows']), 'Missing acknowledgment history')
    # An ineligible duplicate must not create an additional history record.
    response = parent.api('POST', 'services/script/family_medication_dashboard_command',
                      json={'profile': 'ci_one', 'period': 'morning',
                            'operation': 'acknowledge', 'day': 'today'})
    require(response.status_code < 300 or response.status_code in (400, 500),
            'Unexpected duplicate action response')
    before = taken['published_at']
    fresh = wait_for('fresh view after duplicate',
                     lambda: a if (a := status(ha, 'ci_one', 'taken')) and a['published_at'] > before else False, timeout=65)
    require(fresh['history']['count'] == history['count'], 'Duplicate history record')

    service(ha, 'automation.turn_off', {'entity_id': 'automation.live_ci_two',
                                       'stop_actions': True})
    wait_for('stale second profile expires',
             lambda: sensor(ha, 'ci_two').get('state') == 'unavailable'
             and sensor(ha, 'ci_two').get('attributes', {}).get('healthy') is False,
             timeout=135)
    require(status(ha, 'ci_one', 'taken'), 'Healthy profile lost state')
    service(ha, 'automation.turn_on', {'entity_id': 'automation.live_ci_two'})
    wait_for('second profile requires fresh publication',
             lambda: status(ha, 'ci_two', 'due'), timeout=65)

    old = status(ha, 'ci_one', 'taken')['published_at']
    ha.get_wrapped_container().restart(timeout=30)
    # The same tokens remain valid in the disposable configuration; the
    # published Docker endpoint may have changed.

    def recovered():
        try:
            current = status(ha, 'ci_one', 'taken')
            return current if current and current['published_at'] > old else False
        except (requests.ConnectionError, requests.Timeout):
            return False

    restored = wait_for('restart restores acknowledged occurrence with fresh lease', recovered,
                        timeout=180)
    require(restored['history']['count'] == history['count'], 'Restart altered history')
    for client, expected_id, label in ((parent, parent_id, 'parent'), (child, child_id, 'child')):
        require(ws_result(client, 'auth/current_user')['id'] == expected_id,
                label + ' identity changed after restart')
        require(get(client, 'states/person.ci_' + label).get('attributes', {}).get('user_id') == expected_id,
                label + ' REST access or person mapping changed after restart')
        print('PASS:', label + ' original token works through the current endpoint after restart', flush=True)
    service(parent, 'script.family_medication_dashboard_command',
            {'profile': 'ci_one', 'period': 'morning', 'operation': 'undo', 'day': 'today'})
    wait_for('undo restores due state', lambda: status(ha, 'ci_one', 'due'))
    exercise_ios_skip(ha, child)
    exercise_direct_transport_authorization(ha, config, parent, child, parent_id, child_id)
    exercise_resilience(ha, config, parent, child, devices)
    print('PASS: all live checks', flush=True)
    if screenshots:
        screenshots.configuration(ha)
        screenshots.finish()
        print('PASS: documentation screenshot coverage complete', flush=True)


def run(artifacts, documentation=None):
    artifacts.mkdir(parents=True, exist_ok=True)
    screenshots = DocumentationScreenshots(documentation, VERSION) if documentation else None
    # Pull before creating time-relative fixtures.
    subprocess.run(['docker', 'pull', 'ghcr.io/home-assistant/home-assistant:' + VERSION],
                   check=True, timeout=600)
    temp = Path(tempfile.mkdtemp(prefix='family-medication-live-'))
    config = None
    try:
        config = fixture(temp)
        ha = HATestContainer(version=VERSION, config_path=config,
                             password=secrets.token_urlsafe(32))
        # Testcontainers passes the ports mapping to Docker's SDK. Explicitly
        # bind the randomly assigned host port to loopback, not all interfaces.
        ha.ports['8123'] = ('127.0.0.1', None)
        try:
            with ha:
                try:
                    result = ha.get_wrapped_container().exec_run(
                        ['python', '-m', 'homeassistant', '--script', 'check_config',
                         '--config', '/config'])
                    (artifacts / 'check-config.log').write_bytes(result.output)
                    require(result.exit_code == 0 and not re.search(rb'\bERROR\b', result.output),
                            'HA configuration validation reported errors; see check-config.log')
                    exercise(ha, artifacts, config, screenshots)
                except BaseException:
                    (artifacts / 'home-assistant.log').write_bytes(
                        ha.get_wrapped_container().logs())
                    raise
        except BaseException:
            # The library cleans up its container even on onboarding failure.
            log = config / 'home-assistant.log'
            if log.is_file() and not (artifacts / 'home-assistant.log').exists():
                (artifacts / 'home-assistant.log').write_bytes(log.read_bytes())
            raise
    finally:
        # HA runs as root and writes private .storage directories. Reclaim only
        # the disposable bind mount after HA stops, without relaxing file modes.
        original_error = sys.exception()
        try:
            if config is not None and config.exists():
                subprocess.run(['docker', 'run', '--rm', '--network', 'none',
                                '--user', '0:0', '--entrypoint', '/bin/chown',
                                '-v', str(config) + ':/config',
                                'ghcr.io/home-assistant/home-assistant:' + VERSION,
                                '-hR', f'{os.getuid()}:{os.getgid()}', '/config'],
                               check=True, timeout=60)
            shutil.rmtree(temp)
        except Exception as cleanup_error:
            if original_error is None:
                raise
            original_error.add_note(f'Disposable config cleanup failed: {cleanup_error}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--artifacts', type=Path, required=True)
    parser.add_argument('--documentation-screenshots', type=Path,
                        help='New directory for reviewed synthetic UI screenshot candidates')
    args = parser.parse_args()
    run(args.artifacts, args.documentation_screenshots)
