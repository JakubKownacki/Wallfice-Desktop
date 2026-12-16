"""Small negative checks for the online installation path, without network access."""
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib, json, unittest
import components
from unittest.mock import patch

class Checks(unittest.TestCase):
    def test_model_transfer(self):
        payload=b"test model"
        meta=dict(size=len(payload),sha256=hashlib.sha256(payload).hexdigest())
        for data in (payload,payload[:-1],b"bad model!"):
            with TemporaryDirectory() as d, patch.object(components,"MODEL_META",meta), patch.object(
                    components,"download",lambda spec,p:p.write_bytes(data)):
                root=Path(d)
                dest=root/"models"/components.MODEL
                if data==payload:
                    components.install_model(root)
                    self.assertEqual(dest.read_bytes(),data)
                    with self.assertRaises(FileExistsError):
                        components.install_model(root)
                    self.assertEqual(dest.read_bytes(),data)
                else:
                    with self.assertRaises(ValueError):
                        components.install_model(root)
                    self.assertEqual(list(dest.parent.iterdir()),[])

    def test_same_online_and_usb_model(self):
        import offline_verify as usb
        self.assertEqual((usb.MODEL,usb.SIZE,usb.SHA),
                         (components.MODEL,components.MODEL_META["size"],components.MODEL_META["sha256"]))
        self.assertTrue(components.MODEL_META["url"].endswith("/"+usb.MODEL+"?download=true"))

    def test_resume_interrupted_response(self):
        from io import BytesIO
        spec=dict(size=6,url="https://huggingface.co/test",sha256=hashlib.sha256(b"abcdef").hexdigest())
        for status, content, header in [(206,b"def","bytes 3-5/6"),(200,b"abcdef",None),(206,b"xyz","bytes 0-2/6")]:
            first = BytesIO(b"abc")
            first.status = 200
            second = BytesIO(content)
            second.status, second.headers = status, {"Content-Range":header}
            with TemporaryDirectory() as d, patch.object(components,"build_opener") as create, patch.object(components.time,"sleep"):
                dest=Path(d)/"download"
                create.return_value.open.side_effect=[first,second]
                if header == "bytes 0-2/6":
                    with self.assertRaises(ValueError):
                        components.download(spec,dest)
                    self.assertEqual(dest.read_bytes(),b"abc")
                else:
                    components.download(spec,dest)
                    components.check(dest,6,spec["sha256"])
                self.assertEqual(create.return_value.open.call_args[0][0].get_header("Range"),"bytes=3-")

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
