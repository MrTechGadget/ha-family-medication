# Architecture

```mermaid
flowchart TD
    I[iOS Companion apps] <-->|Notifications and actions| H[Home Assistant medication engine]
    Z[Person and zone entities] --> H
    D[Dashboards] <--> H
    E[ESPHome five-button station] <-->|Encrypted native API| H
    H --> P[Parent alerts]
    H <--> S[Persistent dose state and history]
```

Home Assistant is authoritative. Native blueprint/packages with one read-only profile sensor (D25) and a private durable profile store. No HACS or external database required as a design goal, not a verified capability.

## Native-first architecture (D27)

Use standard HA and ESPHome capabilities whenever practical. Keep the existing small local persistence/state engine only where native features cannot meet durable recovery and history requirements. No custom authentication, signed notification tokens or signing-key management. Prefer native action events and exact occurrence validation. See [simplification review](simplification-review.md).

## State model
Each profile/period/scheduled occurrence has a unique dose ID, due timestamp, status, next reminder timestamp, escalation deadline, optional destination, persistent escalation-issued marker, correction history and acknowledgment metadata (time, actor where verifiable, channel). Keep historical missed doses distinct from new doses. Restore state on restart and reconcile overdue deadlines without replaying duplicate alerts. Use local timezone and test DST.

Canonical engine states: scheduled, due, snoozed, waiting_for_location, taken, missed, skipped. Disabled is configuration, overdue is derived, and taken means acknowledged. See [state machine](state-machine.md). Escalation is independent of snooze. Mark an unresolved previous period missed when the next enabled period becomes due; do not automatically suggest taking late doses. Acknowledgment is idempotent and must target the correct occurrence. Reject stale or mismatched notification actions. Validate sender where platform metadata supports it; otherwise document limits. Use unique notification tags per occurrence; clear on acknowledgment where supported.

Physical button: require a one-second hold; allow configurable early acknowledgment and acknowledge only a single eligible, unambiguous occurrence. If multiple are eligible, do not guess; indicate ambiguity and require phone/dashboard selection. Duplicate presses are harmless. Confirm green only after Home Assistant accepts the action. On disconnect or stale data show fault, not green; do not replay offline presses automatically.

Location: trigger on arrival of the assigned person at selected zone; reconcile current location after restart; use configurable timed fallback if already there or tracking unavailable. Presence is best effort.

Parent alerts describe lack of acknowledgment, not proven missed ingestion. Send one escalation per occurrence, default 30 minutes after due time, independent of snooze. Parents may open the dashboard or confirm with actual knowledge; record source. Undo through phone/dashboard must target the original occurrence and retain correction history. Explicit skips remain separate from missed doses. Protect private information in notifications, logs and backups. Dashboard visibility is not authorization.

See [approved functional decisions](decisions.md) for detailed guardrails and unresolved implementation choices.

## Blueprint distribution contract

Use one reusable automation blueprint instance per person with three independent period slots. Five instances cover the family. One serialized mutation path per profile coordinates the three slots and physical button. Keep the canonical blueprint path and input keys stable; see the [import and upgrade guide](../home-assistant/README.md). The initial blueprint is an inert UI schema scaffold, not the state engine.

## Development prototype

The reference engine in `home-assistant/state_engine.py` models occurrence transitions with explicit UTC timestamps and versioned JSON snapshots. The native read-only sensor projection is approved; live transport implementation is pending. The prototype assumes authorized requests and ordered, pre-generated occurrences; it is not an authentication boundary or durable database. Escalation issuance is a state marker, not delivery confirmation.


D11 and D25 select durable profile state, native read-only sensors, structured events/Recorder plus JSONL. See [history design](history.md) for the event contract and runtime limitations.

### HAOS runtime development

Development target: HAOS 2026.10.x. Proposed native shell-command archive bridge
uses one advisory lock for append and prune, a fixed path under `/config`, and
base64 JSON transport. The File writer is an alternative, not a concurrent writer.
The scheduling reference computes local weekday/weekend times with a proposed
DST policy: first occurrence of repeated time, first valid minute after a gap.
Identical due instants are rejected; overlapping early windows still need runtime
resolution. These are engineering proposals, not medication dosing advice.
Next: native blueprint minute tick/startup reconciliation, occurrence IDs, sensor
freshness checks and acknowledgment commands. Do not activate real reminders
until integration tests pass. Archive and durable snapshot recovery use a write-ahead journal; native event delivery remains separate.

## Recovery contract (D23–D24)
The private per-profile snapshot stores an ISO UTC recovery checkpoint.
It must only advance after reconciled state changes and durable history records
have been accepted. An empty or invalid checkpoint is not permission to
backfill arbitrary history. Schedule changes require reconciliation under the old
schedule before switching, or an explicit uncertainty indication if unavailable.
The reference `recovery_reference.py` stages all schedule additions before committing
in-memory changes, then reconciles in chronological order. It preserves prior terminal
states, resumes the current eligible period, and does not emit historical reminders.
It includes the future early window when generating candidate occurrences. Physical
commands require exactly one eligible occurrence; explicit phone/dashboard commands
must carry a valid occurrence ID. No successful station feedback until persisted
acknowledgment. The durable journal and profile store address archive/state replay; a verified sensor
publication and notification outbox protocol is still needed.

See [read-only sensor projection](sensor-projection.md) for D25.

## Component and transaction boundaries

```mermaid
flowchart TD
    B[Native per-profile blueprint] --> C[Serialized coordinator]
    C --> E[Reference state engine]
    E --> J[Write-ahead intent]
    J --> A[Shared JSONL archive]
    A --> S[Durable profile snapshot]
    S --> V[Sanitized profile view]
    V --> T[Native template sensor]
    C --> N[Future notification transport]
```

```mermaid
sequenceDiagram
    participant C as Coordinator
    participant J as Journal
    participant A as Archive
    participant S as Snapshot
    participant V as Sensor transport
    C->>J: Persist validated intent
    J->>A: Append idempotent history
    J->>S: Persist revision and checkpoint
    J->>J: Clear completed intent
    C->>V: Publish fresh sanitized view
    V-->>C: Verify publication (planned)
    Note over C,V: No confirmation on failure or stale view
```

See [interfaces](interfaces.md), [threat model](threat-model.md), and [backup recovery](backup-recovery.md). The coordinator and transport are planned; persistence components are reference implementations.
