"""Confirm the post-installation check rejects tampering, traversal and missing files."""
import hashlib
import json
from pathlib import Path
import tempfile
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'windows'))
from inspect_install import inspect


class Installed(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name).resolve()
        self.root = base / 'installed'
        self.root.mkdir()
        self.file = self.root / 'test.dat'
        self.file.write_bytes(b'abc')
        self.reference = base / 'reference.json'
        self.plan('test.dat')

    def plan(self, *files):
        record = [[f, '', 3, hashlib.sha256(b'abc').hexdigest()] for f in files]
        self.reference.write_text(json.dumps({'demo': {'files': record}}), encoding='utf8')
        (self.root / 'components.json').write_bytes(self.reference.read_bytes())

    def test_ok(self):
        inspect(self.root, self.reference)

    def test_substituted_manifest(self):
        (self.root / 'components.json').write_bytes(b'{}')
        with self.assertRaises(ValueError):
            inspect(self.root, self.reference)

    def test_same_size_corruption(self):
        self.file.write_bytes(b'xyz')
        with self.assertRaises(ValueError):
            inspect(self.root, self.reference)

    def test_missing(self):
        self.file.unlink()
        with self.assertRaises(FileNotFoundError):
            inspect(self.root, self.reference)

    def test_duplicate(self):
        self.plan('test.dat', 'test.dat')
        with self.assertRaises(ValueError):
            inspect(self.root, self.reference)

    def test_escape(self):
        (self.root.parent / 'test.dat').write_bytes(b'abc')
        self.plan('../test.dat')
        with self.assertRaises(ValueError):
            inspect(self.root, self.reference)


if __name__ == '__main__':
    unittest.main()
