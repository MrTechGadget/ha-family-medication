# Acceptance test plan (not executed)

- Independent schedules for all five profiles; optional afternoon disabled; weekday/weekend and DST transitions.
- All iOS actions, critical permissions, available action count, unique tags and stale/duplicate/wrong-person responses.
- Snooze persists through restart; downtime spanning reminder deadline reconciles once.
- Correct person enters correct zone; unrelated arrival ignored; already there and unavailable tracking fallback.
- Child snooze does not postpone parental escalation; acknowledgment cancels pending escalation; no repeated parent spam.
- Morning missed and evening due remain separate; ambiguous physical press does not acknowledge either.
- Phone, dashboard and station remain synchronized; simultaneous acknowledgments idempotent.
- Station disconnected, reconnecting or stale: no false green and no offline replay.
- Disabled periods never trigger; expiry does not advise catch-up dosing.
- No sensitive configuration or secrets in tracked files; review access and log retention.

## Approved decision coverage (not executed)

- D01: before early window reject; at boundary allow only an unambiguous occurrence; zero disables early acknowledgment.
- D02: previous unresolved occurrence becomes missed at next enabled period, including across midnight; preserve earlier record.
- D03: short press does nothing; one-second hold sends one request; continued hold does not repeat.
- D04/D05: default escalation at 30 minutes, exactly one issuance per occurrence under normal operation; restart and repeated child reminders do not duplicate it.
- D06: arrival timeout resumes reminders; restart across timeout reconciles.
- D07: phone/dashboard undo targets correct occurrence and retains correction history; stale undo never alters current dose.
- D08: optional medication names do not create independent dose records; generic notifications protect privacy.
- D09: explicit skipped status remains distinct from missed/taken and stops occurrence reminders.
- D10: authorized parent confirmation records source, time and actor where verifiable; reject unrelated or stale requests.


D11: verify unique history records, undo preservation, restart/replay deduplication, 90-day pruning, malformed archive preservation, Recorder inclusion, private archive path, writer/rotation coordination and observable delivery failures. Runtime tests pending.
