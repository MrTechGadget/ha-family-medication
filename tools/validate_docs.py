# SPDX-License-Identifier: GPL-3.0-or-later
"""Limited Markdown link and decision traceability checks, standard library only."""
import re
from urllib.parse import unquote, urlsplit


def prose_lines(body):
    fence = None
    for line in body.splitlines():
        stripped = line.lstrip(' ')
        if len(line) - len(stripped) <= 3:
            marker = re.match(r'(\x60{3,}|~{3,})(.*)', stripped)
            if marker:
                run, tail = marker.groups()
                if fence is None:
                    fence = run
                    continue
                if run[0] == fence[0] and len(run) >= len(fence) and not tail.strip():
                    fence = None
                    continue
        if fence is None:
            yield line


def validate_docs(root, paths):
    root = root.resolve()
    errors = []
    for path in paths:
        if path.suffix != '.md':
            continue
        for line in prose_lines(path.read_text(encoding='utf-8')):
            for match in re.finditer(r'\]\(([^()\s]+)\)', line):
                target = urlsplit(match.group(1))
                if target.scheme or target.netloc or not target.path:
                    continue
                resolved = (path.parent / unquote(target.path)).resolve()
                if not resolved.is_relative_to(root):
                    errors.append(f'{path.relative_to(root)}: link escapes repository: {target.path}')
                elif not resolved.exists():
                    errors.append(f'{path.relative_to(root)}: broken link {target.path}')
    decisions = (root / 'docs/decisions.md').read_text(encoding='utf-8')
    matrix = (root / 'tests/traceability.md').read_text(encoding='utf-8')
    ids = set(re.findall(r'\bD\d{2}\b', decisions))
    rows = re.findall(r'(?m)^\|\s*(D\d{2})\s*\|', matrix)
    if set(rows) != ids or len(rows) != len(set(rows)):
        errors.append('Decision traceability missing, extra or duplicate rows')
    if errors:
        raise ValueError('\n'.join(errors))
    print('Documentation link and decision coverage checks passed')
