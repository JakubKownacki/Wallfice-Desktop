import unittest
from decimal import Decimal
from email.message import EmailMessage
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from unittest.mock import patch

from PIL import Image
from pypdf import PdfReader, PdfWriter

from wallfice.ai.analysis import batches, ocr_identifier_quote, parse_fact
from wallfice.domain.offers import annual, recognize
from wallfice.domain.pdf_analysis import findings
from wallfice.readers.files import pdf_attachment, read_bytes, read_file
from wallfice.readers.ocr import source_label
from wallfice.storage.workspace import Workspace

ROOT = Path(__file__).resolve().parents[1]
SCAN = ROOT / "examples/ocr/Oferta-skan.pdf"
NATIVE = ROOT / "src/wallfice/resources/Oferta_B.pdf"


class OcrTests(unittest.TestCase):
    def test_real_scan(self):
        self.assertFalse(PdfReader(SCAN).pages[0].extract_text().strip())
        doc = read_file(SCAN)
        part = doc["parts"][0]
        self.assertEqual(source_label(part), "Strona 1 · OCR")
        self.assertIn("Płatność przelewem.", part["text"])
        self.assertEqual(recognize(doc)["supplier"], "Pracownia Łąka")
        self.assertEqual(annual(recognize(doc)), Decimal("2226.00"))
        self.assertEqual(
            [(x.page, x.value) for x in findings(doc["parts"])],
            [(1, Decimal("185.50"))],
        )

    def test_mixed_pdf_keeps_original_text(self):
        writer = PdfWriter()
        writer.add_page(PdfReader(NATIVE).pages[0])
        writer.add_page(PdfReader(SCAN).pages[0])
        stream = BytesIO()
        writer.write(stream)
        progress = []
        doc = read_bytes(
            "mixed.pdf", stream.getvalue(), progress=lambda *args: progress.append(args)
        )
        self.assertEqual(progress, [(2, 2)])
        self.assertEqual(doc["parts"][0], read_file(NATIVE, ocr=False)["parts"][0])
        self.assertEqual(source_label(doc["parts"][1]), "Strona 2 · OCR")
        self.assertTrue(
            any(
                x.page == 2 and x.value == Decimal("185.50")
                for x in findings(doc["parts"])
            )
        )

    def test_price_cell_links_to_second_scanned_page_and_excel(self):
        from xml.etree import ElementTree as ET
        from zipfile import ZipFile
        from wallfice.exporters.excel import export_pdf
        from wallfice.storage.comparison import legacy_proofs

        with TemporaryDirectory() as home:
            path = Path(home) / "dwie-strony.pdf"
            writer = PdfWriter()
            writer.add_blank_page(width=250, height=400)
            writer.add_page(PdfReader(SCAN).pages[0])
            writer.write(path)
            store = Workspace(home)
            project = store.new_project("Dowody")
            _, sid = store.import_path(project, path)
            row = store.row(project, "SK-41")
            proof = legacy_proofs(store, project, row)["price"]
            self.assertEqual((proof["sid"], proof["idx"]), (sid, 1))
            source = store.source(sid)
            self.assertIn(proof["quote"], source["parts"][1]["text"])
            target = Path(home) / "odczyt.xlsx"
            export_pdf(target, source, findings(source["parts"]), [], {})
            with ZipFile(target) as book:
                ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
                shared = ET.fromstring(book.read("xl/sharedStrings.xml"))
                self.assertIn(
                    "Strona 2 · OCR", [t.text for t in shared.findall(".//m:t", ns)]
                )
                table = ET.fromstring(book.read("xl/worksheets/sheet1.xml"))
                self.assertIn("185.5", [v.text for v in table.findall(".//m:v", ns)])
            store.db.close()

    def test_photos_and_no_text(self):
        original = PdfReader(SCAN).pages[0].images[0].image
        for ext in ("PNG", "JPEG"):
            with self.subTest(ext=ext):
                out = BytesIO()
                original.save(out, ext)
                doc = read_bytes("foto." + ext.lower(), out.getvalue())
                self.assertEqual(recognize(doc)["price"], "185.50")
        out = BytesIO()
        Image.new("RGB", (240, 240), "white").save(out, "PNG")
        self.assertEqual(
            read_bytes("pusty.png", out.getvalue())["parts"][0]["ocr"], "empty"
        )
        self.assertEqual(read_bytes("zepsuty.jpg", b"bad")["parts"][0]["ocr"], "error")

    def test_upgrade_project_and_persistence(self):
        with TemporaryDirectory() as home:
            w = Workspace(home)
            p, other = w.new_project("Oferty"), w.new_project("Przegląd")
            for pid in (p, other):
                w.ingest(pid, read_file(SCAN, ocr=False))
            w.review_import(other, True)
            sid = w.sources(p)[0]["id"]
            self.assertEqual(w.import_path(p, SCAN, retry=True), ("offer", sid))
            w.edit(p, "SK-41", "price", "180")
            with patch(
                "wallfice.readers.files.recognize_pages", side_effect=AssertionError
            ):
                self.assertEqual(w.import_path(p, SCAN), ("duplicate", sid))
            self.assertEqual(
                w.source(w.sources(other)[0]["id"])["parts"][0]["text"], ""
            )
            w.import_path(other, SCAN, retry=True)
            self.assertEqual(w.rows(other), [])
            w.db.close()
            w = Workspace(home)
            self.assertEqual(w.row(p, "SK-41")["price"], "180.00")
            self.assertEqual(w.source(sid)["parts"][0]["ocr"], "ok")
            self.assertIn("185,50", w.source(sid)["parts"][0]["text"])
            self.assertEqual(
                (w.files / (w.source(sid)["hash"] + ".pdf")).read_bytes(),
                SCAN.read_bytes(),
            )
            w.db.close()

    def test_duplicate_attachment_names_and_cached_view(self):
        msg = EmailMessage()
        msg.set_content("Wiadomość")
        for path in (NATIVE, SCAN):
            msg.add_attachment(
                path.read_bytes(),
                maintype="application",
                subtype="pdf",
                filename="Oferta.pdf",
            )
        with TemporaryDirectory() as home:
            path = Path(home) / "mail.eml"
            path.write_bytes(msg.as_bytes())
            src = read_file(path)
            for batch in batches(dict(src, id=1), 11000):
                documents = {
                    src["parts"][piece["idx"]].get("attachment_hash") for piece in batch
                }
                self.assertEqual(len(documents), 1)
            ix = next(
                i for i, part in enumerate(src["parts"]) if part.get("ocr") == "ok"
            )
            with patch(
                "wallfice.readers.files.recognize_pages", side_effect=AssertionError
            ):
                doc, n = pdf_attachment(path, src, ix)
            self.assertEqual(doc["data"], SCAN.read_bytes())
            self.assertEqual(n, 1)
            self.assertEqual(doc["parts"][0]["text"], src["parts"][ix]["text"])

    def test_cancellation_has_no_partial_source(self):
        with TemporaryDirectory() as home:
            w = Workspace(home)
            p = w.new_project("Anuluj")
            cancel = Event()
            with self.assertRaises(InterruptedError):
                w.import_path(
                    p, SCAN, progress=lambda *_: cancel.set(), cancel=cancel.is_set
                )
            self.assertEqual(w.sources(p), [])
            self.assertEqual(w.rows(p), [])
            w.db.close()

    def test_ocr_offer_number_requires_one_explicit_match(self):
        text = "Pracownia Łąka | Oferta SK-41\nPakiet dla 4 stanowisk."
        raw = dict(
            field="key",
            value="SK-41",
            unit="",
            part="p",
            quote="Pakiet dla 4 stanowisk.",
        )
        part = dict(text=text, label="Strona 1", ocr="ok")
        pieces = {"p": dict(idx=0, offset=0, text=text)}
        src = dict(id=19, parts=[part])
        proof = ocr_identifier_quote(raw, pieces, src)
        self.assertEqual(
            (proof["value"], proof["quote"], proof["idx"]), ("SK-41", "Oferta SK-41", 0)
        )
        self.assertIsNone(ocr_identifier_quote(dict(raw, value="SK-42"), pieces, src))
        src["parts"].append(dict(text="Oferta SK-42", label="Strona 2", ocr="ok"))
        self.assertIsNone(ocr_identifier_quote(raw, pieces, src))

    def test_ocr_quote_after_line_wrapping(self):
        text = "Rezygnację należy zgłosić na 30 dni\n\nprzed końcem umowy."
        quote = " ".join(text.split())
        src = {"id": 1, "parts": [{"ocr": "ok", "text": text}]}
        parts = {"p": {"idx": 0, "offset": 0, "text": text}}
        fact = dict(field="cancel", value=quote, part="p", unit="", quote=quote)
        parsed = parse_fact(fact, parts, src)
        self.assertEqual((parsed["value"], parsed["quote"]), (text, text))
        with self.assertRaises(ValueError):
            parse_fact(dict(fact, quote=quote.replace("30", "60")), parts, src)

    def test_qt_upgrade_read_and_search(self):
        from PySide6.QtWidgets import QApplication
        from PySide6.QtTest import QTest
        from wallfice.ui.window import Window
        from wallfice.ui.pdf_reader import PdfReaderDialog
        from time import monotonic

        app = QApplication.instance() or QApplication([])
        with TemporaryDirectory() as home:
            w = Workspace(home)
            p = w.new_project("Test źródła")
            w.ingest(p, read_file(SCAN, ocr=False))
            sid = w.sources(p)[0]["id"]
            window = Window(w)
            window.show()
            try:
                window.files.setCurrentRow(0)
                window.render_source(sid)
                self.assertTrue(window.ocr_button.isVisible())
                window.ocr_button.click()
                until = monotonic() + 40
                while (window.busy or window.jobs) and monotonic() < until:
                    QTest.qWait(20)
                self.assertFalse(window.busy)
                self.assertFalse(window.ocr_button.isVisible())
                self.assertIn("Strona 1 · OCR", window.paper.toPlainText())
                source = w.source(sid)
                reader = PdfReaderDialog(
                    w.files / (source["hash"] + ".pdf"), source, 1, window
                )
                try:
                    reader.search.setText("185,50")
                    self.assertEqual(reader.hits, [1])
                    self.assertIn("Pracownia Łąka", reader.text_view.toPlainText())
                    self.assertIn("OCR", reader.state.text())
                finally:
                    reader.reject()
            finally:
                window.close()
                app.processEvents()
                w.db.close()
