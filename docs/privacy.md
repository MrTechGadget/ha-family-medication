# Privacy and data handling

Use opaque local profile IDs, not real names, in examples and filenames. Medication names are optional local configuration, hidden from lock-screen notifications by default. No telemetry or external database is planned; HA Companion delivery may use external infrastructure.

## Original blueprint data handling

| Data | Location | Retention / exposure |
|---|---|---|
| Schedule and recipients | HA configuration | Owner-controlled; included in backups |
| Active state, checkpoint, actors, notice markers | Private profile files | Active state only; backup policy separate |
| Acknowledgment events | Private JSONL | 90-day recorded-time retention target |
| Security audit metadata (account ID, role, profile, time, context) | Private security JSONL | 90 days, pruned on subsequent audit writes; no raw command or medication labels |
| Status and relevant timestamps | Read-only HA sensor | Recorder policy unchanged; accessible to permitted HA users |
| Native history events | HA event bus and optional Recorder sensor | May contain actor/source; existing HA retention applies |
| Notification content | Companion app / phone | Generic by default; device and provider retention outside project control |

Keep runtime files outside www, restrict filesystem and HA access, encrypt backups where supported, redact diagnostics and never commit real data. Review Recorder exclusions and retention with the owner; do not silently modify global policy. Deleting JSONL does not delete Recorder, notifications or backups. Dashboard hiding is not access control.

## Native integration data handling

The replacement preview stores profile configuration in HA config entries and durable medication state and local JSONL history under the integration-specific private `.storage/ha_family_medication_preview/` entry directory. It has no automatic legacy data import. It does not publish individual status to shared HA entity state or return raw archive records through the dashboard status API. The scoped status response includes at most ten relevant history rows with period, action, scheduled/recorded timestamps and source, not actor IDs or event identifiers. Profile discovery reveals only authorized opaque profile IDs. Only explicitly mapped members and caregivers can request a profile's sanitized status and eligible dashboard selections, including through direct WebSocket access. Authorization is rechecked during and after reconciliation. Administrators retain their inherent control of HA configuration and host data; this is not a security boundary against trusted Python code or a compromised administrator.

Detected identity denials currently create a generic persistent Repairs issue and log the actor's HA user ID when available. Unlike the original blueprint, a separate native security JSONL audit is not implemented. Generic security alerts may be sent to configured Companion App devices owned by mapped active HA administrators. Actor identity and profile data are excluded from notification content and shared Repairs data. The generic service call can be visible on the HA event bus. Delivery attempts are rate-limited in memory and physical delivery remains unverified; fictional personal reminder delivery is now under test; no real medication use is approved. The synthetic mobile action listener authorizes the HA event context's mapped account and current configured Companion registration; it does not trust payload identity fields or prove physical phone origin. Authorized equivalent HA events may be recorded with the phone action channel. The new pure notification builder uses generic title/message text and opaque hashed occurrence tags; actionable payload metadata still contains opaque profile and occurrence identifiers. Personal fictional reminder and caregiver escalation payloads are connected to timer dispatch; generic resolution and skip follow-up, personal clearing and phone correction are under test. Correction notices are scoped to the original acknowledging account; undo cleanup resolves that account from the durable acknowledgment history. The native 90-day archive behavior is covered by ported tests; backup and retention on HAOS remain unverified.

Before release, test default payloads, log redaction, backup restore and unauthorized access. No claim of regulatory compliance or verified ingestion is made.

Documentation: [CC-BY-SA-4.0](../LICENSES/CC-BY-SA-4.0.txt).

The internal actionable transport keeps the native webhook identifier within the existing Companion notification object rather than passing it through HA service-call events. It has no public send endpoint. Current account and device ownership are checked before submission, but already-submitted notifications cannot be recalled. This adapter is connected to fictional personal scheduled reminders and configured caregiver escalation and committed skip/resolution updates only.

The private profile projection may contain a bounded current-generation reminder attempt marker (occurrence, generation and attempted timestamp). It is never exposed in dashboard status. It is not evidence of receipt and is removed when that generation is no longer due.

Optional fictional location deferral reads native Person account mapping and zone membership only, not coordinates. Configured zone identifiers and the selected destination are stored in private configuration/state; location action identifiers and zone friendly names may be visible in notifications. No separate tracking or location history is introduced. Presence is reported by Home Assistant and is not independently verified.

The private cleanup ledger tracks at most 32 attempted occurrence tags per profile, including the original acknowledging account for phone correction notices. These records are not delivery receipts and are excluded from public status/history responses. Cleanup routes only to currently configured and authorized accounts; removed targets are not contacted.
