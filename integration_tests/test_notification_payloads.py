# SPDX-License-Identifier: GPL-3.0-or-later
"""Pure actionable notification payload tests; no mobile transport is called."""
import json

import pytest

from custom_components.ha_family_medication.command_policy import Denied, action_id, SNOOZE_ACTIONS
from custom_components.ha_family_medication.notification_payloads import (
    reminder_payload, escalation_payload, correction_payload,
    caregiver_update_payload, clear_payload,
)

OCCURRENCE = json.dumps(["fictional_child", "morning", "2026-01-03T07:00:00+00:00"],
                        separators=(",", ":"))


def reminder(generation=1, occurrence=OCCURRENCE):
    return {"action": action_id("acknowledge", occurrence, generation),
            "skip": action_id("skip", occurrence, generation),
            "snooze": {a: action_id(a, occurrence, generation) for a in SNOOZE_ACTIONS}}


def test_generic_reminder_preserves_exact_actions_and_default_critical():
    r = reminder()
    payload = reminder_payload(r)
    assert [a["action"] for a in payload["data"]["actions"]] == [
        r["action"], r["skip"], *r["snooze"].values()]
    assert payload["data"]["push"]["interruption-level"] == "critical"
    assert "fictional_child" not in payload["title"] + payload["message"] + payload["data"]["tag"]
    assert reminder_payload(r, critical=False)["data"]["push"]["interruption-level"] == "active"


def test_reminder_tag_stable_across_generation_changes_and_clear():
    first = reminder_payload(reminder(1))
    second = reminder_payload(reminder(3))
    assert first["data"]["tag"] == second["data"]["tag"]
    assert first["data"]["actions"] != second["data"]["actions"]
    assert clear_payload("reminder", reminder(3)["action"]) == {
        "message": "clear_notification", "data": {"tag": first["data"]["tag"]}}


def test_caregiver_updates_replace_escalation_without_actions():
    escalation = {"occurrence": OCCURRENCE, "action": action_id("parent_ack", OCCURRENCE, 0)}
    first = escalation_payload(escalation)
    assert first["data"]["actions"][0]["action"] == escalation["action"]
    for kind in ("resolution", "skipped"):
        update = caregiver_update_payload(kind, escalation)
        assert update["data"]["tag"] == first["data"]["tag"]
        assert update["data"]["actions"] == []
    assert first["data"]["tag"] != reminder_payload(reminder())["data"]["tag"]


def test_correction_separate_tag_and_clear():
    command = action_id("undo", OCCURRENCE, 2)
    correction = correction_payload({"occurrence": OCCURRENCE, "action": command})
    assert correction["data"]["actions"] == [{"action": command, "title": "Undo acknowledgment"}]
    assert correction["data"]["tag"] != reminder_payload(reminder())["data"]["tag"]
    assert clear_payload("correction", command)["data"]["tag"] == correction["data"]["tag"]


def test_reject_mixed_occurrences():
    r = reminder()
    other = OCCURRENCE.replace("fictional_child", "other_child")
    r["skip"] = action_id("skip", other, 1)
    with pytest.raises(Denied, match="Mixed"):
        reminder_payload(r)


def test_reject_wrong_action_kind():
    r = reminder()
    r["snooze"]["snooze15"] = r["action"]
    with pytest.raises(Denied, match="Unexpected"):
        reminder_payload(r)
