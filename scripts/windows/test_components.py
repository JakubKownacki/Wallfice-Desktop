"""Small negative checks for the online installation path, without network access."""
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib, json, unittest
import components

class Checks(unittest.TestCase):
    def test_bad_path(self):
        with TemporaryDirectory() as d:
            root=Path(d)
            for path in ('../extension','runtime/../escape','C:/file','runtime/..\\other','runtime/name:stream','src/start.py','/tmp/not-this'):
                with self.assertRaises(ValueError):
                    components.target(root,path)

    def test_collision(self):
        with TemporaryDirectory() as d:
            root=Path(d)
            file=root/'engine'/'user'
            file.parent.mkdir()
            file.write_bytes(b'original')
            with self.assertRaises(ValueError):
                components.target(root,'engine/user')
            self.assertEqual(file.read_bytes(),b'original')

    def test_incomplete_or_corrupt(self):
        with TemporaryDirectory() as d:
            root=Path(d)
            file=root/'ggml.bin'
            digest=hashlib.sha256(b'xyz').hexdigest()
            plan={'ggml.bin':dict(size=3,sha256=digest,project='test',files=[['speech/test.bin','',3,digest]])}
            (root/'components.json').write_text(json.dumps(plan))
            for bad in (b'x',b'abc'):
                file.write_bytes(bad)
                with self.assertRaises(ValueError):components.assemble(root,root)
                self.assertFalse((root/'speech/test.bin').exists())
            file.write_bytes(b'xyz')
            components.assemble(root,root)
            self.assertEqual((root/'speech/test.bin').read_bytes(),b'xyz')

    def test_source_policy(self):
        for url in ('http://github.com/x','https://invalid.example/file','file:///tmp/x'):
            with self.assertRaises(ValueError):
                components.download(dict(url=url),None)
        with self.assertRaises(ValueError):
            components.TLSOnly().redirect_request(None,None,302,'',{},'http://github.com/test')

if __name__=='__main__':unittest.main()
