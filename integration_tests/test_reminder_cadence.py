# SPDX-License-Identifier: GPL-3.0-or-later
"""Durable reminder claims use the real journal, never the mobile transport."""
from datetime import datetime, time, timedelta, timezone
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor

import pytest

from custom_components.ha_family_medication.command_policy import Context, Policy
from custom_components.ha_family_medication.profile_store import ProfileStore
from custom_components.ha_family_medication.runtime_coordinator import reconcile

NOW = datetime(2026, 1, 3, 7, tzinfo=timezone.utc)
PERIODS = {"morning": (time(7), time(7)), "evening": (time(20), time(20))}
POLICY = Policy("p1", frozenset({"member"}), frozenset(), frozenset())
ACTOR = Context("member", "phone")


def refresh(root, minutes=0, **kwargs):
    return reconcile(root, "p1", NOW + timedelta(minutes=minutes), PERIODS, timezone.utc,
                     include_actions=True, **kwargs)


def test_claim_persists_and_no_extra_writes_on_poll(tmp_path):
    first = refresh(tmp_path, trusted_start=NOW, claim_reminder=True)
    assert first["reminder_claimed"]
    store = ProfileStore(tmp_path, "p1")
    snap = store.read()
    assert "reminder_attempt" not in first["view"]
    assert snap["projection"]["reminder_attempt"]["attempted_at"] == NOW.isoformat()
    # Read and reconcile with new store instances (as on process restart).
    assert not refresh(tmp_path, 1)["reminder_claimed"]
    assert not refresh(tmp_path, 14, claim_reminder=True)["reminder_claimed"]
    assert store.read() == snap
    assert refresh(tmp_path, 15, claim_reminder=True)["reminder_claimed"]
    assert not refresh(tmp_path, 16, claim_reminder=True)["reminder_claimed"]


def test_dashboard_reads_cannot_claim(tmp_path):
    initial = refresh(tmp_path, trusted_start=NOW)
    assert initial["reminder"] and not initial["reminder_claimed"]
    assert "reminder_attempt" not in ProfileStore(tmp_path, "p1").read()["projection"]
    assert refresh(tmp_path, claim_reminder=True)["reminder_claimed"]


def test_snooze_resume_and_acknowledgment(tmp_path):
    first = refresh(tmp_path, trusted_start=NOW, claim_reminder=True)
    snoozed = refresh(tmp_path, 1, command=first["reminder"]["snooze"]["snooze15"],
                      policy=POLICY, context=ACTOR)
    assert snoozed["accepted"]
    assert not refresh(tmp_path, 15, claim_reminder=True)["reminder_claimed"]
    resumed = refresh(tmp_path, 16, claim_reminder=True)
    assert resumed["reminder_claimed"]
    assert resumed["reminder"]["action"] != first["reminder"]["action"]
    taken = refresh(tmp_path, 17, command=resumed["reminder"]["action"],
                    policy=POLICY, context=ACTOR)
    assert taken["accepted"]
    assert not refresh(tmp_path, 40, claim_reminder=True)["reminder_claimed"]
    assert "reminder_attempt" not in ProfileStore(tmp_path, "p1").read()["projection"]


def test_offline_rollover_only_claims_latest_due(tmp_path):
    refresh(tmp_path, trusted_start=NOW, claim_reminder=True)
    later = refresh(tmp_path, 13 * 60, claim_reminder=True)
    assert later["reminder_claimed"]
    assert later["reminder"]["period"] == "evening"
    assert later["view"]["periods"]["morning"]["status"] == "missed"


def test_pending_claim_recovered_without_duplicate(tmp_path):
    refresh(tmp_path, trusted_start=NOW)
    with patch("custom_components.ha_family_medication.profile_store.locked_update",
               side_effect=OSError("fictional interrupted commit")):
        with pytest.raises(OSError):
            refresh(tmp_path, claim_reminder=True)
    assert not refresh(tmp_path, 1, claim_reminder=True)["reminder_claimed"]
    assert refresh(tmp_path, 15, claim_reminder=True)["reminder_claimed"]


def test_concurrent_claims_only_one_wins(tmp_path):
    refresh(tmp_path, trusted_start=NOW)
    with ThreadPoolExecutor(max_workers=2) as pool:
        claims = list(pool.map(lambda _: refresh(tmp_path, claim_reminder=True)["reminder_claimed"], range(2)))
    assert sorted(claims) == [False, True]


def test_corrupt_attempt_fails_closed(tmp_path):
    refresh(tmp_path, trusted_start=NOW, claim_reminder=True)
    store = ProfileStore(tmp_path, "p1")
    snap = store.read()
    snap["projection"]["reminder_attempt"]["generation"] = True
    store.commit(snap["revision"], snap["projection"], [])
    with pytest.raises(ValueError, match="Invalid reminder attempt"):
        refresh(tmp_path, claim_reminder=True)


def test_zero_repeat_claims_initial_only_and_resumes_after_snooze(tmp_path):
    first = refresh(tmp_path, trusted_start=NOW, claim_reminder=True, reminder_minutes=0)
    assert first["reminder_claimed"]
    assert not refresh(tmp_path, 120, claim_reminder=True, reminder_minutes=0)["reminder_claimed"]
    later = refresh(tmp_path, 120, command=first["reminder"]["snooze"]["snooze15"],
                    policy=POLICY, context=ACTOR)
    assert later["accepted"]
    assert refresh(tmp_path, 135, claim_reminder=True, reminder_minutes=0)["reminder_claimed"]
    assert not refresh(tmp_path, 136, claim_reminder=True, reminder_minutes=0)["reminder_claimed"]
