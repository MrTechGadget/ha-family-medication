# Native helper projection contract

This reference maps the durable per-profile snapshot into all 34 existing
native helpers, including three period slots and the recovery checkpoint.
The projection uses a UTC checkpoint and explicit period slot mappings.
An absent slot is reset to uninitialized, empty strings, false flags and a
fixed datetime sentinel. The sentinel is not a scheduled or acknowledged dose.

The coordinator must serialize all mutations and projections for a profile,
suppress downstream confirmation while projection is in progress, and check
the durable revision before and after application. Apply the checkpoint last,
after reading back every other helper. On failure, withhold confirmation and
reproject the latest durable snapshot before accepting another operation.
Revision checks alone do not provide mutual exclusion across HA actions.

The pure Python adapter uses canonical UTC ISO datetime values and booleans.
The future HA transport must convert timestamps to input_datetime service
arguments and normalize readback, including ambiguous DST local times and
second-level precision. Native helper availability and authorization must
be checked before use. A verified projection is not proof of ingestion or
notification delivery.

The engine-to-slot conversion, native service calls, schedule changes,
authorization and notification outbox remain separate implementation work.
No production automation is enabled. No new helpers are introduced here.

Documentation license: [CC-BY-SA-4.0](../LICENSES/CC-BY-SA-4.0.txt).
