# Custom integration migration

Status: development only; migration branch authorized 2026-12-14. Implementation details below are proposals until tested. Preserve the existing blueprint preview on main until the replacement passes its release gates. No real medication use is approved.

## Objective

Make installation and upgrades accessible to ordinary Home Assistant users: install Family Medication through Settings > Marketplace (built into Home Assistant 2026.11 and later), add it in Settings > Devices & services, and configure fictional household profiles using native forms. Retain HACS-compatible packaging for earlier supported versions; restart only as required by Home Assistant. No external Python installation, generated bundle, manually copied YAML packages or shell-command runtime should be necessary. Marketplace is community distribution, not certification or inclusion in Home Assistant Core.

Owner-approved distribution direction (2026-12-14): Marketplace catalog publication is the primary public release objective. Core inclusion is optional and by Home Assistant invitation under its December 1, 2026 policy. Use applicable Gold-tier integration quality rules as an internal engineering target, not an official tier or certification. Keep existing licensing. Validate minimum supported Core separately from the version required for built-in Marketplace access.

This revises the blueprint-specific implementation choices in D11, D12, D22 and D25 while retaining their functional and durability requirements and the native-first goal in D27. Preserve the existing GPL-3.0-or-later software license and CC-BY-SA-4.0 prose license.

## Target design

- Single self-contained integration at `custom_components/ha_family_medication/`; root HACS metadata, versioned manifest, release tags, documentation and brand assets per HACS requirements. Do not publish a downloadable release until functional gates pass.
- Native config entries and config flows with reconfiguration; evaluate one household entry with profile subentries versus separate profile entries before committing to a schema. Use native selectors for person, caregiver, registered mobile devices, zones and schedules. Validate inputs and keep stable opaque profile IDs.
- Reuse the pure state engine and durable coordinator rather than rewriting medication behavior. Move runtime code into the integration package with relative imports; retain the existing preview and regression tests during migration. Eliminate shell commands, subprocesses and external runtime dependencies. Keep blocking filesystem work off the HA event loop and serialize each profile's mutations.
- Register read-only status entities with stable unique IDs; retain native dashboard components. Evaluate supported dashboard provisioning or simple UI instructions without editing user dashboards behind their backs.
- Use HA startup/unload lifecycle, timers, person/zone events and Companion App notification actions. Cancel listeners and timers on unload/reload. Restore only known history; never backfill unknown occurrences.
- Evaluate HA Store for versioned local persistence against the existing journal's transaction, recovery and retention guarantees before replacement. Preserve 90-day local history, recorder settings, restart recovery, idempotency, notification marker behavior and privacy. Do not create a second writer to existing data. Explicitly test migration and rollback with backups; no automatic deletion of legacy data.
- Use native authenticated service context and explicit occurrence validation; enforce configured profile/caregiver authorization before mutation. Reuse direct REST/WebSocket negative tests, alert on detectable improper manipulation with verified actor where available, and document notification/station identity limitations. Redact sensitive diagnostics; no custom authentication or signing infrastructure.
- Preserve native ESPHome API as the future station interface; hardware remains deferred.

## Implementation sequence and gates

1. Package the existing engine and establish manifest, config-entry lifecycle, synthetic-only config flow and initial test harness. Verify loading, reload, unload and failed setup; no reminder activation from a scaffold.
2. Port serialized coordinator, schedule and storage adapters. Run existing state, DST, persistence, concurrency, replay and recovery regression suites against the new runtime. Verify blocking I/O handling and no excessive persistence writes.
3. Add profile configuration, read-only entities, authorized acknowledgment/undo/skip/snooze and native mobile notifications. Preserve all approved functional defaults, generic lock-screen text and caregiver follow-up. Test denied actors, stale actions, cross-profile access and direct transport manipulation; ensure rejected actions cannot mutate state.
4. Reconnect dashboards and history, validate reconfiguration, failed delivery, repairs/diagnostics, restart and backup/restore. Update CI to include hassfest, HACS validation and integration lifecycle tests in addition to existing dependency/secret scans and manual disposable live Core workflow.
5. Document Marketplace custom-repository installation, catalog submission, HACS compatibility where supported and upgrade/rollback, then verify a tagged candidate on disposable Core and isolated HAOS with fictional profiles and actual iOS notification actions. Capture new screenshots; retire obsolete bundle/blueprint instructions only when replacement is proven. Submit for Marketplace catalog inclusion after meeting its current publishing requirements; catalog acceptance is not assumed.

## References

- [Marketplace integration publishing guide](https://contributors.home-assistant.io/marketplace/guides/integrations/)
- [Marketplace developer overview](https://contributors.home-assistant.io/marketplace/)
- [December 2026 Core integration policy](https://contributors.home-assistant.io/blog/2026/12/01/new-integrations-go-to-the-marketplace/)
- [Home Assistant config flow](https://contributors.home-assistant.io/core/integrations/config-flow/)
- [Integration manifest](https://contributors.home-assistant.io/core/integrations/manifest/)
- [Integration quality scale](https://contributors.home-assistant.io/core/quality-scale/)
- [Existing approved functional decisions](decisions.md)

Use the quality scale as an engineering checklist, not a claim of official certification.

Documentation license: [CC-BY-SA-4.0](../LICENSES/CC-BY-SA-4.0.txt).
