# Privacy and data handling

Use opaque local profile IDs, not real names, in examples and filenames. Medication names are optional local configuration, hidden from lock-screen notifications by default. No telemetry or external database is planned; HA Companion delivery may use external infrastructure.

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

Before release, test default payloads, log redaction, backup restore and unauthorized access. No claim of regulatory compliance or verified ingestion is made.

Documentation: [CC-BY-SA-4.0](../LICENSES/CC-BY-SA-4.0.txt).
