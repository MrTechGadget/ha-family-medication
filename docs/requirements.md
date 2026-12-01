# Requirements

## Agreed scope
Five family members, each with independent morning and evening schedules and optional afternoon. All medication recipients use iPhones. Parents receive alerts for children's unacknowledged medication. One shared physical station has one light and switch per person.

## Configurable behavior
See [approved functional decisions](decisions.md) for D01–D26.
- Enable each profile and period; weekday/weekend time; reminder repetition; critical-alert preference.
- Each profile maps to a person entity, notification target and home/work/school/custom zones. Hide unconfigured destinations. Already at destination: offer timed fallback.
- Actions: taken, undo via phone/dashboard, explicit skipped status, snooze 30/60/120 minutes, remind at configured destination. Actual iOS action visibility needs testing.
- Child escalation deadline independent of snooze; default 30 minutes, one notification per occurrence; configurable parent recipients. Parent confirmation records source.
- Dashboard: status, schedules, history, manual acknowledgment. No assumption of per-user entity confidentiality in Home Assistant.
- Physical station brightness, dimming, one-second hold (approved), connectivity status.

## Non-goals
Optional medication names per period; no individual pill inventory, prescribing, dose recommendations or verifying ingestion. No family names, real addresses, medication names or credentials in public source.


D11: Native structured history plus local JSONL archive; target 90-day retention, preserving correction events and avoiding automatic changes to global Recorder settings.

## Approved defaults (D12–D21)

- Blueprint instances: One per person, all three periods.
- Early acknowledgment: 60 minutes by default.
- Location timeout: 120 minutes by default.
- Unanswered reminder interval: 15 minutes by default.
- Undo window: 15 minutes by default.
- Child skip: Notify configured parents immediately.
- Critical alerts: Enabled by default, configurable.
- Medication names: Hidden on lock screen by default.
- Overdue resolution: Notify configured parents when overdue medication is acknowledged; enabled by default.
- Recorder retention: Preserve existing global setting; JSONL retains 90 days.

- D23: recover the current period and record earlier unresolved periods as missed;
  preserve already recorded terminal states and do not fabricate unknown history.
- D24: refuse ambiguous physical acknowledgments; require explicit dose selection
  through the phone or dashboard instead.

- D25: one native read-only profile sensor per member, no writable medication helpers; durable private state is authoritative.
- D26: plan a MkDocs Material documentation site on GitHub Pages; repository Markdown remains canonical.
