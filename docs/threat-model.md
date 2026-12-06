# Security architecture and threat model

Status: design requirements; controls below are not all implemented. Home Assistant OS 2026.10.x is the target. The HA administrator, Core process and local filesystem are trusted; compromise of those components is outside the protection offered by the application.

```mermaid
flowchart LR
    Phone[iOS actions] --> HA[HA authorization and coordinator]
    Station[ESPHome station] --> HA
    Dashboard[Dashboard commands] --> HA
    HA --> Store[Private state and journal]
    Store --> Archive[Private JSONL]
    HA --> View[Read-only sensor and Recorder]
    HA --> Notify[Companion notification transport]
```

| Threat | Required mitigation | Residual risk / verification |
|---|---|---|
| Forged HA event or unauthorized parent action | Validate trusted platform identity and configured caregiver/profile mapping; deny missing identity where needed | Event bus is not an authorization boundary; test forged, absent and wrong identity |
| Authenticated direct internal medication service call | Detect and attribute via native HA service event context; caregiver alert and separate audit archive | Detective only: direct calls can mutate records; six of six unauthorized test scenarios detected, four durable mutations observed; contextless calls, other entry points and audit tampering not covered |
| Replay or stale action | Bind command to profile, occurrence and permitted action; validate eligibility and deduplicate under serialization | Test duplicate, expired and concurrent actions |
| Compromised station | Encrypted native API, assigned profile routing, no arbitrary actor assertion, one-second hold | Physical access can impersonate assigned user; test cross-profile requests and disconnect |
| Corrupt or modified state | Private permissions, locked revisioned journal, schema validation, preserve corrupt files | Privileged host can alter files; test corruption, stale revisions, partial writes |
| False green or stale sensor | Require durable acceptance, fresh verified projection and explicit command result; fail closed on silence | Test restart, reload, timeout, network loss and forged views |
| Data disclosure | Minimize sensor attributes and notification payloads; restrict access, backups and logs | HA entity visibility is not per-profile confidentiality; inspect Recorder and backups |
| Lost notification | Durable effect bookkeeping and explicit failure handling; distinguish issuance from delivery | iOS receipt cannot be guaranteed; test retries and ambiguous dispatch |
| Supply chain | Pinned Actions, read-only CI, review dependencies, dependency and secret scanning and release verification | Dependency compromise remains possible; validate release artifacts and scan results |
| Resource exhaustion | Bound payloads, recovery work, queues and retention; reject malformed inputs | Test oversized payloads, repeated events and prolonged downtime |

Release requires documented authorization limitations and executed negative tests. Live Core integration passed detection and attribution in PR #43, not prevention. Actual HAOS and iOS delivery remain unverified; the owner accepted the limited household detective-control approach, not a general security boundary. See [acceptance](../tests/acceptance.md).

Documentation: [CC-BY-SA-4.0](../LICENSES/CC-BY-SA-4.0.txt).

The reference command policy now validates configured native caller mappings, exact occurrence, action, eligibility and history generation. Successful state changes invalidate old action identifiers, including across undo and restart. No standalone replay ledger or cryptographic issuance is required. Rejected actions may be retried if still eligible. Native context provenance and station routing remain integration tests; this is not a separate authentication boundary. See D27 in [decisions](decisions.md).
