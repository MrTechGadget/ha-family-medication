# SPDX-License-Identifier: GPL-3.0-or-later
"""Exercise the packaged durable cutover algorithm without enabling live edits."""
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from custom_components.ha_family_medication.command_policy import Context, Policy
from custom_components.ha_family_medication.profile_config import runtime_schedule
from custom_components.ha_family_medication.profile_store import ProfileStore
from custom_components.ha_family_medication.runtime_coordinator import reconcile


ZONE = ZoneInfo("UTC")
NOW = datetime(2026, 1, 3, 21, tzinfo=ZONE)
OLD = {"profile_id": "p1", "periods": {"morning": "07:00", "evening": "20:00"}}
NEW = {"profile_id": "p1", "periods": {"morning": "08:00", "evening": "20:00"}}


def run(root, profile=OLD, now=NOW, **kwargs):
    periods, identity = runtime_schedule(profile, ZONE)
    return reconcile(root, "p1", now, periods, ZONE, schedule_identity=identity,
                     include_actions=True, **kwargs)


def test_cutover_preserves_history(tmp_path):
    first = run(tmp_path, trusted_start=NOW-timedelta(hours=15))
    policy = Policy("p1", frozenset({"member"}), frozenset(), frozenset())
    context = Context("member", "phone")
    old_action = first["reminder"]["action"]
    acknowledged = run(tmp_path, command=old_action, policy=policy, context=context)
    assert acknowledged["accepted"]
    store = ProfileStore(tmp_path, "p1")
    before = store.archive.read_bytes()
    with pytest.raises(ValueError, match="identity mismatch"):
        run(tmp_path, NEW)
    migrated = run(tmp_path, NEW, migrate_schedule=True)
    assert migrated["view"]["periods"]["evening"]["status"] == "taken"
    assert store.archive.read_bytes() == before
    later = run(tmp_path, NEW, now=NOW+timedelta(hours=11), command=old_action,
                policy=policy, context=context)
    assert later["accepted"] is False
    assert later["view"]["periods"]["morning"]["due"] == "2026-01-04T08:00:00+00:00"


def test_cutover_unsettled_rejected(tmp_path):
    run(tmp_path, trusted_start=NOW-timedelta(hours=15))
    store = ProfileStore(tmp_path, "p1")
    before = store.read()
    history = store.archive.read_bytes()
    with pytest.raises(ValueError, match="outstanding"):
        run(tmp_path, NEW, migrate_schedule=True)
    assert store.read() == before
    assert store.archive.read_bytes() == history
