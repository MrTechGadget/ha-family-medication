# SPDX-License-Identifier: GPL-3.0-or-later
"""Capture verified documentation screenshots from the disposable Core UI only."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
from urllib.parse import urlsplit

from ha_testcontainer.visual import inject_ha_token
from playwright.sync_api import sync_playwright

VIEWPORT = {'width': 1440, 'height': 1350}
EXPECTED = {
    '01-blueprints.png': ('installation', 'Imported Family Medication blueprint in the native blueprint list'),
    '02-automation-list.png': ('installation', 'Configured synthetic profile automations'),
    '03-profile-configuration.png': ('installation', 'Native blueprint family member configuration'),
    '04-morning-schedule.png': ('installation', 'Morning schedule settings'),
    '05a-notifications-escalation.png': ('installation', 'Reminder frequency, critical alerts and parent escalation settings'),
    '05b-caregiver-security.png': ('installation', 'Caregiver mapping and parent and security notification targets'),
    '06-acknowledgment-settings.png': ('installation', 'Early acknowledgment and undo settings'),
    '07-family-status-due.png': ('user-guide', 'Family status with two fictional profiles before acknowledgment'),
    '08-family-status-acknowledged.png': ('user-guide', 'Acknowledged morning occurrence and dashboard action buttons'),
    '09-history.png': ('user-guide', 'Native history view with recorded synthetic events'),
    '10-other-dates.png': ('user-guide', 'Explicit earlier and tomorrow action choices'),
    '11-family-status-mobile.png': ('user-guide', 'Narrow viewport of the native family status dashboard'),
}


def assert_loopback(url):
    parsed = urlsplit(url)
    if parsed.scheme != 'http' or parsed.hostname not in ('127.0.0.1', 'localhost', '::1'):
        raise ValueError('Documentation captures must use the disposable loopback fixture')


class DocumentationScreenshots:
    def __init__(self, directory, version):
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=False)
        self.version = version
        self.entries = {}

    def capture(self, page, name, marker, *, center=False, required=()):
        assert_loopback(page.url)
        if name not in EXPECTED or name in self.entries:
            raise ValueError('Unexpected or duplicate screenshot name')
        marker.wait_for(state='visible', timeout=30000)
        for element in required:
            element.wait_for(state='visible', timeout=30000)
        if center:
            # HA configuration scrolls inside a nested shadow-DOM panel.
            # Playwright visibility alone also matches off-screen elements.
            marker.evaluate("(el) => el.scrollIntoView({block: 'center', inline: 'nearest', behavior: 'instant'})")
        # Wait for fonts, not arbitrary delays or network-idle (HA uses WebSockets).
        page.evaluate('document.fonts.ready.then(() => true)')
        page.evaluate('new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))')
        for element in (marker, *required):
            bounds = element.bounding_box()
            viewport = page.viewport_size
            if not bounds or bounds['y'] < 0 or bounds['y'] + bounds['height'] > viewport['height']:
                # Include only the known UI field label and geometry, not field values.
                label = element.inner_text(timeout=3000)
                raise ValueError(f'Required screenshot content outside viewport: {name}; '
                                 f'label={label!r}; bounds={bounds}; viewport={viewport}')
        path = self.directory / name
        page.screenshot(path=str(path), animations='disabled', caret='hide', scale='css')
        guide, caption = EXPECTED[name]
        self.entries[name] = dict(file=name, guide=guide, caption=caption,
                                  route=urlsplit(page.url).path, viewport=page.viewport_size,
                                  sha256=hashlib.sha256(path.read_bytes()).hexdigest())

    def navigate(self, page, client, path):
        base = client.get_url()
        assert_loopback(base)
        page.goto(base + path, wait_until='domcontentloaded')

    def configuration(self, ha):
        # The admin views configuration only. Do not screenshot sign-in,
        # credentials, user management, token pages, or raw configuration.
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            try:
                page = browser.new_page(viewport=VIEWPORT, locale='en-US', color_scheme='light')
                assert_loopback(ha.get_url())
                inject_ha_token(page, ha.get_url(), ha.get_token())
                self.navigate(page, ha, '/config/blueprint/dashboard')
                self.capture(page, '01-blueprints.png',
                             page.get_by_text('Family Medication — SYNTHETIC TEST ONLY', exact=True).first)
                self.navigate(page, ha, '/config/automation/dashboard')
                self.capture(page, '02-automation-list.png',
                             page.get_by_text('Live ci_one', exact=True).first)
                self.navigate(page, ha, '/config/automation/edit/live_ci_one')
                member = page.get_by_text('Family member', exact=True).first
                member.wait_for(timeout=30000)
                display = page.get_by_text('Display name', exact=True).first
                if not display.is_visible():
                    member.click()
                self.capture(page, '03-profile-configuration.png', display,
                             required=(page.get_by_text('Stable synthetic profile ID (matches sensor package)', exact=True).first,))
                morning = page.get_by_text('Morning schedule', exact=True).first
                enable = page.get_by_text('Enable morning', exact=True).first
                if not enable.is_visible():
                    morning.click()
                weekend = page.get_by_text('Weekend time', exact=True).first
                self.capture(page, '04-morning-schedule.png', weekend, center=True,
                             required=(enable, page.get_by_text('Weekday time', exact=True).first))
                # Show the child's configured caregiver rather than empty parent fields.
                self.navigate(page, ha, '/config/automation/edit/live_ci_two')
                for name, heading, field, required_labels in (
                    ('05a-notifications-escalation.png', 'Notifications and escalation',
                     'Repeat interval (0 disables)',
                     ('Critical alerts', 'Parent escalation',
                      'Default parent escalation delay (one notification per dose)')),
                    ('05b-caregiver-security.png', 'Notifications and escalation',
                     'Parent notification actions, one per line',
                     ('Parent or caregiver person entities (linked to HA users)',
                      'Security alert notification actions, one per line')),
                    ('06-acknowledgment-settings.png', 'Acknowledgment', 'Undo window',
                     ('Early acknowledgment window',)),
                ):
                    section = page.get_by_text(heading, exact=True).first
                    section.wait_for(timeout=30000)
                    section.scroll_into_view_if_needed()
                    target = page.get_by_text(field, exact=True).first
                    if not target.is_visible():
                        section.click()
                    self.capture(page, name, target, center=True,
                                 required=tuple(page.get_by_text(label, exact=True).first for label in required_labels))
            finally:
                browser.close()

    def dashboard_views(self, page, parent):
        self.navigate(page, parent, '/medication-test/history')
        self.capture(page, '09-history.png', page.get_by_text('Test history ci_one', exact=True).first,
                     required=(page.get_by_role('cell', name='Acknowledged', exact=True).first,))
        page.set_viewport_size({'width': 1280, 'height': 1200})
        self.navigate(page, parent, '/medication-test/other-dates')
        self.capture(page, '10-other-dates.png', page.get_by_text('Tomorrow (early window only)', exact=True).first,
                     required=(page.get_by_role('cell', name='Acknowledged', exact=True).first,))
        page.set_viewport_size({'width': 430, 'height': 932})
        self.navigate(page, parent, '/medication-test/family-status')
        # Titles render before the asynchronous Markdown templates. Wait for
        # real status content instead of capturing the empty card skeletons.
        card = page.locator('hui-vertical-stack-card').filter(has_text='Test profile ci_one')
        self.capture(page, '11-family-status-mobile.png', card.get_by_role('cell', name='Acknowledged', exact=True),
                     required=(card.get_by_text('Acknowledge morning', exact=True),))

    def finish(self):
        if set(self.entries) != set(EXPECTED):
            raise ValueError('Documentation screenshot coverage incomplete')
        if len({entry['sha256'] for entry in self.entries.values()}) != len(self.entries):
            raise ValueError('Duplicate screenshot content; check framing and scroll position')
        revision = subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip()
        manifest = dict(schema_version=1, synthetic_only=True, core_version=self.version,
                        source_commit=revision, workflow_run_id=os.environ.get('GITHUB_RUN_ID'),
                        workflow_run_attempt=os.environ.get('GITHUB_RUN_ATTEMPT'),
                        review_required=True, screenshots=[self.entries[n] for n in sorted(self.entries)])
        (self.directory / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
