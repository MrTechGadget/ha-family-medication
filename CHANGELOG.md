# Changelog

## Unreleased — native custom integration migration

- Establish native integration packaging, fictional profile setup and weekday/weekend schedules; map members and caregivers to active HA users and validate Companion device ownership.
- Port durable engine, history, recovery and schedule cutover logic; reject unknown schedule history and recover already-committed promotions.
- Enforce scoped authenticated acknowledgment/undo, generic Repairs warnings and actor logging, with REST/WebSocket regression tests.
- Add server-owned initialization, non-overlapping 30-second reconciliation and scoped WebSocket dashboard status reads. Add scoped profile discovery and up to ten redacted history rows per authorized profile. No medication details are published to shared entity state.
- Bundle a fictional Lovelace card using the authorized status/history APIs and existing command service, with explicit resource registration and JS tests.
- Add bounded generic security push to mapped active administrators' validated Companion notify entities, retaining actor attribution in system logs and Repairs fallback.
- Add account-scoped fictional Companion action handling for acknowledgment, undo, skip and timed snooze using durable replay guards; no outbound medication reminders yet.
- Prepare generic actionable Companion payloads and stable occurrence replacement/clear tags; keep medication dispatch disconnected until routing and durable cadence are verified.
- Add internal account-scoped Companion actionable routing with explicit private targets; scheduler remains disconnected pending durability and compatibility tests.
- Add journaled current-generation reminder attempt claims at the 15-minute default interval; no timer or transport hookup yet.
- Connect timer-driven fictional personal reminders to committed claims and validated transport, with bounded submission and per-recipient freshness/rollover guards. Caregiver effects and clearing remain pending.
- Connect journaled one-time fictional caregiver escalation at 30 minutes, independent of snooze; verify scoped parent confirmation and reload behavior.
- Connect once-per-occurrence fictional caregiver skip and overdue acknowledgment updates to accepted phone/dashboard commands; preserve durable actions on failed submission.
- Clear exact fictional personal reminder tags on accepted actions, send phone undo corrections only to the acknowledging account, and clear the original actor's correction on undo.
- Add per-profile repeat interval, per-period escalation delays, escalation enablement, critical alerts and skip/resolution preferences using native options and approved defaults.
- Add optional native Person/zone deferral with account-scoped presence, configurable fallback and location-specific actionable buttons.
- Add configurable early acknowledgment and undo windows without historical schedule migration; evaluate dashboard command deadlines after serialization.
- Track attempted notification tags in a bounded private journal ledger and clear obsolete rollover/correction tags before new timer sends.
- Add pinned Core native mobile_app service compatibility coverage for local, cloud and disconnected routing without external delivery.
- Native browser validation, actionable notification delivery, HAOS and minimum-version compatibility, Marketplace/HACS validation and real-data deployment remain outstanding.
- Retain original blueprint and documentation; label original screenshots and publish native migration status separately.

## Proposed v0.1.0-rc.1 — synthetic software candidate (unreleased)

- Native dashboard and synthetic Companion reminder actions with durable state, recovery and private history.
- Live Core integration covers non-admin parent and child identities, REST/WebSocket direct-call detection, caregiver notification capture, and restart persistence.
- Known direct service authorization limitation remains: detection and attribution, not prevention. Four unauthorized durable mutations were observed and alerted in the synthetic fixture.
- Dependency and secret scanning, exact-commit source packaging, checksum verification and candidate deployment documentation.
- Actual HAOS, device-level iOS delivery and backup/restore acceptance remain outstanding. No real medication use; ESPHome and hardware deferred.

## 0.0.1-dev — Unreleased

- Record ten approved functional decisions, update acceptance tests and set the inert blueprint escalation default to 30 minutes.
- Establish native Home Assistant blueprint path and grouped configuration schema.
- Add inert UI scaffold, not a working reminder automation.
- Document import, re-import, compatibility and migration policy.

Documentation license: [CC-BY-SA-4.0](LICENSES/CC-BY-SA-4.0.txt).

## Unreleased — state engine prototype

- Add executable reference state engine and seven passing unit tests.
- Keep blueprint inactive pending storage and runtime integration decisions.


### History development
- Adopt native history plus JSONL (D11), 90-day retention.
- Add reference archive utility, escalation event recording, synthetic HA package and tests.

### Per-person configuration and helper provisioning
- Adopt D12–D21, replace inert per-period schema with per-person schema, and add development helper generator and tests. Preserve Recorder configuration.

