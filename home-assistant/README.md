# Home Assistant

**Current entry point:** [Software installation and configuration](../docs/installation.md), [family user guide](../docs/user-guide.md), and [troubleshooting](../docs/troubleshooting.md). The material below records development milestones and legacy examples; where it describes a feature as pending that has since been implemented, use the consolidated guides and current source. Do not install legacy example publishers with the native bundle. No live deployment until the software candidate is complete.

Synthetic native automation blueprint, sensor packages, dashboards and generic example configuration. Up to five profiles, three periods each. Live validation pending. See [approved functional decisions](../docs/decisions.md), including one-time parental escalation (30-minute default), early acknowledgment, undo, skips and optional medication names. Use placeholders for notify.mobile_app_example, person.example and zone.example_work. Keep actual entity mappings local. Validate notification actions and iOS critical alert permissions against supported Companion app versions.

## Licensing

- Original automations, blueprints, dashboards, YAML configuration and scripts: **[GPL-3.0-or-later](../LICENSES/GPL-3.0-or-later.txt)**.
- Standalone prose documentation, including this README: **[CC-BY-SA-4.0](../LICENSES/CC-BY-SA-4.0.txt)**.

Third-party material retains its own license. See the [project licensing policy](../LICENSING.md) for scope and contribution requirements.

## Offline preview bundle (preferred development setup)

Build the software-only bundle in a new local staging directory with Python 3.10+ and an installed IANA timezone database. Use fictional profiles only and supply an explicit timezone-aware trusted start within seven days of generation. For example, substitute a current trusted timestamp in:

```bash
python home-assistant/build_preview_bundle.py preview-bundle --profiles p1 p2 p3 p4 p5 --timezone America/New_York --trusted-start "$TRUSTED_START"
```

The bundle contains a `config` tree with the canonical blueprint, required runtime modules, synthetic profile files and a single shared native package containing the shell command, scripts and five read-only sensors. `dashboard.yaml` is separate for the raw dashboard editor. `manifest.json` lists staged runtime files and profile IDs. The installer refuses existing output directories and never changes a running HA configuration or generates an enabled automation. Do not deploy until release-candidate documentation and software are complete. At that point back up HA, inspect the staged files, copy only nonconflicting files, enable packages using the existing HA configuration, create one disabled blueprint automation per profile in the UI, configure fictional targets and schedules, and check configuration before enabling synthetic tests. Keep generated local files out of Git. Do not install legacy preview publishers alongside the bundle. Actual HA entity IDs must match dashboard references. No station or hardware setup is required.

## Blueprint installation and updates

**Development only:** the [blueprint scaffold](blueprints/automation/ha_family_medication/medication_reminder.yaml) supports synthetic test reminders and acknowledgments only; profile_enabled defaults to false. Do not use it for medication management. A read-only sensor package generator is available for development; runtime wiring and firmware are pending.

For local UI inspection, copy `blueprints/automation/ha_family_medication/medication_reminder.yaml` into `/config/blueprints/automation/ha_family_medication/medication_reminder.yaml`, then reload automations. Open Settings → Automations & scenes → Blueprints and create a disabled test automation. The minimum schema version is 2024.6.0 (input sections); actual supported runtime versions will be established by testing.

### Published installation (future)

After the repository is published and a tested release exists, import the canonical GitHub file URL using Settings → Automations & scenes → Blueprints → Import Blueprint. Provide a My Home Assistant import badge in the root README at release. Set `blueprint.source_url` to the actual stable canonical file URL at publication; do not use a guessed owner or URL. Keep the public file path stable. The development scaffold must not be advertised as ready to use.

Create one automation instance per person (five for this family), selecting the person's entity, iPhone notification action, three period schedules, zones and escalation preferences. The previous inert per-period scaffold is incompatible: recreate preview instances only; no production data migration is required. A shared state/acknowledgment interface must coordinate the five physical buttons and all instances. One read-only profile sensor must be provisioned separately; a blueprint import does not create it. No writable helpers are required (D25).

### Upgrade policy

- Publish stable changes at the same canonical URL; keep development changes separate from the release channel.
- Review release notes and back up configuration and persistent state before re-importing. Use the blueprint menu → Re-import blueprint, then reload automations as needed. Existing instances share the updated blueprint.
- Keep input keys, selector value types, event/action identifiers, and sensor contracts stable. Add optional inputs with defaults. Never silently rename or remove existing keys; breaking changes require an explicit migration or a new major-version blueprint path.
- Use semantic versioning for releases and a changelog. Test old instance inputs against new releases, including active snoozes, pending escalation and stale actions. Verify rollback from a tagged previous version and state backup.
- Use selectors for entity and time inputs; the notification action name is a text input because it is an action rather than an entity. Validate optional destination lists and action names in the eventual runtime implementation.

