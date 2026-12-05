# SPDX-License-Identifier: GPL-3.0-or-later
"""Generate opt-in synthetic HA reconciliation preview; no acknowledgment actions."""
import argparse
import json
from sensor_projection import profile_id
from freshness import HEARTBEAT_SECONDS


def native_shell_package():
    return {'shell_command': {'family_medication_native_preview':
        'python3 /config/medication_tools/reconcile_bridge.py {{ profile }} --preview --command {{ payload }}'},
        'script': {'family_medication_dashboard_review': {
            'alias': 'Review synthetic medication occurrence',
            'mode': 'parallel', 'max': 10,
            'sequence': [{'event': 'family_medication_dashboard_review',
                          'event_data': {'profile': '{{ profile }}', 'period': '{{ period }}'}}]},
            'family_medication_dashboard_command': {
            'alias': 'Synthetic medication dashboard command',
            'mode': 'queued', 'max': 10,
            'fields': {'profile': {'name': 'Profile ID', 'required': True, 'selector': {'text': {}}},
                       'selection': {'name': 'Exact selection JSON from dashboard', 'required': True, 'selector': {'text': {}}}},
            'sequence': [{'event': 'family_medication_dashboard_command',
                          'event_data': {'profile': '{{ profile }}', 'selection': '{{ selection | from_json({}) }}'}}]}}}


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
