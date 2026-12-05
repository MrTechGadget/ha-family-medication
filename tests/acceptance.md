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

## D12–D21 runtime acceptance (pending)

- Verify D12: One per person, all three periods.
- Verify D13: 60 minutes by default.
- Verify D14: 120 minutes by default.
- Verify D15: 15 minutes by default.
- Verify D16: 15 minutes by default.
- Verify D17: Notify configured parents immediately.
- Verify D18: Enabled by default, configurable.
- Verify D19: Hidden on lock screen by default.
- Verify D20: Notify configured parents when overdue medication is acknowledged; enabled by default.
- Verify D21: Preserve existing global setting; JSONL retains 90 days.
- Check critical alert permissions and no medication names in default notification payloads.
- Check five instances have isolated read-only profile sensors and each handles three slots.
- Verify resolution and skip alerts are distinct from the one-time overdue escalation and do not duplicate on replay.

### HAOS runtime preview checks (not yet executed on HAOS)

- Validate package on HAOS 2026.10.x; test synthetic event append and duplicate replay.
- Confirm startup and daily prune preserve records younger than 90 days, leave Recorder unchanged.
- Simulate malformed archive, timeout and restart during delivery; surface failures.
- Confirm no File writer operates concurrently with locked bridge.
- Verify spring-forward and fall-back scheduling against local timezone; verify overlapping periods fail safely.

## D23–D24 recovery and station acceptance
- Offline 06:00–14:00 with 07:00 and 13:00 schedules: morning missed, afternoon due;
  no historical reminder burst. Repeating recovery does not duplicate records.
- Multi-day downtime: all earlier unresolved occurrences become missed, latest is
  active; taken and skipped records remain unchanged; unrelated profiles unaffected.
- Expired location wait or snooze: earlier occurrence becomes missed at rollover.
- Missing/corrupt checkpoint or unknown prior schedule: flag uncertainty, do not
  fabricate missed history; checkpoint must not advance after a failed archive write.
- Current pending dose plus next dose in early window: one-second station hold is
  refused without green feedback; an explicitly selected eligible phone/dashboard
  occurrence can be acknowledged. Repeated or stale commands must remain safe.
- Restart during snapshot writes or history append: verify replay and no duplicate
  effects. Native HA runtime tests remain pending.

## D25 sensor acceptance (pending)
- Generate five isolated sensors and zero writable helpers; verify attributes exclude private state and medication names.
- Invalidate restored views on startup, coordinator failure, silence and reload; station must not show false green.
- Verify stale or forged views cannot authorize a command and revision mismatches suppress confirmation.
- Verify archive and snapshot replay republish the current view without duplicate history.

D26: before website deployment, verify strict MkDocs build, navigation, license notices, version labels and absence of private data.

- For D25, publish a valid synthetic 90-second lease, verify a timer tick retains rather than renews expiry, stop publication and confirm state and attributes clear at expiry (allow normal 30-second polling latency). Test malformed, expired and future-dated envelopes, startup invalidation and reload; verify the station independently fails closed.

- Verify the 30-second heartbeat and polling targets, 90-second original lease, and planned 30-second native API watchdog. Verify disconnect fails closed on detection and timer ticks or replays do not extend the original deadline. Measure actual HA scheduling latency; user actions must not wait for polling.

- Verify coordinator recovery across restart and archive failure; no fresh view on failed persistence, no duplicate history, and no private engine payload in the public view. Validate schedule changes and clock regression before enabling the runtime.

- Synthetic transport: test startup and 30-second reconciliation, fixed per-profile commands, malformed or failed response, timeout, duplicate publisher avoidance, changed schedule rejection, long gap rejection, reload and expiry. Verify transport preview files are isolated from the canonical archive and no real notifications or acknowledgments occur.

- Native command contract: verify configured member/caregiver/station mapping, exact occurrence, history generation, duplicate actions after undo/restart/interrupted writes, one-second hold, station ambiguity and wrong target. Test native context provenance and station routing. Rejected commands may retry only while the same generation and eligibility remain valid. No acknowledgment success on persistence error.

