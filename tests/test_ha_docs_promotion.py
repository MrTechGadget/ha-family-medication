# SPDX-License-Identifier: GPL-3.0-or-later
import ast
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from promote_ha_docs import EXPECTED, GROUPS, promote, reviewed_assets


class DocumentationScreenshotTests(unittest.TestCase):
    def fixture(self, root):
        source = root / 'artifact'
        source.mkdir()
        # Minimal signature bytes are test fixtures only, never published imagery.
        entries = []
        for name in sorted(EXPECTED):
            data = b'\x89PNG\r\n\x1a\n' + name.encode('ascii')
            (source / name).write_bytes(data)
            entries.append(dict(file=name, sha256=hashlib.sha256(data).hexdigest(),
                                caption='Synthetic test fixture', route='/config/fixture'))
        manifest = dict(schema_version=1, synthetic_only=True, review_required=True,
                        source_commit='a' * 40, core_version='2026.10.4',
                        workflow_run_id='123', workflow_run_attempt='1', screenshots=entries)
        (source / 'manifest.json').write_text(json.dumps(manifest))
        for filename, groups in GROUPS.items():
            path = root / filename
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text('\n'.join('<!-- ha-screenshots:' + group + ':start -->\n'
                                      '<!-- ha-screenshots:' + group + ':end -->'
                                      for group in groups))
        return source

    def test_reviewed_set_promoted_and_linked(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = self.fixture(root)
            self.assertEqual(reviewed_assets(root), ())
            with self.assertRaises(ValueError):
                promote(source, reviewed=False, root=root)
            promote(source, reviewed=True, root=root)
            self.assertEqual(len(reviewed_assets(root)), len(EXPECTED) + 1)
            for filename, groups in GROUPS.items():
                body = (root / filename).read_text()
                for names in groups.values():
                    for name in names:
                        self.assertIn('](screenshots/' + name + ')', body)
            # Re-promote without multiplying the image references.
            promote(source, reviewed=True, root=root)
            for filename, groups in GROUPS.items():
                for names in groups.values():
                    for name in names:
                        self.assertEqual((root / filename).read_text().count('](screenshots/' + name + ')'), 1)

    def test_modified_artifact_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = self.fixture(root)
            (source / sorted(EXPECTED)[0]).write_bytes(b'not a PNG')
            with self.assertRaises(ValueError):
                promote(source, reviewed=True, root=root)
            self.assertEqual(reviewed_assets(root), ())

    def test_duplicate_content_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = self.fixture(root)
            manifest_path = source / 'manifest.json'
            manifest = json.loads(manifest_path.read_text())
            first, second = manifest['screenshots'][:2]
            (source / second['file']).write_bytes((source / first['file']).read_bytes())
            second['sha256'] = first['sha256']
            manifest_path.write_text(json.dumps(manifest))
            with self.assertRaisesRegex(ValueError, 'Duplicate screenshot content'):
                promote(source, reviewed=True, root=root)
            self.assertEqual(reviewed_assets(root), ())

    def test_capture_and_promotion_names_match(self):
        script = Path(__file__).resolve().parents[1] / 'tools/capture_ha_docs.py'
        tree = ast.parse(script.read_text(encoding='utf-8'))
        capture_names = next(ast.literal_eval(node.value) for node in tree.body
                             if isinstance(node, ast.Assign)
                             and any(isinstance(target, ast.Name) and target.id == 'EXPECTED'
                                     for target in node.targets))
        self.assertEqual(set(capture_names), EXPECTED)
        self.assertIn('05a-notifications-escalation.png', EXPECTED)
        self.assertIn('05b-caregiver-security.png', EXPECTED)

    def test_missing_split_configuration_image_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = self.fixture(root)
            manifest_path = source / 'manifest.json'
            manifest = json.loads(manifest_path.read_text())
            manifest['screenshots'] = [row for row in manifest['screenshots']
                                       if row['file'] != '05b-caregiver-security.png']
            manifest_path.write_text(json.dumps(manifest))
            with self.assertRaisesRegex(ValueError, 'Incomplete or unexpected screenshot set'):
                promote(source, reviewed=True, root=root)
            self.assertEqual(reviewed_assets(root), ())


    def test_adaptive_framing(self):
        # Load the pure geometry helper without importing browser-only packages.
        script = Path(__file__).resolve().parents[1] / 'tools/capture_ha_docs.py'
        tree = ast.parse(script.read_text(encoding='utf-8'))
        names = {'MAX_FRAME_HEIGHT', 'FRAME_TOP', 'FRAME_BOTTOM'}
        nodes = [node for node in tree.body
                 if (isinstance(node, ast.Assign)
                     and any(isinstance(t, ast.Name) and t.id in names for t in node.targets))
                 or (isinstance(node, ast.FunctionDef) and node.name in ('frame_plan', 'fields_fit'))
                 or (isinstance(node, ast.Import) and any(n.name == 'math' for n in node.names))]
        namespace = {}
        exec(compile(ast.Module(body=nodes, type_ignores=[]), str(script), 'exec'), namespace)
        plan = namespace['frame_plan']
        # Reproduce the actual CI failure: last label ends below 1350px.
        boxes = [{'y': 350, 'height': 22}, {'y': 675, 'height': 22},
                 {'y': 1040, 'height': 22}, {'y': 1376.375, 'height': 22.390625}]
        height, anchor, fits = plan(boxes, 1350)
        self.assertFalse(fits)
        self.assertGreaterEqual(height, 1519)
        self.assertIn(anchor, (1, 2))
        self.assertTrue(plan(boxes, height)[2])
        self.assertEqual(plan(boxes, 1800)[0], 1800)
        # Negative top and oversized field groups remain bounded and fail closed.
        self.assertGreater(plan([{'y': -50, 'height': 22}], 1350)[0], 1350)
        self.assertEqual(plan([{'y': 100, 'height': 5000}], 1350)[0], 3000)
        self.assertFalse(plan([{'y': 100, 'height': 5000}], 3000)[2])
        with self.assertRaisesRegex(ValueError, 'missing screenshot fields'):
            plan([None], 1350)

        # Reproduce the acknowledgment screenshot at the scroll limit.
        # All content fits, despite a six-pixel shortfall in preferred padding.
        visible = namespace['fields_fit']
        viewport = {'width': 1440, 'height': 1434}
        ack = [{'x': 362, 'y': 1297.375, 'width': 478, 'height': 22.390625},
               {'x': 362, 'y': 1200.375, 'width': 478, 'height': 22.390625}]
        self.assertFalse(plan(ack, viewport['height'])[2])
        self.assertTrue(visible(ack, viewport))
        # The latest CI failure was a late layout shift after initial framing.
        # Require a fresh measured plan, rather than reusing the old clip.
        shifted = [{'x': 362, 'y': 1351.375, 'width': 478, 'height': 22.390625},
                   {'x': 362, 'y': 1254.375, 'width': 478, 'height': 22.390625}]
        small_viewport = {'width': 1440, 'height': 1350}
        self.assertFalse(visible(shifted, small_viewport))
        new_height, _, fits = plan(shifted, small_viewport['height'])
        self.assertFalse(fits)
        self.assertGreaterEqual(new_height, 1494)
        self.assertTrue(visible(shifted, dict(small_viewport, height=new_height)))
        # Actual clipping in any direction remains a hard failure.
        for changes in ({'y': -1}, {'y': 1420}, {'x': -1}, {'x': 1000},
                        {'height': 0}, {'width': 0}):
            self.assertFalse(visible([dict(ack[0], **changes), ack[1]], viewport))
        self.assertFalse(visible([None], viewport))
        self.assertFalse(visible([], viewport))
