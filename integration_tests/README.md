# Custom integration tests

Development-only tests using the Home Assistant project's native pytest fixtures. These are separate from the legacy standard-library regression suite until the runtime migration is complete.

Use a disposable environment with a Python version supported by Home Assistant 2026.12.2 and run from the repository root:

```sh
python -m pip install -r integration_tests/requirements.txt
python -m pytest -c integration_tests/pytest.ini integration_tests
```

The initial test target is 2026.12.2; minimum Core compatibility (2026.10.4) remains unverified for the new package. The fictional preview exposes authenticated acknowledgment and undo commands for initialized test profiles, but must not be installed for real reminders. The test suite exercises consent, duplicate setup, reload, unload and fail-closed setup. Native CI is implemented; official Marketplace validations remain subsequent gates; do not infer passing tests from the presence of this directory.

## Migrated regression coverage

The native suite runs the state engine, coordinator, recovery, command policy, profile storage, journal, archive, sensor projection, freshness and calendar/DST tests against the integration's packaged implementations. Legacy-only shell transport, YAML templates, archive bridge and staging tests remain in standard CI. Their behavior must be covered by native equivalents where applicable before release; do not count legacy transport tests as native command-path coverage.

## Temporary JSON dependency audit exception

Home Assistant 2026.12.2 installs orjson 3.13.0 alongside meteorjson 3.13.0 and meteorjson-orjson 0.1.0. Upstream retains orjson metadata for dependency compatibility while redirecting normal imports to the patched fork. See [HA 2026.12.2 release notes](https://www.home-assistant.io/blog/2026/12/02/release-202612/#2026122---december-10) and [Trail of Bits meteorjson](https://github.com/trailofbits/meteorjson).

CI verifies the exact reviewed versions, import redirection and implementation provenance in a fresh interpreter before allowing pip-audit to ignore only PYSEC-2026-4403, PYSEC-2026-4404, PYSEC-2026-4405 and PYSEC-2026-4406. A failed or expired check leaves CI failing and runs the audit without exceptions. All other advisories remain blocking. This is a test-environment mitigation, not proof that every deployment or arbitrary import path is protected. Review before 2027-05-31 UTC, when the exception expires; review sooner on any dependency change or new security advisory. Do not remove the guard or broaden the exceptions to make CI pass.

Documentation license: [CC-BY-SA-4.0](../LICENSES/CC-BY-SA-4.0.txt).

Initialized preview profiles require explicit staging before a durable schedule cutover. Do not bypass the schedule identity check.

Identity or authorization denials create one persistent native Repairs issue and log the authenticated HA user ID when available. Ordinary stale selections are logged but do not create security issues. Repairs issue payloads contain no actor, profile, medication, or occurrence details because the upstream issue data endpoint is not administrator-only. Logs retain actor IDs for investigation. Mobile security alert delivery remains outstanding.

Native transport tests exercise real REST options flow authorization and WebSocket config-entry mutation with positive administrator controls and revoked administrator access. Separate service tests exercise the medication command transport.

Independent HA-user tests exercise scoped member and caregiver commands against the real durable runtime, including denial of an unmapped administrator and revocation while a command waits for the runtime lock. The lock check does not revoke a transaction already submitted to the executor.

The options flow can explicitly stage a replacement for an initialized fictional profile while preserving the active schedule. The internal runtime cutover accepts only that staged replacement, uses the durable identity to distinguish a new cutover from a retry after interrupted options promotion, and rejects unknown histories. No public apply command or automatic cutover is registered. Startup now recovers already-durable promotions, including pending journal replay, but leaves uncommitted staged schedules unchanged. The same journaled snapshot records the exact previous schedule identity. If HA's delayed options write is lost, startup can reconstruct the committed schedule from its canonical identity only when the saved configuration matches that exact predecessor. Unrelated mismatches fail setup closed. Recovery does not restore user mappings or other options, does not initiate a new cutover, and does not cover options rolled back across multiple cutovers or lost profile configuration. Those scenarios and real power-loss testing remain release gates.

The native preview command service is registered whenever the synthetic-only integration loads successfully; no extra development flag is required. It derives principal from the HA service context and time/timezone from the server; it exposes no private command result. REST and WebSocket service tests exercise an authorized command, denied unmapped administrator, rejected identity injection, and unload removal. Registration, reload, unload, absent consent, and rejection of uninitialized profiles are covered by regression tests. Fictional profile initialization is now available through the native lifecycle; mobile/physical commands, notifications and real deployments remain disabled. This is not protection against arbitrary trusted Python code or compromised administrator configuration.

The internal lifecycle refresh uses only the configured schedule and HA server time. The initial checkpoint is the first refresh instant; earlier unknown occurrences are not backfilled. Later refreshes reconcile from the durable checkpoint across reloads and outages. HA's native 30-second timer invokes refreshes, starting at the first interval. Only one batch can run at a time; overlapping ticks are dropped, a failed profile does not stop the others, and unload cancels the timer and drains the running batch before closing storage. Tests capture the registered HA callback and exercise real durable refresh, reload, overlap, failure isolation and unload. Wall-clock timer behavior and real HA shutdown still require live validation. No notifications are sent. No new mode flag is introduced.

The native WebSocket dashboard status command accepts only a profile ID and derives identity from the authenticated connection. Member/caregiver authorization is checked before queued reconciliation, under the runtime lock and again before the reply. It returns the sanitized daily view, acknowledgment/undo selections and up to ten redacted relevant history events from that profile only, not raw engine data or archive records. It cannot initialize profiles, but can reconcile existing state; unauthorized requests are denied. The command remains registered at the HA API level after unload, but resolves only loaded preview entries and returns unavailable otherwise. This avoids publishing individual medication details to globally visible HA entity state. The profile discovery command returns only authorized opaque profile IDs and does not initialize or refresh profiles. Unmapped active users receive an empty list. Tests exercise discovery, mapping changes, cross-profile history isolation and redacted history fields. The bundled Lovelace card consumes those APIs and is served through one static file path. Native tests verify resource serving/reload; standard CI runs dependency-free Node tests for profile rendering, exact service selection, expired status, disconnect and identity-change handling. Browser and older Core compatibility remain unverified.
