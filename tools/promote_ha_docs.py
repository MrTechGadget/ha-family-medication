# SPDX-License-Identifier: GPL-3.0-or-later
"""Promote manually reviewed live Core screenshots; never fetch or publish CI diagnostics."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil

ROOT = Path(__file__).resolve().parents[1]
GROUPS = {
    'docs/installation.md': {
        'blueprint': ('01-blueprints.png', '02-automation-list.png'),
        'configuration': ('03-profile-configuration.png', '04-morning-schedule.png',
                          '05a-notifications-escalation.png', '05b-caregiver-security.png',
                          '06-acknowledgment-settings.png'),
    },
    'docs/user-guide.md': {
        'family-status': ('07-family-status-due.png', '11-family-status-mobile.png'),
        'dashboard-actions': ('08-family-status-acknowledged.png', '10-other-dates.png'),
        'history': ('09-history.png',),
    },
}
EXPECTED = {name for groups in GROUPS.values() for names in groups.values() for name in names}


def validated(directory, *, approved=False):
    directory = Path(directory)
    manifest_path = directory / 'manifest.json'
    if directory.is_symlink() or manifest_path.is_symlink():
        raise ValueError('Refusing symlinked screenshot directory or manifest')
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    if (manifest.get('schema_version') != 1 or manifest.get('synthetic_only') is not True
            or manifest.get('review_required') is not (not approved)
            or not re.fullmatch(r'[0-9a-f]{40}', manifest.get('source_commit', ''))
            or not re.fullmatch(r'\d{4}\.\d+\.\d+', manifest.get('core_version', ''))
            or not re.fullmatch(r'\d+', str(manifest.get('workflow_run_id', '')))
            or not re.fullmatch(r'\d+', str(manifest.get('workflow_run_attempt', '')))):
        raise ValueError('Invalid screenshot provenance or review state')
    rows = manifest['screenshots']
    entries = {row['file']: row for row in rows}
    if set(entries) != EXPECTED or len(rows) != len(EXPECTED):
        raise ValueError('Incomplete or unexpected screenshot set')
    if len({row.get('sha256') for row in rows}) != len(rows):
        raise ValueError('Duplicate screenshot content; capture a distinct image for every required view')
    for name, row in entries.items():
        file = directory / name
        if file.is_symlink() or not file.is_file():
            raise ValueError('Missing or symlinked screenshot: ' + name)
        data = file.read_bytes()
        if (not data.startswith(b'\x89PNG\r\n\x1a\n') or len(data) > 20 * 1024 * 1024
                or hashlib.sha256(data).hexdigest() != row.get('sha256')):
            raise ValueError('Screenshot integrity check failed: ' + name)
        caption = row.get('caption', '')
        if not isinstance(caption, str) or not re.fullmatch(r'[A-Za-z0-9 ,().-]{1,200}', caption):
            raise ValueError('Invalid screenshot caption')
        if not isinstance(row.get('route'), str) or not row['route'].startswith(('/config/', '/medication-test/')):
            raise ValueError('Unexpected screenshot route')
    return manifest, entries


def reviewed_assets(root=ROOT):
    folder = Path(root) / 'docs/screenshots'
    if not (folder / 'manifest.json').exists():
        if any(folder.glob('*.png')):
            raise ValueError('Screenshots present without reviewed manifest')
        return ()
    _, entries = validated(folder, approved=True)
    return tuple('docs/screenshots/' + name for name in sorted(entries)) + ('docs/screenshots/manifest.json',)


def replace_group(body, group, names, entries):
    start = '<!-- ha-screenshots:' + group + ':start -->'
    end = '<!-- ha-screenshots:' + group + ':end -->'
    if body.count(start) != 1 or body.count(end) != 1 or body.index(start) > body.index(end):
        raise ValueError('Missing or ambiguous screenshot markers: ' + group)
    images = '\n\n'.join('![' + entries[name]['caption'] + '](screenshots/' + name + ')'
                          for name in names)
    return body[:body.index(start) + len(start)] + '\n\n' + images + '\n\n' + body[body.index(end):]


def promote(source, *, reviewed, root=ROOT):
    if reviewed is not True:
        raise ValueError('Visually review every screenshot before promotion')
    root = Path(root)
    source = Path(source).resolve()
    target = root / 'docs/screenshots'
    if target.is_symlink() or source == target.resolve():
        raise ValueError('Use a separate extracted artifact directory')
    manifest, entries = validated(source)
    edits = {}
    for filename, groups in GROUPS.items():
        path = root / filename
        if path.is_symlink():
            raise ValueError('Refusing symlinked guide')
        body = path.read_text(encoding='utf-8')
        for group, names in groups.items():
            body = replace_group(body, group, names, entries)
        edits[path] = body
    for name in EXPECTED | {'manifest.json'}:
        if (target / name).is_symlink():
            raise ValueError('Refusing symlinked destination')
    target.mkdir(parents=True, exist_ok=True)
    for name in sorted(EXPECTED):
        shutil.copyfile(source / name, target / name)
    manifest['review_required'] = False
    (target / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
    for path, body in edits.items():
        path.write_text(body, encoding='utf-8')
    reviewed_assets(root)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('--reviewed', action='store_true', required=True)
    args = parser.parse_args()
    promote(args.source, reviewed=args.reviewed)
