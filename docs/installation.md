# Software installation and configuration

**Scope: original blueprint preview (Core 2026.10.4).** This guide and its screenshots do not describe the replacement native integration. See [native integration progress and testing](custom-integration-migration.md) for its capabilities and limitations.

**Development preview — fictional data only.** These are the proposed steps for the software release candidate, not permission to install now. Wait until the candidate and documentation are complete. No ESPHome station, HACS, external database or writable helper is needed. The bundle includes a local notification transport component. Target HAOS 2026.10.x; live installation is not yet verified.

## 1. Prepare

- Obtain the exact candidate source ZIP and manifest from the approved prerelease, verify SHA256SUMS using the trusted release channel, extract to a new staging directory, and record its full SHA. Do not use a moving development branch for a test deployment.
- Requirements: Python 3.10 or newer on the staging computer (Windows, macOS or Linux).
- Make a full Home Assistant backup and save it outside the HA host. Record existing package configuration, automations, dashboard and any existing preview state. See [backup and recovery](backup-recovery.md).
- Choose one to five opaque profile IDs (for example p1 through p5). Create fictional test labels and identify the corresponding HA person entities and registered Companion App notification devices. Link each member and caregiver person to the appropriate HA user. Use test recipients, not unattended real medication reminders.

## 2. Generate the bundle

From the repository root, choose a new output directory. Use the current UTC time as the trusted start for a fresh test; this asserts that no earlier schedule history is known. The timestamp must be timezone-aware and no more than seven days old.

```bash
TRUSTED_START=$(python3 -c 'from datetime import datetime, timezone; print(datetime.now(timezone.utc).isoformat())')
python3 home-assistant/build_preview_bundle.py preview-bundle --profiles p1 p2 p3 p4 p5 --trusted-start "$TRUSTED_START"
```

On Windows, use PowerShell instead:

```powershell
$trustedStart = py -c "from datetime import datetime, timezone; print(datetime.now(timezone.utc).isoformat())"
py home-assistant/build_preview_bundle.py preview-bundle --profiles p1 p2 p3 p4 p5 --trusted-start "$trustedStart"
```

The schedule timezone is taken automatically from the running Home Assistant instance, not the staging computer. The generator writes the canonical blueprint, runtime Python modules, profile JSON files and a combined native package beneath preview-bundle/config. It also writes dashboard.yaml, manifest.json and INSTALL.txt. It refuses an existing output directory. Review the manifest and generated files; do not commit them. The generated profiles use fictional 08:00 and 20:00 defaults, and no automation is created or enabled.

## 3. Stage Home Assistant files

During the approved test window only, copy the contents of the staged config directory into HA's /config using your established configuration-file access method. If you plan to use the import button in step 4, omit the staged blueprints directory; otherwise copy it as the offline alternative. Compare every destination first; do not overwrite unrelated files. The generated package is packages/family_medication_preview.yaml. If packages are not already enabled, add a packages include to the existing homeassistant mapping in configuration.yaml; never create a second homeassistant key or replace the file.

```yaml
homeassistant:
  packages: !include_dir_named packages
```

If packages already use another include convention, adapt the package placement to that convention. Do not install the separate legacy archive or reconciliation example packages; competing publishers can interfere. Do not put the runtime or archive under www. Check configuration using native HA controls, then restart when appropriate. Verify the five read-only sensors and scripts exist; unavailable before reconciliation is expected.

## 4. Configure disabled blueprint instances

The bundle includes a small `custom_components/family_medication_notify` notification transport adapter, enabled by the generated package. It resolves selected HA device IDs using the same mobile_app registration lookup as native device actions, preserving structured Companion notification payloads and supporting multiple recipients. It does not access medication state or change authorization. Restart Core after installing the component; do not install a blueprint alone. Older synthetic automations used text action names (`notify_action`, `parent_notify_actions`, `security_notify_actions`); before upgrading disable the automations, back up, and replace those inputs by selecting the intended devices in the new fields (`notify_device`, `parent_notify_devices`, `security_notify_devices`). Do not copy service names into the new inputs. Recreate the disabled automation if the editor retains obsolete keys; preserve profile ID and schedule. Verify each recipient using fictional messages before enabling testing.

The configuration screenshots below were captured from the native device-selector interface in a disposable synthetic CI instance. They are illustrative test settings, not recommended defaults.

### Import with My Home Assistant

