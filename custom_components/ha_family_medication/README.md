# HA Family Medication custom integration

Synthetic-only native Home Assistant preview. The package includes native profile options, scoped member/caregiver identity mapping, validated Companion device targets, a durable state and schedule recovery engine, a 30-second refresh timer, authenticated acknowledgment/undo service and scoped dashboard profile discovery, status and recent history WebSocket APIs.

A bundled fictional Lovelace card is under development. It requires explicit dashboard resource/card setup; browser validation, administrator security push verification, personal/caregiver notification delivery (fictional mobile action handling under test), public schedule apply control, minimum Core compatibility and live HAOS validation remain outstanding. Generic security warnings can be sent to mapped active administrators' validated Companion devices; fictional personal reminders may be submitted to configured test devices; real medication use and automatic legacy data migration remain disabled.

See [native integration migration](../../docs/custom-integration-migration.md) and [native test guide](../../integration_tests/README.md) for implementation status, testing and release gates. Do not use this preview for real medication management.

Source license: [GPL-3.0-or-later](../../LICENSES/GPL-3.0-or-later.txt).

Documentation license: [CC-BY-SA-4.0](../../LICENSES/CC-BY-SA-4.0.txt).

Pure Companion payload construction is present for fictional reminders and caregiver updates; personal actionable routing, durable cadence and one-time caregiver escalation are connected to the timer; resolution, skip follow-up, personal clearing and actor-scoped phone correction are connected to committed commands; rollover/expiry cleanup remains pending.

The internal actionable routing adapter cross-checks native Companion registration mappings without exposing webhook credentials via service calls. It is version-sensitive; fictional personal delivery is wired into the timer with a bounded dispatch window.

Per-profile Notification preferences now configure repeat cadence, escalation enablement and per-period delays, critical alerts, skip and overdue-resolution follow-up; existing profiles inherit approved defaults. This does not change schedule identity.

Optional native location deferral uses a uniquely linked HA Person and selected zone entities, with a configurable 120-minute default fallback. No GPS coordinates are read or stored by the integration.

A bounded private notification cleanup ledger is now used for rollover and undo-expiry clearing. Cleanup is best effort and limited to currently authorized configured devices; physical delivery remains unverified.
