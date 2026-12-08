# Manual Home Assistant live tests

The [manual workflow](../.github/workflows/home-assistant-live.yml) is independent of the existing automatic CI. It runs only via workflow dispatch; do not configure it as a required PR check. In GitHub, choose **Actions → Home Assistant live tests (manual) → Run workflow**, select the branch, and run. The workflow must first exist on the default branch for GitHub to expose manual dispatch.

The test generates the synthetic preview bundle without a staging timezone, configures Core with a non-UTC timezone and exercises automatic runtime timezone resolution. The test uses the existing synthetic preview bundle, the native automation blueprint, shell bridge, template sensors, and native dashboard. [ha-testcontainer](https://github.com/Lint-Free-Technology/ha-testcontainer) manages Docker and authentication. The initial target is Core 2026.10.4, matching the 2026.10.x HAOS acceptance target. Its upstream revision and GitHub Actions are pinned; transitive Python dependencies and the image digest are not locked.

## Run locally

Use a local Docker daemon, Python 3.13, and a dedicated temporary artifact directory. Do not use a remote or production HA instance.

```bash
python -m venv /tmp/fm-live-venv
source /tmp/fm-live-venv/bin/activate
python -m pip install -r tools/requirements-live-ha.txt
python -m playwright install chromium
python tools/live_ha_test.py --artifacts "$(mktemp -d)"
```

On Linux install Chromium system dependencies with `python -m playwright install --with-deps chromium` if needed.

## Coverage and isolation

- HA configuration check and real blueprint execution for two synthetic profiles.
- Freshness lease and heartbeat publication; independent profiles.
- Native Lovelace status and direct acknowledgment via Chromium using a non-admin parent identity.
- Synthetic iOS reminder payloads captured from real HA notify service calls into recipient-specific native persistent notifications: verify generic text, active interruption level, unique action types, tag identity, acknowledgment, skip and all three snooze action identifiers.
- Use the captured 15-minute snooze action, parent escalation during snooze, parent confirmation and resolution tag, child acknowledgment, notification clearing and captured correction/undo, stale action replay, and child skip with parent alert. The script emits the native Companion event using the real authenticated parent/child context.
- Two separately authenticated non-admin users with native person mappings: a parent owns the first profile and is explicitly configured as caregiver of the second (child). Verify child self-acknowledgment/undo, parent caregiver acknowledgment/undo, and rejection of child acknowledgment of the parent with no durable history change.
- Direct transport security detection regression: the disposable owner proves an eligible direct command can mutate state through REST and WebSocket. For each transport, the original non-admin child exercises three independent unauthorized scenarios. Require one security notification and one separate durable audit record per direct invocation, attributed to the authenticated Home Assistant account rather than any claimed command identity, plus delivery to the configured synthetic caregiver notification service. Report prevention outcomes and durable mutations separately; restore the synthetic occurrence after any mutation. A successful detection does not imply prevention. Normal dashboard, phone and heartbeat activity must not produce security alerts or audit writes. Verify the eight audit records survive restart.
- Duplicate acknowledgment history protection; expiry when heartbeat stops and fresh publication after resuming.
- Durable acknowledgment after container restart and undo; both non-admin clients must authenticate with their original tokens and retain their Person mappings through the dynamically resolved container endpoint (including changed Docker port mappings).
- Failure diagnostics: configuration check output, container logs when available, and a dashboard screenshot on browser failure. No configuration directory, credentials, token, or history files are uploaded.

The fixture uses a temporary directory, a randomly generated admin password, loopback port binding and three synthetic Companion App registrations without external push endpoints. A test-only native automation captures the notify call payloads as persistent notifications, and a test-only native script emits mobile_app_notification_action events. Both exist only in the disposable configuration, never in the release bundle. Each persistent notification holds the latest payload per recipient/category (including clear commands), not a delivery receipt or a complete notification history. HA persistent notifications do not have native iOS-style buttons; the runner reads the captured action IDs and submits them through the script. No actual iOS device, external push service, real Companion webhook actor identity or OS-level action-count behavior is exercised. No personal data or external HA URL is accepted. The test container is destroyed at the end of the run. The onboarding owner is used for test setup and observation only. Parent and child receive separate random passwords and tokens; no family role grants HA administrator rights. All accounts are destroyed with the disposable configuration. The suite checks application-level authorization through native dashboard commands and includes a direct shell-command authorization regression. The direct-call detection and attribution regression is a compensating-control release gate. Do not claim direct transport authorization is enforced: direct calls may still modify records. A passing result covers only the exercised service, role claims and target, not all possible HA service entry points.

The live test does not replace [HAOS validation](haos-validation.md) or the [acceptance plan](acceptance.md). Real iOS delivery, actual Companion webhook identity, critical permissions and lock-screen behavior, broader native service authorization testing, firmware, Wi-Fi recovery and hardware behavior remain separate. This is a first implementation, not evidence of a successful run until the workflow passes.

## Native security monitoring

Update the blueprint and the generated shared package and copy the new security audit module when updating the synthetic preview. Set **Security alert notification devices** on each profile to trusted caregiver mobile-app devices; an empty selection uses the existing parent notification devices. If neither is configured, only the Home Assistant alert and audit record are produced.

An enabled profile watches authenticated calls to its internal medication shell service. The monitor uses the service event's actual Home Assistant context user ID and the configured Person mappings; it never trusts the command's claimed identity or logs its payload. Every direct authenticated call, including an administrator's direct call, is outside the normal coordinator path and generates an alert about possible manipulation. The notification does not assert that a mutation occurred. The separate private security archive is at `/config/medication_history/security/security.jsonl`; it records account ID, profile, role, timestamp and event context, retains 90 days on subsequent audit writes, and is not medication history. Frontend notifications can be dismissed or lost on restart; the audit file is the durable record. Audit failures are surfaced in the frontend alert. Caregiver push delivery is best effort.

This is a limited detective control for the family threat model, not an authorization fix or tamper-proof audit system. A direct call can succeed before or despite notification delivery. Calls with no authenticated user ID cannot reliably be distinguished from native automation activity and are not attributed or alerted by this rule. It does not independently reconcile all durable mutations or cover arbitrary service/event entry points, disabled automations, queue exhaustion, host access or forged audit-writer invocations. Never automatically undo a medication status based on a security alert; verify independently.

## Documentation screenshot artifacts

The manual workflow also captures native Home Assistant UI screenshots with Chromium, using the disposable synthetic fixture. It waits for the expected UI state before capturing and uploads the complete PNG set and provenance manifest only after a successful run. The optional local runner argument is `--documentation-screenshots /path/to/new/output`; omit it for functional tests without screenshot capture. The documentation artifact is separate from failure logs. See [screenshot coverage and review](../docs/screenshots/README.md) for the persistent promotion procedure. These screenshots do not establish interactive HAOS installation or real iOS notification delivery.

Documentation: [CC-BY-SA-4.0](../LICENSES/CC-BY-SA-4.0.txt).

The mobile notification fixture registers synthetic Companion devices and captures the native notify service payloads. No real device or external push destination is used. Device selector migration and the transport adapter must pass the pinned Core live test before HAOS testing.

## Additional resilience regression scenarios

The disposable runner injects one-shot nonzero exit, malformed stdout and a real shell-command timeout into the staged bridge for `ci_one` only. It asserts an invalidation event, fresh recovery and unchanged medication history. A temporary delay fills the actual coordinator queue using stale action identifiers; the suite checks that it reaches capacity, drains, and accepts a new authorized acknowledgment exactly once. It does not establish that a full queue preserves all commands or security events. Malformed Companion and dashboard events and a manual trigger must leave state unchanged. Missing-device routing must not clear notifications on other synthetic devices or prevent an authorized dashboard acknowledgment. Direct adapter calls using a valid registered device ID must be rejected for owner, parent and child. A temporary second automation sharing `ci_one` checks durable replay protection and records the known configuration gap: duplicate enabled profile instances are not rejected by Home Assistant. This test is not evidence of duplicate-profile prevention. The duplicate automation and fault fixtures are removed/restored within the disposable configuration. No fault hooks are installed by the released bundle. Zone cardinality enforcement, action-count bounds, delivery-failure administrative alerts and actual iOS acceptance remain separate work.
