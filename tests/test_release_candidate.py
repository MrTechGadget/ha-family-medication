# SPDX-License-Identifier: GPL-3.0-or-later
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from build_release_candidate import REQUIRED, build, validate_paths


class ReleaseCandidateTests(unittest.TestCase):
    def test_private_and_duplicate_paths_rejected(self):
        names = sorted(REQUIRED)
        validate_paths(names)
        for bad in ('secrets.yaml', '.storage/user', 'p1.local.json',
                    'medication_history/history.jsonl', '../escape', '/absolute',
                    '.docs-build/site/index.html', 'p1.pyc'):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                validate_paths(names + [bad])
        with self.assertRaises(ValueError):
            validate_paths(names + [names[0]])

    def test_archive_from_commit_not_worktree(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / 'repo'
            root.mkdir()
            def git(*args):
                return subprocess.check_output(['git', *args], cwd=root, stderr=subprocess.STDOUT)
            git('init', '-q')
            git('config', 'user.name', 'Synthetic Fixture')
            git('config', 'user.email', 'fixture@example.invalid')
            for name in REQUIRED:
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text('committed fixture')
            git('add', '.')
            git('commit', '-qm', 'fixture')
            rev = git('rev-parse', 'HEAD').decode().strip()
            (root / 'README.md').write_text('uncommitted edit')
            (root / 'secrets.yaml').write_text('fictional local file')
            output = Path(temp) / 'release'
            build(output, 'v0.1.0-rc.1', rev, root=root)
            manifest = json.loads((output / 'release-manifest.json').read_text())
            self.assertEqual(manifest['source_commit'], rev)
            self.assertIs(manifest['synthetic_only'], True)
            self.assertIs(manifest['production_validated'], False)
            archive = output / manifest['archive']
            self.assertEqual(hashlib.sha256(archive.read_bytes()).hexdigest(), manifest['sha256'])
            for line in (output / 'SHA256SUMS').read_text().splitlines():
                digest, name = line.split('  ')
                self.assertEqual(hashlib.sha256((output / name).read_bytes()).hexdigest(), digest)
            with zipfile.ZipFile(archive) as zipped:
                self.assertFalse(any(n.endswith('secrets.yaml') for n in zipped.namelist()))
                readme = next(n for n in zipped.namelist() if n.endswith('/README.md') and n.count('/') == 1)
                self.assertEqual(zipped.read(readme), b'committed fixture')
            with self.assertRaises(FileExistsError):
                build(output, 'v0.1.0-rc.1', rev, root=root)
            with self.assertRaises(ValueError):
                build(Path(temp) / 'invalid', 'v0.1.0', rev, root=root)
            with self.assertRaises(ValueError):
                build(Path(temp) / 'invalid', 'v0.1.0-rc.1', 'HEAD', root=root)
