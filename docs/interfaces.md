# Interfaces and versioning

Reference contracts exist; live commands and authorization are not implemented.

| Interface | Contract |
|---|---|
| Profile ID | Lowercase letter followed by up to 23 lowercase letters, digits or underscores |
| Occurrence ID | Compact JSON array of profile, period and canonical UTC due timestamp |
| Snapshot | Version 1, profile, integer revision, projection; revision zero is uninitialized |
| Projection | checkpoint and slots; period status, occurrence, due, resume, acknowledged, destination, actor/source and notice flags |
| Profile view event | family_medication_profile_view; schema_version, profile, revision, state, periods, healthy |
| Invalidation event | family_medication_profile_invalidated; profile routing key |
| History event | family_medication_record; see [history](history.md) |
| Sensor unique ID | family_medication_<profile>_v1; actual entity ID depends on HA registry |

The view exposes only status and relevant UTC timestamps per period. Aggregate state is informational. Healthy in the reference view means initialized, not a verified freshness guarantee. Consumers must not infer ingestion or authorize commands from a view.

Native commands bind profile, action, exact occurrence and current durable history generation; use native identity context where available. Station requests must resolve exactly one eligible occurrence. Do not accept actor assertions from arbitrary event payloads. Define error codes and notification action encoding in the runtime PR, not here.

Keep schema versions explicit; reject unknown versions, preserve stable blueprint input keys and document migrations. See [sensor projection](sensor-projection.md) and [state machine](state-machine.md).

Documentation: [CC-BY-SA-4.0](../LICENSES/CC-BY-SA-4.0.txt).

The freshness reference adds `published_at` and `expires_at` to a view envelope, both UTC ISO timestamps, with a 90-second maximum lease (exactly 90 seconds in the reference). Live transport must invalidate on startup/reload and enforce expiry independently; neither timestamps nor `healthy` authorize commands.

The generated native sensor preview retains the original published_at and expires_at attributes only while the view passes lease validation. It reevaluates every 30 seconds, never extends the lease on a tick and clears stale attributes. Live integration and station watchdog validation remain pending.

Timing defaults are centralized in freshness.py. Heartbeat target: 30 seconds; HA polling: 30 seconds; planned native ESPHome API reboot timeout: 30 seconds. These constants do not activate the coordinator or firmware.

Coordinator preview: reconcile(root, profile, now, periods, zone, trusted_start, early_minutes) returns a sanitized lease envelope after serialized reconciliation and persistence. The private snapshot adds an engine JSON string retaining active occurrence histories. Initial reconciliation requires a trusted checkpoint; the caller must establish unchanged historical schedules. No command endpoint or live event emission is enabled.

Synthetic transport: reconcile_bridge.py accepts only a validated opaque profile ID on the command line, loads a private local JSON schedule, and emits one sanitized JSON view on stdout with exit code zero, or a generic error on stderr with nonzero exit. The generated automation serializes each profile's calls and event emission in single mode, using fixed commands and explicitly selected public event fields. Schedule identity is persisted privately; changes or gaps longer than seven days fail closed pending review. These are preview constraints, not final recovery policy. Live authorization and cross-publisher ordering remain pending.

Reference native action contract: FM:action:generation:occurrence, where occurrence is the canonical compact JSON occurrence ID and generation is the current length of its durable transition history. Actions are acknowledge, skip and undo. The coordinator checks exact occurrence, history generation, eligibility, configured profile and native caller context. Accepted transitions advance generation atomically; duplicates after acknowledgment or undo cannot act on the changed state. A rejected action may be retried while its generation and eligibility remain valid. No custom request IDs, command TTLs, replay ledger, signing keys or tokens are needed. Station commands additionally require a trusted hold of at least one second and a unique eligible target. Optional include_actions returns private candidate action IDs separately from the sanitized view; callers must still check eligibility. No live ingress is enabled. This replaces the pre-alpha command envelope; old synthetic receipts are ignored and removed on the next successful reconciliation.

