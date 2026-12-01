# Native-first simplification review

Approved direction: D27 in [decisions](decisions.md). This review concerns the current pre-alpha reference implementation, not a deployed medication system.

| Component | Disposition | Rationale |
|---|---|---|
| Native blueprint, Companion App actions, dashboards, ESPHome API | Prefer | Existing platform capabilities should own orchestration and user interaction. |
| state_engine.py and schedule_reference.py | Retain as reference | Tested occurrence identity, rollover, early acknowledgment, undo and DST policy are valuable regression oracles. |
| recovery_reference.py, transition_journal.py, profile_store.py, history_archive.py, archive_lock.py | Retain initially | D11, D21, D23 and D25 require durable history, recovery and serialized writes. No demonstrated native-only replacement yet. Consolidate only where it makes deployment or correctness simpler. |
| runtime_coordinator.py | Simplify | Keep one mutation path and durable state; avoid duplicating policy and scheduling logic across YAML and Python. |
| command_policy.py | Simplify | Keep profile/occurrence validation, configured caregivers, native identity where available, station ambiguity and duplicate protection including undo. Replace custom envelope, separate TTLs and bounded receipt ledger with native occurrence action identifiers and durable history generation. Retain small configured caller mappings. Reference replacement implemented; live HA integration pending. |
| reconcile_bridge.py and reconcile_package.py | Simplify installation | Fixed shell commands and native automation are useful; avoid requiring users to manually maintain duplicated schedule configuration. Keep synthetic testing isolated. |
| sensor_projection.py and sensor_package.py | Retain D25 | One read-only sensor per person. Improve fail-closed behavior, not helper proliferation. |
| freshness.py | Retain agreed timing | HA heartbeat 30s, lease 90s, expiry poll 30s. ESPHome native API timeout 30s; Wi-Fi recovery and blue connectivity indication deferred. |
| Signed action token proposal (PR #11) | Reject | No signing keys, custom cryptographic recipient binding or separate authentication infrastructure. |

## Implementation order

1. Simplify the native action contract using standard Companion App action identifiers bound to an occurrence, with current state validation. Preserve duplicate protection across undo and restart. Use configured notification targets and caregiver mappings; document limitations of native event identity. Do not create a custom login or token system.
2. Build a minimal functional native blueprint path for synthetic scheduled reminders and acknowledgments. Use one profile configuration source and one serialized mutation path. Test on target HAOS before real use.
3. Extend the same path for snooze, location, escalation, undo and skip. Persist simple per-occurrence notice markers; avoid a general-purpose notification delivery framework. Distinguish attempted dispatch from confirmed delivery.
4. Reduce installation steps and duplicated configuration. Consider combining Python modules into a single deployable tool only after tests establish equivalence; retain standard-library-only runtime and no additional service.
5. Complete HAOS and ESPHome validation before production release.

## Boundaries

The trusted household deployment assumes HA administrators and Core are trusted. Native HA authentication does not establish per-profile confidentiality or prove who physically pressed a button. Do not expose arbitrary command ingress or trust asserted actor IDs. No extra services, databases, custom integration, signing-key lifecycle or new secret requirements without a specific approved need.

This review does not claim that native YAML alone can satisfy durable transaction and offline reconciliation requirements, nor does it change D25. Existing custom reference code remains intact until a smaller replacement is tested. The blueprint remains inactive. See [roadmap](roadmap.md) and [acceptance](../tests/acceptance.md).

Documentation: [CC-BY-SA-4.0](../LICENSES/CC-BY-SA-4.0.txt).
