# SPDX-License-Identifier: GPL-3.0-or-later
"""Stage only reviewed public Markdown/license files and render diagrams before strict build."""
import argparse
import json
from pathlib import Path
import re
import shutil
import subprocess
from urllib.parse import quote, unquote, urlsplit
from validate_docs import prose_lines
from promote_ha_docs import reviewed_assets

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / '.docs-build'
SOURCE = BUILD / 'source'
REPO = 'https://github.com/MrTechGadget/ha-family-medication'
BLUEPRINT_PATH = 'home-assistant/blueprints/automation/ha_family_medication/medication_reminder.yaml'
MY_IMPORT = 'https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url='


def blueprint_import_url(revision):
    return MY_IMPORT + quote(REPO + '/blob/' + revision + '/' + BLUEPRINT_PATH, safe='')
PAGES = (
    'README.md', 'CHANGELOG.md', 'LICENSING.md', 'SECURITY.md',
    'docs/README.md', 'docs/installation.md', 'docs/user-guide.md', 'docs/troubleshooting.md',
    'docs/backup-recovery.md', 'docs/privacy.md', 'docs/custom-integration-migration.md',
    'custom_components/ha_family_medication/README.md', 'integration_tests/README.md',
    'docs/requirements.md', 'docs/decisions.md',
    'docs/architecture.md', 'docs/state-machine.md', 'docs/interfaces.md', 'docs/history.md',
    'docs/profile-store.md', 'docs/transition-protocol.md', 'docs/sensor-projection.md',
    'docs/threat-model.md', 'docs/simplification-review.md', 'docs/roadmap.md',
    'docs/release-checklist.md', 'docs/site-publishing.md', 'home-assistant/README.md',
    'tests/acceptance.md', 'tests/traceability.md', 'tests/haos-validation.md',
    'hardware/README.md', 'esphome/README.md', 'LICENSES/README.md',
)
LICENSES = tuple('LICENSES/' + name + '.txt' for name in
                 ('GPL-3.0-or-later', 'CERN-OHL-S-2.0', 'CC-BY-SA-4.0'))
LINK = re.compile(r'\]\(([^()\s]+)\)')
DIAGRAM = re.compile(r'(?m)^\x60{3}mermaid\s*\n([\s\S]*?)^\x60{3}\s*$')


def stage(*, chrome):
    tracked = set(subprocess.check_output(['git', 'ls-files', '-z'], cwd=ROOT).decode().split('\0'))
    rev = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    if not re.fullmatch(r'[0-9a-f]{40}', rev) or BLUEPRINT_PATH not in tracked:
        raise ValueError('Cannot bind blueprint import badge to source revision')
    screenshots = reviewed_assets(ROOT)
    allowed = set(PAGES + LICENSES + screenshots)
    if not allowed <= tracked:
        raise ValueError('Documentation allowlist contains untracked files')
    if BUILD.is_symlink() or SOURCE.is_symlink():
        raise ValueError('Refusing symlinked build directory')
    if SOURCE.exists():
        shutil.rmtree(SOURCE)
    SOURCE.mkdir(parents=True)
    diagrams = BUILD / 'diagrams'
    diagrams.mkdir(exist_ok=True)
    config = BUILD / 'puppeteer.json'
    config.write_text(json.dumps({'executablePath': chrome, 'args': ['--no-sandbox']}))
    for name in LICENSES + screenshots:
        target = SOURCE / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, target)
    count = 0
    for name in PAGES:
        original = ROOT / name
        if original.is_symlink():
            raise ValueError('Refusing symlinked documentation')
        body = original.read_text(encoding='utf-8')
        def rewrite(match):
            link = urlsplit(match[1])
            if link.scheme or link.netloc or not link.path:
                return match[0]
            destination = (original.parent / unquote(link.path)).resolve()
            if not destination.is_relative_to(ROOT) or not destination.exists():
                raise ValueError('Invalid link in ' + name + ': ' + match[1])
            rel = destination.relative_to(ROOT).as_posix()
            if rel in allowed:
                return match[0]
            if destination.is_dir() and rel + '/README.md' in allowed:
                return '](' + match[1].rstrip('/') + '/README.md)'
            if not destination.is_dir() and rel not in tracked:
                raise ValueError('Link to untracked file in ' + name)
            kind = 'tree' if destination.is_dir() else 'blob'
            return '](' + REPO + '/' + kind + '/' + rev + '/' + quote(rel) + (
                '#' + link.fragment if link.fragment else '') + ')'
        # Rewrite only prose, not code examples.
        prose = set(prose_lines(body))
        body = '\n'.join(LINK.sub(rewrite, line) if line in prose else line
                         for line in body.splitlines()) + '\n'
        # The repository badge deliberately targets main; the website must
        # import exactly the same version as the documentation source.
        if name in ('README.md', 'docs/installation.md'):
            development = blueprint_import_url('main')
            if body.count(development) != 1:
                raise ValueError('Missing or ambiguous blueprint import badge in ' + name)
            body = body.replace(development, blueprint_import_url(rev))
            body = body.replace('The repository badge points to development `main`; the published documentation badge is pinned to its source revision.',
                                'This website badge is pinned to the displayed source revision.')
            body = body.replace('The GitHub Markdown button points to development main and is for synthetic development only. ', '')
        def render(match):
            nonlocal count
            count += 1
            stem = 'diagram-' + str(count)
            src = diagrams / (stem + '.mmd')
            src.write_text(match[1], encoding='utf-8')
            target = SOURCE / Path(name).parent / (stem + '.svg')
            target.parent.mkdir(parents=True, exist_ok=True)
            subprocess.run(['mmdc', '-i', str(src), '-o', str(target), '-p', str(config)],
                           check=True, timeout=90)
            return '\n![' + stem + '](' + target.name + ')\n'
        body = DIAGRAM.sub(render, body)
        if name == 'README.md':
            body = body.replace('# HA Family Medication\n', '# HA Family Medication\n\n'
                '**Development preview — synthetic data only.** Source revision: `' + rev + '`.\n', 1)
        target = SOURCE / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(body, encoding='utf-8')
    print(f'Staged {len(PAGES)} public pages and rendered {count} Mermaid diagrams')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--chrome', default='/usr/bin/google-chrome')
    args = parser.parse_args()
    stage(chrome=args.chrome)
    subprocess.run(['mkdocs', 'build', '--strict', '-f', str(ROOT / 'mkdocs.yml')],
                   cwd=ROOT, check=True, timeout=120)
