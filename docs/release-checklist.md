# Release gates

No production release is approved. A software-only candidate for fictional-data testing is distinct from a validated release. ESPHome and physical hardware are deferred until the software phase is complete.

## Before software candidate deployment

- [ ] All four required CI checks pass on the exact candidate commit.
- [ ] Installation, configuration, user guide, troubleshooting and rollback procedures complete and reviewed against source.
- [ ] Offline bundle generation and integrity verified; no existing configuration overwritten.
- [ ] Software scope, version, license notices, dependency review, artifact checksums and release notes complete.
- [ ] Documentation links and strict site build checked; known limitations and unverified HAOS behaviors listed.
- [ ] Owner approves the fictional-data test window and verifies a usable backup.

## Before validated software release

- [ ] Applicable software decisions and [acceptance tests](../tests/acceptance.md) executed on HAOS 2026.10.x with fictional data; station-specific portions explicitly deferred.
- [ ] Native Companion action count, context identity, critical permissions, scheduling, notification failure behavior and dashboard rendering verified.
- [ ] Authorization, replay, freshness, failure and privacy negative tests pass; no false confirmation.
- [ ] Shared archive path/lock, retention, restart, schedule cutover and backup restore demonstrated.
- [ ] Per-period escalation configuration matches D04.
- [ ] Installation and troubleshooting tested by a fresh installer; rollback demonstrated.
- [ ] Unresolved software risks reviewed and owner explicitly approves release.

## Phase two — hardware release (deferred)

- [ ] Station-specific decision tests, ESPHome integration, disconnect/freshness behavior and physical acknowledgment verified.
- [ ] Hardware sources, BOM, electrical checks, enclosure and assembly guidance complete.

Record evidence, versions and unresolved risks. A passing unit suite alone is not release approval. See [HAOS validation](../tests/haos-validation.md).

Documentation: [CC-BY-SA-4.0](../LICENSES/CC-BY-SA-4.0.txt).
