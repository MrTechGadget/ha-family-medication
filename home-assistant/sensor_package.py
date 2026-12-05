# SPDX-License-Identifier: GPL-3.0-or-later
"""Generate native trigger-based template sensor preview packages (no helpers)."""
import argparse
import json
from sensor_projection import profile_id
from freshness import LEASE_SECONDS, EXPIRY_POLL_SECONDS


def package(profile):
    profile_id(profile)
    # Timer re-evaluates the last accepted envelope, never extends its lease.
    # A startup/invalidation event clears attributes, including lease timestamps.
    # A restored sensor may briefly precede startup invalidation: not authority.
    valid = (
        "{% set incoming = trigger.id == 'view' %}"
        "{% set data = trigger.event.data if incoming else this.attributes %}"
        "{% set issued = as_timestamp(data.published_at | default(none), none) %}"
        "{% set expires = as_timestamp(data.expires_at | default(none), none) %}"
        "{% set current = as_timestamp(now()) %}"
        "{% set valid = trigger.id in ['view', 'tick'] and data.healthy is sameas true "
        "and data.schema_version is integer and data.schema_version == 1 "
        "and data.revision is integer and data.revision > 0 "
        "and issued is not none and expires is not none "
        "and issued <= current and current < expires "
        "and ((expires - issued - " + str(LEASE_SECONDS) + ") | abs) < 0.00001 "
        "and (not incoming or (data.profile == '" + profile + "' "
        "and data.periods is mapping and data.state in ['idle', 'due', 'snoozed', 'waiting_for_location'] "
        "and data.periods.morning is mapping and data.periods.afternoon is mapping "
        "and data.periods.evening is mapping)) and (incoming or this.state in ['idle', 'due', 'snoozed', 'waiting_for_location']) %}"
    )
    # Each entity template uses the same validity predicate.
    # On a tick retain only previously accepted state; invalid state cannot revive.
    return {'template': [{
        'triggers': [
            {'trigger': 'homeassistant', 'event': 'start', 'id': 'invalidate'},
            {'trigger': 'event', 'event_type': 'family_medication_profile_view',
             'event_data': {'profile': profile}, 'id': 'view'},
            {'trigger': 'event', 'event_type': 'family_medication_profile_invalidated',
             'event_data': {'profile': profile}, 'id': 'invalidate'},
            {'trigger': 'time_pattern', 'seconds': f'/{EXPIRY_POLL_SECONDS}', 'id': 'tick'},
        ],
        'sensor': [{
            'name': 'Medication ' + profile,
            'unique_id': 'family_medication_' + profile + '_v1',
            # The validity expression uses this, which is available in entity templates.
            'state': valid +
                     "{{ (trigger.event.data.state if trigger.id == 'view' else this.state) "
                     "if valid else 'unavailable' }}",
            'attributes': {
                'schema_version': '{{ 1 }}',
                'healthy': valid + '{{ valid }}',
                'revision': valid +
                            "{{ (trigger.event.data.revision if trigger.id == 'view' else this.attributes.revision) "
                            "if valid else none }}",
                **{key: valid +
                        "{{ (trigger.event.data." + key + " if trigger.id == 'view' else this.attributes." + key + ") "
                        "if valid else none }}"
                   for key in ('published_at', 'expires_at')},
                'local_date': valid +
                    "{{ (trigger.event.data.local_date | default(none) if trigger.id == 'view' else this.attributes.local_date | default(none)) if valid else none }}",
                'previous_active': valid +
                    "{{ (trigger.event.data.previous_active | default([]) if trigger.id == 'view' else this.attributes.previous_active | default([])) if valid else [] }}",
                'history': valid +
                    "{{ (trigger.event.data.history | default({}) if trigger.id == 'view' else this.attributes.history | default({})) if valid else {} }}",
                'dashboard_actions': valid +
                    "{{ (trigger.event.data.dashboard_actions | default({}) if trigger.id == 'view' else this.attributes.dashboard_actions | default({})) if valid else {} }}",
                **{period: valid +
                           "{{ (trigger.event.data.periods." + period + " if trigger.id == 'view' else this.attributes." + period + ") "
                           "if valid else {} }}"
                   for period in ('morning', 'afternoon', 'evening')},
            },
        }],
    }]}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('profile')
    print(json.dumps(package(parser.parse_args().profile), indent=2))
