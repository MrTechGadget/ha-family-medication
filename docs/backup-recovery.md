# Backup and recovery

Development policy; validate on HAOS before use with real records.

Canonical future runtime root: /config/medication_history. The profile store uses history.jsonl and history.lock in this directory, plus per-profile .state.json, .pending.json and .lock files. The HAOS preview now uses the canonical path; the separate File example remains synthetic-only. Do not mix writers. The runtime must use the same archive and advisory lock for append and prune.

Stop the coordinator and archive writers before copying/restoring the directory and HA configuration, or use a proven consistent snapshot. Protect backups as sensitive data. Preserve pending journals; never discard them to silence an error. Restore matching configuration and state, then recover pending intents, verify revision and history, reconcile known schedules and republish fresh sensor views before allowing confirmation. If schedule history is unknown, flag uncertainty rather than inventing missed doses.

Test restore, corrupted snapshot, interrupted writes, stale restored sensors and missing archive. Retention of backups is separate from the 90-day live archive. No guarantee against storage hardware failure.

Documentation: [CC-BY-SA-4.0](../LICENSES/CC-BY-SA-4.0.txt).

## Explicit schedule change (synthetic runtime)

Normal reconciliation still refuses a changed schedule identity. An initialized profile can recover up to 90 days under its unchanged stored timetable; a new profile's trusted initial checkpoint remains limited to seven days. Longer gaps require review, not fabricated history.

For a planned schedule change, disable that profile's automation and stop its writers, back up the matching configuration and state, and settle outstanding occurrences using the old timetable before disabling. Choose a cutover after all old and new scheduled times for the local day have passed. Do not migrate while an early-confirmed future occurrence remains. Update the local profile JSON periods and early_minutes to exactly match the intended new blueprint inputs. From the Core Python environment run `python3 /config/medication_tools/reconcile_bridge.py p1 --migrate-schedule` (replace p1 with the profile ID). This explicitly asserts the old stored timetable was in force through the cutover. It reconciles the old schedule, refuses unresolved or future-history occurrences, retains recorded history, and adopts the new timetable for subsequent days. Timezone changes require separate review and are rejected. Do not use the command if the historical schedule is uncertain. After success update the disabled blueprint to the matching inputs, validate, and re-enable only during synthetic release-candidate testing. On failure keep disabled and investigate; do not delete state or the journal. A matching backup is required for rollback. No separate schedule-change event is added to the archive; retain the pre-change backup and operator record. Live HAOS procedure remains unverified.
