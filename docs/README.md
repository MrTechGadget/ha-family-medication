# Documentation

HA Family Medication is a shared reminder and acknowledgment system for households using Home Assistant. It is intended to help families coordinate different medication schedules without having to rely on separate phone alarms or repeatedly ask whether someone has acted on a reminder.

**Development preview — fictional data only.** The software has been tested in a disposable Home Assistant Core environment. Actual Home Assistant OS installation and physical iPhone notification delivery remain to be validated. Do not use this preview to manage real medication.

## Choose the correct preview

The original blueprint and its dashboard are retained during the migration to a native Home Assistant integration. The screenshots and family workflows in the existing guides describe that blueprint. The replacement integration already has native profile setup, periodic state reconciliation and scoped acknowledgment, undo and status APIs, but its dashboard and mobile reminders are not complete.

Read the [native integration progress and testing guide](custom-integration-migration.md) before testing the replacement. Marketplace publication and real medication use are not approved.

## Start here

| I want to… | Guide |
| --- | --- |
| Check native integration progress and testing | [Custom integration migration](custom-integration-migration.md) |
| Understand how the solution works | [Project overview](../README.md) |
| Set up the software and configure family members | [Installation and configuration](installation.md) |
| Use reminders, snooze, acknowledgments and the family dashboard | [Family user guide](user-guide.md) |
| Resolve a problem with my setup | [Troubleshooting](troubleshooting.md) |
| Protect my data, change schedules or restore an installation | [Backup and recovery](backup-recovery.md) |
| Understand what the system records and shares | [Privacy](privacy.md) |

## A family's day with the system

Imagine a household with separate morning and evening schedules. One person can respond to a reminder on their iPhone; another can record an acknowledgment on the shared dashboard. Someone who is away from home can snooze a reminder or defer it until arrival at a configured location. A configured caregiver can receive a follow-up alert when an occurrence has not been acknowledged.

The dashboard makes it easier to see the current status and recent recorded actions in one place. Each person has an independent schedule, and the coordinator retains local state across restarts for known schedules.

![Shared dashboard displaying fictional family members and recorded acknowledgments](screenshots/08-family-status-acknowledged.png)

*Original blueprint dashboard screenshot from the synthetic Home Assistant CI environment.*

An acknowledgment does not establish that medication was taken. Follow prescribed instructions and do not use the system to decide what to do about missed doses.

## What is available?

The software preview contains the Home Assistant blueprint, supporting runtime, profile sensors, dashboard and notification transport. A separate ESPHome station with one light and button per family member is planned for a later phase; it is not required for software testing. See the [roadmap](roadmap.md) for current progress.

## Technical documentation

### Design

- [Requirements](requirements.md)
- [Approved functional decisions](decisions.md)
- [Architecture](architecture.md)
- [State machine](state-machine.md)
- [Interfaces](interfaces.md)
- [History and retention](history.md)
- [Durable profile store](profile-store.md)
- [Transition protocol](transition-protocol.md)
- [Sensor projection](sensor-projection.md)
- [Threat model](threat-model.md)

### Development and validation

- [Roadmap](roadmap.md)
- [Release checklist](release-checklist.md)
- [Home Assistant development guide](../home-assistant/README.md)
- [Acceptance tests](../tests/acceptance.md)
- [Decision traceability](../tests/traceability.md)
- [HAOS validation](../tests/haos-validation.md)
- [Documentation build and publishing](site-publishing.md)
- [Security reporting](../SECURITY.md)

## Licensing

Standalone prose is licensed under [CC-BY-SA-4.0](../LICENSES/CC-BY-SA-4.0.txt); original code examples under [GPL-3.0-or-later](../LICENSES/GPL-3.0-or-later.txt); original embedded hardware designs under [CERN-OHL-S-2.0](../LICENSES/CERN-OHL-S-2.0.txt). Third-party material retains its own license. See the [component licensing policy](../LICENSING.md).
