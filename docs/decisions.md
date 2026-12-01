# Approved functional design decisions

Status: accepted decisions; reference implementation maturity is tracked in [traceability](../tests/traceability.md). Live runtime validation remains pending.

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

Remaining: authorization and delivery failure handling, sensor freshness and durable-state reconciliation, runtime notification integration and archive writer coordination. D12–D21 settle the configuration defaults below.

Documentation license: [CC-BY-SA-4.0](../LICENSES/CC-BY-SA-4.0.txt).

## D11 — Native history plus JSONL (approved)

Originally approved native blueprint/helper state (storage portion superseded by D25), structured `family_medication_record` events, template sensors and Recorder, plus a local JSONL archive. Desired retention is 90 days. No custom integration required for the initial architecture. Recorder retention is global; do not automatically override the owner's settings. JSONL retention is independent. See [history design](history.md). One instance per person is approved in D12.

## Approved implementation defaults

| ID | Decision | Approved behavior |
|---|---|---|
| D12 | Blueprint instances | One per person, all three periods. |
| D13 | Early acknowledgment | 60 minutes by default. |
| D14 | Location timeout | 120 minutes by default. |
| D15 | Unanswered reminder interval | 15 minutes by default. |
| D16 | Undo window | 15 minutes by default. |
| D17 | Child skip | Notify configured parents immediately. |
| D18 | Critical alerts | Enabled by default, configurable. |
| D19 | Medication names | Hidden on lock screen by default. |
| D20 | Overdue resolution | Notify configured parents when overdue medication is acknowledged; enabled by default. |
| D21 | Recorder retention | Preserve existing global setting; JSONL retains 90 days. |

Defaults are configurable where appropriate. Parent alerts require a configured child and caregiver recipients. Resolution after an already-issued escalation is a distinct event, not another escalation. No global Recorder setting is changed.

### D22 — Development target (confirmed)

Home Assistant OS 2026.10.x. Retain native blueprint and 90-day JSONL; the originally approved helper storage is superseded by D25.
Proposed implementation: native shell_command bridge with locked archive operations.
DST policy (first valid minute for gap, first occurrence for repeated time) remains
an implementation assumption pending validation. No change to minimum blueprint version yet.

### D23 — Offline recovery (approved)
Restore the latest scheduled occurrence at startup; record earlier unresolved occurrences
as missed, preserving taken/skipped/missed history. Do not replay reminders for earlier
periods. Generate missing occurrences from a trusted persisted checkpoint using the
schedule applicable to that interval. On first installation or an unknown schedule
history, do not invent missed doses; flag the uncertainty for review. Replay must be
idempotent. The recovery timestamp is the observed reconciliation time, not a claim
about when medication was taken or missed.

### D24 — Overlapping acknowledgment windows (approved)
Reject a physical button acknowledgment when more than one occurrence is eligible,
including the current pending occurrence and a future occurrence in its early window.
Require explicit occurrence selection on phone or dashboard. Do not mark either taken
or show a green confirmation. A one-second hold remains required; never infer ingestion.

### D25 — Consolidated read-only profile state (approved)
One native read-only template sensor per profile exposes status and structured period attributes. The durable local profile store holds internal state, occurrence IDs, notification markers and recovery checkpoint. All changes pass through the validated coordinator; no writable per-period helpers are required. This supersedes the helper-storage portions of D11, D22 and D23 while preserving native history, Recorder policy, 90-day JSONL retention, scheduling and recovery behavior. Five family profiles require five profile sensors; optional shared history sensor is separate. Startup invalidation, freshness watchdog, and live HAOS validation remain required.

### D26 — Documentation website (approved)
Plan a public MkDocs documentation site using Material for MkDocs, hosted on GitHub Pages. Repository Markdown remains the canonical source; preserve component licensing and never publish household data. Add a pinned documentation toolchain, strict build and link/diagram validation before enabling deployment. Publish versioned release documentation and clearly label development previews. Site configuration and deployment are future work, not a current release or enabled service.

### D27 — Native-first architecture and simplicity (approved)
Prioritize native Home Assistant and ESPHome capabilities over custom infrastructure. Reliability, maintainability and ease of installation take precedence over enterprise-grade security controls. Introduce custom components only when native capabilities cannot reasonably satisfy an approved functional requirement. Prefer native blueprints, automations, Companion App actions, entity triggers and encrypted ESPHome API. Use occurrence-specific action identifiers, configured caregiver mappings, available native identity context and durable state validation; do not build signed action tokens, custom authentication or signing-key infrastructure. Preserve D01–D26, including one read-only profile sensor, durable history, offline recovery and rejection of ambiguous or stale acknowledgments. Document platform identity limitations rather than claim unverified guarantees. See [simplification review](simplification-review.md).

Timed snooze options (owner-approved update): 15, 30 and 60 minutes. The separate D14 location fallback remains 120 minutes by default; escalation timing remains independent of snooze.
