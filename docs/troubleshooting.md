# Troubleshooting the software preview

This guide is for eventual fictional-data HAOS testing, not a validated live deployment. Stop testing on any uncertain acknowledgment or incorrect occurrence. Disable the affected profile's automation, retain evidence and use [backup and recovery](backup-recovery.md). Never delete a pending journal to clear an error.

| Symptom | What to check |
| --- | --- |
| Blueprint unavailable | Canonical file path, package configuration, automation reload and HA configuration validation |
| Sensor missing | Generated package is included, no duplicate unique ID, actual entity ID matches dashboard |
| Sensor unavailable | Profile enabled only during test, shell command response, synthetic opt-in, trusted checkpoint, matching schedule identity and clock |
| View stops refreshing | 30-second heartbeat, original 90-second lease and 30-second expiry polling; check automation errors and queue pressure |
| History unavailable | Archive readability, healthy sensor lease and matching runtime root; do not infer an empty archive |
| Phone notification missing | Selected Companion device, notification adapter loaded, Companion registration, device permissions, Focus, network and HA automation trace |
| Phone action rejected | Linked HA user, authorized member/caregiver, exact occurrence and generation, eligibility or undo expiry |
| Dashboard action rejected or status unchanged | Check the displayed local date, matching canonical sensor ID, fresh lease, selected period/day/action, mapped native user, and undo expiry. Verify the updated status and trace; a tap alone does not prove acceptance. |
| Snooze/arrival not resumed | Correct person and destination state, unique zone names, timeout, next-occurrence rollover and heartbeat |
| Parent alert missing | Escalation enabled, delay override, recipient list, prior issuance marker and notification error |
| Security alert | Verify status independently, identify the HA account in the persistent notification and private security audit, review native traces and caregiver routing; do not automatically undo medication status. |
| Schedule change rejected | Expected fail-closed behavior; use the explicit offline cutover procedure |
| Long downtime rejected | Initial checkpoint limit seven days; initialized known schedule limit 90 days; uncertain history requires review |

The preview's durable files are under /config/medication_history/transport_preview, not the separate example archive root. Shared history and profile state are authoritative; sensor attributes and notifications are not. Preserve the state directory and journal intact. Review automation traces and Core logs locally, using fictional data; redact user IDs, notification targets and labels before sharing.

If a notification fails after the state was committed, the acknowledgment may still be recorded. Verify the fresh dashboard and private history before retrying. Escalation, skip and resolution issuance are at most once per occurrence; there is no confirmed-delivery retry guarantee. A stale notification may remain visible but cannot validly replay an already consumed generation.

## Safe stop

Disable all project automations and stop project archive writers, if any. Do not manually invoke commands during recovery. If rollback is necessary, restore matching software/configuration and state from the same backup while writers are stopped. Verify pending journals recover and fresh sensor views are republished before resuming fictional tests. Do not restore an older state alone while leaving newer archive data in place.

Documentation: [CC-BY-SA-4.0](../LICENSES/CC-BY-SA-4.0.txt).
