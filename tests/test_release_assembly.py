"""Small file fixtures verify the handoff between signing, testing and release."""
import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import sys

ROOT = Path(__file__).resolve().parents[1]


class Assembly(unittest.TestCase):
    def setUp(self):
        # Keep packager imports separate from the desktop Python packages.
        modules = patch.dict(sys.modules)
        modules.start()
        self.addCleanup(modules.stop)
        with patch.object(sys, "path", [str(ROOT / "tools"), *sys.path]):
            import assemble_verified as pkg
        self.pkg = pkg
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.files = self.root / "files"
        self.files.mkdir()
        self.model = self.root / "model"
        self.model.write_bytes(b"0123456789ABC")
        for key, value in (("SIZE", 13), ("BLOCK", 3), ("SHA", pkg.usb.digest(self.model))):
            change = patch.object(pkg.usb, key, value)
            change.start()
            self.addCleanup(change.stop)
        for name in (pkg.PKG, pkg.BASIC, "components.json", pkg.usb.MANIFEST):
            (self.files / name).write_bytes(name.encode())
        for variant, files in pkg.EXTRA_PROOFS.items():
            path = self.root / ("proof-" + variant)
            path.mkdir()
            rows = []
            for name in files:
                (self.files / name).write_bytes(name.encode())
                rows.append(pkg.usb.digest(self.files / name))
            (path / "digest.txt").write_text("\n".join(rows))
        pkg.sums(self.files)
        self.parts = [self.model.read_bytes()[i:i+3] for i in range(0, 13, 3)]
        for variant in ("Windows", "Offline", "Full-Offline"):
            path = self.root / ("proof-" + variant)
            path.mkdir()
            rows = [pkg.usb.digest(self.files / (pkg.PKG if variant == "Windows" else pkg.BASIC))]
            if variant == "Full-Offline":
                rows.extend(hashlib.sha256(part).hexdigest() for part in self.parts)
            (path / "digest.txt").write_text("\n".join(rows))

    def assemble(self):
        self.pkg.assemble(self.files, self.root, self.model)

    def test_exact_delivery(self):
        self.assemble()
        lines = (self.files / "SHA256SUMS.txt").read_text().splitlines()
        self.assertEqual(len(lines), 19)
        for line in lines:
            checksum, name = line.split("  ")
            self.assertEqual(checksum, self.pkg.usb.digest(self.files / name))
        self.assertEqual([ (self.files / part).read_bytes() for part in self.pkg.usb.PARTS], self.parts)
        self.assertEqual((self.files / self.pkg.FULL).read_bytes(), (self.files / self.pkg.BASIC).read_bytes())

    def test_substituted_wizard_installer_manifest_or_zip(self):
        for variant, names in self.pkg.EXTRA_PROOFS.items():
            for name in names:
                with self.subTest(asset=name), self.assertRaisesRegex(ValueError, variant):
                    (self.files / name).write_bytes(b"changed")
                    self.assemble()
                (self.files / name).write_bytes(name.encode())

    def test_swapped_installer(self):
        (self.files / self.pkg.PKG).write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "Windows"):
            self.assemble()

    def test_corrupt_part(self):
        self.model.write_bytes(b"012345xxx9ABC")
        with self.assertRaisesRegex(ValueError, "003"):
            self.assemble()

    def test_missing_proof(self):
        (self.root / "proof-Full-Offline/digest.txt").write_text("")
        with self.assertRaisesRegex(ValueError, "Full"):
            self.assemble()

    def test_wrong_whole_model(self):
        with patch.object(self.pkg.usb, "SHA", "0" * 64):
            with self.assertRaisesRegex(ValueError, "model digest"):
                self.assemble()

    def test_unexpected_content(self):
        (self.files / "extra").touch()
        with self.assertRaisesRegex(ValueError, "Unexpected"):
            self.assemble()
