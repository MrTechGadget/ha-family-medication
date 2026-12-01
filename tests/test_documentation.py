# SPDX-License-Identifier: GPL-3.0-or-later
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from validate_docs import validate_docs


class DocumentationTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        (self.root / 'docs').mkdir()
        (self.root / 'tests').mkdir()
        (self.root / 'docs/decisions.md').write_text('D01 D02', encoding='utf-8')
        self.matrix = self.root / 'tests/traceability.md'
        self.matrix.write_text('| D01 | row |\n| D02 | row |\n', encoding='utf-8')
        self.page = self.root / 'README.md'

    def check(self, body):
        self.page.write_text(body, encoding='utf-8')
        validate_docs(self.root, [self.page])

    def test_valid_links_and_fences(self):
        fence = chr(96) * 3
        self.check('[decisions](docs/decisions.md#section)\n[web](https://example.com)\n'
                   + fence + 'md\n[example](missing.md)\n' + fence + '\n'
                   + '~~~~\n[example](missing.md)\n~~~\n[example](missing.md)\n~~~~\n')

    def test_broken_link_after_fence(self):
        with self.assertRaisesRegex(ValueError, 'broken link'):
            self.check('~~~\n[example](ignored.md)\n~~~\n[bad](missing.md)')

    def test_escape_repository(self):
        with self.assertRaisesRegex(ValueError, 'escapes repository'):
            self.check('[bad](../outside.md)')

    def test_duplicate_decision(self):
        self.matrix.write_text('| D01 | row |\n| D01 | row |\n| D02 | row |\n', encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'traceability'):
            self.check('')

    def test_missing_decision(self):
        self.matrix.write_text('| D01 | row |\n', encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'traceability'):
            self.check('')
