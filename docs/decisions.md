# Approved functional design decisions

Status: accepted for implementation; not implemented or runtime-tested.

| ID | Decision | Approved behavior |
|---|---|---|
| D01 | Early acknowledgment | Allow within a configurable early window. |
| D02 | Missed medication | Mark the previous unacknowledged period missed when the next period becomes due; activate the next period separately. |
| D03 | Physical button | Hold for one second. |
| D04 | Parent escalation delay | Default 30 minutes after scheduled due time; configurable per period. |
| D05 | Parent escalation frequency | Notify once per dose occurrence, not once per repeat reminder. |
| D06 | Location timeout | Resume reminders after a configurable timeout. |
| D07 | Undo | Allow undo through phone and dashboard. |
| D08 | Medication identification | Optional medication names for each period; acknowledgment remains period-level. |
| D09 | Skipped medication | Record separately from missed or taken. |
| D10 | Parent confirmation | Allow parents to confirm on behalf of a child, recording acknowledgment source. |

## Implementation guardrails (proposed details)

- Early acknowledgment targets only a unique eligible occurrence. Never select a dose by guesswork; no automatic catch-up or double-dose advice. A zero-minute early window disables early acknowledgment.
- Roll over at the next enabled period, including across midnight; preserve the previous record and never silently change skipped or acknowledged to missed.
- Persist a per-occurrence escalation marker independently of snooze or arrival deferral. Cancel unsent escalation on acknowledgment; do not resend an already-issued escalation after restart or undo. Delivery is best effort, not proof that a parent received an alert.
- Undo must target the exact occurrence and retain the original acknowledgment plus correction metadata. Reconcile against the current schedule; never reopen a previous dose as the current one. If escalation is still unsent and the dose remains eligible, reevaluate its deadline.
- Skipping is an explicit recorded action, not a recommendation to skip; stop reminders for that occurrence. Record actor where verifiable, timestamp and channel for confirmations and corrections. Restrict parent confirmation to configured caregivers as far as platform identity permits; document identity limitations.
- Medication names are optional local configuration, excluded from examples and public Git; default lock-screen content should be generic.

## Still to resolve

Exact early-window default and allowed range, undo window and authorization, skip interaction and caregiver notification policy, escalation delivery failure handling, helper provisioning, and one-blueprint-per-person versus per-period architecture. Keep the existing per-period scaffold until that architecture decision is explicitly settled.

Documentation license: [CC-BY-SA-4.0](../LICENSES/CC-BY-SA-4.0.txt).

## D11 — Native history plus JSONL (approved)

Use native blueprint/helper state, structured `family_medication_record` events, template sensors and Recorder, plus a local JSONL archive. Desired retention is 90 days. No custom integration required for the initial architecture. Recorder retention is global; do not automatically override the owner's settings. JSONL retention is independent. See [history design](history.md). Blueprint instance granularity remains undecided.
