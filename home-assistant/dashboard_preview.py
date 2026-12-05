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
    history_cards = []
    review_cards = []
    for profile in profiles:
        profile_id(profile)
        entity = 'sensor.medication_' + profile
        lines = [
            "{% set e = '" + entity + "' %}",
            "{% set expiry = as_timestamp(state_attr(e, 'expires_at'), 0) %}",
            "{% if states(e) in ['unknown', 'unavailable'] or state_attr(e, 'healthy') is not sameas true or expiry <= as_timestamp(now()) or state_attr(e, 'local_date') != now().date().isoformat() %}",
            "**Unavailable — status not verified.**",
            "{% else %}",
            "**Today: {{ state_attr(e, 'local_date') }}**",
            "",
            "| Period | Status | Scheduled |",
            "| --- | --- | --- |",
            "{% for period in " + repr(list(PERIODS)) + " %}",
            "{% set item = state_attr(e, period) %}",
            "{% set status = item.get('status', 'uninitialized') if item is mapping else 'uninitialized' %}",
            "{% set due = as_timestamp(item.get('due'), none) if item is mapping else none %}",
            "| {{ period | capitalize }} | {{ {'taken': 'Acknowledged', 'due': 'Due', 'scheduled': 'Scheduled', 'snoozed': 'Snoozed', 'waiting_for_location': 'Waiting for arrival', 'skipped': 'Skipped', 'missed': 'Missed'}.get(status, 'Not initialized') }} | {{ due | timestamp_custom('%Y-%m-%d %H:%M', true) if due is not none else '—' }} |",
            "{% endfor %}",
            "{% set older = state_attr(e, 'previous_active') %}",
            "{% if older %}",
            "**Earlier unresolved occurrence (not today's status):**",
            "{% for item in older %}",
            "{{ item.period | capitalize }} — {{ {'due': 'Due', 'snoozed': 'Snoozed', 'waiting_for_location': 'Waiting for arrival'}.get(item.status, 'Unverified') }} — {{ as_timestamp(item.due) | timestamp_custom('%Y-%m-%d %H:%M', true) }}",
            "{% endfor %}",
            "{% endif %}",
            "{% set choices = state_attr(e, 'dashboard_actions') %}",
            "{% if choices is mapping and choices %}",
            "**Advanced fallback:** use Review for phone confirmation, or copy exact JSON into the command script with profile ID " + profile + ".",
            "{% for period, options in choices.items() %}",
            "{% for choice in options %}",
            "{{ period | capitalize }} — {{ choice.action }} ({{ as_timestamp(choice.due) | timestamp_custom('%Y-%m-%d %H:%M', true) }}): `{{ choice | to_json }}`",
            "{% endfor %}",
            "{% endfor %}",
            "{% endif %}",
            "{% endif %}",
        ]
        cards.append({'type': 'markdown', 'title': 'Test profile ' + profile,
                      'entity_id': [entity], 'content': '\n'.join(lines)})
        review_cards.append({'type': 'horizontal-stack', 'cards': [
            {'type': 'button', 'name': period.capitalize(), 'icon': 'mdi:clipboard-check-outline',
             'tap_action': {'action': 'perform-action', 'perform_action': 'script.family_medication_dashboard_review',
                            'data': {'profile': profile, 'period': period},
                            'confirmation': {'text': 'Request a phone confirmation for ' + profile + ' ' + period + '? No acknowledgment is recorded yet.'}}}
            for period in PERIODS]})
        history_lines = [
            "{% set e = '" + entity + "' %}",
            "{% set h = state_attr(e, 'history') %}",
            "{% if states(e) in ['unknown', 'unavailable'] or state_attr(e, 'healthy') is not sameas true or as_timestamp(state_attr(e, 'expires_at'), 0) <= as_timestamp(now()) or h is not mapping or h.available is not sameas true %}",
            "**History unavailable.**",
            "{% elif not h.rows %}",
            "No recorded test events in the retention window.",
            "{% else %}",
            "Latest {{ h.rows | length }} of {{ h.count }} relevant events (90-day window).",
            "",
            "| Period | Event | Scheduled | Recorded | Source |",
            "| --- | --- | --- | --- | --- |",
            "{% for row in h.rows[:10] %}",
            "| {{ row.period | capitalize }} | {{ {'taken': 'Acknowledged', 'skipped': 'Skipped', 'missed': 'Missed', 'undo': 'Undone', 'escalation_issued': 'Escalated'}.get(row.action, 'Other') }} | {{ as_timestamp(row.scheduled_at) | timestamp_custom('%m/%d %H:%M', true) }} | {{ as_timestamp(row.recorded_at) | timestamp_custom('%m/%d %H:%M', true) }} | {{ row.source or '—' }} |",
            "{% endfor %}",
            "{% endif %}",
        ]
        history_cards.append({'type': 'markdown', 'title': 'Test history ' + profile,
                              'entity_id': [entity], 'content': '\n'.join(history_lines)})
    return {'title': 'Family medication — synthetic only', 'views': [{
        'title': 'Family status', 'path': 'family-status', 'type': 'masonry',
        'cards': [{'type': 'markdown', 'content': '**Synthetic test only.** Acknowledged does not verify ingestion. Not a medication instruction.'}] + cards + [{'type': 'button', 'name': 'Run exact test command', 'entity': 'script.family_medication_dashboard_command', 'tap_action': {'action': 'more-info'}, 'icon': 'mdi:clipboard-check-outline'}]
    }, {'title': 'History', 'path': 'history', 'type': 'masonry', 'cards': history_cards},
        {'title': 'Review', 'path': 'review', 'type': 'masonry', 'cards': [
        {'type': 'markdown', 'content': '**Synthetic test only.** Select a period to request dated phone confirmations for each eligible occurrence. Check the scheduled date and time before selecting an action. Nothing is recorded until the phone action is accepted.'}]
        + [card for pair in zip(cards, review_cards) for card in pair]}]}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('profiles', nargs='+')
    print(json.dumps(dashboard(parser.parse_args().profiles), indent=2))
