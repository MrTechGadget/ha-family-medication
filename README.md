# HA Family Medication

[![CI](https://github.com/MrTechGadget/ha-family-medication/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/MrTechGadget/ha-family-medication/actions/workflows/ci.yml)

**A shared medication reminder and acknowledgment system for families, built on Home Assistant.**

HA Family Medication brings personal reminders, caregiver notifications and a shared household dashboard together in one open-source, self-hosted solution. Each family member can have their own schedule, while caregivers can see recorded acknowledgments and receive alerts when a scheduled dose has not been acknowledged.

[Read the documentation website](https://mrtechgadget.github.io/ha-family-medication/) · [Installation guide](docs/installation.md) · [Family user guide](docs/user-guide.md)

**Development preview — fictional data only.** The software is being prepared for release-candidate testing. Automated tests against a disposable Home Assistant Core instance have passed; installation on Home Assistant OS and physical iPhone notification delivery still require validation. Do not rely on this preview for real medication reminders or health decisions.

## Native integration migration

The project is moving from the original blueprint and generated support bundle to a self-contained Home Assistant custom integration. The intended distribution channel is Home Assistant Marketplace, with HACS-compatible packaging. The existing blueprint preview is retained while the replacement is developed and validated.

The native preview currently supports configuration for up to five fictional profiles, weekday/weekend schedules, mapped members and caregivers, durable state and schedule recovery, periodic reconciliation, and authenticated acknowledgment, undo, scoped profile discovery, status and recent history requests. A bundled replacement Lovelace card is under development; browser validation remains pending. Fictional personal reminder delivery is under development, with critical test notifications possible on configured devices; caregiver escalation is under development; resolution and skip follow-up remain pending. Generic security warnings may be sent to configured devices of mapped active administrators. No real medication deployment or Marketplace listing is approved.

Follow the [native integration progress and testing guide](docs/custom-integration-migration.md). The installation guide, screenshots and import badge below describe the original blueprint preview, not the replacement integration.

## The problem

Medication routines can be difficult to coordinate when several people in a household have different schedules. Morning routines change on weekends, children leave for school, adults go to work, and a reminder may arrive when someone is away from their medication. A parent or caregiver may not know whether a reminder was acted on, and family members may have to interrupt one another to find out.

Independent phone alarms are useful, but they usually do not give the whole household a shared record of acknowledgments or a way to coordinate follow-up. Repeated reminders alone also do not distinguish a recorded acknowledgment from a skipped or unacknowledged occurrence.

## How this project helps

The project uses the Home Assistant instance a household already manages to coordinate reminders and recorded actions across up to five independently configured family members.

- **Personal schedules:** Morning, optional afternoon and evening reminders, with separate weekday and weekend times and configurable repeat intervals.
- **Actionable iPhone notifications:** Record an acknowledgment, mark an occurrence skipped, snooze for 15, 30 or 60 minutes, or defer a reminder until arrival at a configured location, with a time-based fallback.
- **Caregiver follow-up:** Configured parents or caregivers can receive an alert when a scheduled occurrence remains unacknowledged, and can record an authorized acknowledgment when appropriate.
- **Shared family dashboard:** See current status and recent history, acknowledge a specific occurrence and undo an eligible acknowledgment without switching to a phone notification.
- **Local records:** The coordinator keeps persistent state and a local history archive, so it can reconcile known schedules after a restart without silently inventing unknown history. Medication labels are hidden in notifications by default.

The goal is to reduce repetitive reminders and make follow-up easier, not to replace supervision or clinical judgment. An acknowledgment is a record of a reported action, **not proof that medication was taken**. The project does not prescribe medication, calculate doses or recommend what to do after a missed dose.

![Family status dashboard with fictional profiles in the Home Assistant test environment](docs/screenshots/07-family-status-due.png)

*Actual screenshot of the original blueprint dashboard from the synthetic Home Assistant Core CI fixture, not the replacement integration.*

## What is included?

| Component | Purpose | Status |
| --- | --- | --- |
| Native custom integration | Native profile configuration, durable runtime and scoped command/status API | Fictional preview; dashboard UI and personal notification dispatch under test |
| Original Home Assistant blueprint | Per-person automation blueprint, notification transport, state and history coordinator, and read-only profile sensors | Synthetic preview; Core CI tested |
| Family dashboard | Shared status, acknowledgment, undo and recent history | Synthetic preview; Core CI tested |
| iOS Companion App notifications | Personal reminders and caregiver follow-up with actionable controls | Synthetic notification tests passed; physical iOS validation pending |
| ESPHome station | Planned shared physical reminder station with one indicator and button per person | Phase two; firmware and hardware deferred |

The software preview does not require the planned physical station. Home Assistant hosts the coordinator and local records; mobile push notifications use the Companion App's notification transport. See [privacy](docs/privacy.md) and [architecture](docs/architecture.md) for details and limitations.

## Getting started

For the original blueprint preview, begin with the [installation and configuration guide](docs/installation.md). For the approved fictional-data test, use a matching source bundle, Python 3.10 or newer on the staging computer, Home Assistant OS with Core 2026.10.4 or newer within the candidate's supported test scope, and registered iOS Companion App test devices.

[![Import blueprint into My Home Assistant](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2FMrTechGadget%2Fha-family-medication%2Fblob%2Fmain%2Fhome-assistant%2Fblueprints%2Fautomation%2Fha_family_medication%2Fmedication_reminder.yaml)

The button opens the native blueprint importer. It does **not** install the supporting runtime, packages, notification component or dashboard. Stage the matching support files first and keep profile automations disabled until the approved test procedure calls for enabling them. The repository badge points to development `main`; the published documentation badge is pinned to its source revision.

## Documentation

The [documentation website](https://mrtechgadget.github.io/ha-family-medication/) is the main guide for families and Home Assistant administrators.

| Guide | What you will find |
| --- | --- |
| [Native integration progress](docs/custom-integration-migration.md) | Implemented capabilities, limitations, development testing and migration gates |
| [Installation and configuration](docs/installation.md) | Original blueprint prerequisites, installation steps and configuration screenshots |
| [Family user guide](docs/user-guide.md) | Reminders, dashboard controls, acknowledgments and caregiver follow-up |
| [Troubleshooting](docs/troubleshooting.md) | Common configuration and runtime issues |
| [Backup and recovery](docs/backup-recovery.md) | Protecting state, restoring backups and schedule changes |
| [Privacy](docs/privacy.md) | Information stored, displayed and sent through notifications |
| [Documentation index](docs/README.md) | Full technical documentation and development resources |

## Repository layout

| Path | Contents |
| --- | --- |
| [`custom_components/ha_family_medication/`](custom_components/ha_family_medication/README.md) | Native integration, configuration, authenticated API and durable runtime |
| [`integration_tests/`](integration_tests/README.md) | Native Home Assistant fixture tests and dependency audit notes |
| [`home-assistant/`](home-assistant/README.md) | Blueprint, runtime Python modules, notification adapter, package and dashboard generators, and offline bundle generator |
| [`docs/`](docs/README.md) | Installation and user guides, reviewed UI screenshots, requirements, architecture and design decisions |
| [`tests/`](tests/acceptance.md) | Automated regression tests, acceptance criteria, decision traceability and validation procedures |
| [`tools/`](tools/) | Repository validation, CI fixtures, release packaging, screenshot capture and documentation build tools |
| [`esphome/`](esphome/README.md) | Planned physical station firmware and ESPHome design notes |
| [`hardware/`](hardware/README.md) | Planned station hardware and enclosure design |
| [`.github/workflows/`](.github/workflows/) | Automated testing, security scanning, live Core tests and documentation deployment |
| [`LICENSES/`](LICENSES/README.md) | Full component license texts |

For development, see the [architecture](docs/architecture.md), [approved decisions](docs/decisions.md), [roadmap](docs/roadmap.md), [release checklist](docs/release-checklist.md), [changelog](CHANGELOG.md) and [security reporting policy](SECURITY.md).

## Open-source licenses

Original project contributions use strong copyleft licenses by component:

| Component | License |
| --- | --- |
| Home Assistant and ESPHome software, configurations, scripts and executable tests | [GNU General Public License v3.0 or later (GPL-3.0-or-later)](LICENSES/GPL-3.0-or-later.txt) |
| Hardware design sources, schematics, PCB and enclosure designs | [CERN Open Hardware Licence v2 — Strongly Reciprocal (CERN-OHL-S-2.0)](LICENSES/CERN-OHL-S-2.0.txt) |
| Standalone prose documentation, including this README and prose test plans | [Creative Commons Attribution-ShareAlike 4.0 (CC-BY-SA-4.0)](LICENSES/CC-BY-SA-4.0.txt) |

Embedded code and hardware designs follow their respective component licenses. Third-party material retains its own license. See [LICENSING.md](LICENSING.md) for the full licensing policy and attribution requirements.
