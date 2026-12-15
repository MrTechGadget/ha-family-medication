# SPDX-License-Identifier: GPL-3.0-or-later
"""Serialized reconciliation preview; no commands or notification dispatch."""
from datetime import datetime, timedelta, time
import json
from zoneinfo import ZoneInfo
from .schedule_reference import schedule
from .state_engine import Engine, instant
from .recovery_reference import recover
from .history_archive import records, recent
from .profile_store import ProfileStore
from .sensor_projection import public_view
from .freshness import envelope
from .command_policy import consume, Denied, action_id, SNOOZE_ACTIONS, generation
from .reminder_cadence import next_attempt
from .notification_cleanup import advance_cleanup


def project(engine, profile, now):
    now = instant(now)
    slots = {}
    for dose in sorted(engine.doses.values(), key=lambda d: d.due_at):
        if dose.profile != profile:
            raise ValueError('Cross-profile engine')
        # Prefer latest elapsed occurrence over upcoming occurrence of same period.
        previous = slots.get(dose.period)
        if previous and dose.due_at > now:
            continue
        ack = next((e for e in reversed(dose.history) if e['status'] == 'taken'), {}) if dose.status == 'taken' else {}
        slots[dose.period] = dict(status=dose.status, occurrence=dose.id, due=dose.due,
                                  resume=dose.resume_at, acknowledged=ack.get('at'),
                                  destination=dose.destination or '', actor=ack.get('actor', ''),
                                  source=ack.get('channel', ''), escalation_issued=dose.escalation_issued,
                                  skip_notice_issued=dose.skip_notice_issued, resolution_notice_issued=dose.resolution_notice_issued)
    return dict(checkpoint=now.isoformat(), slots=slots)


def daily_view(view, engine, profile, now, periods, zone):
    """Display the configured local day without changing the durable engine.

    Future schedule rows outside the early window are informational only.
    Preserve the aggregate state and separately show an older active occurrence.
    """
    day = now.astimezone(zone).date()
    today = Engine()
    today.doses = {k: d for k, d in engine.doses.items()
                   if d.due_at.astimezone(zone).date() == day}
    current = public_view(dict(version=1, profile=profile, revision=view['revision'],
                               projection=project(today, profile, now)))['periods']
    for period, due in schedule(day, periods, zone):
        if current[period]['status'] == 'uninitialized':
            # Never invent past history before the trusted checkpoint.
            current[period] = dict(status='scheduled' if instant(due) > now else 'uninitialized',
                                   due=instant(due).isoformat())
    older = []
    for period, item in view['periods'].items():
        if item['status'] in ('due', 'snoozed', 'waiting_for_location') and (
                datetime.fromisoformat(item['due']).astimezone(zone).date() < day):
            older.append(dict(period=period, **item))
    return dict(view, periods=current, local_date=day.isoformat(), previous_active=older)


