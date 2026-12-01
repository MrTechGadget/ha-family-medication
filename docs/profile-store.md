# Durable profile state (reference implementation)

The file-backed snapshot retains the most recently accepted projection even
after the pending intent is removed. Native helpers are a recoverable view,
not the authority for accepted acknowledgments. Home Assistant remains the
system coordinator; there is no external server, HACS or custom integration.

The store uses a private local directory, one advisory lock per profile and a
shared archive lock. All writers must use the same archive path and lock.
A transition is computed from a revision and rejected if another writer
has advanced it. Archive append precedes the snapshot write. A pending
intent is replayed before a new read or write; a matching already-committed
snapshot is accepted idempotently.

The next adapter must project the snapshot into native helpers, verify readback
and update the recovery checkpoint last. Do not dispatch confirmation or turn
the station green based on a failed or stale projection. This commit does not
implement helper projection, actor authorization, schedule reconciliation or
notification dispatch. The projection is an opaque mapping; the caller must
validate all fields. Never use this prototype for live medication reminders.

The JSONL archive retains 90 days; the snapshot must contain only active state,
not indefinite historical records. Keep the entire runtime directory under
the ignored medication_history path, outside www. Deployment must create
the directory privately before use and protect backups. Filesystem durability
depends on the storage device and filesystem; no power-loss guarantee is made.
The snapshot and journal use file and directory fsync; archive durability
requires the same directory-sync guarantee. No global Recorder change.

Documentation license: [CC-BY-SA-4.0](../LICENSES/CC-BY-SA-4.0.txt).
