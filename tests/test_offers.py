import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

from docx import Document

from wallfice.__main__ import open_workspace
from wallfice.domain.offers import annual, display
from wallfice.exporters.word import export_word
from wallfice.readers.files import read_bytes, read_file
from wallfice.storage.workspace import Workspace

SAMPLES = Path(__file__).resolve().parents[1] / "examples" / "offers"


class OfferTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.s = open_workspace(self.tmp.name, include_examples=True)
        self.p = self.s.projects()[0]["id"]

    def tearDown(self):
        self.s.db.close()
        self.tmp.cleanup()

    def test_seed_and_evidence(self):
        a, b, c = self.s.rows(self.p)
        self.assertEqual(
            [annual(r) for r in (a, b, c)], [Decimal("1080"), Decimal("1320"), None]
        )
        self.assertEqual(
            self.s.source(a["sid"])["meta"]["subject"], "Korekta oferty A-17"
        )
        self.assertEqual(
            self.s.source(b["sid"])["parts"][b["idx"]]["label"], "Strona 2"
        )

    def test_duplicates_and_project_isolation(self):
        pid = self.s.new_project("Drugi")
        d = read_file(SAMPLES / "Oferta_B.pdf")
        self.assertEqual(self.s.ingest(pid, d), "offer")
        self.assertEqual(self.s.ingest(pid, d), "duplicate")
        self.assertEqual(len(self.s.rows(pid)), 1)
        self.assertEqual(len(self.s.rows(self.p)), 3)

    def test_other_names(self):
        d = read_bytes(
            "new.txt",
            "Acme | Oferta Z-888\nPakiet dla 4 stanowisk\nCena: 55,25 zł netto za miesiąc".encode(),
        )
        self.s.ingest(self.p, d)
        row = self.s.row(self.p, "Z-888")
        self.assertEqual(display(row, "annual"), "663 zł")
        self.assertEqual(display(row, "unit"), "165,75 zł")

    def test_manual_restart_and_undo(self):
        self.s.edit(self.p, "B-17", "price", "120,50")
        self.s.db.close()
        self.s = Workspace(self.tmp.name)
        self.assertEqual(display(self.s.row(self.p, "B-17"), "annual"), "1 446 zł")
        self.s.undo(self.p)
        self.assertEqual(display(self.s.row(self.p, "B-17"), "annual"), "1 320 zł")

    def test_export_and_reminder(self):
        self.s.remind(self.p, "Sprawdź odnowienie", "2027-06-10")
        self.assertEqual(self.s.reminders(self.p)[0]["day"], "2027-06-10")
        self.s.enable_unit(self.p)
        rows = self.s.rows(self.p)
        f = Path(self.tmp.name) / "result.docx"
        export_word(
            f, "Oferty", rows, {r["sid"]: self.s.source(r["sid"]) for r in rows}, True
        )
        t = Document(f).tables[0]
        self.assertEqual((len(t.rows), len(t.columns)), (4, 6))
        self.assertEqual(t.cell(1, 4).text, "360 zł")
        self.assertIn("Korekta_A.eml", t.cell(1, 5).text)
