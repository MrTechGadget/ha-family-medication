# Backup and recovery

Development policy; validate on HAOS before use with real records.

Canonical future runtime root: /config/medication_history. The profile store uses history.jsonl and history.lock in this directory, plus per-profile .state.json, .pending.json and .lock files. The current native reminder preview instead uses /config/medication_history/transport_preview; the older separate archive examples use other paths and must not be installed alongside it. The separate security audit is /config/medication_history/security/security.jsonl. Include the security directory in consistent backups; retain its provenance separately from medication history. Do not mix writers. The runtime must use the same archive and advisory lock for append and prune.

Stop the coordinator and archive writers before copying/restoring the directory and HA configuration, or use a proven consistent snapshot. Protect backups as sensitive data. Preserve pending journals; never discard them to silence an error. Restore matching configuration and state, then recover pending intents, verify revision and history, reconcile known schedules and republish fresh sensor views before allowing confirmation. If schedule history is unknown, flag uncertainty rather than inventing missed doses.

Test restore, corrupted snapshot, interrupted writes, stale restored sensors and missing archive. Retention of backups is separate from the 90-day live archive. No guarantee against storage hardware failure.

## Explicit schedule change (synthetic runtime)

Normal reconciliation still refuses a changed schedule identity. An initialized profile can recover up to 90 days under its unchanged stored timetable; a new profile's trusted initial checkpoint remains limited to seven days. Longer gaps require review, not fabricated history.

For a planned schedule change, disable that profile's automation and stop its writers, back up the matching configuration and state, and settle outstanding occurrences using the old timetable before disabling. Choose a cutover after all old and new scheduled times for the local day have passed. Do not migrate while an early-confirmed future occurrence remains. Update the local profile JSON periods and early_minutes to exactly match the intended new blueprint inputs. From the Core Python environment run `python3 /config/medication_tools/reconcile_bridge.py p1 --migrate-schedule --timezone America/New_York` (replace p1 and the example timezone with the profile ID and exact timezone configured in Home Assistant Settings → System → General). The offline command has no running automation context, so supply that timezone explicitly. This explicitly asserts the old stored timetable was in force through the cutover. It reconciles the old schedule, refuses unresolved or future-history occurrences, retains recorded history, and adopts the new timetable for subsequent days. Timezone changes require separate review and are rejected. Do not use the command if the historical schedule is uncertain. After success update the disabled blueprint to the matching inputs, validate, and re-enable only during synthetic release-candidate testing. On failure keep disabled and investigate; do not delete state or the journal. A matching backup is required for rollback. No separate schedule-change event is added to the archive; retain the pre-change backup and operator record. Live HAOS procedure remains unverified.

## Candidate rollback checklist

1. Before installation, record the candidate SHA, all planned file destinations, the existing package include, profile automation IDs, dashboard and existing project state. Take a full HA backup and keep a copy off-host.
2. For a failed test, disable every affected project automation and prevent manual script calls. Stop all project writers before copying data; preserve any pending journals and capture redacted evidence. Do not remove unrelated files.
3. For a clean removal of a newly installed preview, remove only the files and dashboard/automation instances added by this deployment, after saving synthetic state for diagnosis. Restore the prior package include only if this deployment changed it. Check configuration before restart.
4. For a version rollback with existing state, restore the matching pre-upgrade runtime modules, blueprint, package, local profile configurations, dashboard and full transport_preview state directory together. Preserve the security archive as separate incident evidence; do not silently discard newer audit records during rollback. Never combine a restored older snapshot with a newer archive. Preserve the failed version separately. Full HA backup restore is an alternative if other HA changes can also be rolled back safely.
5. Check configuration with project automations disabled. Verify state and history are consistent, pending intents are recovered using the matching code, and fresh sensor status is published before accepting test confirmations. If provenance or schedule history is uncertain, leave the preview disabled and investigate rather than inventing history.

The procedure is documented but not yet demonstrated on HAOS. No rollback of actual medication records should be attempted using this preview.

Documentation: [CC-BY-SA-4.0](../LICENSES/CC-BY-SA-4.0.txt).