def reconcile(root, profile, now, periods, zone, *, trusted_start=None, early_minutes=60, schedule_identity=None, max_gap=None, command=None, policy=None, context=None, undo_minutes=15, include_actions=False, destinations=(), present_zones=(), location_minutes=120, escalation_delays=None, resolution_enabled=False, skip_notice_enabled=False, dashboard_selection=None, migrate_schedule=False, initial_max_gap=None, claim_reminder=False, reminder_minutes=15, track_cleanup=False, claim_cleanup=False):
    """Recover known schedule only. Caller guarantees unchanged historical schedule.

    Retain histories of active occurrences in a private engine field embedded
    in the snapshot; no HA command transport is enabled. A trusted in-process caller may
    submit an occurrence-specific action; the resulting history invalidates old actions.
    """
    now = instant(now)
    if (type(early_minutes) is not int or not 0 <= early_minutes <= 240
            or type(undo_minutes) is not int or not 0 <= undo_minutes <= 120):
        raise ValueError('Invalid acknowledgment windows')
    if type(claim_reminder) is not bool or type(reminder_minutes) is not int or not 0 <= reminder_minutes <= 1440:
        raise ValueError('Invalid reminder cadence')
    if type(track_cleanup) is not bool or type(claim_cleanup) is not bool or (claim_cleanup and not track_cleanup):
        raise ValueError('Invalid cleanup policy')
    if (claim_reminder or claim_cleanup) and (command is not None or dashboard_selection is not None or migrate_schedule):
        raise ValueError('Reminder claims require a standalone refresh')
    store = ProfileStore(root, profile)
    with store._locked():
        store._recover()
        current = store._snapshot()
        if current['revision']:
            prior = current['projection']
            changed = prior.get('schedule_identity') != schedule_identity
            if changed and not migrate_schedule:
                raise ValueError('Historical schedule identity mismatch')
            engine = Engine.loads(prior['engine'])
            checkpoint = datetime.fromisoformat(prior['checkpoint'])
            if project(engine, profile, checkpoint) != {k: prior[k] for k in ('checkpoint', 'slots')}:
                raise ValueError('Snapshot engine mismatch')
        else:
            changed = False
            if migrate_schedule:
                raise ValueError('Migration requires an initialized profile')
            if trusted_start is None:
                raise ValueError('Trusted initial checkpoint required')
            checkpoint = instant(trusted_start)
            engine = Engine()
        gap_limit = initial_max_gap if not current['revision'] and initial_max_gap is not None else max_gap
        if gap_limit is not None and now - checkpoint > gap_limit:
            raise ValueError('Recovery gap requires review')
        before = {r['event_id'] for r in records(engine)}
        if migrate_schedule:
            if not changed or command is not None or dashboard_selection is not None:
                raise ValueError('Migration requires changed schedule and no command')
            # The operator asserts that the stored schedule remained in force
            # through this explicit cutover. Never reconstruct the past using
            # the replacement schedule.
            old = json.loads(prior['schedule_identity'])
            new = json.loads(schedule_identity)
            if old['timezone'] != new['timezone']:
                raise ValueError('Timezone migration requires separate review')
            old_zone = ZoneInfo(old['timezone'])
            old_periods = {p: tuple(time.fromisoformat(t) for t in times)
                           for p, times in old['periods'].items()}
            recover(engine, profile, checkpoint, now, old_periods, old_zone, old['early_minutes'])
            if any(d.status in ('due', 'snoozed', 'waiting_for_location') or
                   (d.due_at > now and d.history) for d in engine.doses.values()):
                raise ValueError('Resolve outstanding and early-confirmed occurrences before migration')
            # Require a quiet end-of-day cutover. The replacement timetable
            # must have no remaining occurrence today, avoiding a second
            # occurrence for an already settled period on the same local day.
            local_day = now.astimezone(zone).date()
            if any(instant(due) >= now for timetable in (old_periods, periods)
                   for _, due in schedule(local_day, timetable, zone)):
                raise ValueError('Migrate after all old and replacement times today have passed')
            engine.doses = {k: d for k, d in engine.doses.items() if d.due_at <= now}
            recover(engine, profile, now, now, periods, zone, early_minutes)
        else:
            recover(engine, profile, checkpoint, now, periods, zone, early_minutes)
        # Reconcile reported presence with the current durable destination.
        current_dose = engine.current(profile, now)
        if current_dose and current_dose.destination in present_zones and current_dose.destination in destinations:
            engine.arrive(profile, current_dose.destination, now)
        if dashboard_selection is not None:
            if command is not None or context is None or context.channel != 'dashboard' or not current['revision']:
                raise Denied('Invalid dashboard context')
            if not isinstance(dashboard_selection, dict) or set(dashboard_selection) != {'period', 'action', 'due', 'generation'}:
                raise Denied('Invalid dashboard selection')
            selection = dashboard_selection
            if selection['period'] not in ('morning', 'afternoon', 'evening'):
                raise Denied('Invalid dashboard period')
            if selection['action'] not in ('acknowledge', 'undo') or not isinstance(selection['due'], str):
                raise Denied('Invalid dashboard selection')
            occurrence = json.dumps([profile, selection['period'], selection['due']], separators=(',', ':'))
            dose = engine.doses.get(occurrence)
            if dose is None:
                raise Denied('Stale dashboard selection')
            if type(selection['generation']) is not int or selection['generation'] != generation(dose):
                raise Denied('Stale dashboard generation')
            command = action_id(selection['action'], dose.id, generation(dose))
        accepted = None
        clear_tag = None
        undo_recipient = None
        if command is not None:
            if not current['revision'] or policy is None or policy.profile != profile:
                raise Denied('Initialized profile and scoped policy required')
            if command.startswith('FM:parent_ack:'):
                target = engine.doses.get(command.split(':', 3)[-1])
                if target and target.status == 'due':
                    clear_tag = action_id('acknowledge', target.id, generation(target))
            if command.startswith('FM:undo:'):
                target = engine.doses.get(command.split(':', 3)[3])
                if target and target.status == 'taken' and target.history and target.history[-1]['channel'] == 'phone':
                    undo_recipient = target.history[-1]['actor']
            accepted = consume(engine, command, policy, context, now,
                                         early_minutes=early_minutes, undo_minutes=undo_minutes,
                                         destinations=destinations, location_minutes=location_minutes)
        # A selection made while already at its destination resumes immediately.
        current_dose = engine.current(profile, now)
        if accepted and current_dose and current_dose.destination in present_zones and current_dose.destination in destinations:
            engine.arrive(profile, current_dose.destination, now)
        resolution = None
        if accepted and resolution_enabled and command.startswith(('FM:acknowledge:', 'FM:parent_ack:')):
            dose = engine.doses[command.split(':', 3)[3]]
            if dose.escalation_issued and not dose.resolution_notice_issued:
                dose.resolution_notice_issued = True
                resolution = dict(period=dose.period, occurrence=dose.id)
        skipped = None
        correction = None
        if accepted and command.startswith('FM:skip:') and skip_notice_enabled:
            dose = engine.doses[command.split(':', 3)[3]]
            if not dose.skip_notice_issued:
                dose.skip_notice_issued = True
                skipped = dict(period=dose.period, occurrence=dose.id)
        if accepted and command.startswith(('FM:acknowledge:', 'FM:parent_ack:')) and undo_minutes > 0:
            dose = engine.doses[command.split(':', 3)[3]]
            correction = dict(action=action_id('undo', dose.id, generation(dose)), occurrence=dose.id,
                              expires_at=(now + timedelta(minutes=undo_minutes)).isoformat())
        escalation = None
        current_dose = engine.current(profile, now)
        if current_dose and escalation_delays and current_dose.period in escalation_delays:
            issued = engine.escalation(profile, now, enabled=True, delay_minutes=escalation_delays[current_dose.period])
            if issued:
                escalation = dict(period=current_dose.period, occurrence=issued,
                                  action=action_id('parent_ack', issued, sum(e['status'] == 'taken' for e in current_dose.history)))
        projection = project(engine, profile, now)
        # Keep the latest elapsed and earliest future occurrence per period,
        # plus the current occurrence; archive all transitions before pruning.
        incoming = [r for r in records(engine) if r['event_id'] not in before]
        keep = {slot['occurrence'] for slot in projection['slots'].values()}
        for period in ('morning', 'afternoon', 'evening'):
            future = sorted((d for d in engine.doses.values() if d.period == period and d.due_at > now), key=lambda d: d.due_at)
            if future:
                keep.add(future[0].id)
        engine.doses = {k: d for k, d in engine.doses.items() if k in keep}
        projection['engine'] = engine.dumps()
        # Claim only the current due generation, in the same journal as state.
        # An ordinary status read preserves the marker but cannot claim delivery.
        active = engine.current(profile, now)
        marker, reminder_claimed = next_attempt(
            current['projection'].get('reminder_attempt'), active, now,
            claim=claim_reminder, minutes=reminder_minutes)
        if marker is not None:
            projection['reminder_attempt'] = marker
        cleanup, clears = advance_cleanup(
            current['projection'].get('notification_cleanup', []), engine, profile, now,
            track=track_cleanup, claim=claim_cleanup, accepted=accepted, command=command,
            context=context, correction=correction, escalation=escalation, resolution=resolution,
            skipped=skipped, reminder_claimed=reminder_claimed, undo_minutes=undo_minutes)
        if cleanup:
            projection['notification_cleanup'] = cleanup
        if schedule_identity is not None:
            projection['schedule_identity'] = schedule_identity
        # Record the exact preceding schedule in the same durable transaction.
        # This proves a cutover even if HA's delayed options save was lost.
        if migrate_schedule:
            projection['schedule_previous_identity'] = prior['schedule_identity']
        elif current['revision'] and 'schedule_previous_identity' in prior:
            projection['schedule_previous_identity'] = prior['schedule_previous_identity']
        # The durable checkpoint is a recovery cursor, not a heartbeat timestamp.
        # Compare every other persisted field (including the private engine and
        # notification flags) and commit immediately on any real change or event.
        # A successful no-op reconciliation renews only the public freshness lease.
        previous = current['projection']
        changed_state = (
            not current['revision'] or bool(incoming)
            or {k: v for k, v in projection.items() if k != 'checkpoint'}
            != {k: v for k, v in previous.items() if k != 'checkpoint'}
        )
        if changed_state:
            target = dict(version=1, profile=profile, revision=current['revision'] + 1, projection=projection)
            public_view(target)
            store.journal.prepare(target, incoming)
            store._recover()
        committed = store._snapshot()
        view = daily_view(envelope(committed, now), engine, profile, now, periods, zone)
        dashboard_actions = {}
        eligible = set(engine.eligible(profile, now, early_minutes))
        # Every eligible occurrence is independently selectable, even when two
        # occurrences of the same period overlap across local midnight.
        for dose in sorted(engine.doses.values(), key=lambda d: d.due_at):
            period = dose.period
            undoable = (dose.status == 'taken' and undo_minutes > 0 and
                        timedelta(0) <= now - datetime.fromisoformat(dose.history[-1]['at']) <= timedelta(minutes=undo_minutes) and
                        (dose.due_at > now or engine.current(profile, now) is dose))
            if dose.id in eligible or undoable:
                choice = dict(period=period, due=dose.due, generation=generation(dose),
                              action='undo' if dose.status == 'taken' else 'acknowledge')
                dashboard_actions.setdefault(period, []).append(choice)
        # Generate action identifiers from durable occurrence state, not sensor data.
        # Keep them separate from the public sensor view.
        if command is None and not include_actions and not escalation_delays and not claim_reminder and not claim_cleanup:
            return view
        try:
            history = recent(store.archive, profile, now)
        except (OSError, ValueError, KeyError, TypeError):
            history = dict(available=False, count=0, rows=[])
        actions = {}
        for dose in engine.doses.values():
            if dose.status in ('scheduled', 'due', 'snoozed', 'waiting_for_location'):
                actions[dose.id] = {'acknowledge': action_id('acknowledge', dose.id, generation(dose))}
                if dose.status == 'due':
                    actions[dose.id].update({a: action_id(a, dose.id, generation(dose)) for a in SNOOZE_ACTIONS})
                if dose.status != 'scheduled':
                    actions[dose.id]['skip'] = action_id('skip', dose.id, generation(dose))
            elif dose.status == 'taken':
                actions[dose.id] = {'undo': action_id('undo', dose.id, generation(dose))}
        # Last due transition is the reminder cadence anchor, including resume.
        reminder = None
        for dose in engine.doses.values():
            if dose.status == 'due':
                reminder = dict(period=dose.period, anchor=next(e['at'] for e in reversed(dose.history) if e['status'] == 'due' and e.get('action') != 'escalation_issued'),
                                action=actions[dose.id]['acknowledge'],
                                snooze={a: actions[dose.id][a] for a in SNOOZE_ACTIONS},
                                skip=actions[dose.id]['skip'],
                                locations={z: action_id('arrive@' + z, dose.id, generation(dose))
                                           for z in destinations if z not in present_zones})
                break
        return {'accepted': accepted, 'view': view, 'actions': actions, 'reminder': reminder, 'reminder_claimed': reminder_claimed, 'escalation': escalation, 'resolution': resolution, 'skipped': skipped, 'correction': correction, 'clear_tag': clear_tag if accepted else None, 'history': history, 'dashboard_actions': dashboard_actions, 'command': command if accepted else None, 'undo_recipient': undo_recipient if accepted else None, 'notification_clears': clears}
