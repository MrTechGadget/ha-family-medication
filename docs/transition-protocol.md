# Durable transition protocol (development proposal)

The native per-person blueprint remains the coordinator; helpers are the
current-state projection, and the JSONL archive retains 90 days. The new
reference journal demonstrates a write-ahead intent without adding HACS or a
custom integration. The runtime adapter has not been implemented.

## Sequence

1. Serialize operations per profile; recover any pending intent before accepting
   another command. Validate actor, occurrence, schedule and current state.
2. Compute the new projection and immutable history events. Persist the intent
   with a unique transaction ID and stable event IDs before any helper mutation.
3. Append events using the existing locked archive writer. Replay must deduplicate
   identical events and reject conflicting event IDs.
4. Apply the complete helper projection idempotently, updating the recovery
   checkpoint last. Verify the projection before reporting success.
5. Remove the pending intent only after both callbacks accept the operation.
6. Publish native history events and notification effects through a future
   runtime adapter. Notification dispatch is not transactional with iOS.

The prototype fsyncs the journal file and containing directory on Linux. HA
helper service completion is not proof that HA has persisted state to disk.
Runtime recovery must verify restored helpers against a retained durable
projection before clearing or accepting new transitions. The reference journal
alone does not guarantee this across power loss. All callers must serialize
per-profile access; this module does not acquire locks itself.

A failed archive append must block acknowledgment confirmation; a partially
updated projection must be recovered before accepting another operation.
The system must surface errors and avoid displaying a false green indicator.
A corrupt journal is preserved for investigation, never silently discarded.

Use private storage outside www; never commit live intents or medication logs.
No global Recorder retention changes. Retention and secure backup of pending
intents need a deployment policy. No claims of exactly-once notification delivery.

Documentation license: [CC-BY-SA-4.0](../LICENSES/CC-BY-SA-4.0.txt).
