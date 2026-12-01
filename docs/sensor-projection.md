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

`freshness.py` defines a 90-second lease from a timezone-aware UTC publication time. The future coordinator should publish after each successful reconciliation and at least every 30 seconds during healthy operation. Reject expired, future-dated, malformed, uninitialized or wrong-profile views. Lease checks are not authentication, do not prove reconciliation occurred, and cannot by themselves detect replay within a lease or restored state before expiry. The HA sensor expiry trigger and independent station monotonic watchdog remain unimplemented. Do not use the reference for positive acknowledgment feedback.
