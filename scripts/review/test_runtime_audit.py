import contextlib
import io
from pathlib import Path
import sys
import unittest
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import audit_runtime as audit


class RuntimeAudit(unittest.TestCase):
    def setUp(self):
        self.enterContext(contextlib.redirect_stdout(io.StringIO()))
        self.pins = {"pillow": "13.0.0"}
        self.issue = {"id": "CVE-2026-137940", "aliases": ["GHSA-rr9w-vmjp-9cg9"], "fix_versions": []}
        self.dep = {"name": "pillow", "version": "13.0.0", "vulns": [self.issue]}
        self.report = {"dependencies": [self.dep]}

    def test_exact_finding(self):
        audit.evaluate(self.report, self.pins, 1)
        self.dep["vulns"] = []
        audit.evaluate(self.report, self.pins, 0)

    def test_fail_closed(self):
        for status in (0, 2, -1):
            with self.assertRaises(ValueError):
                audit.evaluate(self.report, self.pins, status)
        self.report["dependencies"] = []
        with self.assertRaises(ValueError):
            audit.evaluate(self.report, self.pins, 0)

    def test_unrelated_or_fixed_findings(self):
        for change in ({"id": "CVE-other"}, {"aliases": ["other"]}, {"fix_versions": ["13.0.1"]}):
            self.dep["vulns"] = [dict(self.issue, **change)]
            with self.assertRaises(ValueError):
                audit.evaluate(self.report, self.pins, 1)
        self.dep["vulns"] = [self.issue, dict(self.issue, id="CVE-other")]
        with self.assertRaises(ValueError):
            audit.evaluate(self.report, self.pins, 1)

    def test_wrong_package(self):
        self.dep["name"] = "other"
        with self.assertRaises(ValueError):
            audit.evaluate(self.report, {"other": "13.0.0"}, 1)

    def test_reintroduced_module(self):
        for name in (*audit.OMITTED, "pil\\__pycache__\\IMAGEMATH.cp313.pyc", "pil/_ImagingMath.pyd"):
            with self.assertRaises(ValueError):
                audit.check_paths([name])

    def test_wrong_wheel(self):
        with self.assertRaises(ValueError):
            audit.verify_manifest({}, b"")

    def test_changed_files(self):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as archive:
            archive.writestr("PIL/Image.py", b"different")
        for expected in ({}, {"PIL/Image.py": "wrong"}):
            with self.assertRaises(ValueError):
                audit.verify_zip(buf, expected)


if __name__ == "__main__":
    unittest.main()
