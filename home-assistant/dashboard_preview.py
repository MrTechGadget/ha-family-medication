# SPDX-License-Identifier: GPL-3.0-or-later
"""Generate a native Lovelace dashboard for synthetic profiles."""
import argparse
import json
from sensor_projection import profile_id, PERIODS


def dashboard(profiles):
    profiles = list(profiles)
    if not profiles or len(set(profiles)) != len(profiles):
        raise ValueError('Provide distinct profile IDs')
    cards = []
    for profile in profiles:
        profile_id(profile)
        entity = 'sensor.medication_' + profile
        lines = [
            "{% set e = '" + entity + "' %}",
            "{% set expiry = as_timestamp(state_attr(e, 'expires_at'), 0) %}",
            "{% if states(e) in ['unknown', 'unavailable'] or state_attr(e, 'healthy') is not sameas true or expiry <= as_timestamp(now()) %}",
            "**Unavailable — status not verified.**",
            "{% else %}",
            "| Period | Status | Scheduled |",
            "| --- | --- | --- |",
            "{% for period in " + repr(list(PERIODS)) + " %}",
            "{% set item = state_attr(e, period) %}",
            "{% set status = item.get('status', 'uninitialized') if item is mapping else 'uninitialized' %}",
            "{% set due = as_timestamp(item.get('due'), none) if item is mapping else none %}",
            "| {{ period | capitalize }} | {{ {'taken': 'Acknowledged', 'due': 'Due', 'scheduled': 'Scheduled', 'snoozed': 'Snoozed', 'waiting_for_location': 'Waiting for arrival', 'skipped': 'Skipped', 'missed': 'Missed'}.get(status, 'Not initialized') }} | {{ due | timestamp_custom('%a %H:%M', true) if due is not none else '—' }} |",
            "{% endfor %}",
            "{% set choices = state_attr(e, 'dashboard_actions') %}",
            "{% if choices is mapping and choices %}",
            "**Available test commands:** copy the exact JSON below into the command script, with profile ID " + profile + ".",
            "{% for period, choice in choices.items() %}",
            "{{ period | capitalize }} — {{ choice.action }}: `{{ choice | to_json }}`",
            "{% endfor %}",
            "{% endif %}",
            "{% endif %}",
        ]
        cards.append({'type': 'markdown', 'title': 'Test profile ' + profile,
                      'entity_id': [entity], 'content': '\n'.join(lines)})
    return {'title': 'Family medication — synthetic only', 'views': [{
        'title': 'Family status', 'path': 'family-status', 'type': 'masonry',
        'cards': [{'type': 'markdown', 'content': '**Synthetic test only.** Acknowledged does not verify ingestion. Not a medication instruction.'}] + cards + [{'type': 'button', 'name': 'Run exact test command', 'entity': 'script.family_medication_dashboard_command', 'tap_action': {'action': 'more-info'}, 'icon': 'mdi:clipboard-check-outline'}]
    }]}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('profiles', nargs='+')
    print(json.dumps(dashboard(parser.parse_args().profiles), indent=2))
