# SPDX-License-Identifier: GPL-3.0-or-later
"""Build a versioned source-only synthetic test candidate from an exact Git commit."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
REQUIRED = {
    'README.md', 'CHANGELOG.md', 'LICENSING.md', 'SECURITY.md',
    'LICENSES/GPL-3.0-or-later.txt', 'LICENSES/CC-BY-SA-4.0.txt',
    'LICENSES/CERN-OHL-S-2.0.txt', 'docs/installation.md',
    'docs/release-checklist.md', 'docs/backup-recovery.md',
    'tests/haos-validation.md', 'home-assistant/build_preview_bundle.py',
    'home-assistant/security_audit.py',
}


def validate_paths(names):
    paths = set(names)
    if not REQUIRED <= paths or len(paths) != len(names):
        raise ValueError('Missing required source or duplicate archive entries')
    for name in paths:
        path = PurePosixPath(name)
        if (path.is_absolute() or '..' in path.parts or '\\' in name
                or any(part in ('.git', '.storage', '.esphome', 'medication_history', '.docs-build',
                                '__pycache__') for part in path.parts)
                or path.name in ('secrets.yaml', '.env')
                or path.name.startswith('.env.')
                or path.name.endswith(('.jsonl', '.local.json', '.local.yaml', '.local.yml', '.pyc'))):
            raise ValueError('Unexpected private or generated path: ' + name)


def build(output, version, revision, *, root=ROOT):
    if not re.fullmatch(r'v\d+\.\d+\.\d+-rc\.\d+', version):
        raise ValueError('Use a release-candidate version such as v0.1.0-rc.1')
    if not re.fullmatch(r'[0-9a-f]{40}', revision):
        raise ValueError('Supply an exact full Git commit SHA')
    output = Path(output)
    if output.exists() or output.is_symlink():
        raise FileExistsError('Choose a new output directory')
    def git(*args):
        return subprocess.check_output(['git', *args], cwd=root)
    if git('rev-parse', revision + '^{commit}').decode().strip() != revision:
        raise ValueError('Not an exact Git commit')
    entries = git('ls-tree', '-r', '-z', revision).decode().rstrip('\0').split('\0')
    names = []
    for entry in entries:
        meta, name = entry.split('\t', 1)
        mode, kind, _ = meta.split()
        if kind != 'blob' or mode not in ('100644', '100755'):
            raise ValueError('Non-regular tracked file: ' + name)
        names.append(name)
    validate_paths(names)
    stem = 'ha-family-medication-' + version + '-synthetic-source'
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.fm-rc-', dir=output.parent) as temp:
        stage = Path(temp)
        archive = stage / (stem + '.zip')
        # git archive reads the immutable tree, never untracked local configuration.
        archive.write_bytes(git('archive', '--format=zip', '--prefix=' + stem + '/', revision))
        with zipfile.ZipFile(archive) as zipped:
            actual = [info.filename[len(stem)+1:] for info in zipped.infolist()
                      if not info.is_dir() and info.filename.startswith(stem + '/')]
            if set(actual) != set(names) or len(actual) != len(names) or zipped.testzip() is not None:
                raise ValueError('Archive verification failed')
        digest = hashlib.sha256(archive.read_bytes()).hexdigest()
        manifest = stage / 'release-manifest.json'
        manifest.write_text(json.dumps(dict(version=version, source_commit=revision,
            synthetic_only=True, production_validated=False, archive=archive.name,
            sha256=digest), indent=2) + '\n', encoding='utf-8')
        checksums = stage / 'SHA256SUMS'
        checksums.write_text(''.join(hashlib.sha256(p.read_bytes()).hexdigest() + '  ' + p.name + '\n'
                                     for p in (archive, manifest)), encoding='utf-8')
        output.mkdir()
        try:
            for p in (archive, manifest, checksums):
                p.rename(output / p.name)
        except Exception:
            for p in (archive, manifest, checksums):
                (output / p.name).unlink(missing_ok=True)
            output.rmdir()
            raise
    return output


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output')
    parser.add_argument('--version', required=True)
    parser.add_argument('--commit', required=True)
    args = parser.parse_args()
    print(build(args.output, args.version, args.commit))
