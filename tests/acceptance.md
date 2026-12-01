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
