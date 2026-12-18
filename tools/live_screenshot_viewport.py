# SPDX-License-Identifier: GPL-3.0-or-later
"""Viewport checks for synthetic documentation screenshots."""
SCROLL_INTO_VIEW = """element => element.scrollIntoView({
    block: 'nearest', inline: 'nearest', behavior: 'instant'
})"""


def fits_viewport(bounds, viewport):
    """Require a nonempty target fully inside the screenshot's CSS viewport."""
    return bool(bounds and viewport
                and bounds['width'] > 0 and bounds['height'] > 0
                and bounds['x'] >= 0 and bounds['y'] >= 0
                and bounds['x'] + bounds['width'] <= viewport['width']
                and bounds['y'] + bounds['height'] <= viewport['height'])


def prepare_screenshot_target(target, viewport, verify_intersection):
    """Scroll only when needed; verify actual visibility and both viewport axes.

    Playwright's scroll_into_view_if_needed waits for stable element geometry
    even when an already visible HA component does not need scrolling. Use
    the DOM's immediate scroll operation only for out-of-frame content, then
    let the caller's Playwright viewport assertion wait for actual intersection.
    """
    target.wait_for(state='visible', timeout=60000)
    if not fits_viewport(target.bounding_box(timeout=10000), viewport):
        target.evaluate(SCROLL_INTO_VIEW, timeout=10000)
    verify_intersection(target)
    if not fits_viewport(target.bounding_box(timeout=10000), viewport):
        raise AssertionError('Required screenshot content does not fit viewport')