- Native synthetic blueprint: verify import, disabled default, schedule selection, startup and scheduled test reminder, native notification action, original event context identity, durable acknowledgment before clearing the notification, repeat timing and duplicate action rejection. Do not run competing reconciliation publishers. Test only fictional data; no actual medication use.

- Synthetic timed snooze: exercise all three durations, restart before and after expiry, duplicate and stale action rejection, reminder resumption and repeat cadence, rollover while snoozed, and clear notification only after persistence. Verify iOS exposes all four actions and no reminders are sent before resume. Test with fictional schedules only.

- Synthetic location deferral: verify configured home/work/school/custom actions, correct person state matching, unique zone names, unavailable or ambiguous presence, restart, arrival/selection race, timeout, and rollover. Confirm the selected destination is private and stale actions cannot affect another occurrence. Validate iOS action visibility with multiple destinations; do not rely on the preview for actual medication.

- Synthetic escalation: verify per-period delay overrides, no dispatch with disabled escalation or no recipients, independent snooze/location timing, acknowledgment at deadline, no historical alert, stable reminder action IDs, restart and failed native notify action. Document at-most-once issuance and the persistence-to-dispatch interruption window.

- Synthetic resolution: verify one update after a previously escalated occurrence is durably acknowledged, no update without escalation or when disabled, no duplicates after restart or undo, same notification tag, and no claim of ingestion. Validate actual parent device delivery and interruption behavior on HAOS.

- Synthetic skip and correction: verify explicit skip versus missed, immediate parent alert when enabled, no duplicates, no further reminders after skip, undo within the configured window, disabled/expired undo, rejection after rollover, preserved history, fresh action IDs after correction, and no repeated escalation or resolution. Validate native notification presentation and clearing on HAOS/iOS.

- D18 synthetic critical notifications: test with preference on/off, iOS critical-alert permission granted/denied, Focus and mute, reminder resumption, parental escalation and skip. Verify routine confirmation and clearing remain ordinary, and generic text does not disclose medication names. Native delivery is best effort.

- Synthetic parent confirmation: verify linked member and caregiver person entities, missing user mapping, unauthorized user, original native event context, correct actor/source in private history, confirmation through snooze/location, rejection after rollover and acknowledgment/undo, child notification clearing and parent resolution. Confirm no separate credentials are required. Test only synthetic data.

- D08/D19 synthetic labels: verify default-hidden, explicit opt-in, blank labels, correct morning/afternoon/evening selection, repeat and undo resumption, no labels in parent notifications, sensor, command payload or archive. Verify actual iOS lock-screen preview settings; use fictional labels only.

- Native dashboard preview: verify five distinct cards, morning/afternoon/evening status, local scheduled times, missing/unavailable/expired sensor handling, mobile layout and update behavior. Acknowledged must not imply verified ingestion. No custom frontend or extra helpers. Test with fictional profiles only.

## Software regression suite (synthetic, CI only)

The software regression suite exercises five profiles writing the same archive concurrently, simultaneous replay of one acknowledgment, explicit overlapping early windows and cross-profile rejection, next-day early selection after the previous occurrence was acknowledged, interrupted persistence after archive append and journal recovery, and static best-effort notification action configuration. These tests do not establish native HAOS notification delivery or template execution. ESPHome and hardware acceptance are deferred to phase two.

### Local calendar-day dashboard regression

- At local midnight, yesterday's acknowledged or missed status must not be shown as today's status, even during the previous view's unexpired lease. Verify local timezone rather than UTC date; check scheduled rows before the early window and uninitialized past times without trusted history.
- Verify an earlier unresolved occurrence remains separately visible and active until normal rollover, including snooze and location wait. During overlapping same-period early windows, expose all exact dated action choices; selecting one must not alter the other. Verify early acknowledgment appears on today's row immediately and undo preserves correct identity. Verify the main dashboard's direct buttons act only on today's explicitly selected period and operation, while Other dates selects earlier or tomorrow occurrences independently. Verify no phone-confirmation or JSON workflow is needed, stale/ambiguous/ineligible choices do not mutate state, native user mapping is enforced, and history records dashboard provenance. Check the updated generated package and dashboard together on HAOS; the private snapshot format remains unchanged.
