# Decision traceability

Reference coverage is module-level, not a claim that every approved behavior has a dedicated passing test. Actual HAOS validation remains pending; the manual disposable Core 2026.10.4 suite passed on commit `44eb25d3c13b57e86a371a478f677610cdbf4582`. D26 is a documentation delivery decision; D27 is an architectural policy. See [decisions](../docs/decisions.md) and [acceptance](acceptance.md).

| Decision | Requirement | Implementation or target | Relevant reference tests | Maturity |
|---|---|---|---|---|
| D01 | Early acknowledgment | state_engine.py | test_state_engine.py | Reference |
| D02 | Rollover | state_engine.py | test_state_engine.py; test_recovery.py | Reference |
| D03 | One-second hold | state_engine.py | test_state_engine.py | Reference; hardware pending |
| D04 | Per-period escalation delay | state_engine.py; blueprint | test_state_engine.py | Preview; live HAOS pending |
| D05 | One-time escalation | state_engine.py; runtime_coordinator.py; blueprint | test_state_engine.py; test_reconcile_transport.py | Preview |
| D06 | Location timeout | state_engine.py | test_state_engine.py; test_recovery.py | Reference |
| D07 | Undo | state_engine.py | test_state_engine.py | Reference |
| D08 | Optional medication names | blueprint | test_configuration.py | Preview; live rendering pending |
| D09 | Explicit skip | state_engine.py | test_state_engine.py; test_recovery.py | Reference |
| D10 | Parent confirmation | state_engine.py; command_policy.py | test_command_policy.py | Core dashboard/phone synthetic identity tested; direct service detection passed; HAOS pending |
| D11 | History and JSONL | history_archive.py; profile_store.py | test_history_archive.py; test_profile_store.py | Reference |
| D12 | One blueprint per person | blueprint; sensor_package.py | test_configuration.py | Preview |
| D13 | Early default 60 min | blueprint | None specific | Schema only |
| D14 | Location default 120 min | blueprint | None specific | Schema only |
| D15 | Repeat default 15 min | blueprint | None specific | Schema only |
| D16 | Undo default 15 min | blueprint | None specific | Schema only |
| D17 | Immediate child skip alert | runtime_coordinator.py; blueprint | test_reconcile_transport.py | Preview; live HAOS pending |
| D18 | Critical alerts default | blueprint | test_configuration.py | Preview; iOS validation pending |
| D19 | Generic lock screen | blueprint; sensor_projection.py | test_configuration.py; test_sensor_projection.py | Preview; iOS validation pending |
| D20 | Overdue resolution alert | runtime_coordinator.py; blueprint | test_reconcile_transport.py | Preview; live HAOS pending |
| D21 | 90-day retention; Recorder unchanged | history_archive.py; archive_bridge.py | test_history_archive.py; test_haos_preview.py; test_runtime_foundation.py | Reference; HA policy verification pending |
| D22 | HAOS target | history_package.haos.example.yaml | test_haos_preview.py | Preview only |
| D23 | Offline recovery | recovery_reference.py; profile_store.py | test_recovery.py; test_profile_store.py; test_transition_journal.py; test_runtime_coordinator.py; test_reconcile_transport.py | Reference |
| D24 | Ambiguous physical hold rejected | state_engine.py | test_recovery.py; test_state_engine.py; test_command_policy.py | Reference |
| D25 | One read-only sensor per profile | sensor_projection.py; sensor_package.py | test_sensor_projection.py; test_configuration.py; test_runtime_foundation.py; test_runtime_coordinator.py; test_reconcile_transport.py | Core synthetic expiry/restart passed; HAOS and station watchdog pending |
| D26 | MkDocs site | Strict build and diagram rendering | Repository validation CI; main-only Pages deployment after all CI checks pass | Deployment pending |

| D27 | Native-first simplicity | Architecture and contribution policy; simplification review | Documentation validation; functional regression tests | Approved; runtime simplification pending |

Additional evidence: [manual Core run](https://github.com/MrTechGadget/ha-family-medication/actions/runs/47676057007) verified dashboard, synthetic phone actions, parent/child roles, freshness and restart, and six direct unauthorized scenarios detected with correct attribution; four unauthorized durable mutations succeeded and were alerted. This does not establish prevention or actual device delivery. See [live test scope](live-ha.md).

Documentation: [CC-BY-SA-4.0](../LICENSES/CC-BY-SA-4.0.txt).
