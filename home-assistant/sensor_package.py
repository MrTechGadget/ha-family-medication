# SPDX-License-Identifier: GPL-3.0-or-later
"""Generate native trigger-based template sensor preview packages (no helpers)."""
import argparse
import json
from sensor_projection import profile_id


def package(profile):
    profile_id(profile)
    # Always invalidate restored state at startup and when the coordinator
    # explicitly signals failure. The runtime must send periodic fresh views.
    event = 'family_medication_profile_view'
    return {'template': [{
        'triggers': [
            {'trigger': 'homeassistant', 'event': 'start', 'id': 'invalidate'},
            {'trigger': 'event', 'event_type': event, 'event_data': {'profile': profile}, 'id': 'view'},
            {'trigger': 'event', 'event_type': 'family_medication_profile_invalidated',
             'event_data': {'profile': profile}, 'id': 'invalidate'},
        ],
        'sensor': [{
            'name': 'Medication ' + profile,
            'unique_id': 'family_medication_' + profile + '_v1',
            'state': "{{ trigger.event.data.state if trigger.id == 'view' and trigger.event.data.healthy | default(false) else 'unavailable' }}",
            'attributes': {
                'schema_version': '1',
                'healthy': "{{ trigger.id == 'view' and trigger.event.data.healthy | default(false) }}",
                'revision': "{{ trigger.event.data.revision if trigger.id == 'view' else none }}",
                'morning': "{{ trigger.event.data.periods.morning if trigger.id == 'view' else {} }}",
                'afternoon': "{{ trigger.event.data.periods.afternoon if trigger.id == 'view' else {} }}",
                'evening': "{{ trigger.event.data.periods.evening if trigger.id == 'view' else {} }}",
            },
        }],
    }]}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('profile')
    print(json.dumps(package(parser.parse_args().profile), indent=2))