### HAOS runtime preparation
- Add native shell-command archive preview with locked append/prune and startup/daily retention.
- Add local-calendar scheduling reference and DST/weekend/overlap tests.
- Document HAOS 2026.10.x target; blueprint remains inactive pending runtime reconciliation.

### Recovery contract
- Approve D23–D24: recover latest period, record earlier missed occurrences, reject ambiguous station acknowledgments.
- Add staged calendar recovery reference, deterministic reconciliation ordering and five recovery tests.
- Provision per-profile recovery checkpoint; native runtime and durable outbox remain pending.

### Durable transition reference
- Add write-ahead intent prototype, replay tests and recovery protocol; native runtime remains inactive.

### Durable profile store
- Retain a revisioned durable profile snapshot, replay pending archive/state writes under locks, and add eight recovery and isolation tests. Native helper projection remains pending.

### Native helper projection
- Add a strict, complete 34-helper projection contract, checkpoint-last application and readback verification, with eight synthetic unit tests. Native service transport remains pending.

### D25 — Consolidated profile sensors
- Supersede the 34-helper preview with one native read-only sensor per profile and zero writable helpers. Retain private durable state and replace helper tests with sensor projection tests. Live runtime remains inactive.

### Documentation governance
- Record D26 (future MkDocs Material site), reconcile D25 documentation, add security/privacy, interface/state machine, backup/release and traceability documentation. Add baseline documentation checks to existing CI. No live runtime or site deployment changes.

### Runtime foundation
- Share archive lock implementation across profile commits and maintenance, align HAOS preview path, and isolate its synthetic event listener. Add a reference 90-second sensor freshness envelope and six tests; live sensor expiry and station watchdog remain pending.

### Native sensor expiry preview
- Generate a 30-second freshness reevaluation trigger, retain original lease timestamps, clear expired/invalid views, and add three package contract tests. Live HAOS template rendering and station watchdog remain pending.

- Centralize approved timing constants (30-second heartbeat and HA polling, 90-second lease, planned 30-second native ESPHome API watchdog); investigate deadline-driven expiry before production.

### Runtime reconciliation preview
- Add serialized engine reconciliation, private active occurrence persistence, sanitized freshness envelope and seven tests. Update deferred firmware connectivity policy. No live commands, firmware or notification dispatch.

### Synthetic reconciliation transport
- Add fixed-profile shell-command bridge and generated single-mode HA automation for startup and 30-second reconciliation. Persist private schedule identity, reject unknown changes and recovery gaps over seven days in the preview, isolate synthetic storage, and add six tests. Live HAOS validation remains pending.

### Reference command authorization
- Add profile-scoped trusted-context policy, exact occurrence binding, time-limited command envelopes, and durable replay receipts committed with engine transitions. Add nine tests and document live identity/transport limitations. No command ingress or notification effects enabled.

### Native-first direction (D27)
- Record approved simplicity policy, close signed-token proposal without merge, and document runtime simplification priorities. No runtime behavior changes in this PR.

### Simplified native command contract
- Replace pre-alpha command envelopes, separate command TTLs and replay receipts with plain occurrence-specific action IDs and durable history generation. Retain configured caller mappings, station hold and ambiguity checks, undo/restart protection, and existing durable storage. No live ingress or signed tokens.

### Synthetic native reminder blueprint
- Connect native startup/tick and Companion action triggers to the existing coordinator, with schedule inputs from the blueprint, serialized acknowledgment, generic test notification and clear-on-accept. Add four transport tests. HAOS validation and remaining actions pending.

### Synthetic timed snooze
- Add native 15/30/60-minute snooze actions, durable resume timestamps and actor provenance, resume-relative repeat anchor, notification clearing after acceptance and three transport tests. No additional helpers or timers. HAOS/iOS validation pending.

### Synthetic native location reminders
- Reuse existing location deferral state and fallback deadline; add configured zone actions, native person state reconciliation and four transport tests. No extra tracking or timers. HAOS/iOS validation pending.

### Synthetic parent escalation
- Add native parent notification fanout, per-period delay overrides, durable once-per-occurrence escalation issuance and four transport tests. Preserve reminder cadence and action validity across issuance. Delivery is best effort; HAOS validation pending.

### Synthetic overdue resolution
- Add durable once-per-occurrence resolution marker and native parent notification update after acknowledgment of an escalated reminder. Three transport tests; no new helper or service. Delivery and tag replacement remain unverified on HAOS/iOS.

