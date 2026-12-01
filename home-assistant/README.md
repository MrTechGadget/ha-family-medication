# Home Assistant

Planned reusable automation blueprint, packages/helpers, dashboards and generic example configuration. Five profiles, three periods each. Implementation pending. See [approved functional decisions](../docs/decisions.md), including one-time parental escalation (30-minute default), early acknowledgment, undo, skips and optional medication names. Use placeholders for notify.mobile_app_example, person.example and zone.example_work. Keep actual entity mappings local. Validate notification actions and iOS critical alert permissions against supported Companion app versions.

## Licensing

- Original automations, blueprints, dashboards, YAML configuration and scripts: **[GPL-3.0-or-later](../LICENSES/GPL-3.0-or-later.txt)**.
- Standalone prose documentation, including this README: **[CC-BY-SA-4.0](../LICENSES/CC-BY-SA-4.0.txt)**.

Third-party material retains its own license. See the [project licensing policy](../LICENSING.md) for scope and contribution requirements.

## Blueprint installation and updates

**Development only:** the [blueprint scaffold](blueprints/automation/ha_family_medication/medication_reminder.yaml) previews the configuration UI; its condition is always false and it cannot send reminders. Do not use it for medication management. A helper package generator is available for development; runtime wiring and firmware are pending.

For local UI inspection, copy `blueprints/automation/ha_family_medication/medication_reminder.yaml` into `/config/blueprints/automation/ha_family_medication/medication_reminder.yaml`, then reload automations. Open Settings → Automations & scenes → Blueprints and create a disabled test automation. The minimum schema version is 2024.6.0 (input sections); actual supported runtime versions will be established by testing.

### Published installation (future)

After the repository is published and a tested release exists, import the canonical GitHub file URL using Settings → Automations & scenes → Blueprints → Import Blueprint. Provide a My Home Assistant import badge in the root README at release. Set `blueprint.source_url` to the actual stable canonical file URL at publication; do not use a guessed owner or URL. Keep the public file path stable. The development scaffold must not be advertised as ready to use.

Create one automation instance per person (five for this family), selecting the person's entity, iPhone notification action, three period schedules, zones and escalation preferences. The previous inert per-period scaffold is incompatible: recreate preview instances only; no production data migration is required. A shared state/acknowledgment interface must coordinate the five physical buttons and all instances. Persistent helpers must be provisioned separately; a blueprint import does not create them. Document helper setup and migration before releasing.

### Upgrade policy

- Publish stable changes at the same canonical URL; keep development changes separate from the release channel.
- Review release notes and back up configuration and persistent state before re-importing. Use the blueprint menu → Re-import blueprint, then reload automations as needed. Existing instances share the updated blueprint.
- Keep input keys, selector value types, event/action identifiers, and helper contracts stable. Add optional inputs with defaults. Never silently rename or remove existing keys; breaking changes require an explicit migration or a new major-version blueprint path.
- Use semantic versioning for releases and a changelog. Test old instance inputs against new releases, including active snoozes, pending escalation and stale actions. Verify rollback from a tagged previous version and state backup.
- Use selectors for entity and time inputs; the notification action name is a text input because it is an action rather than an entity. Validate optional destination lists and action names in the eventual runtime implementation.

References: [Blueprint schema](https://www.home-assistant.io/docs/blueprint/schema/), [Using blueprints](https://www.home-assistant.io/docs/automation/using_blueprints/), [Authoring guidance](https://contributors.home-assistant.io/marketplace/guides/blueprints/).

## Reference state engine

`state_engine.py` is an executable, platform-independent model of dose identity, early acknowledgment, rollover, skips, deferral, arrival, undo and one-time escalation. JSON serialization exercises state restoration but does not itself write durable storage. The caller must authorize actors, supply scheduled UTC occurrences, serialize transactions, persist before dispatching notifications and reconcile after downtime. No notification delivery, calendar generation or HA helper adapter is implemented. A separate reference JSONL retention utility is implemented; runtime retention is pending. The station channel identifies the assigned profile, not the actual person pressing the button. The blueprint remains inactive.

Architecture approved (D11): native blueprint/helpers, structured sensors and Recorder plus JSONL; use the model as a test oracle. Do not install the Python file as a Home Assistant integration.

## History development

See [history design](../docs/history.md) for the native example package, JSONL utility and 90-day retention policy. Neither package nor blueprint has been runtime-tested.

## Development helper provisioning

Generate a package for each stable opaque profile ID on a development machine:

```bash
python home-assistant/helper_package.py p1 > medication_p1.local.yaml
```

Output is JSON syntax, which is valid YAML. Use a separate file per profile in the existing HA packages configuration. Match the blueprint profile ID to the generated package. Do not overwrite existing helper definitions or reset state. Three slots each have status, occurrence, destination, actor, source, timestamps and notice markers. No `initial` values are set, allowing native restore behavior. Fresh or inconsistent helper states must be treated as uninitialized until reconciled. This generator does not create live entities automatically or configure a working automation. Helper updates are not atomic; runtime reconciliation, unique event IDs, and crash behavior remain to be designed and tested. Local timestamps require DST testing. Actual profile IDs and packages stay local.

### HAOS 2026.10.x development target

The target installation is Home Assistant OS 2026.10.x; the blueprint remains inert.
For synthetic archive testing only, copy `archive_bridge.py` and `history_archive.py`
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
trusted checkpoint and unchanged historical schedule for that interval. The package
generator now creates 34 helpers per profile (170 for five), including a UTC recovery
checkpoint. Regenerate development packages before future runtime testing; preserve
existing helper states. The checkpoint is not yet consumed by the inactive blueprint.
Do not deploy this reference as a medication reminder. Ambiguous physical presses
must be rejected without confirming either occurrence.
