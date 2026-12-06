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
- Two separately authenticated non-admin users with native person mappings: a parent owns the first profile and is explicitly configured as caregiver of the second (child). Verify child self-acknowledgment/undo, parent caregiver acknowledgment/undo, and rejection of child acknowledgment of the parent with no durable history change.
- Duplicate acknowledgment history protection; expiry when heartbeat stops and fresh publication after resuming.
- Durable acknowledgment after container restart and undo; both non-admin clients must authenticate with their original tokens and retain their Person mappings through the dynamically resolved container endpoint (including changed Docker port mappings).
- Failure diagnostics: configuration check output, container logs when available, and a dashboard screenshot on browser failure. No configuration directory, credentials, token, or history files are uploaded.

The fixture uses a temporary directory, a randomly generated admin password, loopback port binding and a notification group with no recipients. No personal data or external HA URL is accepted. The test container is destroyed at the end of the run. The onboarding owner is used for test setup and observation only. Parent and child receive separate random passwords and tokens; no family role grants HA administrator rights. All accounts are destroyed with the disposable configuration. The test checks application-level authorization through native dashboard commands; it does not yet establish that lower-level shell-command or other service entry points cannot bypass authorization. Treat that as an outstanding security release gate.

The live test does not replace [HAOS validation](haos-validation.md) or the [acceptance plan](acceptance.md). Real iOS delivery and caregiver notification actions, direct transport bypass testing, firmware, Wi-Fi recovery and hardware behavior remain separate. This is a first implementation, not evidence of a successful run until the workflow passes.

Documentation: [CC-BY-SA-4.0](../LICENSES/CC-BY-SA-4.0.txt).
