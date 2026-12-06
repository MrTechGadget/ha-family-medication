# Manual Home Assistant live tests

The [manual workflow](../.github/workflows/home-assistant-live.yml) is independent of the existing automatic CI. It runs only via workflow dispatch; do not configure it as a required PR check. In GitHub, choose **Actions → Home Assistant live tests (manual) → Run workflow**, select the branch, and run. The workflow must first exist on the default branch for GitHub to expose manual dispatch.

The test uses the existing synthetic preview bundle, the native automation blueprint, shell bridge, template sensors, and native dashboard. [ha-testcontainer](https://github.com/Lint-Free-Technology/ha-testcontainer) manages Docker and authentication. The initial target is Core 2026.10.4, matching the 2026.10.x HAOS acceptance target. Its upstream revision and GitHub Actions are pinned; transitive Python dependencies and the image digest are not locked.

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
- Direct transport negative authorization regression: using the original non-admin child session, submit a valid current synthetic parent occurrence selection directly to the native shell-command service, testing forged caller identity and a forged caregiver mapping. Require an explicit platform denial or a successfully executed bridge response with acceptance false, unchanged private parent snapshot and archive records, and unchanged healthy sensor state after a fresh heartbeat. A malformed request, transport failure, or stale occurrence does not count as evidence of enforcement. A durable unauthorized mutation fails the workflow immediately. The test runs after the other live checks; it is not run against a real installation.
- Duplicate acknowledgment history protection; expiry when heartbeat stops and fresh publication after resuming.
- Durable acknowledgment after container restart and undo; both non-admin clients must authenticate with their original tokens and retain their Person mappings through the dynamically resolved container endpoint (including changed Docker port mappings).
- Failure diagnostics: configuration check output, container logs when available, and a dashboard screenshot on browser failure. No configuration directory, credentials, token, or history files are uploaded.

The fixture uses a temporary directory, a randomly generated admin password, loopback port binding and two notification groups with no recipients. A test-only native automation captures the notify call payloads as persistent notifications, and a test-only native script emits mobile_app_notification_action events. Both exist only in the disposable configuration, never in the release bundle. Each persistent notification holds the latest payload per recipient/category (including clear commands), not a delivery receipt or a complete notification history. HA persistent notifications do not have native iOS-style buttons; the runner reads the captured action IDs and submits them through the script. No actual iOS device, push service, Companion webhook identity or OS-level action-count behavior is exercised. No personal data or external HA URL is accepted. The test container is destroyed at the end of the run. The onboarding owner is used for test setup and observation only. Parent and child receive separate random passwords and tokens; no family role grants HA administrator rights. All accounts are destroyed with the disposable configuration. The suite checks application-level authorization through native dashboard commands and includes a direct shell-command authorization regression. The latter is a security release gate; do not claim the direct transport is protected until the regression passes. A passing result covers only the exercised service, role claims and target, not all possible HA service entry points.

The live test does not replace [HAOS validation](haos-validation.md) or the [acceptance plan](acceptance.md). Real iOS delivery, actual Companion webhook identity, critical permissions and lock-screen behavior, broader native service authorization testing, firmware, Wi-Fi recovery and hardware behavior remain separate. This is a first implementation, not evidence of a successful run until the workflow passes.

Documentation: [CC-BY-SA-4.0](../LICENSES/CC-BY-SA-4.0.txt).
