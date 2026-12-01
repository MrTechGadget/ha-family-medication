# Requirements

## Agreed scope
Five family members, each with independent morning and evening schedules and optional afternoon. All medication recipients use iPhones. Parents receive alerts for children's unacknowledged medication. One shared physical station has one light and switch per person.

## Proposed configurable behavior
- Enable each profile and period; weekday/weekend time; reminder repetition; critical-alert preference.
- Each profile maps to a person entity, notification target and home/work/school/custom zones. Hide unconfigured destinations. Already at destination: offer timed fallback.
- Actions: taken, snooze 30/60/120 minutes, remind at configured destination. Actual iOS action visibility needs testing.
- Child escalation deadline independent of snooze; configurable parent recipients and optional resolution notice.
- Dashboard: status, schedules, history, manual acknowledgment. No assumption of per-user entity confidentiality in Home Assistant.
- Physical station brightness, dimming, one-second hold (proposed), connectivity status.

## Non-goals
Individual pill inventory, prescribing, dose recommendations or verifying ingestion. No family names, real addresses, medication names or credentials in public source.
