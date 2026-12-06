# SPDX-License-Identifier: GPL-3.0-or-later
"""Generate the native reconciliation transport and direct dashboard script."""
import argparse
import json
from sensor_projection import profile_id
from freshness import HEARTBEAT_SECONDS


def native_shell_package():
    """Direct native button actions capture one fresh, exact selection."""
    return {'shell_command': {'family_medication_native_preview':
        'python3 /config/medication_tools/reconcile_bridge.py {{ profile }} --preview --command {{ payload }}',
        'family_medication_security_audit': 'python3 /config/medication_tools/security_audit.py {{ event }}'},
        'script': {'family_medication_dashboard_command': {
            'alias': 'Medication dashboard action',
            'mode': 'parallel', 'max': 10,
            'fields': {
                'profile': {'name': 'Profile ID', 'required': True, 'selector': {'text': {'multiline': False}}},
                'period': {'name': 'Period', 'required': True, 'selector': {'select': {'options': ['morning', 'afternoon', 'evening']}}},
                'operation': {'name': 'Action', 'required': True, 'selector': {'select': {'options': ['acknowledge', 'undo']}}},
                'day': {'name': 'Scheduled day', 'required': True, 'selector': {'select': {'options': ['today', 'earlier', 'tomorrow']}}},
            },
            'sequence': [
                {'if': ["{{ profile is not defined or profile is not string or not profile is match('^[a-z][a-z0-9_]{0,23}$') or period | default('') not in ['morning', 'afternoon', 'evening'] or operation | default('') not in ['acknowledge', 'undo'] or day | default('') not in ['today', 'earlier', 'tomorrow'] }}"],
                 'then': [{'stop': 'Invalid dashboard action', 'error': True}]},
                {'variables': {'sensor': "{{ 'sensor.medication_' ~ profile }}",
                               'today': "{{ now().date().isoformat() }}",
                               'tomorrow': "{{ (now().date() + timedelta(days=1)).isoformat() }}"}},
                {'if': ["{{ states(sensor) in ['unknown', 'unavailable'] or state_attr(sensor, 'healthy') is not sameas true or state_attr(sensor, 'local_date') != today or as_timestamp(state_attr(sensor, 'expires_at'), 0) <= as_timestamp(now()) }}"],
                 'then': [{'stop': 'Status is unavailable or stale; refresh before trying again.', 'error': True}]},
                {'variables': {'matches': (
                    "{% set ns = namespace(rows=[]) %}"
                    "{% set choices = state_attr(sensor, 'dashboard_actions') %}"
                    "{% for item in (choices.get(period, []) if choices is mapping else []) %}"
                    "{% if item is mapping and item.action == operation and item.period == period %}"
                    "{% set stamp = as_timestamp(item.due, none) %}"
                    "{% if stamp is not none %}"
                    "{% set date = stamp | timestamp_custom('%Y-%m-%d', true) %}"
                    "{% if (day == 'today' and date == today) or (day == 'earlier' and date < today) or (day == 'tomorrow' and date == tomorrow) %}"
                    "{% set ns.rows = ns.rows + [item] %}{% endif %}{% endif %}{% endif %}{% endfor %}{{ ns.rows }}"
                )}},
                {'if': ["{{ matches | length != 1 or now().date().isoformat() != today }}"],
                 'then': [{'stop': 'No unique eligible occurrence for this action; check the dated status.', 'error': True}]},
                {'event': 'family_medication_dashboard_command',
                 'event_data': {'profile': '{{ profile }}', 'selection': '{{ matches[0] }}'}},
            ]}}}

def package(profile):
    profile_id(profile)
    action = 'family_medication_preview_' + profile
    invalid = {'event': 'family_medication_profile_invalidated', 'event_data': {'profile': profile}}
    condition = (
        "{{ view is mapping and view.profile | default('') == '" + profile + "' "
        "and view.healthy | default(false) is sameas true "
        "and view.revision | default(0) is integer and view.revision > 0 "
        "and as_timestamp(view.published_at | default(none), none) is not none "
        "and as_timestamp(view.expires_at | default(none), 0) > as_timestamp(now()) }}"
    )
    fields = ('schema_version', 'revision', 'state', 'periods', 'healthy', 'published_at', 'expires_at', 'local_date', 'previous_active')
    return {'shell_command': {action: 'python3 /config/medication_tools/reconcile_bridge.py ' + profile},
            'automation': [{
                'id': action, 'alias': 'Medication synthetic reconciliation ' + profile,
                'mode': 'single', 'max_exceeded': 'silent',
                'triggers': [{'trigger': 'homeassistant', 'event': 'start', 'id': 'startup'},
                             {'trigger': 'time_pattern', 'seconds': f'/{HEARTBEAT_SECONDS}', 'id': 'heartbeat'}],
                'actions': [
                    {'if': ["{{ trigger.id | default('') == 'startup' }}"], 'then': [invalid]},
                    {'variables': {'result': {}, 'view': {}}},
                    {'action': 'shell_command.' + action, 'response_variable': 'result', 'continue_on_error': True},
                    {'variables': {'view': "{{ (result.stdout | from_json({})) if result is mapping and result.returncode | default(-1) == 0 and result.stdout is string else {} }}"}},
                    {'if': [condition], 'then': [{'event': 'family_medication_profile_view',
                        'event_data': dict(profile=profile, **{key: '{{ view.' + key + ' | default(none) }}' for key in fields})}],
                     'else': [invalid]},
                ],
            }]}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('profile', nargs='?')
    parser.add_argument('--native-shell', action='store_true')
    args = parser.parse_args()
    if args.native_shell and args.profile is None:
        result = native_shell_package()
    elif args.profile and not args.native_shell:
        result = package(args.profile)
    else:
        parser.error('Specify profile or --native-shell')
    print(json.dumps(result, indent=2))
