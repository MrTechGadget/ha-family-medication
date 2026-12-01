# Read-only profile projection (D25)

One native trigger-based template sensor per profile replaces the proposed
34 writable helpers. The private durable store remains authoritative.
The sensor publishes only a compact status, revision, health and structured
morning, afternoon and evening attributes (status and relevant timestamps).
Occurrence identities, actor/source, destinations, notice flags and checkpoint
remain private. The aggregate state is informational and never selects a dose.

The preview generator emits one sensor definition per profile, no input helpers.
The coordinator must publish a validated view only after durable acceptance,
serialize publication, invalidate on error and republish after startup.
Restored sensor values and event payloads are not authoritative. Event filtering
by profile is routing, not authorization. A future runtime must enforce a
freshness deadline and fail closed at the station, including coordinator silence,
HA reload, restart, and transport loss. The preview sensor alone does not provide
that watchdog or guarantee immediate invalidation before startup events.
The native event transport and template expressions require live HAOS testing.
The existing shared history sensor remains optional and separate.

No medication commands are enabled by this change. No production migration
is needed; remove obsolete synthetic helper packages before testing the preview.

Documentation license: [CC-BY-SA-4.0](../LICENSES/CC-BY-SA-4.0.txt).

## Freshness reference

`freshness.py` defines a 90-second lease from a timezone-aware UTC publication time. The future coordinator should publish after each successful reconciliation and at least every 30 seconds during healthy operation. Reject expired, future-dated, malformed, uninitialized or wrong-profile views. Lease checks are not authentication, do not prove reconciliation occurred, and cannot by themselves detect replay within a lease or restored state before expiry. The generated HA preview now checks expiry every 30 seconds; the independent station freshness enforcement remains unimplemented. Do not use the reference for positive acknowledgment feedback.

## Native expiry preview

The generated template sensor accepts a healthy view envelope with a valid 90-second lease, then checks its original expiry on a 30-second time-pattern trigger. A timer tick never renews the lease. Expired or invalid views clear health, revision, timestamps and period attributes and render unavailable. Startup and explicit invalidation also clear the view. Under normal scheduling, expiry is detected within 30 seconds of the deadline; HA scheduling delays may extend this. No claim of hard real-time behavior or immediate invalidation on reload is made. Restore, reload, Jinja rendering and event ordering require live HAOS testing; the station must enforce its own watchdog.

## Approved timing policy

Use centralized constants in freshness.py: 30-second coordinator heartbeat, 90-second lease, 30-second HA polling, and planned 30-second native ESPHome API reboot timeout. This reduces five-profile timer evaluations from 86,400 to 14,400 per day (83.3%), excluding event-driven updates. Normal polling detection is within 120 seconds of the last valid publication; scheduler delays can extend it. The station must independently enforce the original expiry and fail closed on API disconnect, without renewing a lease on replay or reconnect. User interactions remain event-driven. Investigate deadline-driven invalidation before production release; do not replace the polling design without validating restart and reload behavior. Timing is an internal engineering policy, not a user-facing setting.

The reference coordinator stores a private serialized engine alongside checkpoint and slots; it is never published. Reconciliation returns a freshness envelope only after journal recovery and durable acceptance. Live event delivery and ordering remain pending.
