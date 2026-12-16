# SPDX-License-Identifier: GPL-3.0-or-later
"""Pure Companion payload preparation; no scheduling or network side effects."""
from hashlib import sha256

from .command_policy import Denied, SNOOZE_ACTIONS
from .mobile_actions import parse_action


def _occurrence(command, expected_action):
    _, action = parse_action(command)
    if action != expected_action:
        raise Denied("Unexpected notification action")
    return command.split(":", 3)[3]


def _tag(kind, occurrence):
    # Keep replacement/clearing stable through generation changes and avoid
    # putting profile identifiers or scheduled times in notification tags.
    return "FM:" + kind + ":" + sha256(occurrence.encode("utf-8")).hexdigest()


def _button(command, expected_action, occurrence, title):
    if _occurrence(command, expected_action) != occurrence:
        raise Denied("Mixed notification occurrences")
    return {"action": command, "title": title}


def _payload(title, message, kind, occurrence, *, critical=False, actions=()):
    if type(critical) is not bool:
        raise ValueError("Invalid critical alert preference")
    return {
        "title": title,
        "message": message,
        "data": {
            "tag": _tag(kind, occurrence),
            "push": {"interruption-level": "critical" if critical else "active"},
            "actions": list(actions),
        },
    }


def reminder_payload(reminder, *, critical=True, location_labels=None):
    """Build a generic fictional reminder from committed coordinator output."""
    occurrence = _occurrence(reminder["action"], "acknowledge")
    if set(reminder["snooze"]) != set(SNOOZE_ACTIONS):
        raise Denied("Invalid snooze selection")
    buttons = [_button(reminder["action"], "acknowledge", occurrence, "Acknowledge test"),
               _button(reminder["skip"], "skip", occurrence, "Mark test skipped")]
    for action in SNOOZE_ACTIONS:
        buttons.append(_button(reminder["snooze"][action], action, occurrence,
                               "Snooze " + action[6:] + " min"))
    for zone, label in (location_labels or {}).items():
        if zone in reminder.get("locations", {}):
            buttons.append(_button(reminder["locations"][zone], "arrive@" + zone,
                                   occurrence, "Remind at " + label))
    return _payload("Synthetic medication test",
                    "A fictional reminder is due. This is not a medication instruction.",
                    "reminder", occurrence, critical=critical, actions=buttons)


def escalation_payload(escalation, *, critical=True):
    """Prepare a caregiver confirmation; dispatch must separately authorize recipients."""
    occurrence = _occurrence(escalation["action"], "parent_ack")
    if escalation["occurrence"] != occurrence:
        raise Denied("Mixed escalation occurrences")
    return _payload("Synthetic caregiver test",
                    "A fictional reminder is unacknowledged. Review Home Assistant.",
                    "caregiver", occurrence, critical=critical,
                    actions=[_button(escalation["action"], "parent_ack", occurrence,
                                     "Confirm test acknowledgment")])


def correction_payload(correction):
    occurrence = _occurrence(correction["action"], "undo")
    if correction["occurrence"] != occurrence:
        raise Denied("Mixed correction occurrences")
    return _payload("Synthetic acknowledgment recorded",
                    "Use Undo if this test acknowledgment was incorrect.",
                    "correction", occurrence,
                    actions=[_button(correction["action"], "undo", occurrence,
                                     "Undo acknowledgment")])


def caregiver_update_payload(kind, notice, *, critical=True):
    """Replace escalation with a generic resolution or skip notice."""
    if kind not in ("resolution", "skipped"):
        raise ValueError("Invalid caregiver update")
    occurrence = notice["occurrence"]
    # Validate canonical occurrence format via the same action parser.
    _occurrence("FM:parent_ack:0:" + occurrence, "parent_ack")
    message = ("A previously escalated fictional reminder was acknowledged."
               if kind == "resolution" else
               "A fictional reminder was explicitly marked skipped.")
    return _payload("Synthetic caregiver update", message + " Review Home Assistant.",
                    "caregiver", occurrence, critical=critical if kind == "skipped" else False)


def clear_payload(kind, command):
    """Clear by stable occurrence tag, regardless of action generation."""
    if kind not in ("reminder", "caregiver", "correction"):
        raise ValueError("Invalid notification kind")
    parse_action(command)
    return {"message": "clear_notification",
            "data": {"tag": _tag(kind, command.split(":", 3)[3])}}
