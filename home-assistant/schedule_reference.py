# SPDX-License-Identifier: GPL-3.0-or-later
"""Reference local-calendar scheduling, independent of HA runtime."""
from datetime import datetime, timedelta, timezone


def due_at(day, wall_time, zone):
    """First occurrence on fall-back; advance to first valid minute in a gap."""
    naive = datetime.combine(day, wall_time)
    for offset in range(181):
        wall = naive + timedelta(minutes=offset)
        candidate = wall.replace(tzinfo=zone, fold=0)
        if candidate.astimezone(timezone.utc).astimezone(zone).replace(tzinfo=None) == wall:
            return candidate
    raise ValueError('No valid wall time within three hours')


def schedule(day, periods, zone):
    """periods maps enabled period to (weekday time, weekend time)."""
    rows = [(period, due_at(day, times[day.weekday() >= 5], zone)) for period, times in periods.items()]
    rows.sort(key=lambda row: row[1].astimezone(timezone.utc))
    if len({dt.astimezone(timezone.utc) for _, dt in rows}) != len(rows):
        raise ValueError('Overlapping scheduled periods')
    return rows
