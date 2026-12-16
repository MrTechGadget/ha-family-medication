# Roadmap

## Completed reference milestones
- [x] Strong copyleft licensing and approved decisions D01–D27.
- [x] Reference state engine, scheduling and offline reconciliation.
- [x] Durable journal, revisioned profile store and archive reference.
- [x] D25 read-only sensor projection and package preview.
- [x] GitHub CI foundation and branch ruleset (owner configured).

## Native custom integration migration (active)

- [x] Package native runtime and establish synthetic config-entry lifecycle and CI (PR #53).
- [x] Configure profiles and schedules through native options (PR #54).
- [x] Implement scoped command authorization, durable schedule staging/recovery and generic Repairs alerts (PR #55).
- [x] Implement synthetic initialization, periodic reconciliation and authenticated dashboard status API (PR #56, merged).
- [x] Verify scoped profile discovery and redacted history API (124 native tests passed).
- [ ] Verify bundled Lovelace card, registration, browser rendering, mobile layout and screenshots.
- [ ] Verify bounded administrator mobile security alerts in CI and physical delivery.
- [x] Verify fictional mobile action authorization and replay tests (136 native tests passed).
- [x] Verify pure Companion payload construction and stable replacement/clear tags (142 native tests passed; PR #56 merged).
- [x] Verify internal actionable routing with synthetic registry-backed tests (148 native tests passed).
- [x] Verify pinned Core's actual mobile_app notification service (local, cloud and disconnected paths; 207 native tests passed; PR #57 merged).
- [ ] Verify physical Companion delivery.
- [x] Verify durable reminder attempt claims, including interrupted commit and restart (155 native tests passed).
- [x] Verify timer-driven personal fictional reminder submission, freshness and failure handling (160 native tests passed).
- [x] Verify once-per-occurrence caregiver escalation, snooze independence and authorized parent confirmation (165 native tests passed).
- [x] Verify immediate caregiver skip and overdue acknowledgment updates, including replay and failed delivery (170 native tests passed).
- [x] Verify exact-occurrence personal clears and actor-scoped phone correction/undo (176 native tests passed).
- [x] Verify per-profile notification preferences and defaults (190 native tests passed).
- [x] Verify native person/zone location deferral and fallback (194 native tests passed).
- [x] Verify configurable early acknowledgment and undo windows, including queued command expiration (201 native tests passed).
- [x] Verify durable rollover and correction-expiry notification cleanup (204 native tests passed).
- [x] Implement synthetic actionable recipient routing, durable reminder cadence, caregiver escalation, location handling and bounded failure handling (204 native tests passed).
- [ ] Review preview activation consent, optional medication labels (D08/D19), Recorder/history compatibility and native dashboard access before release.
- [ ] Finish native schedule apply controls, options concurrency and power-loss validation.
- [ ] Validate minimum Core, hassfest, HACS and Marketplace packaging, isolated HAOS and physical iOS delivery.
- [ ] Verify fresh native installation, backup, upgrade and rollback; capture native screenshots before retiring blueprint instructions.

See [native integration migration](custom-integration-migration.md) for current capabilities and release gates.

## Original blueprint and reference runtime
- [x] Unify reference archive path/lock and retention preview.
- [ ] Validate archive maintenance on HAOS.
- [x] Reference freshness lease and native sensor expiry preview.
- [ ] Validate 30-second native expiry polling on HAOS; implement native 30-second station API watchdog and Wi-Fi recovery and evaluate deadline-driven invalidation.
- [x] Reference engine-to-slot conversion and serialized reconciliation.
- [x] Synthetic shell-command transport and single-publisher automation preview.
- [ ] Validate HAOS response rendering, timeout and publication ordering; implement production schedule migration and longer recovery handling.
- [x] Simplified native action contract and durable history-generation validation.
- [ ] Simplify runtime installation per D27; connect native action identifiers and existing HA context.
- [x] Synthetic native blueprint with scheduled test reminders and acknowledgment.
- [ ] Validate preview on HAOS; add durable notification markers and remaining functional actions.
- [x] Synthetic parent confirmation and native person-to-user authorization mapping.
- [ ] Validate native identity limitations, production reconciliation and notification failure behavior. No custom authentication or signed tokens.
- [x] D04 per-period escalation delay overrides in synthetic blueprint.
- [x] Synthetic timed snooze and resume using native actions.
- [x] Synthetic location-based deferral and fallback using native person state.
- [x] Synthetic parent escalation with durable once-per-occurrence issuance.
- [x] Synthetic overdue resolution alerts.
- [x] Synthetic phone skip and undo actions and immediate parent skip alerts.
- [x] Synthetic native iOS critical alert preference.
- [x] Synthetic opt-in medication label display; hidden by default.
- [ ] Validate native notification presentation and dashboard correction controls.
- [x] Native read-only five-profile dashboard preview.
- [x] Native dashboard acknowledgment and undo using explicit occurrence selection.
- [x] Native history presentation: ten recent relevant events per profile, 90-day archive retained.
- [x] Direct native dashboard acknowledgment and undo buttons; no separate phone confirmation or JSON entry. Earlier and tomorrow selections use a secondary view.
- [x] Offline software-only bundle generator for up to five profiles.
- [x] Guarded offline synthetic schedule migration and longer known-schedule recovery.
- [x] Software regression coverage for concurrent profiles, replay, overlapping windows and interrupted acknowledgment persistence.
- [x] Consolidated installation, family user guide, troubleshooting and rollback procedures.
- [ ] Validate migration and rollback procedure on HAOS after candidate preparation.
- [ ] Prepare software-only release candidate before live HAOS testing.
- [ ] Phase two (deferred): ESPHome station firmware and hardware.
- [ ] Phase two (deferred): schematic, PCB, enclosure, BOM and assembly.

## Software candidate evidence
- [x] Manual live Home Assistant Core integration tests, including authenticated REST/WebSocket direct-service detection and audit persistence (PR #43).
- [x] Automated dependency vulnerability and secret scanning in standard CI.
- [ ] Build and verify immutable source candidate with checksums; run CI and live tests on the exact candidate commit.
- [ ] Owner approves fictional-data HAOS test window; actual iOS delivery and backup/restore remain unverified.

## Documentation and release
- [x] Consolidated software installation/configuration and user documentation drafted.
- [ ] Review documentation against candidate and verify with a fresh installer.
- [ ] Execute [release gates](release-checklist.md) and [HAOS validation](../tests/haos-validation.md).
- [x] D26: configure MkDocs Material, strict build, source revision label and CI-gated automatic Pages deployment.
- [ ] Verify Pages deployment and retain version-specific documentation with release artifacts.
- [ ] Complete Markdown lint and release checks; diagram validation and secret scanning are implemented.
- [ ] Publish initial tested release.

See [traceability](../tests/traceability.md) for decision-level maturity.

Documentation: [CC-BY-SA-4.0](../LICENSES/CC-BY-SA-4.0.txt).
