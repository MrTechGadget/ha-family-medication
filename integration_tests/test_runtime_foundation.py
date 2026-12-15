# SPDX-License-Identifier: GPL-3.0-or-later
import sys
import unittest
import tempfile
import json
from datetime import datetime, timezone, timedelta
from pathlib import Path
from custom_components.ha_family_medication.freshness import envelope, fresh, LEASE_SECONDS
from custom_components.ha_family_medication.profile_store import ProfileStore


class RuntimeFoundationTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime.now(timezone.utc)
        self.snapshot = dict(version=1, profile='p1', revision=1,
                             projection=dict(checkpoint=self.now.isoformat(), slots={}))

    def test_lease_boundary(self):
        view = envelope(self.snapshot, self.now)
        self.assertTrue(fresh(view, 'p1', self.now))
        self.assertTrue(fresh(view, 'p1', self.now + timedelta(seconds=LEASE_SECONDS-1)))
        self.assertFalse(fresh(view, 'p1', self.now + timedelta(seconds=LEASE_SECONDS)))

    def test_future_and_cross_profile(self):
        view = envelope(self.snapshot, self.now)
        self.assertFalse(fresh(view, 'p1', self.now - timedelta(seconds=1)))
        self.assertFalse(fresh(view, 'p2', self.now))

    def test_malformed_and_unhealthy(self):
        view = envelope(self.snapshot, self.now)
        for key, value in [('healthy', 'true'), ('revision', True), ('expires_at', 'bad'),
                           ('published_at', '2026-01-01T00:00:00'), ('schema_version', True)]:
            self.assertFalse(fresh(dict(view, **{key: value}), 'p1', self.now))
        self.assertFalse(fresh({}, 'p1', self.now))
        self.assertFalse(fresh(None, 'p1', self.now))

    def test_extended_lease_rejected(self):
        view = envelope(self.snapshot, self.now)
        view['expires_at'] = (self.now + timedelta(hours=1)).isoformat()
        self.assertFalse(fresh(view, 'p1', self.now))

    def test_uninitialized(self):
        view = envelope(dict(version=1, profile='p1', revision=0, projection={}), self.now)
        self.assertFalse(fresh(view, 'p1', self.now))
