# Architecture

```mermaid
flowchart TD
    I[iOS Companion apps] <-->|Notifications and actions| H[Home Assistant medication engine]
    Z[Person and zone entities] --> H
    D[Dashboards] <--> H
    E[ESPHome five-button station] <-->|Encrypted native API| H
    H --> P[Parent alerts]
    H <--> S[Persistent dose state and history]
```

Home Assistant is authoritative. Proposed native blueprint/packages with per-period helpers; evaluate whether native persistence adequately supports outstanding historical doses before selecting implementation. No HACS or external database required as a design goal, not a verified capability.

## State model
Each profile/period/scheduled occurrence has a unique dose ID, due timestamp, status, next reminder timestamp, escalation deadline, optional destination and acknowledgment metadata (time, actor where verifiable, channel). Keep historical missed doses distinct from new doses. Restore state on restart and reconcile overdue deadlines without replaying duplicate alerts. Use local timezone and test DST.

States: disabled, scheduled, due, snoozed, waiting for location, overdue, acknowledged, missed. Escalation is independent of snooze. Define configurable expiry policy; do not automatically suggest taking late doses. Acknowledgment is idempotent and must target the correct occurrence. Reject stale or mismatched notification actions. Validate sender where platform metadata supports it; otherwise document limits. Use unique notification tags per occurrence; clear on acknowledgment where supported.

Physical button: acknowledge only a single eligible, unambiguous occurrence. If multiple are eligible, do not guess; indicate ambiguity and require phone/dashboard selection. Duplicate presses are harmless. Confirm green only after Home Assistant accepts the action. On disconnect or stale data show fault, not green; do not replay offline presses automatically.

Location: trigger on arrival of the assigned person at selected zone; reconcile current location after restart; use configurable timed fallback if already there or tracking unavailable. Presence is best effort.

Parent alerts describe lack of acknowledgment, not proven missed ingestion. Parent actions may resend, snooze parent alerts, open dashboard or confirm only with actual knowledge. Protect private information in notifications, logs and backups. Dashboard visibility is not authorization.

## Blueprint distribution contract

Use one reusable automation blueprint instance per person and medication period, sharing a coordinated persistent-state and acknowledgment interface. Up to 15 instances are supported by the planned architecture. Keep the canonical blueprint path and input keys stable; see the [import and upgrade guide](../home-assistant/README.md). The initial blueprint is an inert UI schema scaffold, not the state engine.
