# SPDX-License-Identifier: GPL-3.0-or-later
"""Synthetic-only reconciliation and acknowledgment CLI; no notification dispatch."""
import argparse
import base64
from datetime import datetime, time, timezone, timedelta
import json
from pathlib import Path
import re
import sys
from zoneinfo import ZoneInfo
from sensor_projection import profile_id, PERIODS
from runtime_coordinator import reconcile
from command_policy import Policy, Context, SNOOZE_ACTIONS, location_action

ROOT = Path('/config/medication_history/transport_preview')
CONFIG = Path('/config/medication_tools')


def configuration(path, *, override=None, ha_timezone=None):
    with Path(path).open(encoding='utf-8') as f:
        raw = f.read(8193)
    if len(raw) > 8192:
        raise ValueError('Configuration too large')
    cfg = json.loads(raw)
    if override is not None:
        if not isinstance(cfg, dict) or set(override) != {'periods', 'early_minutes'}:
            raise ValueError('Invalid schedule override')
        cfg = dict(cfg, **override)
    if not isinstance(cfg, dict) or set(cfg) != {'schema_version', 'synthetic_only', 'timezone', 'periods', 'trusted_start', 'early_minutes'}:
        raise ValueError('Invalid configuration fields')
    if type(cfg['schema_version']) is not int or cfg['schema_version'] != 1 or cfg['synthetic_only'] is not True:
        raise ValueError('Synthetic opt-in required')
    # New bundles leave the timezone unspecified. Only the running Core's
    # configured timezone (or an explicit offline migration argument) can
    # resolve it. Never infer a zone from a current UTC offset or staging host.
    configured = cfg['timezone']
    for name in (configured, ha_timezone):
        if name is not None and (not isinstance(name, str) or not name or len(name) > 128):
            raise ValueError('Invalid timezone')
    if configured is not None and ha_timezone is not None and configured != ha_timezone:
        raise ValueError('Configured timezone does not match Home Assistant')
    resolved = ha_timezone if ha_timezone is not None else configured
    if resolved is None:
        raise ValueError('Home Assistant timezone required')
    zone = ZoneInfo(resolved)
    cfg = dict(cfg, timezone=zone.key)
    early = cfg['early_minutes']
    if type(early) is not int or not 0 <= early <= 240:
        raise ValueError('Invalid early window')
    periods = {}
    if not isinstance(cfg['periods'], dict) or not cfg['periods'] or not set(cfg['periods']) <= set(PERIODS):
        raise ValueError('Invalid periods')
    for period, times in cfg['periods'].items():
        if not isinstance(times, list) or len(times) != 2 or any(not isinstance(t, str) or not re.fullmatch(r'[0-9]{2}:[0-9]{2}', t) for t in times):
            raise ValueError('Invalid schedule')
        periods[period] = tuple(time.fromisoformat(t) for t in times)
    start = datetime.fromisoformat(cfg['trusted_start'])
    if start.utcoffset() is None:
        raise ValueError('Timezone-aware checkpoint required')
    # Canonical schedule identity excludes initial checkpoint, which is only used
    # for a new profile. Changes to schedule are rejected under the profile lock.
    identity = json.dumps({k: cfg[k] for k in ('timezone', 'periods', 'early_minutes')}, sort_keys=True, separators=(',', ':'))
    return periods, zone, start, early, identity


