# SPDX-License-Identifier: GPL-3.0-or-later
"""Generate a native Lovelace dashboard for synthetic profiles."""
import argparse
import json
from sensor_projection import profile_id, PERIODS


def action_row(profile, day, operation):
    """Native direct buttons; the script captures the exact occurrence on tap."""
    verb = 'Acknowledge' if operation == 'acknowledge' else 'Undo'
    return {'type': 'horizontal-stack', 'cards': [
        {'type': 'button', 'name': f'{verb} {period}',
         'icon': 'mdi:check-circle-outline' if operation == 'acknowledge' else 'mdi:undo',
         'tap_action': {'action': 'perform-action',
                        'perform_action': 'script.family_medication_dashboard_command',
                        'data': dict(profile=profile, period=period, operation=operation, day=day)}}
        for period in PERIODS]}


def dashboard(profiles):
    profiles = list(profiles)
    if not profiles or len(set(profiles)) != len(profiles):
        raise ValueError('Provide distinct profile IDs')
    cards = []
    history_cards = []
    other_day_cards = []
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
            "{% for period in " + repr(list(PERIODS)) + " -%}",
            "{% set item = state_attr(e, period) -%}",
            "{% set status = item.get('status', 'uninitialized') if item is mapping else 'uninitialized' -%}",
            "{% set due = as_timestamp(item.get('due'), none) if item is mapping else none -%}",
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
            "**Available actions (scheduled date and time):**",
            "{% for period, options in choices.items() %}",
            "{% for choice in options %}",
            "{{ period | capitalize }} — {{ choice.action }} ({{ as_timestamp(choice.due) | timestamp_custom('%Y-%m-%d %H:%M', true) }})",
            "{% endfor %}",
            "{% endfor %}",
            "{% endif %}",
            "{% endif %}",
        ]
        status = {'type': 'markdown', 'title': 'Test profile ' + profile,
                  'entity_id': [entity], 'content': '\n'.join(lines)}
        cards.append({'type': 'vertical-stack', 'cards': [
            status, action_row(profile, 'today', 'acknowledge'), action_row(profile, 'today', 'undo')]})
        other_day_cards.append({'type': 'vertical-stack', 'cards': [
            status, {'type': 'markdown', 'content': '**Earlier unresolved occurrence**'},
            action_row(profile, 'earlier', 'acknowledge'), action_row(profile, 'earlier', 'undo'),
            {'type': 'markdown', 'content': '**Tomorrow (early window only)**'},
            action_row(profile, 'tomorrow', 'acknowledge'), action_row(profile, 'tomorrow', 'undo')]})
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
            "{% for row in h.rows[:10] -%}",
            "| {{ row.period | capitalize }} | {{ {'taken': 'Acknowledged', 'skipped': 'Skipped', 'missed': 'Missed', 'undo': 'Undone', 'escalation_issued': 'Escalated'}.get(row.action, 'Other') }} | {{ as_timestamp(row.scheduled_at) | timestamp_custom('%m/%d %H:%M', true) }} | {{ as_timestamp(row.recorded_at) | timestamp_custom('%m/%d %H:%M', true) }} | {{ row.source or '—' }} |",
            "{% endfor %}",
            "{% endif %}",
        ]
        history_cards.append({'type': 'markdown', 'title': 'Test history ' + profile,
                              'entity_id': [entity], 'content': '\n'.join(history_lines)})
    return {'title': 'Family medication — synthetic only', 'views': [{
        'title': 'Family status', 'path': 'family-status', 'type': 'masonry',
        'cards': [{'type': 'markdown', 'content': '**Synthetic test only.** Tap Acknowledge or Undo for today’s period. Only eligible actions are accepted; verify the updated status. For earlier or tomorrow’s occurrences use Other dates. Acknowledgment does not verify ingestion.'}] + cards
    }, {'title': 'History', 'path': 'history', 'type': 'masonry', 'cards': history_cards},
        {'title': 'Other dates', 'path': 'other-dates', 'type': 'masonry', 'cards': [
        {'type': 'markdown', 'content': '**Synthetic test only.** Use the explicitly labeled earlier or tomorrow actions only for the dated eligible occurrences shown below. Ineligible or ambiguous actions are rejected.'}]
        + other_day_cards}]}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('profiles', nargs='+')
    print(json.dumps(dashboard(parser.parse_args().profiles), indent=2))
