# Medication history (D11)

Use the private durable profile store for current state (D25), a versioned event contract for history, a trigger-based sensor for native Recorder history, and a local JSONL archive outside `/config/www`. Default retention target: 90 days based on recorded UTC time. No medication names or precise location data in history by default. Records describe acknowledgment, not ingestion. 

## Contract

`family_medication_record` carries `schema_version` (1), `event_id` (unique stable string), `occurrence_id`, `profile`, `period`, `scheduled_at`, `recorded_at`, `action`, `previous`, `status`, `actor`, `source`. Use UTC ISO 8601 timestamps and opaque local profile IDs. Keep corrections as separate events. Escalation issued means dispatch requested, not verified delivery. Runtime must validate authorization before emitting events; an event bus is not a security boundary. Physical button actor is an assigned profile, not verified identity.

## Native example

`home-assistant/history_package.example.yaml` is a synthetic-test package with a shared latest-event sensor and queued File notification consumer. Configure File integration with a private existing directory in `allowlist_external_dirs`, filename `events.jsonl`, timestamp prefix disabled, and notify entity matching the example. Merge into an existing package configuration rather than replacing it. The sensor stores the latest record; Recorder stores changes. Ensure the sensor is not excluded. D21 explicitly preserves the existing global Recorder configuration; JSONL alone provides the 90-day retention target. Longer existing retention may retain medication data longer; backups also have separate retention. No automatic global setting changes.

## Archive prototype

`history_archive.py` exports reference engine transitions with deterministic event IDs and merges/deduplicates/prunes JSONL using a same-directory temporary file and atomic replacement. Run `python home-assistant/history_archive.py /private/path/events.jsonl` with exclusive access to prune at 90 days. This is a reference utility, not an automatically scheduled HA service. Do not run against an active File integration writer: coordinate exclusive access first. Automatic daily retention and serialized writer/rotation are required before release; HA installation type determines deployment options. Atomic replacement does not ensure full power-loss durability. The journal addresses durable archive/state replay; native event delivery, queue overflow and cross-sink reconciliation remain unresolved. Do not claim a transactional audit ledger. Keep archives private, exclude from Git, protect backups and restrict HA access; dashboards are not security boundaries.

References: [Recorder](https://www.home-assistant.io/integrations/recorder/), [Template](https://www.home-assistant.io/integrations/template/), [File](https://www.home-assistant.io/integrations/file/).

Documentation license: [CC-BY-SA-4.0](../LICENSES/CC-BY-SA-4.0.txt).

## Canonical future runtime path

Use /config/medication_history/history.jsonl and history.lock, matching ProfileStore. The HAOS preview now uses history.jsonl and the shared archive_lock.py implementation. Its synthetic event listener is isolated from the native history event. Do not enable the synthetic append listener with the future live runtime; archive writes must originate from validated transactions. See [backup and recovery](backup-recovery.md).
