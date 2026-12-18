# SPDX-License-Identifier: GPL-3.0-or-later
"""Regression checks for the native screenshot capture geometry helper."""
import unittest
from unittest.mock import Mock

from tools.live_screenshot_viewport import fits_viewport, prepare_screenshot_target


class ScreenshotViewportTests(unittest.TestCase):
    viewport = {'width': 1440, 'height': 1050}
    visible = {'x': 450, 'y': 350, 'width': 500, 'height': 400}

    def test_visible_target_does_not_scroll_or_require_stability(self):
        target = Mock()
        target.bounding_box.return_value = self.visible
        verify_intersection = Mock()
        prepare_screenshot_target(target, self.viewport, verify_intersection)
        target.wait_for.assert_called_once_with(state='visible', timeout=60000)
        target.evaluate.assert_not_called()
        target.scroll_into_view_if_needed.assert_not_called()
        verify_intersection.assert_called_once_with(target)

    def test_offscreen_target_scrolls_and_rechecks_geometry(self):
        target = Mock()
        target.bounding_box.side_effect = [{**self.visible, 'y': 1150}, self.visible]
        verify_intersection = Mock()
        prepare_screenshot_target(target, self.viewport, verify_intersection)
        target.evaluate.assert_called_once()
        self.assertIn('scrollIntoView', target.evaluate.call_args.args[0])
        target.scroll_into_view_if_needed.assert_not_called()
        verify_intersection.assert_called_once_with(target)
        self.assertEqual(target.bounding_box.call_count, 2)

    def test_target_still_clipped_after_scroll_is_rejected(self):
        target = Mock()
        target.bounding_box.return_value = {**self.visible, 'x': 1000}
        with self.assertRaisesRegex(AssertionError, 'does not fit viewport'):
            prepare_screenshot_target(target, self.viewport, Mock())

    def test_hidden_or_empty_bounds_are_rejected(self):
        self.assertFalse(fits_viewport(None, self.viewport))
        self.assertFalse(fits_viewport({**self.visible, 'width': 0}, self.viewport))
        self.assertFalse(fits_viewport({**self.visible, 'x': -1}, self.viewport))
        self.assertFalse(fits_viewport({**self.visible, 'y': -1}, self.viewport))

    def test_intersection_failure_is_not_suppressed(self):
        target = Mock()
        target.bounding_box.return_value = self.visible
        with self.assertRaisesRegex(AssertionError, 'Clipped by container'):
            prepare_screenshot_target(target, self.viewport,
                                      Mock(side_effect=AssertionError('Clipped by container')))
