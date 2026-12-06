# HAOS validation record

Target: Home Assistant OS 2026.10.x. No actual HAOS/device acceptance execution recorded.

## Automated baseline (not HAOS acceptance)

- Source: `44eb25d3c13b57e86a371a478f677610cdbf4582`.
- [Standard CI](https://github.com/MrTechGadget/ha-family-medication/actions/runs/47676015852): passed.
- [Manual Core integration](https://github.com/MrTechGadget/ha-family-medication/actions/runs/47676057007): passed; Core target 2026.10.4, isolated Docker fixture, two fictional profiles and separate non-admin parent/child identities.
- Direct service detection: six of six unauthorized scenarios alerted with actual account attribution; four durable unauthorized mutations observed and alerted; two prevention results inconclusive. Eight direct-call audit records retained across restart. No false alerts in exercised normal operations. Captured notify service calls are not iOS delivery receipts.
- Repeat both workflows on the exact candidate commit before approving deployment. These baseline results do not establish HAOS, real Companion delivery or hardware acceptance.

## Candidate execution record (pending)

| Field | Value |
| --- | --- |
| Candidate version and full commit | Pending |
| SHA256SUMS verification | Pending |
| HAOS/Core/Companion versions | Pending |
| Test timezone and fictional profiles | Pending |
| Owner-approved test window | Pending |
| Off-host backup and recovery plan verified | Pending |
| Install/configuration validation | Pending |
| Real Companion and security alert delivery | Pending |
| Restore and rollback | Pending |
| Residual risk disposition and owner approval | Pending |

For each case in the acceptance plan retain expected and actual outcomes, timestamps and redacted evidence. Record failed, skipped and inconclusive cases separately; do not treat them as passed. Stop on uncertain acknowledgment, incorrect target or unexpected disclosure. No real medication records or credentials.

For each run record exact OS/Core/Companion/ESPHome versions, commit SHA, synthetic profile IDs, timezone, configuration validation result, test case, expected/actual result, evidence and disposition. Do not attach real logs or medication data.

Initial sequence: validate generated package and disabled blueprint; verify startup invalidation; verify archive path and lock; exercise reconciliation and commands only when runtime is available; simulate restart, reload, network outage, malformed events and power interruption in a disposable environment. Use [acceptance plan](acceptance.md) as the release gate.

Documentation: [CC-BY-SA-4.0](../LICENSES/CC-BY-SA-4.0.txt).
