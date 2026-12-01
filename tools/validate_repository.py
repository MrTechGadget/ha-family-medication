# SPDX-License-Identifier: GPL-3.0-or-later
"""Static validation; not a replacement for Home Assistant configuration checks."""
from pathlib import Path
import re
import subprocess
import yaml

ROOT = Path(__file__).resolve().parents[1]


class Loader(yaml.SafeLoader):
    pass


def unique_mapping(loader, node):
    result = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node)
        if key in result:
            raise ValueError(f'duplicate YAML key {key!r} at {key_node.start_mark}')
        result[key] = loader.construct_object(value_node)
    return result


Loader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, unique_mapping)
Loader.add_constructor('!input', lambda loader, node: ('blueprint_input', loader.construct_scalar(node)))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def inputs(mapping):
    found = {}
    for key, value in mapping.items():
        if 'input' in value:
            section = inputs(value['input'])
            if value.get('collapsed'):
                require(all('default' in v for v in section.values()), f'{key}: collapsed inputs need defaults')
            require(not (found.keys() & section.keys()), f'{key}: duplicate input IDs')
            found.update(section)
        else:
            require(key not in found, f'duplicate input {key}')
            require('selector' in value, f'{key}: selector missing')
            found[key] = value
    return found


def references(value):
    if isinstance(value, tuple) and len(value) == 2 and value[0] == 'blueprint_input':
        yield value[1]
    elif isinstance(value, dict):
        for child in value.values():
            yield from references(child)
    elif isinstance(value, list):
        for child in value:
            yield from references(child)



def validate_docs(paths):
    """Check simple inline relative Markdown links and decision coverage."""
    from urllib.parse import unquote, urlsplit
    for path in paths:
        if path.suffix != '.md':
            continue
        body = path.read_text(encoding='utf-8')
        body = re.sub(r'(?ms)^ {0,3}(\x60{3,}|~{3,}).*?^ {0,3}\1[ \t]*
    tracked = subprocess.check_output(['git', 'ls-files', '-z'], cwd=ROOT).decode().split('\0')
    paths = [ROOT / p for p in tracked if p]
    for path in paths:
        rel = path.relative_to(ROOT)
        require(not any(part in ('.storage', '.esphome', 'medication_history') for part in rel.parts),
                f'private runtime data tracked: {rel}')
        require(not (path.name == 'secrets.yaml' or path.name == '.env' or
                     path.name.startswith('.env.') or path.name.endswith(('.jsonl', '.local.yaml', '.local.yml'))),
                f'private configuration tracked: {rel}')
        if path.suffix in ('.py', '.yaml', '.yml') and rel.parts[0] in ('home-assistant', 'tests', 'tools', '.github', 'esphome'):
            require('SPDX-License-Identifier: GPL-3.0-or-later' in '\n'.join(path.read_text(encoding='utf-8').splitlines()[:4]),
                    f'missing SPDX header: {rel}')
        if path.suffix in ('.yaml', '.yml'):
            with path.open(encoding='utf-8') as f:
                data = yaml.load(f, Loader=Loader)
            if 'blueprints' in rel.parts:
                bp = data['blueprint']
                require(bp['domain'] == 'automation', f'{rel}: wrong domain')
                require(re.fullmatch(r'\d{4}\.\d+\.\d+', bp['homeassistant']['min_version']), f'{rel}: minimum version')
                ids = inputs(bp['input'])
                require(set(references(data)) <= ids.keys(), f'{rel}: undeclared !input reference')
                require(all(k in ids for k in ('profile_id', 'morning_enabled', 'afternoon_enabled', 'evening_enabled')),
                        f'{rel}: missing profile or period input')
    for name in ('GPL-3.0-or-later', 'CERN-OHL-S-2.0', 'CC-BY-SA-4.0'):
        require((ROOT / 'LICENSES' / (name + '.txt')).stat().st_size > 1000, f'missing license text: {name}')
    for directory in sorted({p.parent for p in paths}):
        require((directory / 'README.md').is_file(), f'missing directory README: {directory.relative_to(ROOT)}')
        readme = (directory / 'README.md').read_text(encoding='utf-8')
        require(any(x in readme for x in ('GPL-3.0-or-later', 'CERN-OHL-S-2.0', 'CC-BY-SA-4.0')),
                f'missing README license: {directory.relative_to(ROOT)}')
    validate_docs(paths)
    print('Static repository validation passed')


if __name__ == '__main__':
    validate()
, '', body)
        for match in re.finditer(r'\]\(([^()\s]+)\)', body):
            target = urlsplit(match.group(1))
            if target.scheme or target.netloc or not target.path:
                continue
            resolved = (path.parent / unquote(target.path)).resolve()
            require(resolved.is_relative_to(ROOT), f'{path.relative_to(ROOT)}: link escapes repository')
            require(resolved.exists(), f'{path.relative_to(ROOT)}: broken link {target.path}')
    decisions = (ROOT / 'docs/decisions.md').read_text(encoding='utf-8')
    matrix = (ROOT / 'tests/traceability.md').read_text(encoding='utf-8')
    ids = set(re.findall(r'\bD\d{2}\b', decisions))
    rows = re.findall(r'(?m)^\|\s*(D\d{2})\s*\|', matrix)
    require(set(rows) == ids and len(rows) == len(set(rows)), 'Decision traceability missing, extra or duplicate rows')
    print('Documentation link and decision coverage checks passed')


