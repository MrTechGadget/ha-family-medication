# SPDX-License-Identifier: GPL-3.0-or-later
"""Generate occurrences across a known offline interval, then reconcile.
Never infer historical schedules before the supplied trusted checkpoint.
Caller supplies unchanged schedule configuration for this interval.
"""
from datetime import timedelta
from .state_engine import Engine, instant
from .schedule_reference import schedule


def recover(engine, profile, checkpoint, now, periods, zone, early_minutes=60):
    start, end = instant(checkpoint), instant(now)
    if start > end:
        raise ValueError('Checkpoint is in the future')
    if not 0 <= early_minutes <= 240:
        raise ValueError('Invalid early window')
    # Stage changes so schedule errors cannot partially mutate the caller.
    staged = Engine.loads(engine.dumps())
    horizon = end + timedelta(minutes=early_minutes)
    day = start.astimezone(zone).date()
    last = horizon.astimezone(zone).date()
    while day <= last:
        for period, due in schedule(day, periods, zone):
            if start <= instant(due) <= horizon:
                staged.add(profile, period, due)
        day += timedelta(days=1)
    staged.reconcile(profile, end)
    engine.doses = staged.doses
    return engine.current(profile, end)
