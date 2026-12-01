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

Future command envelope must bind profile, action, exact occurrence where applicable, trusted actor context and replay identity. Station requests must resolve exactly one eligible occurrence. Do not accept actor assertions from arbitrary event payloads. Define error codes and notification action encoding in the runtime PR, not here.

Keep schema versions explicit; reject unknown versions, preserve stable blueprint input keys and document migrations. See [sensor projection](sensor-projection.md) and [state machine](state-machine.md).

Documentation: [CC-BY-SA-4.0](../LICENSES/CC-BY-SA-4.0.txt).

The freshness reference adds `published_at` and `expires_at` to a view envelope, both UTC ISO timestamps, with a 90-second maximum lease (exactly 90 seconds in the reference). Live transport must invalidate on startup/reload and enforce expiry independently; neither timestamps nor `healthy` authorize commands.

The generated native sensor preview retains the original published_at and expires_at attributes only while the view passes lease validation. It reevaluates every 30 seconds, never extends the lease on a tick and clears stale attributes. Live integration and station watchdog validation remain pending.

Timing defaults are centralized in freshness.py. Heartbeat target: 30 seconds; HA polling: 30 seconds; planned native ESPHome API reboot timeout: 30 seconds. These constants do not activate the coordinator or firmware.

Coordinator preview: reconcile(root, profile, now, periods, zone, trusted_start, early_minutes) returns a sanitized lease envelope after serialized reconciliation and persistence. The private snapshot adds an engine JSON string retaining active occurrence histories. Initial reconciliation requires a trusted checkpoint; the caller must establish unchanged historical schedules. No command endpoint or live event emission is enabled.

Synthetic transport: reconcile_bridge.py accepts only a validated opaque profile ID on the command line, loads a private local JSON schedule, and emits one sanitized JSON view on stdout with exit code zero, or a generic error on stderr with nonzero exit. The generated automation serializes each profile's calls and event emission in single mode, using fixed commands and explicitly selected public event fields. Schedule identity is persisted privately; changes or gaps longer than seven days fail closed pending review. These are preview constraints, not final recovery policy. Live authorization and cross-publisher ordering remain pending.

Reference command contract: schema_version 1, request_id (16–64 opaque URL-safe characters), profile, action (acknowledge, skip, undo), exact canonical occurrence, issued_at (timezone-aware timestamp), hold_seconds (null except station). A separate trusted Context supplies principal and channel; never construct it from an untrusted event body. A profile-scoped Policy lists members, caregivers and stations. Phone/dashboard reference commands expire after 15 minutes, station commands after 30 seconds; these are proposed transport defaults, not medication timing rules. Station must hold at least one second and the exact target must match the sole eligible occurrence. Under the profile lock, consume records accepted and eligible-but-rejected request IDs in a private receipt ledger, committed atomically with engine and history. Replays are denied, not reported as new success. The ledger caps at 4096 active receipts and prunes expired entries on subsequent commands. The in-process coordinator returns accepted and sanitized view only after commit; errors raise. No actual HA authentication adapter or notification action encoding exists yet.

Reference notification action token: FM1_ followed by unpadded base64url canonical JSON and a dot-separated HMAC-SHA256 tag. The token binds request ID, profile, action, occurrence, issue time and a keyed recipient digest. The verifier requires independently trusted original event context, current profile policy and the same secret (at least 32 random bytes). Verification preserves the original request ID and time; coordinator receipts remain responsible for replay prevention. Tokens are signed, not encrypted, and must not be logged. The 2048-character reference limit is not a verified iOS limit. Actual HA event ingress, token length compatibility and secret provisioning/rotation remain pending.
