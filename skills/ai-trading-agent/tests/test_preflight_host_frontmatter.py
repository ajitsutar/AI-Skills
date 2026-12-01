import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import research_preflight as preflight


class HostPreflightTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.enterContext(patch.object(preflight, 'ROOT', self.root))
        # Isolate package verification from the host's optional libraries and files.
        self.enterContext(patch.object(preflight.importlib, 'import_module'))
        self.enterContext(patch.object(preflight.importlib.metadata, 'version', return_value='1'))
        capabilities = {key: ['scripts/probe.py'] for key in preflight.CAPABILITY_FILES}
        self.enterContext(patch.object(preflight, 'CAPABILITY_FILES', capabilities))

    def install(self, newline=b'\n'):
        self.header = newline.join([b'---', b'name: fixture', b'---', b''])
        self.body = newline.join([b'# Skill', b'Package version: 1.2.3', b'Body.  ', b''])
        self.complete = self.header + newline + self.body
        files = {'SKILL.md': self.complete, 'VERSION': b'1.2.3\n',
                 'scripts/probe.py': b'# shipped\n', 'subskills/sample/SKILL.md': self.complete}
        for name, data in files.items():
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        self.manifest = {'version': '1.2.3', 'skill_md_frontmatter': self.header.decode(),
                         'files': {name: hashlib.sha256(data).hexdigest() for name, data in files.items()}}
        self.write_manifest()

    def write_manifest(self):
        (self.root / 'PACKAGE-MANIFEST.json').write_text(json.dumps(self.manifest), encoding='utf-8')

    def assert_blocked(self, member):
        report = preflight.check()
        integrity = report['package_integrity']
        self.assertEqual(integrity['status'], 'INVALID')
        self.assertIn('HASH_MISMATCH:' + member, integrity['errors'])
        self.assertEqual('recovery' in integrity, member == 'SKILL.md')
        self.assertEqual(preflight.task_preflight(report, require_garch=True)['blocked'], ['garch'])
        return report

    def test_host_copies_preserve_the_entire_capability_report(self):
        for newline in (b'\n', b'\r\n'):
            self.install(newline)
            pristine = preflight.check()
            self.assertEqual(pristine['package_integrity']['status'], 'VERIFIED')
            self.assertEqual(pristine['research_handoff'], 'AVAILABLE')
            self.assertEqual(preflight.task_preflight(pristine, require_garch=True)['status'], 'READY')
            for separator in (b'', newline):
                with self.subTest(newline=newline, separator=separator):
                    installed = separator + self.body
                    path = self.root / 'SKILL.md'
                    path.write_bytes(installed)
                    self.assertEqual(preflight.check(), pristine)
                    self.assertEqual(path.read_bytes(), installed)

    def test_unrecoverable_member_changes_remain_attributed_and_block_garch(self):
        self.install()
        for name, data in [('SKILL.md', self.body.replace(b'Body.', b'body.')),
                           ('SKILL.md', self.body + b'\xff'),
                           ('SKILL.md', self.complete.replace(b'fixture', b'replaced')),
                           ('SKILL.md', b'\n\n' + self.body),
                           ('scripts/probe.py', b'# Shipped\n'),
                           ('subskills/sample/SKILL.md', self.body),
                           ('VERSION', b'1.2.4\n'), ('VERSION', b'\xff')]:
            with self.subTest(member=name, data=data):
                self.install()
                (self.root / 'SKILL.md').write_bytes(self.body)
                (self.root / name).write_bytes(data)
                report = self.assert_blocked(name)
                if name == 'VERSION' and data == b'\xff':
                    self.assertIsNone(report['skill_version'])

    def test_only_the_exact_manifest_header_can_restore_stripped_members(self):
        self.install()
        for header in (None, 42, '', '---\nname: other\n---\n',
                       self.header.decode() + '\n', '---\n\ud800\n---\n'):
            with self.subTest(header=header):
                if header is None:
                    self.manifest.pop('skill_md_frontmatter')
                else:
                    self.manifest['skill_md_frontmatter'] = header
                self.write_manifest()
                (self.root / 'SKILL.md').write_bytes(self.complete)
                self.assertEqual(preflight.package_integrity()['status'], 'VERIFIED')
                (self.root / 'SKILL.md').write_bytes(self.body)
                self.assert_blocked('SKILL.md')


if __name__ == '__main__':
    unittest.main()
