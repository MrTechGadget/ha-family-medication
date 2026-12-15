# SPDX-License-Identifier: GPL-3.0-or-later
"""Reference state engine, not yet connected to Home Assistant.

Caller supplies authorized actors, UTC instants and ordered schedule occurrences.
Caller must serialize transactions and persist before dispatching effects.
"""
from dataclasses import dataclass, asdict, field
from datetime import datetime, timedelta, timezone
import json


def instant(value):
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError('Timezone-aware timestamp required')
    return value.astimezone(timezone.utc)


@dataclass
class Dose:
    profile: str
    period: str
    due: str
    status: str = 'scheduled'
    escalation_issued: bool = False
    resume_at: str | None = None
    destination: str | None = None
    history: list = field(default_factory=list)
    resolution_notice_issued: bool = False
    skip_notice_issued: bool = False

    @property
    def id(self):
        return json.dumps([self.profile, self.period, self.due], separators=(',', ':'))

    @property
    def due_at(self):
        return datetime.fromisoformat(self.due)


class Engine:
    def __init__(self):
        self.doses = {}

    def add(self, profile, period, due):
        if period not in ('morning', 'afternoon', 'evening'):
            raise ValueError('Unknown period')
        dose = Dose(profile, period, instant(due).isoformat())
        if any(d.profile == profile and d.due == dose.due and d.id != dose.id for d in self.doses.values()):
            raise ValueError('Overlapping scheduled times')
        return self.doses.setdefault(dose.id, dose).id

    def current(self, profile, now):
        now = instant(now)
        return max((d for d in self.doses.values() if d.profile == profile and d.due_at <= now),
                   key=lambda d: d.due_at, default=None)

    def reconcile(self, profile, now):
        now = instant(now)
        current = self.current(profile, now)
        if current is None:
            return
        for d in sorted(self.doses.values(), key=lambda dose: dose.due_at):
            if d.profile != profile or d.due_at > now or d.status in ('taken', 'skipped', 'missed'):
                continue
            if d.id != current.id:
                self._change(d, 'missed', now, 'system', 'rollover')
            elif d.status == 'scheduled' or (d.resume_at and datetime.fromisoformat(d.resume_at) <= now):
                self._change(d, 'due', now, 'system', 'schedule_or_timeout')

    @staticmethod
    def _change(d, status, now, actor, channel):
        d.history.append(dict(previous=d.status, status=status, at=instant(now).isoformat(), actor=actor, channel=channel))
        d.status = status
        d.resume_at = d.destination = None

    def eligible(self, profile, now, early_minutes):
        now = instant(now)
        self.reconcile(profile, now)
        current = self.current(profile, now)
        return [d.id for d in self.doses.values() if d.profile == profile and (
            (d is current and d.status in ('due', 'snoozed', 'waiting_for_location')) or
            (d.status == 'scheduled' and now < d.due_at <= now + timedelta(minutes=max(0, early_minutes))))]

    def acknowledge(self, profile, dose_id, now, actor, channel, early_minutes=0):
        if dose_id not in self.eligible(profile, now, early_minutes):
            return False
        self._change(self.doses[dose_id], 'taken', now, actor, channel)
        return True

    def physical(self, profile, now, hold_seconds, early_minutes=0):
        if hold_seconds < 1:
            return False
        candidates = self.eligible(profile, now, early_minutes)
        return len(candidates) == 1 and self.acknowledge(profile, candidates[0], now, profile, 'station', early_minutes)

    def skip(self, profile, dose_id, now, actor, channel):
        if dose_id not in self.eligible(profile, now, 0):
            return False
        self._change(self.doses[dose_id], 'skipped', now, actor, channel)
        return True

    def undo(self, profile, dose_id, now, actor, channel, undo_minutes):
        now = instant(now)
        self.reconcile(profile, now)
        d = self.doses.get(dose_id)
        if not d or d.profile != profile or d.status != 'taken' or channel not in ('phone', 'dashboard'):
            return False
        elapsed = now - datetime.fromisoformat(d.history[-1]['at'])
        if not timedelta(0) <= elapsed <= timedelta(minutes=undo_minutes):
            return False
        if d.due_at <= now and self.current(profile, now) is not d:
            return False
        self._change(d, 'scheduled' if d.due_at > now else 'due', now, actor, channel)
        return True

    def defer(self, profile, dose_id, now, minutes, destination=None, *, actor=None, channel='defer'):
        if minutes <= 0 or dose_id not in self.eligible(profile, now, 0):
            return False
        d = self.doses[dose_id]
        self._change(d, 'waiting_for_location' if destination else 'snoozed', now, actor or profile, channel)
        d.resume_at = (instant(now) + timedelta(minutes=minutes)).isoformat()
        d.destination = destination
        return True

    def arrive(self, profile, zone, now):
        self.reconcile(profile, now)
        d = self.current(profile, now)
        if d and d.status == 'waiting_for_location' and d.destination == zone:
            self._change(d, 'due', now, 'system', 'arrival')
            return True
        return False

    def escalation(self, profile, now, enabled=False, delay_minutes=30):
        self.reconcile(profile, now)
        d = self.current(profile, now)
        if enabled and d and d.status in ('due', 'snoozed', 'waiting_for_location') and not d.escalation_issued and instant(now) >= d.due_at + timedelta(minutes=delay_minutes):
            d.escalation_issued = True
            d.history.append(dict(previous=d.status, status=d.status, at=instant(now).isoformat(), actor="system", channel="escalation", action="escalation_issued"))
            return d.id
        return None

    def dumps(self):
        return json.dumps({'version': 1, 'doses': [asdict(d) for d in self.doses.values()]}, sort_keys=True)

    @classmethod
    def loads(cls, data):
        payload = json.loads(data)
        if payload['version'] != 1:
            raise ValueError('Unsupported state version')
        engine = cls()
        for record in payload['doses']:
            d = Dose(**record)
            engine.doses[d.id] = d
        return engine
