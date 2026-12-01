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
| Replay or stale action | Bind command to profile, occurrence and permitted action; validate eligibility and deduplicate under serialization | Test duplicate, expired and concurrent actions |
| Compromised station | Encrypted native API, assigned profile routing, no arbitrary actor assertion, one-second hold | Physical access can impersonate assigned user; test cross-profile requests and disconnect |
| Corrupt or modified state | Private permissions, locked revisioned journal, schema validation, preserve corrupt files | Privileged host can alter files; test corruption, stale revisions, partial writes |
| False green or stale sensor | Require durable acceptance, fresh verified projection and explicit command result; fail closed on silence | Test restart, reload, timeout, network loss and forged views |
| Data disclosure | Minimize sensor attributes and notification payloads; restrict access, backups and logs | HA entity visibility is not per-profile confidentiality; inspect Recorder and backups |
| Lost notification | Durable effect bookkeeping and explicit failure handling; distinguish issuance from delivery | iOS receipt cannot be guaranteed; test retries and ambiguous dispatch |
| Supply chain | Pinned Actions, read-only CI, review dependencies, planned scanning and release verification | Dependency compromise remains possible; validate release artifacts and scan results |
| Resource exhaustion | Bound payloads, recovery work, queues and retention; reject malformed inputs | Test oversized payloads, repeated events and prolonged downtime |

Release requires documented authorization limitations and executed negative tests. Existing reference tests do not demonstrate live HA enforcement. See [acceptance](../tests/acceptance.md).

Documentation: [CC-BY-SA-4.0](../LICENSES/CC-BY-SA-4.0.txt).

The reference command policy now validates scoped principal mappings, exact occurrence, issue time and action, with durable bounded replay receipts. It assumes a trusted caller supplies authenticated context and immutable request metadata. Live HA context provenance, notification token issuance, station target binding, receipt replay across transport retries and actual authorization enforcement must be verified before enabling any command listener. A caller that can invent trusted context or reissue arbitrary request IDs is outside this reference guarantee.

The notification token reference adds HMAC integrity and recipient binding; it is not authentication by itself. The original event context user_id must be obtained by trusted HA code, never from event data or a freely callable shell command. Missing identity fails closed. Validate iOS action event provenance on target HAOS, including forged events, account sharing and missing context. Station origin remains unresolved; arbitrary ESPHome event fields are not trusted device identity. Protect signing keys and action tokens from logs, traces and backups; key rotation invalidates outstanding actions. See [HA permissions](https://contributors.home-assistant.io/core/internals/permissions/) and [Companion actions](https://companion.home-assistant.io/docs/notifications/actionable-notifications/).
