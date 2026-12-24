"""Integrity, restart and non-overwrite checks for the USB wizard."""
import hashlib
from pathlib import Path
import tempfile
import unittest
from download_usb import transfer, asset_url

class Download(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dest = Path(tmp.name)/'Zestaw USB'
        self.items = [dict(name=f'Wallfice-Mowa.00{i}', size=3, sha256=hashlib.sha256(b'abc').hexdigest()) for i in (1,2)]
        self.calls = []

    def fetch(self, meta, path):
        self.calls.append(meta['name'])
        path.write_bytes(b'abc')

    def test_rc5_sources(self):
        self.assertIn('/v3.0.0-rc.5/Wallfice-Instaluj.exe', asset_url('Wallfice-Instaluj.exe'))
        for name in ('Wallfice-Mowa.001', 'Wallfice-Qwen.005'):
            self.assertIn('/v3.0.0-rc.1/' + name, asset_url(name))

    def test_resume(self):
        transfer(self.dest, self.items[:1], self.fetch)
        transfer(self.dest, self.items, self.fetch)
        self.assertEqual(self.calls, [i['name'] for i in self.items])
        self.assertEqual(len(list(self.dest.iterdir())), 2)

    def test_corrupt(self):
        with self.assertRaises(ValueError):
            transfer(self.dest, self.items, lambda meta, path: path.write_bytes(b'bad'))
        self.assertEqual(list(self.dest.iterdir()), [])

    def test_no_overwrite(self):
        self.dest.mkdir()
        target = self.dest/self.items[-1]['name']
        target.write_bytes(b'old')
        with self.assertRaises(ValueError):
            transfer(self.dest, self.items, self.fetch)
        self.assertEqual(target.read_bytes(), b'old')
        self.assertFalse(self.calls)

    def test_path(self):
        with self.assertRaises(ValueError):
            transfer(self.dest, [dict(self.items[0],name='../file')], self.fetch)
        self.assertFalse(self.calls)

if __name__ == '__main__':
    unittest.main()