def run(profile, *, root=ROOT, config_dir=CONFIG, now=None, request=None, user=None, include_actions=False, override=None, destinations=(), present_zones=(), location_minutes=120, escalation_delays=None, resolution_enabled=False, skip_notice_enabled=False, undo_minutes=15, member_ids=None, caregiver_ids=(), dashboard_selection=None, migrate_schedule=False, ha_timezone=None):
    profile_id(profile)
    periods, zone, start, early, identity = configuration(Path(config_dir) / (profile + '.local.json'), override=override, ha_timezone=ha_timezone)
    now = now or datetime.now(timezone.utc)
    if (not isinstance(destinations, (list, tuple)) or not isinstance(present_zones, (list, tuple))
            or any(not isinstance(z, str) or not location_action('arrive@' + z) for z in destinations)
            or not set(present_zones) <= set(destinations)
            or len(destinations) > 20 or type(location_minutes) is not int or not 1 <= location_minutes <= 720):
        raise ValueError('Invalid location settings')
    if escalation_delays is not None and (not isinstance(escalation_delays, dict) or not set(escalation_delays) <= set(PERIODS) or any(type(v) is not int or not 1 <= v <= 720 for v in escalation_delays.values())):
        raise ValueError('Invalid escalation settings')
    if type(resolution_enabled) is not bool or type(skip_notice_enabled) is not bool or type(undo_minutes) is not int or not 0 <= undo_minutes <= 120:
        raise ValueError('Invalid resolution setting')
    for identities in (member_ids if member_ids is not None else (), caregiver_ids):
        if not isinstance(identities, (list, tuple)) or any(not isinstance(u, str) or not re.fullmatch(r'[0-9a-f]{32}', u) for u in identities):
            raise ValueError('Invalid native user mapping')
    destinations = tuple(dict.fromkeys(destinations))
    if migrate_schedule and (request is not None or dashboard_selection is not None):
        raise ValueError('Migration cannot accept a command')
    options = {}
    if dashboard_selection is not None:
        if request is not None or member_ids is None or not isinstance(user, str) or not re.fullmatch(r'[0-9a-f]{32}', user):
            raise ValueError('Explicit dashboard user mapping required')
        options = dict(dashboard_selection=dashboard_selection, policy=Policy(profile, frozenset(member_ids), frozenset(caregiver_ids), frozenset()), context=Context(user, 'dashboard'))
    elif request is not None:
        # Synthetic phone acknowledgments only. Native user context must be
        # supplied by the automation, never copied from event data.
        if not isinstance(user, str) or not re.fullmatch(r'[0-9a-f]{32}', user):
            raise ValueError('Native user identity required')
        if not isinstance(request, str) or not (request.startswith(tuple('FM:' + a + ':' for a in ('acknowledge', 'parent_ack', 'skip', 'undo') + SNOOZE_ACTIONS)) or request.startswith('FM:arrive@')):
            raise ValueError('Unsupported synthetic action')
        # Older synthetic callers retain their previous behavior; the blueprint
        # always supplies explicit native user mappings (empty means deny).
        members = frozenset({user}) if member_ids is None else frozenset(member_ids)
        options = dict(command=request, policy=Policy(profile, members, frozenset(caregiver_ids), frozenset()),
                       context=Context(user, 'phone'))
    result = reconcile(root, profile, now, periods, zone, trusted_start=start,
                       early_minutes=early, schedule_identity=identity, max_gap=timedelta(days=90), initial_max_gap=timedelta(days=7), migrate_schedule=migrate_schedule,
                       include_actions=include_actions, destinations=destinations,
                       present_zones=present_zones, location_minutes=location_minutes, escalation_delays=escalation_delays, resolution_enabled=resolution_enabled, skip_notice_enabled=skip_notice_enabled, undo_minutes=undo_minutes, **options)
    if include_actions or request is not None or dashboard_selection is not None or escalation_delays:
        view = result['view']
        return dict(view=view, accepted=result['accepted'], reminder=result['reminder'], escalation=result['escalation'], resolution=result['resolution'], skipped=result['skipped'], correction=result['correction'], clear_tag=result['clear_tag'], history=result['history'], dashboard_actions=result['dashboard_actions'], command=result['command'])
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('profile')
    parser.add_argument('--preview', action='store_true')
    parser.add_argument('--command')
    parser.add_argument('--migrate-schedule', action='store_true', help='Offline explicit schedule cutover; stop profile automation first')
    parser.add_argument('--timezone', help='Exact Home Assistant timezone for offline schedule cutover')
    args = parser.parse_args(argv)
    try:
        options = {}
        if args.timezone is not None:
            if not args.migrate_schedule:
                raise ValueError('Explicit timezone is for offline migration only')
            options['ha_timezone'] = args.timezone
        if args.migrate_schedule and (args.command is not None or args.preview):
            raise ValueError('Migration is offline only')
        if args.command is not None:
            if len(args.command) > 8192 or not re.fullmatch(r'[A-Za-z0-9+/=]+', args.command):
                raise ValueError('Invalid transport')
            payload = json.loads(base64.b64decode(args.command, validate=True))
            if not isinstance(payload, dict) or set(payload) - {'escalation_delays', 'resolution_enabled', 'skip_notice_enabled', 'undo_minutes', 'member_ids', 'caregiver_ids', 'dashboard_selection', 'ha_timezone'} not in ({'action', 'user', 'periods', 'early_minutes'}, {'action', 'user', 'periods', 'early_minutes', 'destinations', 'present_zones', 'location_minutes'}):
                raise ValueError('Invalid command')
            if 'ha_timezone' in payload and not isinstance(payload['ha_timezone'], str):
                raise ValueError('Invalid Home Assistant timezone')
            options = dict(ha_timezone=payload.get('ha_timezone'), request=payload['action'], user=payload['user'], override={'periods': payload['periods'], 'early_minutes': payload['early_minutes']},
                           destinations=payload.get('destinations', []), present_zones=payload.get('present_zones', []),
                           location_minutes=payload.get('location_minutes', 120), escalation_delays=payload.get('escalation_delays'), resolution_enabled=payload.get('resolution_enabled', False),
                           skip_notice_enabled=payload.get('skip_notice_enabled', False), undo_minutes=payload.get('undo_minutes', 15), member_ids=payload.get('member_ids'), caregiver_ids=payload.get('caregiver_ids', []), dashboard_selection=payload.get('dashboard_selection'))
        view = run(args.profile, include_actions=args.preview, migrate_schedule=args.migrate_schedule, **options)
        print(json.dumps(view, allow_nan=False, separators=(',', ':')))
        return 0
    except Exception:
        # Do not print local paths, configuration, raw errors or medication data.
        print('Reconciliation preview failed', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
