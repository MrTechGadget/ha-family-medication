# Custom integration migration

Status: development only; migration authorized 2026-12-14. The native foundation, reminder lifecycle, dashboard and notification payload preparation are merged through PR #56. Actionable routing is the next development milestone. Preserve the existing blueprint preview on main until the replacement passes its release gates. No real medication use is approved.

## Objective

Make installation and upgrades accessible to ordinary Home Assistant users: install Family Medication through Settings > Marketplace (built into Home Assistant 2026.11 and later), add it in Settings > Devices & services, and configure fictional household profiles using native forms. Retain HACS-compatible packaging for earlier supported versions; restart only as required by Home Assistant. No external Python installation, generated bundle, manually copied YAML packages or shell-command runtime should be necessary. Marketplace is community distribution, not certification or inclusion in Home Assistant Core.

Owner-approved distribution direction (2026-12-14): Marketplace catalog publication is the primary public release objective. Core inclusion is optional and by Home Assistant invitation under its December 1, 2026 policy. Use applicable Gold-tier integration quality rules as an internal engineering target, not an official tier or certification. Keep existing licensing. Validate minimum supported Core separately from the version required for built-in Marketplace access.

This revises the blueprint-specific implementation choices in D11, D12, D22 and D25 while retaining their functional and durability requirements and the native-first goal in D27. Preserve the existing GPL-3.0-or-later software license and CC-BY-SA-4.0 prose license.

## Current implementation and evidence

| Capability | Native preview status |
| --- | --- |
| Packaging and setup | Single household config entry, explicit fictional-data consent; HACS metadata present, distribution validation pending |
| Profiles | Up to five profiles, morning and evening with optional afternoon, weekend overrides, mapped HA accounts and caregiver relationships |
| Notifications configuration | Native Companion device selector with registry and mapped-user ownership validation; generic security push and fictional personal/caregiver reminder dispatch under development |
| State and history | Ported engine, durable journal and local archive, server-owned initial checkpoint, recovery of known schedules only |
| Schedule changes | Explicit staging and internal cutover, automatic recovery of already-committed promotions; no public apply control yet |
| Reconciliation | Native 30-second timer, single running batch, failure isolation, cancellation and drain on unload |
| Dashboard | Authenticated profile discovery, daily status, redacted recent history and acknowledgment/undo API, scoped to member or caregiver; bundled Lovelace card under development; no globally visible medication entities |
| Security alerts | Generic persistent Repairs issue, actor ID in HA logs and bounded administrator Companion security push; physical delivery unverified |
| Validation | 160 native tests passed on PR #57 head `19e7687`; PR #56 merged as `542c836` using Core 2026.12.2; standard CI and dependency audit also passed |