### Synthetic skip and undo
- Wire native skip and phone correction actions, configurable undo window, durable immediate parent skip notice, and four transport tests. Preserve original history and reject stale actions. Dashboard and HAOS/iOS validation pending.

### Synthetic critical alerts
- Wire existing critical-alert preference to native iOS interruption level for reminders and parent escalation/skip alerts. Keep routine confirmations ordinary. Add static contract test and update documentation. No runtime dependencies or services.

### Synthetic parent confirmation
- Add native parent escalation confirmation action and linked HA person/user mapping, preserve actual confirming actor, reject unauthorized and obsolete actions, and add four transport tests. Native identity rendering and device delivery remain unverified.

### Synthetic optional medication labels
- Enable existing opt-in label preference for personal reminders only; generic by default and no labels in bridge, sensor or archive. Add static configuration test. HAOS/iOS validation pending.

### Native family dashboard preview
- Add standard Lovelace Markdown dashboard generator with one card per profile, per-period status and scheduled time, unavailable/expired view handling, and two configuration tests. Read-only preview; HAOS rendering and dashboard actions pending.

### Dashboard commands
- Add exact occurrence selection, native script and dashboard entry, mapped user authorization and durable acknowledgment/undo. Three transport tests and dashboard configuration updates. Live validation and software release documentation pending; physical station deferred.

### History dashboard
- Native history tab with ten recent relevant events per profile, preserving the 90-day archive. Profile filtering, shared read lock, local timestamps, source and stale/unavailable indication. No new entities or writable helpers.

### Streamlined dashboard review
- Native period buttons request a fresh exact-occurrence phone confirmation for acknowledgment or undo; no JSON entry on the normal path. Preserve direct exact-selection fallback, native user mapping and durable replay guard. Live validation pending.

### Offline installation bundle
- Stage the native blueprint, required runtime modules, shared package, one read-only sensor per profile, synthetic profile files and dashboard with a single local command. Refuse existing output paths and invalid checkpoints. No live deployment, enabled automation or hardware required.

### Schedule migration and recovery
- Explicit offline end-of-day cutover for settled synthetic profiles, rejecting timezone changes, unresolved occurrences and ambiguous future history. Preserve prior archive and reject ordinary mismatched schedules. Extend known initialized recovery to 90 days, retaining seven-day initialization limit.

### Software regression hardening
- Expose an eligible upcoming occurrence when the previous same-period occurrence is no longer actionable; exact selection is validated against durable occurrence identity and generation. Label selection with scheduled local date/time. Continue independent notification actions after a notification error. Add concurrent five-profile and same-occurrence replay tests, overlap and crash recovery tests, and static notification failure configuration checks. Native delivery remains unverified.

### Consolidated software documentation
- Add candidate installation, family user guide, troubleshooting and rollback instructions. Distinguish pre-deployment candidate gates from live software acceptance and deferred hardware release gates. Clarify the native preview state root and legacy example restrictions.

### Persistent storage write reduction
- Keep durable state revisions and checkpoints unchanged on no-op heartbeats while renewing freshness. Commit all real state changes and events immediately using the existing journal. Skip unchanged archive maintenance rewrites; retain 90-day pruning and crash recovery. Recorder settings remain unchanged; measure native Recorder and storage behavior on HAOS.

### Documentation website
- Automatically publish the development preview after all required CI checks pass on main. Manual CI dispatch uses the same gate; pull requests never publish.
- Add an allowlisted Material for MkDocs build, strict validation and static Mermaid rendering in the existing CI job. Include source revision and development labeling, pinned direct tool versions and a manual GitHub Pages publishing workflow. Actual deployment and multi-version publishing remain pending.

### Local-day dashboard correction
- Project today's local calendar day independently of the private durable slots, show earlier unresolved occurrences separately, and reject previous-day dashboard publications. Show future schedules outside the early window without creating action eligibility or fabricating past history. Expose every eligible exact occurrence grouped by period, including same-period overlaps, and request separately dated phone confirmations. Update runtime, blueprint, sensor package and dashboard together; no private state migration. HAOS rendering remains unverified.

### Direct dashboard acknowledgment and undo
- Replace the separate phone review and manual JSON workflow with native one-tap Acknowledge and Undo buttons. Keep rare earlier/tomorrow choices in Other dates; select one exact fresh descriptor at invocation and revalidate authorization, generation and eligibility in the existing coordinator. No new helpers or custom frontend; HAOS execution and feedback remain unverified.
