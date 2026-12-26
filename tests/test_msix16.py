"""Check unsigned package metadata, paths, activation and the payload block map."""
from base64 import b64encode
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from urllib.parse import unquote
from xml.etree import ElementTree as ET
from zipfile import ZipFile

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location("build_msix",ROOT/"scripts/windows/build_msix.py")
msix=importlib.util.module_from_spec(spec)
spec.loader.exec_module(msix)


class Packaging(unittest.TestCase):
    def test_manifest_payload_and_hashes(self):
        with TemporaryDirectory() as home:
            folder=Path(home)
            fake=folder/"portable.zip"
            with ZipFile(fake,"w") as z:
                z.writestr("Wallfice/runtime/pythonw.exe",b"fixture"*12000)
                z.writestr("Wallfice/runtime/a/[Content_Types].xml",b"abc")
                z.writestr("Wallfice/src/wallfice/__main__.py",b"")
                z.writestr("Wallfice/speech/ggml-small-q5_1.bin",b"fixture")
                z.writestr("Wallfice/tests/not-packaged.txt",b"none")
                z.writestr("Wallfice/Start_Wallfice.cmd",b"none")
            client=folder/"desktop.json"
            client.write_text(json.dumps({"installed":{"client_id":"fixture.apps.googleusercontent.com","client_secret":"example","refresh_token":"omit"}}))
            package=folder/"test.msix"
            msix.package(fake,package,"Wallfice.Test","CN=Test","Test",client)
            with ZipFile(package) as z:
                names=set(z.namelist())
                self.assertNotIn("Start_Wallfice.cmd",names)
                self.assertNotIn("tests/not-packaged.txt",names)
                self.assertNotIn(b"refresh_token",z.read(msix.CLIENT))
                doc=ET.fromstring(z.read("AppxManifest.xml"))
                id_=doc.find("{*}Identity")
                self.assertEqual(id_.get("Version"),"3.0.0.11")
                self.assertIn("speech/ggml-small-q5_1.bin",names)
                self.assertEqual((id_.get("Publisher"),id_.get("Name")),("CN=Test","Wallfice.Test"))
                app=doc.find(".//{*}Application")
                self.assertIn(app.get("Executable").replace("\\","/"),names)
                self.assertEqual(app.get("{"+msix.UAP10+"}Parameters"),"-B -m wallfice")
                rows=ET.fromstring(z.read("AppxBlockMap.xml"))
                decoded={unquote(name):name for name in names}
                self.assertEqual({f.get("Name").replace("\\","/") for f in rows},set(decoded)-{"AppxBlockMap.xml","[Content_Types].xml"})
                for f in rows:
                    info=z.getinfo(decoded[f.get("Name").replace("\\","/")])
                    raw=z.read(info)
                    self.assertEqual(len(raw),int(f.get("Size")))
                    self.assertEqual(len(info.FileHeader()),int(f.get("LfhSize")))
                    self.assertEqual([x.get("Hash") for x in f],[b64encode(sha256(raw[i:i+65536]).digest()).decode() for i in range(0,len(raw),65536)])