The test count is a checkpoint, not a guarantee about later commits. See the [native CI workflow](https://github.com/MrTechGadget/ha-family-medication/actions/workflows/integration-tests.yml) and [native test guide](../integration_tests/README.md) for current results and the temporary, verified upstream JSON dependency audit exceptions. The checkpoint reported 61 pytest warnings from Home Assistant/aiohttp and backoff; JavaScript tests and the documentation build also passed.

### Testing the native preview

Use a disposable Home Assistant development environment and fictional profiles only. There is no published native installation candidate yet. The current automated test target is Core 2026.12.2; the proposed minimum Core 2026.10.4 has not been validated. Run the pinned native pytest suite using the [test guide](../integration_tests/README.md).

In an isolated developer installation of the integration, use Settings > Devices & services to add Family Medication, accept fictional-data consent, and open its options to add fictional profile IDs and schedules, assign distinct test HA accounts, configure caregiver relationships and select registered test notification devices owned by the mapped account. The first 30-second refresh establishes the trusted checkpoint. Earlier unknown occurrences are not fabricated. Notification target selection itself does not send a notification, but the next timer refresh may send a fictional reminder (critical by default) if the configured test profile is due. Clear its notification targets to stop new personal test reminders. Subsequent detected authorization failures can send a generic security warning to configured devices of mapped active HA administrators. The sender uses only an unambiguous registered mobile_app notify entity and native notify.send_message; non-admin, disabled, missing or foreign devices are excluded. Attempts are limited to one batch per five minutes per loaded runtime (reload resets the limit). Actor identity remains in HA logs, not the push or Repairs payload. Missing or failed delivery leaves Repairs and logs intact. Physical push delivery is not yet validated. Automated tests route through the native service registry to a synthetic handler, without making network requests.

The scoped WebSocket command `ha_family_medication/dashboard_status` accepts a profile ID, derives identity from the authenticated HA connection and returns the sanitized daily view and eligible dashboard selections. It rechecks authorization before queued reconciliation and before returning the result. It does not initialize a profile or return raw archive records. It includes up to ten relevant history rows for the requested profile (period, action, scheduled/recorded timestamps and source; no actor IDs). The `ha_family_medication/dashboard_profiles` command returns only the opaque profile IDs accessible to the authenticated account; active unmapped users receive an empty list. The service `ha_family_medication.preview_dashboard_command` accepts the corresponding profile ID, period, action (acknowledge or undo), due timestamp and generation; it uses server time and authenticated context. Stale or unauthorized selections are rejected. These APIs support the bundled development dashboard card.

### Fictional mobile action boundary

The native `mobile_app_notification_action` event listener accepts canonical occurrence-specific acknowledgment, undo, skip and 15/30/60-minute snooze actions. Member actions require the mapped member; parent acknowledgment requires a configured caregiver and a durable escalation; undo can be performed by a mapped member or caregiver. The authenticated HA account must own a configured, loaded Companion registration. Authorization, device ownership, configuration and timezone are rechecked after waiting for the serialized runtime. Server time and durable occurrence generation govern action validity; a phone cannot initialize a profile.

HA Core 2026.12.2 associates the Companion webhook event context with the registration's user ID. This establishes account scope, not proof of physical device origin: an authorized account may also create an equivalent event through other HA APIs. Payload user/device identifiers are not trusted. Local or derived automation events are rejected, and unauthorized requests retain existing generic security alerts. The listener is removed on unload. Fictional personal reminder dispatch is now under test. Location actions, caregiver resolution/skip follow-up and notification clearing are not yet enabled; device-level testing remains required.

### Outbound notification preparation

The pure payload builder prepares generic fictional reminders, caregiver confirmation, resolution/skip updates, undo corrections and occurrence-stable replacement/clear tags. Critical alerts default to enabled for reminders and escalation; correction and resolution are ordinary alerts. No names, medication labels or profile identifiers are included in visible title/message text or tags. Action identifiers still carry the opaque profile ID, scheduled occurrence and generation, so payload data is not anonymous.

Personal fictional reminders and caregiver escalation payloads are connected to the timer; other notice payloads are not yet connected. Core's mobile_app notify entity currently supports message/title but not Companion action data. The new internal adapter cross-checks the native mobile_app registry, loaded registration, account ownership and existing explicit notify target. It calls the existing Companion notification object with a single private target rather than putting webhook credentials into public service-call events. This uses version-sensitive internal Core data structures; compatibility and actual delivery must be tested. No public send service is registered. The native legacy transport can log some delivery errors without raising them, so submitted is not confirmed delivery. The adapter is invoked by the timer only for committed personal reminder or caregiver escalation attempts. A standalone internal reconciliation can now durably claim a current due reminder attempt with the approved default 15-minute interval. Ordinary status reads do not claim attempts. The marker is journaled with state, scoped to the current occurrence/generation, and cleared when that generation is no longer due. No-op polling does not rewrite storage; snooze/resume and rollover permit a new generation. A crash after a claim but before submission can lose that attempt; the next regular interval can retry if still due. Claims are not delivery receipts. This conservative at-most-one-claim-per-interval policy avoids immediate duplicate sends after restart without promising exactly-once delivery. The native 30-second timer now claims and submits personal fictional reminders only for mapped profiles with configured devices. A final guard checks the committed 90-second freshness lease, active runtime, unchanged options/timezone and next scheduled rollover before each submission. The runtime lock serializes claims and commands during a bounded 10-second transport window. Failed or uncertain submissions do not retry before the next regular interval. No dashboard read or public service can initiate dispatch. Old notifications may remain visible after acknowledgment, snooze or rollover until explicit clearing is implemented; durable action generation prevents stale buttons from changing state. Caregiver escalation uses the existing journaled once-per-occurrence flag and a fixed 30-minute default after scheduled due time, independent of snooze. A mapped active caregiver with an owner-matched loaded device is required before the flag can be issued, even if the child has no personal target. The same freshness, rollover and recipient checks apply, with a separate bounded 10-second window for each notice type. A failed or interrupted escalation attempt is not reissued, per the once-per-occurrence design; this is an attempt marker, not proof of delivery. Configurable per-period delays, caregiver resolution/skip follow-up, clearing/correction and physical device validation remain required.

### Fictional dashboard card

The integration serves a single static JavaScript file, not runtime data. In a disposable HA instance, enable Advanced Mode for the administrator if needed, open Settings > Dashboards > Resources, and add `/ha_family_medication/family-medication-card.js` as a JavaScript module. Add a manual card to a test dashboard:

```yaml
type: custom:ha-family-medication-card
```

No dashboard or resource is automatically modified. The card uses the current HA connection, discovers only authorized profiles, displays daily status and up to ten recent history rows, and submits explicit acknowledge/undo selections through the authenticated service. It clears old content during refresh and on detected account/connection change, and rejects expired status selections. Unavailable status is not acknowledgment. Browser clocks must be sufficiently synchronized to validate the 90-second lease.

The module is served without private data and remains registered until HA restarts; the APIs fail closed after integration unload. Remove the dashboard card/resource when removing the integration. Actual browser rendering, Home Assistant frontend behavior, mobile layout and screenshots still require validation. The automated JS tests use a minimal DOM fixture, not a real browser.

After unload, the command service is removed and the WebSocket endpoint returns unavailable. Timer callbacks are tested directly; live wall-clock timing and shutdown behavior remain unverified. Existing blueprint data is not automatically imported. Schedule recovery handles a lost options save for the immediately preceding committed schedule, not arbitrary multi-cutover rollback or lost profile configuration.

## Target design

- Single self-contained integration at `custom_components/ha_family_medication/`; root HACS metadata, versioned manifest, release tags, documentation and brand assets per HACS requirements. Do not publish a downloadable release until functional gates pass.
- Native config entries and config flows with reconfiguration; the current implementation uses one household entry with profile options. Use native selectors for person, caregiver, registered mobile devices, zones and schedules. Validate inputs and keep stable opaque profile IDs.
- Reuse the pure state engine and durable coordinator rather than rewriting medication behavior. Move runtime code into the integration package with relative imports; retain the existing preview and regression tests during migration. Eliminate shell commands, subprocesses and external runtime dependencies. Keep blocking filesystem work off the HA event loop and serialize each profile's mutations.
- Use scoped authenticated WebSocket reads for individual medication status instead of globally readable status entities. Evaluate a native dashboard frontend that consumes only authorized data without modifying user dashboards behind their backs. Any future shared physical status projection requires explicit privacy review.
- Use HA startup/unload lifecycle, timers, person/zone events and Companion App notification actions. Cancel listeners and timers on unload/reload. Restore only known history; never backfill unknown occurrences.
- Evaluate HA Store for versioned local persistence against the existing journal's transaction, recovery and retention guarantees before replacement. Preserve 90-day local history, recorder settings, restart recovery, idempotency, notification marker behavior and privacy. Do not create a second writer to existing data. Explicitly test migration and rollback with backups; no automatic deletion of legacy data.
- Use native authenticated service context and explicit occurrence validation; enforce configured profile/caregiver authorization before mutation. Reuse direct REST/WebSocket negative tests, alert on detectable improper manipulation with verified actor where available, and document notification/station identity limitations. Redact sensitive diagnostics; no custom authentication or signing infrastructure.
- Preserve native ESPHome API as the future station interface; hardware remains deferred.

## Implementation sequence and gates

1. Package the existing engine and establish manifest, config-entry lifecycle, synthetic-only config flow and initial test harness. Verify loading, reload, unload and failed setup; no reminder activation from a scaffold.
2. Port serialized coordinator, schedule and storage adapters. Run existing state, DST, persistence, concurrency, replay and recovery regression suites against the new runtime. Verify blocking I/O handling and no excessive persistence writes.
3. Add profile configuration, scoped status reads, authorized acknowledgment/undo/skip/snooze and native mobile notifications. Preserve all approved functional defaults, generic lock-screen text and caregiver follow-up. Test denied actors, stale actions, cross-profile access and direct transport manipulation; ensure rejected actions cannot mutate state.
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

Security notification routing resolves a single owner-matched mobile registration through the current device registry API and rejects composite/ambiguous registrations. Authorization is rechecked after asynchronous device validation; delivery already submitted to HA cannot be recalled. Older Core compatibility remains a release gate.
