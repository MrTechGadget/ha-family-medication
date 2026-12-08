# SPDX-License-Identifier: GPL-3.0-or-later
"""Capture verified documentation screenshots from the disposable Core UI only."""
import hashlib
import json
import math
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


# Bound growth so a broken UI cannot allocate an enormous screenshot.
MAX_FRAME_HEIGHT = 3000
FRAME_TOP = 100
FRAME_BOTTOM = 120


def fields_fit(boxes, viewport):
    """Require complete field bounds; decorative margins are not a gate."""
    return bool(boxes) and all(
        box is not None and box['width'] > 0 and box['height'] > 0
        and box['x'] >= 0 and box['y'] >= 0
        and box['x'] + box['width'] <= viewport['width']
        and box['y'] + box['height'] <= viewport['height']
        for box in boxes)


def frame_plan(boxes, height):
    """Return a target height and anchor index for the measured field group."""
    if not boxes or any(box is None for box in boxes):
        raise ValueError('Cannot frame missing screenshot fields')
    top = min(box['y'] for box in boxes)
    bottom = max(box['y'] + box['height'] for box in boxes)
    midpoint = (top + bottom) / 2
    anchor = min(range(len(boxes)),
                 key=lambda i: abs(boxes[i]['y'] + boxes[i]['height'] / 2 - midpoint))
    if top >= FRAME_TOP and bottom <= height - FRAME_BOTTOM:
        return height, anchor, True
    # Allow for the entire group, including controls beneath their labels.
    # Grow based on measured overflow, rather than a fixed guessed viewport.
    needed = math.ceil(max(height, bottom - top + FRAME_TOP + FRAME_BOTTOM,
                           height + max(0, bottom + FRAME_BOTTOM - height),
                           height + max(0, FRAME_TOP - top)))
    return min(MAX_FRAME_HEIGHT, needed), anchor, False


def settle_layout(page):
    page.evaluate('document.fonts.ready.then(() => true)')
    page.evaluate('new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))')


def frame_fields(page, elements):
    """Fit a group inside the actual HA scroll panel; remeasure after layout."""
    # Reset for each view, so a preceding tall capture cannot hide a framing
    # problem or force two sections into the same screenshot.
    page.set_viewport_size(dict(VIEWPORT))
    settle_layout(page)
    for _ in range(6):
        boxes = [element.bounding_box() for element in elements]
        height = page.viewport_size['height']
        needed, anchor, fits = frame_plan(boxes, height)
        if fits and fields_fit(boxes, page.viewport_size):
            return boxes
        # Center the field nearest the group's midpoint in the native nested
        # scroll panel. Centering an arbitrary field caused the previous failure.
        elements[anchor].evaluate(
            "(el) => el.scrollIntoView({block: 'center', inline: 'nearest', behavior: 'instant'})")
        settle_layout(page)
        boxes = [element.bounding_box() for element in elements]
        needed, _, fits = frame_plan(boxes, height)
        if fits and fields_fit(boxes, page.viewport_size):
            return boxes
        # If only preferred margins remain, the current image is acceptable.
        # Try centering first, then avoid repeated growth at the scroll limit.
        if fields_fit(boxes, page.viewport_size):
            return boxes
        if needed > height:
            page.set_viewport_size({'width': VIEWPORT['width'], 'height': needed})
            settle_layout(page)
        else:
            break
    boxes = [element.bounding_box() for element in elements]
    # At the end of a nested scroll container, resizing can move the
    # fields with the viewport and leave the preferred margin unattainable.
    # Accept the real visible group, not an arbitrary decorative margin.
    if fields_fit(boxes, page.viewport_size):
        return boxes
    raise ValueError(f'Cannot fit required field group: bounds={boxes}; viewport={page.viewport_size}')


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
        elements = (marker, *required)
        # HA can relayout a newly opened accordion after initial framing.
        # Retry the framing against the final measured layout, not the earlier
        # viewport coordinates. Never accept clipped required content.
        for attempt in range(4 if center else 1):
            if center:
                try:
                    frame_fields(page, elements)
                except ValueError as exc:
                    if attempt == 3:
                        raise ValueError(f'{name}: {exc}') from exc
                    continue
            settle_layout(page)
            boxes = [element.bounding_box() for element in elements]
            if fields_fit(boxes, page.viewport_size):
                settle_layout(page)
                boxes = [element.bounding_box() for element in elements]
                if fields_fit(boxes, page.viewport_size):
                    break
        else:
            boxes = [element.bounding_box() for element in elements]
        for element, bounds in zip(elements, boxes):
            viewport = page.viewport_size
            if not fields_fit([bounds], viewport):
                # Include only the known UI field label and geometry, not field values.
                label = element.inner_text(timeout=3000)
                raise ValueError(f'Required screenshot content outside viewport: {name}; '
                                 f'label={label!r}; bounds={bounds}; viewport={viewport}')
        path = self.directory / name
        options = {}
        if center:
            # Crop the actual rendered view to the measured section, preserving
            # the full horizontal context and space around the controls.
            # This also keeps separate sections distinct if scroll reaches its end.
            top = max(0, math.floor(min(box['y'] for box in boxes) - 88))
            bottom = min(page.viewport_size['height'],
                         math.ceil(max(box['y'] + box['height'] for box in boxes) + FRAME_BOTTOM))
            options['clip'] = dict(x=0, y=top, width=page.viewport_size['width'], height=bottom-top)
        page.screenshot(path=str(path), animations='disabled', caret='hide', scale='css', **options)
        guide, caption = EXPECTED[name]
        self.entries[name] = dict(file=name, guide=guide, caption=caption,
                                  route=urlsplit(page.url).path, viewport=page.viewport_size,
                                  sha256=hashlib.sha256(path.read_bytes()).hexdigest())
        if center:
            self.entries[name]['clip'] = options['clip']
        print(f'PASS: captured {name}; viewport={page.viewport_size}', flush=True)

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
                     'Parent notification devices',
                     ('Parent or caregiver person entities (linked to HA users)',
                      'Security alert notification devices')),
                    ('06-acknowledgment-settings.png', 'Acknowledgment', 'Undo window',
                     ('Early acknowledgment window',)),
                ):
                    if heading == 'Acknowledgment':
                        # Start from a fresh editor with the long notification
                        # accordion collapsed, rather than carrying its scroll
                        # position and layout transitions into this capture.
                        self.navigate(page, ha, '/config/automation/edit/live_ci_two')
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
