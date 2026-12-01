# HA Family Medication

Open-source project for family medication reminders using Home Assistant, actionable iOS notifications and an ESPHome five-button station.

**Status:** planning / pre-alpha. No working automation or firmware yet. This is an acknowledgment aid, not a medical device or proof of ingestion. Follow prescribed schedules; never infer that a missed dose should be taken or doubled.

## Goals
- Five independently configurable family profiles; morning and evening, optional afternoon.
- Adjustable weekday/weekend schedules, repeat intervals and critical alerts.
- iOS acknowledgment, 30/60/120-minute snooze, and arrival at home, work, school or custom zones.
- Parent notifications for unacknowledged child doses.
- Central station: one RGB indicator and momentary switch per person.
- Persistent state, separate dose identities and synchronized dashboard, phone and station.

## Project layout
- [Requirements](docs/requirements.md)
- [Architecture and state model](docs/architecture.md)
- [Roadmap](docs/roadmap.md)
- [Hardware concept](hardware/README.md)
- [Home Assistant](home-assistant/README.md)
- [ESPHome](esphome/README.md)
- [Acceptance tests](tests/acceptance.md)

License choice is pending maintainer approval; do not assume an open-source license has been granted yet. See [CONTRIBUTING.md](CONTRIBUTING.md).