[![Import blueprint into My Home Assistant](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2FMrTechGadget%2Fha-family-medication%2Fblob%2Fmain%2Fhome-assistant%2Fblueprints%2Fautomation%2Fha_family_medication%2Fmedication_reminder.yaml)

Once the support files from step 3 are installed and Core has restarted, select the button to open your own Home Assistant with the blueprint URL prefilled. Check the instance address, select Open link, then Preview and Import blueprint. The published site pins this button to its displayed source revision. Use it only when that revision matches your approved bundle; otherwise use the blueprint included in the bundle. The GitHub Markdown button points to development main and is for synthetic development only. Do not import a second copy if the matching blueprint is already installed; review any Override blueprint prompt before proceeding.

The button imports only the automation blueprint, not the runtime modules, packages, custom notification component, profile files or dashboard. Complete steps 1–3 first; the offline alternative is to copy the blueprint from your matching staged bundle and reload automations.

In Settings → Automations & scenes → Blueprints, select Family Medication — SYNTHETIC TEST ONLY and create one automation for each profile. Keep the profile_enabled input false until the test sequence calls for enabling it. Match each profile ID to its generated sensor and local JSON file.

<!-- ha-screenshots:blueprint:start -->

![Imported Family Medication blueprint in the native blueprint list](screenshots/01-blueprints.png)

![Configured synthetic profile automations](screenshots/02-automation-list.png)

<!-- ha-screenshots:blueprint:end -->

| Setting | Example / default |
| --- | --- |
| Display name | Test Person 1 |
| Person | person.example |
| Family member notification device | Select the fictional test phone from the mobile_app device picker |
| Profile ID | p1 |
| Morning | Enabled, 08:00 weekday and weekend |
| Afternoon | Disabled; 13:00 if enabled |
| Evening | Enabled, 20:00 weekday and weekend |
| Early acknowledgment | 60 minutes |
| Repeat interval | 15 minutes; 0 disables repeats |
| Undo | 15 minutes; 0 disables |
| Location fallback | 120 minutes |
| Parent escalation | Off initially; 30 minutes when enabled |
| Per-period escalation override | 0 inherits default |
| Critical alerts | On by default; turn off for quiet initial testing |
| Parent skip and resolution notices | On by default |
| Fictional medication labels | Hidden by default |

Set weekday/weekend times independently; do not choose overlapping scheduled times. Choose home, optional work/school and custom zone entities; keep friendly names unique. Configure caregiver person entities and parent notification devices separately using the native mobile_app device selectors. Set Security alert notification devices to trusted test caregiver devices on every profile (empty falls back to parent notification devices). Verify a synthetic security alert reaches the intended recipient; if both lists are blank only the HA alert and audit record are produced. Verify the notification targets with a generic test message. Actual HA entity IDs may differ from examples. Local JSON supplies explicit synthetic opt-in and the initial checkpoint; new bundles leave the timezone unset so the running Home Assistant instance supplies it. Blueprint inputs override the periods and early window. After initialization, do not change the timetable or early window without the explicit [schedule change procedure](backup-recovery.md).

<!-- ha-screenshots:configuration:start -->

![Native blueprint family member configuration](screenshots/03-profile-configuration.png)

![Morning schedule settings](screenshots/04-morning-schedule.png)

![Reminder frequency, critical alerts and parent escalation settings](screenshots/05a-notifications-escalation.png)

![Caregiver mapping and parent and security notification targets](screenshots/05b-caregiver-security.png)

![Early acknowledgment and undo settings](screenshots/06-acknowledgment-settings.png)

<!-- ha-screenshots:configuration:end -->

## 5. Install the dashboard

Create a dedicated dashboard in Settings → Dashboards. Open its raw configuration editor and paste the generated dashboard.yaml contents. JSON is valid YAML. Do not replace another dashboard. Verify the actual sensor IDs in Developer Tools → States match sensor.medication_p1 through sensor.medication_p5 (or the corresponding configured profile IDs). Direct dashboard actions derive the sensor ID from the profile ID. If HA assigned a different ID, resolve the conflict and rename the project sensor to its expected ID; do not rename an unrelated sensor. The dashboard has Family status, History and Other dates views. Install the matching generated package, blueprint and dashboard together; remove the obsolete dashboard review script if upgrading an older synthetic preview. Keep access limited to trusted household users; dashboard visibility is not a privacy boundary.

## 6. Verify before enabling

In Settings → System → General, verify Home Assistant's configured timezone is correct for the household. The coordinator uses this timezone automatically, including daylight saving transitions. Do not change it after initializing a profile without reviewing the stored schedule. Older bundles with an explicit timezone must match Home Assistant's setting. Check configuration again. Verify no competing publisher exists and all test recipients and user mappings are correct. The initial checkpoint must still be within seven days; regenerate a fresh staging bundle if necessary, rather than modifying existing durable state. Enable one fictional profile only when beginning the approved [HAOS validation](../tests/haos-validation.md). Verify it before enabling the remaining fictional profiles. Disable on unexpected behavior and follow [troubleshooting](troubleshooting.md).

Do not enter real medication names or rely on this preview for health decisions. Acknowledgment is not proof of ingestion. See the [user guide](user-guide.md) for the intended workflow and the [release gates](release-checklist.md) for remaining validation.

Documentation: [CC-BY-SA-4.0](../LICENSES/CC-BY-SA-4.0.txt).
