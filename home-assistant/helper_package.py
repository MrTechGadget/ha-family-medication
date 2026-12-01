# SPDX-License-Identifier: GPL-3.0-or-later
"""Generate a native HA package for one profile. Development only.
JSON is a YAML-compatible mapping. No initial values: HA restores helper state.
"""
import argparse
import json
import re

PERIODS = ('morning', 'afternoon', 'evening')


def package(profile):
    if not re.fullmatch(r'[a-z][a-z0-9_]{0,23}', profile):
        raise ValueError('Use a stable lowercase ID of 1–24 characters')
    prefix = f'med_{profile}'
    # Separate slots retain occurrence state, including an early acknowledgment.
    # Runtime must validate all restored fields before accepting commands.
    result = {'input_select': {}, 'input_text': {}, 'input_boolean': {}, 'input_datetime': {}}
    # UTC ISO timestamp, blank until a trusted initial checkpoint is established.
    result['input_text'][prefix+'_recovery_checkpoint'] = {'name': prefix+' recovery checkpoint', 'max': 64}
    for period in PERIODS:
        base = f'{prefix}_{period}'
        result['input_select'][base+'_status'] = {'name': base+' status', 'options': ['uninitialized','scheduled','due','snoozed','waiting_for_location','taken','missed','skipped']}
        for field in ('occurrence','destination','actor','source'):
            result['input_text'][base+'_'+field] = {'name': base+' '+field, 'max': 255}
        for field in ('due','resume','acknowledged'):
            result['input_datetime'][base+'_'+field] = {'name':base+' '+field,'has_date':True,'has_time':True}
        for field in ('escalation_issued','skip_notice_issued','resolution_notice_issued'):
            result['input_boolean'][base+'_'+field] = {'name':base+' '+field}
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('profile')
    args = parser.parse_args()
    print(json.dumps(package(args.profile), indent=2))
