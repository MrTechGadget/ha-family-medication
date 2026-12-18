# SPDX-License-Identifier: GPL-3.0-or-later
"""Manual synthetic live test: native integration, independent accounts and real browser."""
import argparse
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
from urllib.parse import urlsplit
import secrets
import shutil
import subprocess
import tempfile
from zoneinfo import ZoneInfo

from ha_testcontainer import HATestContainer
from ha_testcontainer.visual import inject_ha_token
from playwright.sync_api import expect as browser_expect, sync_playwright

from live_ha_test import create_family_user, require, wait_for, ws_result
from live_screenshot_viewport import prepare_screenshot_target

ROOT = Path(__file__).resolve().parents[1]
VERSION = '2026.12.2'
DOMAIN = 'ha_family_medication'
SERVICE = DOMAIN + '/preview_dashboard_command'
PARENT = 'fictional_parent'
CHILD = 'fictional_child'
FLOW = 'config/config_entries/flow'
OPTIONS = 'config/config_entries/options/flow'
DASHBOARD = '/native-medication-test/status'
RESOURCE = '/ha_family_medication/family-medication-card.js'
INTEGRATIONS_PAGE = '/config/integrations/dashboard'
ADD_INTEGRATION = INTEGRATIONS_PAGE + '/add?domain=' + DOMAIN


def api(client, method, path, **kwargs):
    response = client.api(method, path, **kwargs)
    require(response.ok, f'HA API {method} {path.split("/")[-1]} returned {response.status_code}')
    return response.json()


def step(client, path, flow, data):
    return api(client, 'POST', path + '/' + flow['flow_id'], json=data)


def expect(flow, kind, name=None):
    require(flow.get('type') == kind and (name is None or flow.get('step_id') == name),
            f'Unexpected config flow outcome: expected {kind}/{name}, got {flow.get("type")}/{flow.get("step_id")}')
    return flow


def options(ha, entry, menu, fields, profile=None):
    flow = api(ha, 'POST', OPTIONS, json={'handler': entry})
    if flow['type'] == 'menu':
        expect(flow, 'menu', 'init')
        flow = step(ha, OPTIONS, flow, {'next_step_id': menu})
    expect(flow, 'form', menu)
    if profile is not None:
        flow = step(ha, OPTIONS, flow, {'profile_id': profile})
        expect(flow, 'form')
    expect(step(ha, OPTIONS, flow, fields), 'create_entry')


def discover(client):
    return set(ws_result(client, DOMAIN + '/dashboard_profiles')['profiles'])


def query(client, profile):
    return client._ws_call({'id': 1, 'type': DOMAIN + '/dashboard_status', 'profile_id': profile})


def view(client, profile, status=None):
    result = query(client, profile)
    if not result.get('success'):
        return False
    data = result['result']
    require(set(data) == {'view', 'dashboard_actions', 'history'}, 'Unexpected private status response fields')
    require(data['view']['profile'] == profile, 'Wrong profile returned')
    if status is not None and data['view']['periods'].get('morning', {}).get('status') != status:
        return False
    return data


def selection(client, profile, action):
    data = view(client, profile)
    require(data, 'Authorized view unavailable')
    matching = [s for s in data['dashboard_actions']['morning'] if s['action'] == action]
    require(len(matching) == 1, 'Expected one current morning action')
    return {'profile_id': profile, **{k: matching[0][k] for k in ('period', 'action', 'due', 'generation')}}


def command(client, data):
    return client.api('POST', 'services/' + SERVICE, json=data)


def deny_read(client, profile):
    result = query(client, profile)
    require(result.get('success') is False and result.get('error', {}).get('code') == 'unauthorized'
            and 'result' not in result, 'Cross-profile data was exposed')


