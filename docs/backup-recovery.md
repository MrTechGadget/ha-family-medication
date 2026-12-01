# Backup and recovery

Development policy; validate on HAOS before use with real records.

Canonical future runtime root: /config/medication_history. The profile store uses history.jsonl and history.lock in this directory, plus per-profile .state.json, .pending.json and .lock files. The HAOS preview now uses the canonical path; the separate File example remains synthetic-only. Do not mix writers. The runtime must use the same archive and advisory lock for append and prune.

Stop the coordinator and archive writers before copying/restoring the directory and HA configuration, or use a proven consistent snapshot. Protect backups as sensitive data. Preserve pending journals; never discard them to silence an error. Restore matching configuration and state, then recover pending intents, verify revision and history, reconcile known schedules and republish fresh sensor views before allowing confirmation. If schedule history is unknown, flag uncertainty rather than inventing missed doses.

Test restore, corrupted snapshot, interrupted writes, stale restored sensors and missing archive. Retention of backups is separate from the 90-day live archive. No guarantee against storage hardware failure.

Documentation: [CC-BY-SA-4.0](../LICENSES/CC-BY-SA-4.0.txt).