def validate():
    tracked = subprocess.check_output(['git', 'ls-files', '-z'], cwd=ROOT).decode().split('\0')
    paths = [ROOT / p for p in tracked if p]
    for path in paths:
        rel = path.relative_to(ROOT)
        require(not any(part in ('.storage', '.esphome', 'medication_history') for part in rel.parts),
                f'private runtime data tracked: {rel}')
        require(not (path.name == 'secrets.yaml' or path.name == '.env' or
                     path.name.startswith('.env.') or path.name.endswith(('.jsonl', '.local.yaml', '.local.yml'))),
                f'private configuration tracked: {rel}')
        if path.suffix in ('.py', '.yaml', '.yml') and rel.parts[0] in ('home-assistant', 'tests', 'tools', '.github', 'esphome'):
            require('SPDX-License-Identifier: GPL-3.0-or-later' in '\n'.join(path.read_text(encoding='utf-8').splitlines()[:4]),
                    f'missing SPDX header: {rel}')
        if path.suffix in ('.yaml', '.yml'):
            with path.open(encoding='utf-8') as f:
                data = yaml.load(f, Loader=Loader)
            if 'blueprints' in rel.parts:
                bp = data['blueprint']
                require(bp['domain'] == 'automation', f'{rel}: wrong domain')
                require(re.fullmatch(r'\d{4}\.\d+\.\d+', bp['homeassistant']['min_version']), f'{rel}: minimum version')
                ids = inputs(bp['input'])
                require(set(references(data)) <= ids.keys(), f'{rel}: undeclared !input reference')
                require(all(k in ids for k in ('profile_id', 'morning_enabled', 'afternoon_enabled', 'evening_enabled')),
                        f'{rel}: missing profile or period input')
    for name in ('GPL-3.0-or-later', 'CERN-OHL-S-2.0', 'CC-BY-SA-4.0'):
        require((ROOT / 'LICENSES' / (name + '.txt')).stat().st_size > 1000, f'missing license text: {name}')
    for directory in sorted({p.parent for p in paths}):
        require((directory / 'README.md').is_file(), f'missing directory README: {directory.relative_to(ROOT)}')
        readme = (directory / 'README.md').read_text(encoding='utf-8')
        require(any(x in readme for x in ('GPL-3.0-or-later', 'CERN-OHL-S-2.0', 'CC-BY-SA-4.0')),
                f'missing README license: {directory.relative_to(ROOT)}')
    print('Static repository validation passed')


if __name__ == '__main__':
    validate()
