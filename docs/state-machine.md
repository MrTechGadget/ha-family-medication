# Reference state machine

Canonical engine statuses: scheduled, due, snoozed, waiting_for_location, taken, missed, skipped. Taken means acknowledged, not verified ingestion. Overdue is a derived timing condition, not a stored engine status. Disabled is configuration; uninitialized is a projection sentinel. Aggregate sensor idle is not a dose status.

```mermaid
stateDiagram-v2
    [*] --> scheduled
    scheduled --> due: reconcile current
    scheduled --> taken: early acknowledgment
    scheduled --> missed: earlier unresolved occurrence
    due --> taken: acknowledge
    due --> skipped: skip
    due --> snoozed: defer
    due --> waiting_for_location: defer to zone
    snoozed --> due: timeout
    waiting_for_location --> due: arrival or timeout
    snoozed --> taken: acknowledge
    waiting_for_location --> taken: acknowledge
    snoozed --> skipped: skip
    waiting_for_location --> skipped: skip
    snoozed --> snoozed: defer again
    snoozed --> waiting_for_location: change deferral
    waiting_for_location --> snoozed: change deferral
    waiting_for_location --> waiting_for_location: defer again
    due --> missed: rollover
    snoozed --> missed: rollover
    waiting_for_location --> missed: rollover
    taken --> scheduled: valid early undo
    taken --> due: valid current undo
```

Escalation records a one-time marker without changing dose status. Eligibility reconciles first; only the current pending occurrence or an eligible future scheduled occurrence can be acknowledged. Skip and deferral require the current pending occurrence. Undo is phone/dashboard only and must be within the configured window; previous periods cannot reopen. The physical hold requires exactly one eligible occurrence.

The diagram describes reference engine behavior, not complete live authorization or notification delivery.

Documentation: [CC-BY-SA-4.0](../LICENSES/CC-BY-SA-4.0.txt).
