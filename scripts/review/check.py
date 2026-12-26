"""Small offline consistency checks for maintainers. This does not verify signatures."""
import re
import subprocess
import tomllib
import unittest
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
VERSION = tomllib.loads((ROOT / "pyproject.toml").read_text("utf8"))["project"]["version"]
WINDOWS_VERSION = VERSION + ".0"
NS = "{http://signpath.io/artifact-configuration/v1}"


class Review(unittest.TestCase):
    def test_exact_signing_scope(self):
        for config, expected in {
            'parts': ['Wallfice.exe', 'Odinstaluj.exe'],
            'installer': [f'Wallfice-{VERSION}-Windows-x64.exe', f'Wallfice-{VERSION}-Offline-x64.exe']
        }.items():
            root = ET.parse(ROOT / 'docs/signpath' / (config + '.xml')).getroot()
            self.assertEqual(root.tag, NS + 'artifact-configuration')
            self.assertEqual([x.tag for x in root], [NS + 'zip-file'])
            self.assertEqual(len(root[0]), len(expected))
            for node, name in zip(root[0], expected):
                self.assertEqual(node.tag, NS + 'pe-file')
                self.assertEqual(node.attrib, {'path': name, 'product-name': 'Wallfice',
                    'file-version': WINDOWS_VERSION, 'product-version': WINDOWS_VERSION})
                self.assertEqual([x.tag for x in node], [NS + 'authenticode-sign'])
                self.assertFalse(node[0].attrib)
                self.assertEqual(len(node[0]), 0)

    def test_version_resources(self):
        launcher = (ROOT / 'scripts/windows/launcher.rc').read_text('utf8')
        installer = (ROOT / 'scripts/windows/Wallfice.nsi').read_text('utf8')
        for field in ('ProductVersion', 'FileVersion'):
            self.assertIn(f'VALUE "{field}", "{WINDOWS_VERSION}"', launcher)
            self.assertIn('VIAddVersionKey "' + field + '" "${VERSION}.0"', installer)
        self.assertIn('VALUE "ProductName", "Wallfice"', launcher)
        self.assertIn('VIAddVersionKey "ProductName" "Wallfice"', installer)
        self.assertIn(f'!define VERSION "{VERSION}"', installer)
        self.assertIn(f'VIProductVersion "{WINDOWS_VERSION}"', installer)
        self.assertIn('RequestExecutionLevel user', installer)

    def test_workflow_basics(self):
        for workflow in (ROOT / '.github/workflows').glob('*.y*ml'):
            text = workflow.read_text('utf8')
            with self.subTest(path=workflow.name):
                self.assertNotIn('pull_request_target', text)
                writes = re.findall(r'(?m)^\s*([\w-]+):\s*(write(?:-all)?)\s*$', text)
                if workflow.name == 'publish-wallfice.yml':
                    # Owner-approved one-release job. Its entire content is pinned,
                    # including artifact, commit, release notes, gates and digests.
                    import hashlib
                    self.assertEqual(hashlib.sha256(workflow.read_bytes()).hexdigest(),
                                     'b434831d9de3b705b8b84b34eef168dab807df92bbf55823a9239cd8ba549473')
                    self.assertEqual(writes, [('contents', 'write')])
                    self.assertNotIn('uses:', text)
                    self.assertNotIn('pull_request', text)
                    self.assertIn("needs: verify", text)
                    self.assertEqual(text.count("github.ref == 'refs/heads/main'"), 2)
                elif workflow.name == 'archive-452036e.yml':
                    import hashlib
                    self.assertEqual(hashlib.sha256(workflow.read_bytes()).hexdigest(),
                                     '6b294ad96fcc14e4e566c5f7a10a06b016816f78f9e7ab201a525c27ffa46558')
                    self.assertEqual(writes, [('contents', 'write')])
                    self.assertIn('--prerelease --latest=false', text)
                    self.assertIn('needs: verify', text)
                    self.assertNotIn('uses:', text)
                    self.assertNotIn('pull_request', text)
                else:
                    self.assertEqual(writes, [])
                self.assertRegex(text, r'(?m)^  contents: read$')
                for action in re.findall(r'(?m)^\s*(?:- )?uses:\s*(\S+)', text):
                    self.assertRegex(action, r'^[\w.-]+/[\w.-]+@[a-f0-9]{40}$')
                if workflow.name != 'windows.yml':
                    self.assertNotIn('secrets.SIGNPATH_', text)
                else:
                    self.assertIn("if: github.ref == 'refs/heads/main'", text)
                    self.assertEqual(text.split('permissions:', 1)[0].split('\non:', 1)[1].strip(),
                                     'workflow_dispatch:')

    def test_no_private_profiles_or_executables_in_git(self):
        tracked = subprocess.check_output(['git', 'ls-files', '-z'], cwd=ROOT).decode().split(chr(0))
        for path in tracked:
            name = Path(path).name.lower()
            self.assertNotIn(name, {'.env', 'google-desktop.json', 'credentials.json', 'token.json'}, path)
            self.assertFalse(name.endswith(('.exe', '.dll', '.p12', '.pfx', '.key', '.pem', '.wfs',
                                            '.sqlite', '.sqlite3', '.eml', '.msi')), path)


if __name__ == '__main__':
    unittest.main(verbosity=2)
