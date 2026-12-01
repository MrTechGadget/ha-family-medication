# HAOS validation record

Target: Home Assistant OS 2026.10.x. No live execution recorded.

For each run record exact OS/Core/Companion/ESPHome versions, commit SHA, synthetic profile IDs, timezone, configuration validation result, test case, expected/actual result, evidence and disposition. Do not attach real logs or medication data.

Initial sequence: validate generated package and disabled blueprint; verify startup invalidation; verify archive path and lock; exercise reconciliation and commands only when runtime is available; simulate restart, reload, network outage, malformed events and power interruption in a disposable environment. Use [acceptance plan](acceptance.md) as the release gate.

Documentation: [CC-BY-SA-4.0](../LICENSES/CC-BY-SA-4.0.txt).