class Captures:
    """Native screenshot candidate set, intentionally separate from legacy promotion."""
    def __init__(self, folder):
        self.folder = folder
        self.rows = []
        folder.mkdir(parents=True, exist_ok=False)

    def capture(self, page, filename, caption, required):
        prepare_screenshot_target(
            required, page.viewport_size,
            lambda target: browser_expect(target).to_be_in_viewport(ratio=0.99, timeout=10000))
        page.screenshot(path=str(self.folder / filename), animations='disabled')
        data = (self.folder / filename).read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        require(all(row['sha256'] != digest for row in self.rows), 'Duplicate native screenshot')
        self.rows.append({'file': filename, 'caption': caption,
                          'route': '/' + page.url.split('://', 1)[-1].partition('/')[2],
                          'viewport': page.viewport_size, 'sha256': digest})
        print('PASS: captured ' + filename, flush=True)

    def finish(self):
        require(len(self.rows) == 6, 'Incomplete native documentation coverage')
        manifest = {'schema_version': 1, 'synthetic_only': True, 'integration': DOMAIN,
                    'core_version': VERSION, 'source_commit': os.environ.get('GITHUB_SHA', ''),
                    'workflow_run_id': os.environ.get('GITHUB_RUN_ID', ''),
                    'workflow_run_attempt': os.environ.get('GITHUB_RUN_ATTEMPT', ''),
                    'review_required': True, 'screenshots': self.rows}
        (self.folder / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')


def browser_failure(page, diagnostics, stage):
    """Capture only the synthetic UI and structural metadata, not auth/session data."""
    if diagnostics is None:
        return
    # Diagnostics must never obscure the original test failure. Keep them
    # separate from the successful, reviewable documentation candidates.
    try:
        diagnostics.mkdir(parents=True, exist_ok=True)
        state = {'stage': stage, 'route': urlsplit(page.url).path if page else None}
        (diagnostics / 'browser-failure.json').write_text(json.dumps(state, indent=2) + '\n')
        if page is not None and not page.is_closed():
            page.screenshot(path=str(diagnostics / 'browser-failure.png'),
                            animations='disabled', timeout=10000)
        print('Captured synthetic browser failure diagnostics: ' + stage, flush=True)
    except Exception as error:
        print('Unable to capture browser failure diagnostics: ' + type(error).__name__, flush=True)


def browser_config(ha, captures, diagnostics=None):
    """Capture real HA integration setup and option menu, never the login screen."""
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = None
        stage = 'config-authentication'
        try:
            page = browser.new_page(viewport={'width': 1440, 'height': 1050})
            inject_ha_token(page, ha.get_url(), ha.get_token())
            # Core 2026.12.2 bundles frontend 20261125.5. The integration
            # router mounts the dashboard under /dashboard; its child route
            # /add opens the domain-specific confirmation. /integrations/add
            # is not a registered page and never opens that dialog.
            stage = 'config-add-route'
            page.goto(ha.get_url() + ADD_INTEGRATION)
            page.wait_for_url(lambda url: urlsplit(url).path == INTEGRATIONS_PAGE, timeout=60000)
            stage = 'config-confirmation'
            dialog = page.locator('dialog-box')
            dialog.locator('#dialog-box-title').filter(has_text='HA Family Medication').wait_for(
                state='visible', timeout=60000)
            # HA's generic dialog uses a slotted ha-button; its native role
            # and accessible name are implementation details of Web Awesome.
            confirm = dialog.locator('ha-button[slot="primaryAction"]')
            confirm.wait_for(state='visible', timeout=60000)
            with page.expect_response(
                    lambda r: r.request.method == 'POST'
                    and urlsplit(r.url).path == '/api/' + FLOW, timeout=60000) as started:
                confirm.click(timeout=60000)
            require(started.value.ok, 'Browser config flow failed to start')
            flow = expect(started.value.json(), 'form', 'user')
            require(flow.get('handler') == DOMAIN, 'Browser started the wrong integration flow')
            stage = 'config-consent'
            consent = page.locator('dialog-data-entry-flow').get_by_text(
                'I understand this preview is for fictional data only', exact=True)
            captures.capture(page, '01-native-consent.png', 'Native integration fictional data consent', consent)
            print('PASS: browser displayed actual native consent form', flush=True)
            # Explicitly abort the exact browser-started flow before API setup.
            # Closing a page alone does not guarantee HA aborts its flow.
            stage = 'config-cancel-flow'
            api(ha, 'DELETE', FLOW + '/' + flow['flow_id'])
        except Exception:
            browser_failure(page, diagnostics, stage)
            raise
        finally:
            browser.close()


def browser_views(ha, parent, child, captures, diagnostics=None):
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = None
        stage = 'installed-integration'
        try:
            admin_page = page = browser.new_page(viewport={'width': 1440, 'height': 1050})
            inject_ha_token(admin_page, ha.get_url(), ha.get_token())
            admin_page.goto(ha.get_url() + INTEGRATIONS_PAGE)
            link = admin_page.locator('a[href="/config/integrations/integration/' + DOMAIN + '"]')
            captures.capture(admin_page, '02-native-integration.png', 'Installed native integration', link)
            stage = 'integration-options'
            link.click()
            # Configure is an icon button with an accessible label, not text.
            admin_page.locator('ha-config-entry-row').get_by_role(
                'button', name='Configure', exact=True).click(timeout=60000)
            menu = admin_page.locator('dialog-data-entry-flow step-flow-menu')
            # Validate both ends of the actual native options list. Capture
            # the list container rather than an inner animated text label.
            for label in ('Add profile', 'Remove profile'):
                menu.get_by_text(label, exact=True).wait_for(state='visible', timeout=60000)
            captures.capture(admin_page, '03-native-options.png', 'Native profile configuration menu',
                             menu.locator('ha-list-base.options'))
            admin_page.close()

            stage = 'caregiver-dashboard-due'
            page = browser.new_page(viewport={'width': 1280, 'height': 1000})
            inject_ha_token(page, parent.get_url(), parent.get_token())
            page.goto(parent.get_url() + DASHBOARD)
            card = page.locator('ha-family-medication-card')
            card.get_by_text(PARENT, exact=True).wait_for(timeout=60000)
            card.get_by_text(CHILD, exact=True).wait_for(timeout=60000)
            section = card.locator('section').filter(has_text=PARENT)
            due = section.get_by_text('morning: Due', exact=False)
            captures.capture(page, '04-native-dashboard-due.png', 'Caregiver dashboard with two authorized fictional profiles', due)
            stage = 'caregiver-dashboard-acknowledge'
            section.get_by_role('button', name='Acknowledge morning', exact=False).click()
            wait_for('browser acknowledgment persisted', lambda: view(parent, PARENT, 'taken'))
            captures.capture(page, '05-native-dashboard-history.png', 'Acknowledged morning and recent history', section.get_by_text('morning: Acknowledged', exact=False))
            require(view(child, CHILD, 'due'), 'Other profile changed during browser action')
            stage = 'child-mobile-dashboard'
            mobile = page = browser.new_page(viewport={'width': 430, 'height': 932}, is_mobile=True, has_touch=True)
            inject_ha_token(mobile, child.get_url(), child.get_token())
            mobile.goto(child.get_url() + DASHBOARD)
            mobile_card = mobile.locator('ha-family-medication-card')
            captures.capture(mobile, '06-native-dashboard-mobile.png', 'Child scoped dashboard in narrow browser viewport',
                             mobile_card.get_by_text(CHILD, exact=True))
            require(mobile_card.get_by_text(PARENT, exact=True).count() == 0, 'Parent profile rendered for child')
        except Exception:
            browser_failure(page, diagnostics, stage)
            raise
        finally:
            browser.close()


def fixture(config):
    config.mkdir()
    zone = next(z for z in ('UTC', 'Pacific/Honolulu', 'Asia/Tokyo')
                if 3 <= datetime.now(ZoneInfo(z)).hour < 19)
    shutil.copytree(ROOT / 'custom_components' / DOMAIN, config / 'custom_components' / DOMAIN)
    (config / 'configuration.yaml').write_text(
        'homeassistant:\n  name: Synthetic native CI\n  latitude: 0\n  longitude: 0\n  elevation: 0\n'
        '  unit_system: metric\n  time_zone: ' + zone + '\n'
        'frontend:\napi:\nconfig:\nperson:\nzone:\n'
        'lovelace:\n  resource_mode: yaml\n  resources:\n'
        '    - url: ' + RESOURCE + '\n      type: module\n'
        '  dashboards:\n    native-medication-test:\n      mode: yaml\n'
        '      title: Synthetic native medication\n      filename: native-dashboard.yaml\n'
        '      show_in_sidebar: true\n')
    (config / 'native-dashboard.yaml').write_text(json.dumps({'views': [
        {'title': 'Native status', 'path': 'status',
         'cards': [{'type': 'custom:ha-family-medication-card'}]}]}))
    return zone


def exercise(ha, zone, captures, diagnostics=None):
    # Verify Core sees the installed custom integration before opening its UI.
    handlers = api(ha, 'GET', 'config/config_entries/flow_handlers')
    require(DOMAIN in handlers, 'Native integration is missing from HA config flow handlers')
    print('PASS: native integration discovered by Home Assistant', flush=True)
    # Start with actual native flow, verify refusal of absent consent.
    browser_config(ha, captures, diagnostics)
    flow = api(ha, 'POST', FLOW, json={'handler': DOMAIN, 'show_advanced_options': False})
    expect(flow, 'form', 'user')
    denied = step(ha, FLOW, flow, {'synthetic_only': False})
    expect(denied, 'form', 'user')
    require(denied.get('errors', {}).get('base') == 'synthetic_only_required', 'Consent not enforced')
    created = expect(step(ha, FLOW, denied, {'synthetic_only': True}), 'create_entry')
    entry = created['result']['entry_id']
    wait_for('native integration loaded', lambda: any(
        item.get('domain') == DOMAIN and item.get('state') == 'loaded'
        for item in api(ha, 'GET', 'config/config_entries/entry')))
    parent, parent_id = create_family_user(ha, PARENT)
    child, child_id = create_family_user(ha, CHILD)
    outsider, _ = create_family_user(ha, 'fictional_outsider')
    # Future occurrence ensures the native runtime observes the schedule
    # before due; do not seed or manipulate private checkpoints.
    due = (datetime.now(ZoneInfo(zone)) + timedelta(minutes=3)).strftime('%H:%M')
    for profile, user_id in ((PARENT, parent_id), (CHILD, child_id)):
        options(ha, entry, 'add', {'profile_id': profile, 'morning': due, 'evening': '22:00'})
        options(ha, entry, 'identity', {'ha_user_id': user_id}, profile)
    options(ha, entry, 'caregivers', {'caregiver_profiles': [PARENT]}, CHILD)
    require(discover(parent) == {PARENT, CHILD}, 'Caregiver discovery incorrect')
    require(discover(child) == {CHILD} and discover(outsider) == set() and discover(ha) == set(),
            'Discovery exposed unrelated profiles')
    wait_for('native parent due', lambda: view(parent, PARENT, 'due'), timeout=300)
    wait_for('native child due', lambda: view(child, CHILD, 'due'))
    deny_read(child, PARENT)
    deny_read(outsider, CHILD)
    deny_read(ha, CHILD)
    current = selection(parent, PARENT, 'acknowledge')
    require(not command(child, current).ok, 'Cross-profile REST command accepted')
    forged = {**current, 'ha_user_id': parent_id}
    require(not command(child, forged).ok, 'Forged identity accepted')
    require(view(parent, PARENT, 'due'), 'Denied command changed occurrence')
    require(command(parent, current).ok, 'Authorized REST command rejected')
    wait_for('authorized REST acknowledgment', lambda: view(parent, PARENT, 'taken'))
    require(not command(parent, current).ok, 'Replay accepted')
    require(command(parent, selection(parent, PARENT, 'undo')).ok, 'Authorized undo rejected')
    wait_for('authorized undo', lambda: view(parent, PARENT, 'due'))
    # Separate native WS service transport using the child's credentials.
    child_command = selection(child, CHILD, 'acknowledge')
    response = outsider._ws_call({'id': 1, 'type': 'call_service', 'domain': DOMAIN,
                                  'service': 'preview_dashboard_command', 'service_data': child_command})
    require(response.get('success') is False, 'Outsider WS command accepted')
    ws_result(child, 'call_service', domain=DOMAIN, service='preview_dashboard_command', service_data=child_command)
    wait_for('authorized WS acknowledgment', lambda: view(child, CHILD, 'taken'))
    require(command(parent, selection(parent, CHILD, 'undo')).ok, 'Caregiver undo rejected')
    wait_for('caregiver undo', lambda: view(child, CHILD, 'due'))
    browser_views(ha, parent, child, captures, diagnostics)
    # Reload through supported HA API and prove durable state survives.
    api(ha, 'POST', 'config/config_entries/entry/' + entry + '/reload')
    wait_for('native acknowledged state survives reload', lambda: view(parent, PARENT, 'taken'))
    require(view(child, CHILD, 'due'), 'Child state not retained')
    deny_read(child, PARENT)
    captures.finish()
    print('PASS: native synthetic live tests and six screenshot candidates', flush=True)


def run(output, diagnostics=None):
    subprocess.run(['docker', 'pull', 'ghcr.io/home-assistant/home-assistant:' + VERSION], check=True, timeout=600)
    temp = Path(tempfile.mkdtemp(prefix='family-native-live-'))
    config = temp / 'config'
    try:
        zone = fixture(config)
        captures = Captures(output)
        ha = HATestContainer(version=VERSION, config_path=config, password=secrets.token_urlsafe(32))
        ha.ports['8123'] = ('127.0.0.1', None)
        with ha:
            exercise(ha, zone, captures, diagnostics)
    finally:
        if config.exists():
            subprocess.run(['docker', 'run', '--rm', '--network', 'none', '--user', '0:0',
                            '--entrypoint', '/bin/chown', '-v', str(config) + ':/config',
                            'ghcr.io/home-assistant/home-assistant:' + VERSION,
                            '-hR', f'{os.getuid()}:{os.getgid()}', '/config'], check=True, timeout=60)
        shutil.rmtree(temp)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--documentation-screenshots', type=Path, required=True)
    parser.add_argument('--diagnostics', type=Path,
                        help='Separate directory for failure-only synthetic browser screenshots')
    args = parser.parse_args()
    run(args.documentation_screenshots, args.diagnostics)
