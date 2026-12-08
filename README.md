# HA Family Medication

[![CI](https://github.com/MrTechGadget/ha-family-medication/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/MrTechGadget/ha-family-medication/actions/workflows/ci.yml)

Open-source project for family medication reminders using Home Assistant, actionable iOS notifications and an ESPHome five-button station.

**Status:** development / pre-alpha. Reference engine and synthetic native reminder/dashboard implementation exist; disposable Core integration and security detection tests passed on the baseline, but actual HAOS and iOS validation are pending. Software-only candidate preparation is in progress. ESPHome firmware and hardware are deferred. This is an acknowledgment aid, not a medical device or proof of ingestion. Follow prescribed schedules; never infer that a missed dose should be taken or doubled.

## Goals
- Five independently configurable family profiles; morning and evening, optional afternoon.
- Adjustable weekday/weekend schedules, repeat intervals and critical alerts.
- iOS acknowledgment, 15/30/60-minute snooze, and arrival at home, work, school or custom zones.
- Parent notifications for unacknowledged child doses.
- Central station: one RGB indicator and momentary switch per person.
- Persistent state, separate dose identities and synchronized dashboard, phone and station.

## Software preview documentation

[![Import blueprint into My Home Assistant](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2FMrTechGadget%2Fha-family-medication%2Fblob%2Fmain%2Fhome-assistant%2Fblueprints%2Fautomation%2Fha_family_medication%2Fmedication_reminder.yaml)

**Synthetic preview only.** Read the [installation and configuration guide](docs/installation.md) and stage the matching support files before enabling an imported blueprint. The repository badge points to development `main`; the published documentation badge is pinned to its source revision.

- [Installation and configuration](docs/installation.md)
- [Family user guide](docs/user-guide.md)
- [Troubleshooting](docs/troubleshooting.md)
- [Backup and recovery](docs/backup-recovery.md)

The software-only candidate must be completed before any live HAOS testing. ESPHome and physical station development are phase two.

## Project layout
- [Documentation index](docs/README.md)
- [Security policy](SECURITY.md)
- [Requirements](docs/requirements.md)
- [Approved functional decisions](docs/decisions.md)
- [Architecture and state model](docs/architecture.md)
- [Roadmap](docs/roadmap.md)
- [Hardware concept](hardware/README.md)
- [Home Assistant](home-assistant/README.md)
- [ESPHome](esphome/README.md)
- [Acceptance tests](tests/acceptance.md)

## Licensing

This project uses strong copyleft licenses by component:

| Component | License |
|---|---|
| [Hardware design sources](hardware/README.md) | [CERN-OHL-S-2.0](LICENSES/CERN-OHL-S-2.0.txt) |
| [Home Assistant](home-assistant/README.md) and [ESPHome](esphome/README.md) software, configurations and executable tests | [GPL-3.0-or-later](LICENSES/GPL-3.0-or-later.txt) |
| [Standalone documentation](docs/README.md), including this README and prose test plans | [CC-BY-SA-4.0](LICENSES/CC-BY-SA-4.0.txt) |

Each component directory documents its applicable licenses. Third-party material retains its own license. See [LICENSING.md](LICENSING.md) for scope and [LICENSES/](LICENSES/README.md) for full license texts.

## Blueprint distribution

See the [software installation guide](docs/installation.md) and [Home Assistant development notes](home-assistant/README.md) and [changelog](CHANGELOG.md). The current blueprint is a disabled-by-default synthetic reminder preview, not a validated medication reminder. An offline bundle generator stages the software, profile packages and dashboard without modifying an existing HA configuration. The My Home Assistant badge opens the native blueprint import dialog; it does not install the support files or dashboard.


History architecture approved: durable local state, one read-only sensor per profile (D25), structured events and Recorder plus JSONL, with 90-day retention target. See [history design](docs/history.md).

Documentation website: [MkDocs build and publishing](docs/site-publishing.md) (D26). See the [release gates](docs/release-checklist.md) for candidate preparation and verification.
