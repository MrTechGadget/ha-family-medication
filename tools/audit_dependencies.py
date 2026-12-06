# SPDX-License-Identifier: GPL-3.0-or-later
"""Resolve each tooling environment and audit its registry dependencies."""
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
GROUPS = (
    ('requirements-ci.txt', 'requirements-docs.txt'),
    ('requirements-live-ha.txt',),
)


def run(*args):
    subprocess.run([sys.executable, '-m', *args], cwd=ROOT, check=True)


def audit():
    failed = False
    with tempfile.TemporaryDirectory(prefix='dependency-audit-') as tmp:
        for index, group in enumerate(GROUPS):
            report = Path(tmp) / f'{index}.json'
            requirements = Path(tmp) / f'{index}.txt'
            args = [arg for name in group for arg in ('-r', str(ROOT / 'tools' / name))]
            print('Resolving:', ', '.join(group), flush=True)
            run('pip', 'install', '--dry-run', '--ignore-installed', '--report', str(report), *args)
            packages = json.loads(report.read_text())['install']
            pins = []
            for package in packages:
                meta = package['metadata']
                name, version = meta['name'], meta['version']
                normalized = re.sub(r'[-_.]+', '-', name).lower()
                if package.get('is_direct'):
                    vcs = package.get('download_info', {}).get('vcs_info', {})
                    # The pinned upstream Git checkout is not a registry artifact.
                    # Audit all its resolved transitive dependencies; require
                    # explicit review of this one immutable source revision.
                    if (group == GROUPS[1] and normalized == 'ha-testcontainer'
                            and vcs.get('vcs') == 'git'
                            and vcs.get('commit_id') == '0a95cccb9d98744e9734d47ea0ea3b0e3a681e7d'):
                        print('Coverage exception: pinned ha-testcontainer source itself; review upstream commit.', flush=True)
                        continue
                    raise ValueError('Unexpected direct dependency: ' + name)
                if not re.fullmatch(r'[A-Za-z0-9_.-]+', name) or not re.fullmatch(r'[A-Za-z0-9_.+!-]+', version):
                    raise ValueError('Invalid package metadata')
                pins.append(f'{name}=={version}')
            if not pins:
                raise ValueError('Empty resolved dependency graph')
            requirements.write_text('\n'.join(sorted(set(pins))) + '\n', encoding='utf-8')
            result = subprocess.run([sys.executable, '-m', 'pip_audit', '--strict',
                                     '--no-deps', '--disable-pip', '-r', str(requirements)],
                                    cwd=ROOT)
            failed |= result.returncode != 0
    return int(failed)


if __name__ == '__main__':
    sys.exit(audit())
