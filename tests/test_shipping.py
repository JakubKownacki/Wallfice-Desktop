"""Final packaging invariants. No private keys, live downloads or fake signatures."""
from pathlib import Path
import json
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


class ShippingTests(unittest.TestCase):
    def setUp(self):
        isolated = patch.dict(sys.modules)
        isolated.start()
        self.addCleanup(isolated.stop)
        with patch.object(sys, "path", [str(ROOT / "tools"), *sys.path]):
            import shipping
        self.shipping = shipping
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)

    def test_release_help_distinguishes_signed_and_unsigned_installers(self):
        from scripts.windows.offline_help import install
        first = self.work / "Pierwsze-kroki.txt"
        shutil.copyfile(ROOT / "Start-tutaj-3.0.txt", first)
        install(self.work)
        self.assertIn("bez podpisu cyfrowego", first.read_text("utf8"))
        self.assertIn("Skopiuj Wallfice-Instaluj.exe", first.read_text("utf8"))
        for path in (self.work / "docs").glob("*.md"):
            self.assertNotRegex(path.read_text("utf8"), r"(?i)\bRC[0-9]+|wersja testowa|test bez podpisu")
        for file in ("USB.md", "Instrukcja.md"):
            self.assertIn("nie ma podpisu cyfrowego", (self.work / "docs" / file).read_text("utf8"))
        self.assertIn("zrób mi fiszki", (self.work / "docs/Instrukcja.md").read_text("utf8"))
        self.shipping.public_help(self.work)
        self.assertNotIn("bez podpisu cyfrowego", first.read_text("utf8"))
        for file in ("USB.md", "Instrukcja.md"):
            self.assertIn("sprawdź podpis cyfrowy", (self.work / "docs" / file).read_text("utf8"))
        self.assertIn("Wallfice-3.0.0-USB.exe", first.read_text("utf8"))
        self.assertNotIn("z archiwum", (self.work / "docs/USB.md").read_text("utf8"))

    def test_carrier_bytes_change_only_one_of_ten_digests(self):
        nsis = self.shipping.nsis
        file = self.work / nsis.CARRIER
        file.write_bytes(b"first")
        before = nsis.manifest_for(file)
        file.write_bytes(b"second")
        after = nsis.manifest_for(file)
        self.assertEqual(len(after), 10)
        self.assertEqual([a["name"] for a, b in zip(after, before) if a != b], [nsis.CARRIER])
        entry, = (a for a in after if a["name"] == nsis.CARRIER)
        self.assertEqual(entry["size"], 6)
        self.assertEqual(entry["sha256"], nsis.ov.digest(file))

    def test_tampered_frozen_model(self):
        nsis = self.shipping.nsis
        folder = self.work / "releases"
        folder.mkdir()
        name = "usb-3.0.0.json"
        data = json.loads((ROOT / "releases" / name).read_text("utf8"))
        pin = "v3.0.0-rc.1.sha256"
        shutil.copyfile(ROOT / "releases" / pin, folder / pin)
        next(item for item in data if item["name"] == "Wallfice-Qwen.002")["sha256"] = "0" * 64
        (folder / name).write_text(json.dumps(data), "utf8")
        with patch.object(nsis, "ROOT", self.work), self.assertRaisesRegex(ValueError, "Qwen.002"):
            nsis.manifest_for(folder / pin)

    def test_shared_uninstaller_uses_specific_names(self):
        from scripts.windows.build_installer import removal_commands
        lines = removal_commands(self.work)
        for item in ("full-install.json", "offline-sha256.json", "Wallfice-Mowa.001", "Wallfice-Mowa.004"):
            self.assertEqual(lines.count(item), 1)
        self.assertNotIn("*", lines)
        self.assertNotIn("/r ", lines.lower())