Native synthetic blueprint uses the shared family_medication_native_preview shell action with a validated profile and base64 JSON containing action, user, periods and early_minutes. Blueprint schedule inputs override preview JSON schedule values. Response contains view, accepted and reminder; only the view is published to the sensor. Original event context user_id is required for acknowledgment; preview assumes trusted household users, not per-profile caregiver enforcement. No real medication deployment.

Native synthetic action identifiers additionally support snooze15, snooze30 and snooze60. The durable engine records the initiating actor/channel, sets resume_at and advances history generation. The bridge reminder now includes period, anchor (most recent due transition), acknowledgment action and snooze action mapping. The blueprint uses anchor-relative repeat timing and clears the original acknowledgment tag on accepted snooze. A snooze has no effect on the independent escalation deadline. Notification delivery remains best effort.

Location preview extends native actions with arrive@zone.entity, bound to the existing occurrence and history generation. The blueprint supplies configured destination IDs, observed presence among those zones and the fallback duration. The private engine stores the selected destination; the public view does not expose it. Reconciliation resumes only the current waiting occurrence when matching presence is observed or its fallback expires. If arrival and selection coincide, resume immediately. No coordinates or location history are sent to the bridge. Presence matching uses native person state and zone names; unavailable or ambiguous matches are treated as unknown. HAOS testing remains required.

Synthetic escalation uses a map of per-period delay minutes, with an empty map disabling issuance. The blueprint retains the shared 30-minute default and adds optional period overrides (zero inherits default). The coordinator evaluates the current occurrence after reconciliation and command processing, persists the existing escalation marker before returning a one-time escalation payload, and leaves reminder action generation and cadence unchanged by issuance. Native notify actions fan out to configured parents. This is at-most-once attempted dispatch, not a delivery guarantee; interruption after persistence but before dispatch can lose an alert.

Resolution preview: an accepted acknowledgment of a previously escalated occurrence sets its durable resolution_notice_issued flag when resolution notifications are enabled and recipients configured. The bridge returns a one-time resolution payload after persistence. The native notification replaces the escalation tag with an acknowledgment message, not a claim of ingestion. No alert is sent merely because a reminder is late, or for a historical occurrence. The marker survives undo and restart. At-most-once issuance has the same persistence-to-dispatch loss window as escalation.

Synthetic phone skip and undo reuse the existing occurrence-specific action contract. Explicit skip stops reminders and, if configured with parent recipients, persists a once-only skip notice marker before dispatch. Acknowledgment returns a correction action and expiration timestamp; zero undo minutes disables correction. Undo restores the eligible occurrence without deleting original history or reissuing a previously issued escalation or resolution. Old action IDs are rejected. The phone correction notification may remain visible after expiry, but the engine rejects expired commands. Dashboard correction controls remain pending.

Native critical alert preference (D18): the blueprint sends push.interruption-level critical when enabled, otherwise active, on scheduled/resumed reminders, parental escalation and explicit skip alerts. Correction and resolution confirmations and clear-notification commands remain ordinary. This uses the Companion App's native payload, not a delivery service; iOS permission and actual device behavior must be validated. See [Companion critical notifications](https://companion.home-assistant.io/docs/notifications/critical-notifications/). Synthetic messages remain generic test notices; medication name display is not implemented yet.

Parent confirmation preview uses native linked person user IDs: the configured profile person identifies the member, and selected caregiver person entities identify authorized caregivers. The blueprint supplies these IDs from HA configuration, not notification payload. Parent escalation actions bind the exact occurrence and count of prior taken transitions so they survive deferrals but cannot be reused after acknowledgment and undo. Only configured caregivers may use parent_ack; the stored actor is the actual HA user ID and source is phone. Ordinary profile actions accept mapped members or caregivers. The bridge retains a permissive compatibility mode for older synthetic callers that omit member_ids; the current blueprint always provides explicit mappings. Native user context and person user_id attribute rendering require HAOS validation. No custom login or signed tokens.