References: [Blueprint schema](https://www.home-assistant.io/docs/blueprint/schema/), [Using blueprints](https://www.home-assistant.io/docs/automation/using_blueprints/), [Authoring guidance](https://contributors.home-assistant.io/marketplace/guides/blueprints/).

## Reference state engine

`state_engine.py` is an executable, platform-independent model of dose identity, early acknowledgment, rollover, skips, deferral, arrival, undo and one-time escalation. JSON serialization exercises state restoration but does not itself write durable storage. The caller must authorize actors, supply scheduled UTC occurrences, serialize transactions, persist before dispatching notifications and reconcile after downtime. Calendar generation exists as a reference; notification delivery and live HA sensor transport remain unimplemented. A separate reference JSONL retention utility is implemented; runtime retention is pending. The station channel identifies the assigned profile, not the actual person pressing the button. The blueprint is synthetic-only and defaults to disabled.

Architecture approved (D11 and D25): native blueprint/read-only sensors, structured sensors and Recorder plus JSONL; use the model as a test oracle. Do not install the Python file as a Home Assistant integration.

## History development

See [history design](../docs/history.md) for the native example package, JSONL utility and 90-day retention policy. Neither package nor blueprint has been runtime-tested.

## Development sensor provisioning (D25)

Generate one native template sensor package per opaque profile ID:

```bash
python home-assistant/sensor_package.py p1 > medication_p1.local.yaml
```

JSON is valid YAML. Match the profile ID to the blueprint. Remove obsolete synthetic helper packages; do not delete unrelated entities. Five profiles need five read-only profile sensors and zero writable helpers. The optional shared history sensor is separate. The private durable store remains authoritative. Keep packages and actual profile mappings local. The preview listens for sanitized view events and invalidation; the generated preview now has a 30-second expiry check for the 90-second lease. Live transport and the independent station watchdog remain pending. Do not use for live medication reminders.

### HAOS 2026.10.x development target

The target installation is Home Assistant OS 2026.10.x; the blueprint is synthetic-only.
For synthetic archive testing only, copy `archive_bridge.py`, `archive_lock.py` and `history_archive.py`
to `/config/medication_tools/` and install `history_package.haos.example.yaml` as a
package. Do not install the File-based archive writer at the same time. To retain
native history, keep only the `template:` section from `history_package.example.yaml`.
Check configuration before restarting. Use Developer Tools to call
`shell_command.family_medication_archive_prune` and check the returned code.
The bridge uses the Core container's Python standard library; no pip installs or
host shell access are intended. All writers and pruning must use the bridge's lock.
The archive is pruned at startup, daily at 03:30, and on each append. Recorder is unchanged.
Use synthetic records only until HAOS runtime validation is complete. An event can
still be lost if HA stops between state update and archive delivery; there is no durable
outbox yet. Shell command timeouts and action exceptions need additional recovery tests.
Keep records and backups private; base64 is transport encoding, not encryption.
See [HA shell command documentation](https://www.home-assistant.io/integrations/shell_command/).

### Recovery reference and checkpoint
D23–D24 are approved. `recovery_reference.py` generates scheduled occurrences across a
known offline interval and reconciles them with the state engine. It requires a
trusted checkpoint and unchanged historical schedule for that interval. The private durable store retains the UTC recovery checkpoint. D25 replaces the
34-helper preview with one read-only sensor per profile. The checkpoint is not yet
consumed by the inactive blueprint.
Do not deploy this reference as a medication reminder. Ambiguous physical presses
must be rejected without confirming either occurrence.

The canonical runtime archive is /config/medication_history/history.jsonl (history.lock). The HAOS preview now uses the canonical path and listens only for synthetic record events. The separate File example is synthetic-only. Do not enable competing writers. See [backup and recovery](../docs/backup-recovery.md).

### Reconciliation preview

The runtime_coordinator.py module serializes recovery and reconciliation under the profile lock, persists state and history, and returns a sanitized freshness envelope. Initial reconciliation requires an explicitly trusted checkpoint and unchanged historical schedule. It retains active engine histories privately to preserve event IDs. It is not a shell command or live HA event publisher; the blueprint defaults to disabled.

### Synthetic shell-command transport (development only)

Copy the Python modules from this directory into /config/medication_tools. Generate the sensor and reconciliation packages separately with sensor_package.py p1 and reconcile_package.py p1; install both JSON-as-YAML outputs as local packages. Create /config/medication_tools/p1.local.json with schema_version 1, synthetic_only true, timezone (IANA name), periods mapping each enabled period to two HH:MM strings (weekday, weekend), trusted_start (timezone-aware ISO timestamp within the last seven days), and early_minutes (0–240). Use fictional profiles and schedules only. The transport uses /config/medication_history/transport_preview, isolated from the canonical archive. Never install alongside a live runtime or another publisher for the same profile. The preview automatically reconciles on startup and every 30 seconds, with one active run per profile. A failed or malformed response invalidates the view where HA continues action execution; otherwise the lease expires. Check configuration, logs, restart/reload and timeout behavior on HAOS before any further integration. See [Shell Command](https://www.home-assistant.io/integrations/shell_command/). No medication commands or notifications are enabled.

### Reference command policy (not a live endpoint)

command_policy.py validates configured native caller context and plain occurrence-specific action IDs with durable history generation. A successful transition invalidates old actions even after restart or undo; no separate replay receipts, token signing or TTLs. Station requests must satisfy unique eligibility and trusted hold duration. The coordinator can return private candidate action identifiers with include_actions=True; they are not published in the profile sensor. Native ingress and identity mapping remain pending. The synthetic reconciliation package still does not accept commands.

### Native reminder preview setup

For fictional test data only: copy the Python modules into /config/medication_tools, generate the shared shell package with reconcile_package.py --native-shell and the profile sensor with sensor_package.py p1. Install both as local packages. Do NOT install the older generated reconciliation automation for this profile. Create p1.local.json as described above; the blueprint overrides periods and early_minutes, so those two JSON values are unused by the native preview. The file still supplies explicit synthetic opt-in, timezone and trusted initial checkpoint. Import the blueprint, configure one instance per profile with a test notification target and enable the synthetic profile. Use a fictional schedule with a due time after the trusted checkpoint. Check HA configuration and restart. Native Companion action events require a user_id in the original event context; the preview trusts household HA users and does not enforce individual caregiver mappings yet. Acknowledgment must persist before clearing the notification. Repeat timing and native action rendering need HAOS testing. All notifications are labeled synthetic; station ingress remains pending. Never use for actual medication.

Timed snooze preview: choose 15, 30 or 60 minutes from the synthetic notification. The existing durable resume timestamp suppresses reminders until reconciliation reaches the deadline; a new due transition anchors the reminder cadence and creates fresh action identifiers. Clear the old notification tag only after durable acceptance. The next scheduled period supersedes unresolved snoozed occurrences. No new HA timers or helpers. Native notification button presentation (four actions), delivery, queue latency and actual resume timing require HAOS/iOS validation.

Location preview: configure the person entity and home/work/school/custom zones using existing selectors. Synthetic notifications offer configured destinations other than the observed current zone. The native person state trigger and existing heartbeat reconcile the selected destination; the fallback is 120 minutes by default. If a selected zone is already reached, the reminder resumes immediately. Unknown or ambiguous presence uses the fallback. The preview matches person state to zone friendly name (home handled separately); use unique zone names and validate on HAOS. The actual number of visible iOS actions is not yet verified; a native secondary action-selection flow may be needed. No extra trackers, timers or services.

Synthetic parental escalation: enable parent escalation, configure parent mobile notification actions, and use the default 30-minute delay or per-period overrides. The deadline is measured from scheduled due time, independent of snooze and location deferral. Only the current unresolved occurrence qualifies. Escalation issuance is persisted before native notification dispatch; restart does not repeat it. A crash before dispatch can lose the alert; no retry service is introduced. Parent confirmation is available in the synthetic preview. Test only with fictional profiles.

Synthetic resolution: the existing notify_parents_on_resolution setting (default true) enables a single parent notification after acknowledgment of a previously escalated occurrence. Configured parent mobile actions receive the update using the original escalation tag. Acknowledgment is not verified ingestion. No historical or repeated resolution notices are generated. Actual iOS tag replacement and delivery remain untested.

Synthetic skip and undo: select Mark test skipped to record a distinct skipped state and optionally notify configured parents immediately. A successful acknowledgment sends an Undo acknowledgment action with a configurable 15-minute default window (zero disables undo). Undo restores the eligible occurrence and retains the original history. The correction button may remain visible after expiration, but expired actions are rejected. Parent skip notices use the existing at-most-once dispatch pattern; a crash before dispatch can lose the notification. No new helpers or timers. Dashboard controls and real iOS action presentation require further testing.

### Critical alert preview

The existing critical_alerts input defaults to true and controls native iOS interruption level for reminders and parent escalation/skip alerts. Disable it for quiet synthetic testing or grant the Companion App critical-alert permission to test Focus and silent-mode behavior. Acknowledgment and resolution confirmations remain ordinary. No sound volume override or new service is used. Actual delivery and permission behavior remain unverified on iOS. Fictional medication labels are optional in personal synthetic reminders and hidden by default.

### Parent confirmation preview

Link the profile person and each caregiver person to their native HA users. Select caregiver people in the blueprint and configure parent mobile notification actions separately. Escalation includes a confirmation button if caregivers are mapped. The action remains valid through snooze and arrival but not after acknowledgment/undo or rollover. The actual confirming HA user ID is stored in private history. Unlinked people are not authorized by the current blueprint. Parent confirmation clears the current child reminder when applicable and replaces or clears the escalation notification. No correction notification is sent to the child for a parent confirmation; parent/dashboard correction UI remains pending. Verify linked identity, action event context, and recipient configuration on HAOS before any real use.

### Optional medication label preview

Enter fictional labels in each period's optional medication names input. Personal test notifications remain generic unless Include fictional medication names in personal test notifications is explicitly enabled. Empty labels remain generic. Parent alerts and confirmations do not include labels. Labels stay out of the runtime bridge, sensor and JSONL archive, but HA configuration/traces can contain them and opted-in notification text can be visible on a locked phone or delivered through push infrastructure. No actual medication names should be entered during synthetic testing.

### Native family dashboard preview

Generate a standard Lovelace dashboard with `python home-assistant/dashboard_preview.py p1 p2 p3 p4 p5 > dashboard.local.yaml` from the repository root. Copy the generated JSON (valid YAML) into the raw configuration editor of a new dedicated dashboard; do not overwrite an existing dashboard. Verify the actual entity IDs in Developer Tools and adjust the generated sensor.medication_p1 through sensor.medication_p5 references if HA assigned different IDs. Rename card titles locally as desired. The native Markdown cards display today's local-date per-period status and full scheduled date/time, with earlier unresolved occurrences shown separately. They hide status when the sensor is unavailable, unhealthy, expired or from a previous local day. No custom frontend cards, additional entities or helpers. Manual acknowledgment, undo and history are described below. Use fictional data only. HAOS rendering and refresh behavior require validation.

### Dashboard command preview

Regenerate the native shell package (`reconcile_package.py --native-shell`), sensor packages and dashboard after updating the Python modules and blueprint. On the synthetic dashboard copy an available period's exact selection JSON, open the Run exact test command script, enter the profile ID and paste the selection. If the script dialog does not expose fields, use Developer Tools → Actions → `script.family_medication_dashboard_command` with `profile` and `selection` (JSON string). The action uses native event user context and configured member/caregiver mappings. Stale occurrence/generation, unauthorized users and expired undo requests are rejected. The displayed descriptor is not a credential. No writable helpers or custom frontend. Live HAOS script dialog, event context and refresh behavior remain unverified. Do not deploy before the software release candidate and documentation are complete; ESPHome is deferred.

### Native history view

Regenerate the dashboard and each profile sensor package after updating the runtime modules and blueprint. Open the History tab to view up to ten recent relevant events per profile (acknowledged, skipped, missed, undone or escalated), newest recorded timestamp first. Scheduled and recorded times display in Home Assistant local time. The full 90-day archive remains unchanged; the ten-event limit affects only the displayed rows. The dashboard omits raw actor IDs and medication names, and identifies the recorded channel, not the identity of the caregiver. All household users with access to the sensor may see its attributes; this is not a per-user privacy boundary. A missing or unreadable archive or expired sensor lease displays History unavailable, not an empty history. Archive read errors alone do not suppress reminders. Live HAOS rendering remains unverified.

### Streamlined period review

Regenerate the native shell package and dashboard. In Review, choose the profile's period and confirm the request. This requests a fresh, occurrence-specific Companion App notification for each eligible occurrence of the selected period; it does not acknowledge or undo anything itself. Check the dated selection if the same period overlaps across midnight. The message identifies the scheduled local date/time and operation. Confirm on the phone only if it is the intended occurrence. Existing command policy verifies native user mapping, occurrence, generation and eligibility on final confirmation. Member requests go to the member's configured mobile notification target; caregiver requests go to configured parent targets, where any authorized mapped user may confirm. This is not a private per-caregiver routing mechanism. The final history source is phone, not dashboard, because the actual confirmation is a phone action. If no eligible occurrence or no applicable target exists, no confirmation is sent. The exact JSON script remains an advanced dashboard-only fallback. No persistent selection helper, custom frontend or new archive is added. HAOS script event identity propagation, notification delivery and rendering still require release-candidate testing.

### Schedule changes and longer offline recovery

See [backup and recovery](../docs/backup-recovery.md) for the guarded offline schedule cutover. Normal blueprint changes remain fail-closed until the stored timetable is explicitly migrated. The initialized-profile recovery bound is 90 days; initial trusted start remains seven days. Synthetic only.
