import json
import socket
import tempfile
import threading
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
from wallfice.ai.analysis import analyze, batches, bind_price_terms, DEFAULT, parse_fact
from wallfice.ai.engine import Canceled, Server, download, verify
from wallfice.domain.offers import annual, per_seat, ranking
from wallfice.domain.scenario import requested_seats, view_rows
from wallfice.readers.files import read_bytes
from wallfice.storage.comparison import apply_review, snapshot
from wallfice.storage.workspace import Workspace


class Stub:
    ctx = 8192

    def __init__(self, result):
        self.result = result

    def ask(self, instr, data, schema, budget=None):
        if budget == 220:
            return {"columns": ["price", "cancel", "unit", "annual"]}
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


class ComparisonTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.w = Workspace(self.temp.name)
        self.addCleanup(self.w.db.close)
        self.p = self.w.new_project("Oferty")
        self.w.review_import(self.p, True)
        self.cancel = threading.Event()
        self.add(
            "Oferta Q-91. Cena całego pakietu dla 2 stanowisk: 89 EUR netto miesięcznie. Wypowiedzenie wymaga listu."
        )
        self.sid = self.doc["id"]

    def add(self, text, project=None):
        pid = project or self.p
        self.w.ingest(pid, read_bytes("Wiadomość.txt", text.encode()))
        self.doc = self.w.source(self.w.sources(pid)[-1]["id"])
        return self.doc

    def fact(self, field, value, q, unit="", src=None):
        src = src or self.doc
        pid = f"{src['id']}.0.0"
        return parse_fact(
            dict(field=field, value=value, unit=unit, part=pid, quote=q),
            {pid: dict(idx=0, offset=0, text=src["parts"][0]["text"])},
            src,
        )

    def entries(self):
        facts = [
            self.fact("key", "Q-91", "Oferta Q-91"),
            self.fact("price", 89, "89 EUR netto", "EUR"),
            self.fact("currency", "EUR", "89 EUR"),
            self.fact("tax", "netto", "89 EUR netto"),
            self.fact("scope", "pakiet", "całego pakietu"),
            self.fact("period", "miesiąc", "netto miesięcznie"),
            self.fact("seats", 2, "2 stanowisk"),
            self.fact(
                "cancel", "Wypowiedzenie wymaga listu.", "Wypowiedzenie wymaga listu."
            ),
        ]
        return [dict(f, key="Q-91", role="oferta", identity=facts[0]) for f in facts]

    def apply(self, items, before=None, **kwargs):
        return apply_review(
            self.w,
            self.p,
            items,
            DEFAULT,
            snapshot(self.w, self.p) if before is None else before,
            {self.sid, self.doc["id"]},
            **kwargs,
        )

    def test_import_only_then_accept_replay_undo(self):
        self.assertEqual(self.w.rows(self.p), [])
        items = self.entries()
        self.assertEqual(self.apply(items), 1)
        self.assertEqual(self.apply(items), 0)
        row = self.w.row(self.p, "Q-91")
        self.assertEqual((annual(row), per_seat(row)), (1068, 534))
        self.w.undo(self.p)
        self.assertEqual(self.w.rows(self.p), [])

    def test_wrong_project_and_wrong_identity(self):
        items = self.entries()
        alt = self.add("Oferta Q-91. Cena 89 EUR netto.", self.w.new_project("Inny"))
        items[-1] = dict(
            self.fact("price", 89, "89 EUR netto", "EUR", alt),
            key="Q-91",
            identity=items[0],
        )
        with self.assertRaises(ValueError):
            self.apply(items)
        self.assertEqual(self.w.rows(self.p), [])
        with self.assertRaises(ValueError):
            self.apply([dict(items[0], key="OTHER")])

    def test_stale_snapshot_and_persistent_lock(self):
        items = self.entries()
        self.apply(items)
        old = snapshot(self.w, self.p)
        self.w.edit(self.p, "Q-91", "price", "77")
        with self.assertRaisesRegex(ValueError, "zmieniono"):
            self.apply(items, old)
        with self.assertRaisesRegex(ValueError, "zablokowane"):
            self.apply(items)
        with closing(Workspace(self.temp.name).db) as db:
            row = json.loads(db.execute("SELECT data FROM offers").fetchone()[0])
            self.assertEqual(row["price"], "77.00")
            self.assertIn("price", row["locked"])
        self.apply(items, overrides=[("Q-91", "price")])
        self.assertEqual(self.w.row(self.p, "Q-91")["price"], "89.00")

    def test_two_conflicting_sources_and_atomicity(self):
        items = self.entries()
        self.add("Oferta Q-91. Cena 120 EUR netto.")
        kp = self.fact("key", "Q-91", "Oferta Q-91")
        alt = dict(
            self.fact("price", 120, "120 EUR netto", "EUR"), key="Q-91", identity=kp
        )
        with self.assertRaisesRegex(ValueError, "spornego"):
            self.apply([*items, alt])
        self.assertFalse(self.w.rows(self.p))
        self.apply(items)
        self.apply([alt])
        row = self.w.row(self.p, "Q-91")
        self.assertNotEqual(
            row["proofs"]["price"]["sid"], row["proofs"]["cancel"]["sid"]
        )

    def test_bad_json_disconnect_and_cancel(self):
        for result in (
            "niedozwolony tekst",
            {"records": "błąd"},
            RuntimeError("Zerwane połączenie"),
        ):
            out = analyze(
                Stub(result), "Porównaj", [self.doc], self.cancel, lambda *_: None
            )
            self.assertFalse(out["offers"])
            self.assertEqual(out["reports"][0]["done"], 0)
        self.cancel.set()
        with self.assertRaises(Canceled):
            analyze(Stub({}), "Porównaj", [self.doc], self.cancel, lambda *_: None)
        srv = Server("missing", threading.Event(), lambda *_: None)
        with patch.object(srv, "request", side_effect=socket.timeout()):
            with self.assertRaisesRegex(RuntimeError, "połączenie"):
                srv.ask("", "", {})
        with patch.object(srv, "request", side_effect=json.JSONDecodeError("x", "", 0)):
            with self.assertRaisesRegex(ValueError, "JSON"):
                srv.ask("", "", {})

    def test_missing_engine_model_and_hash(self):
        with self.assertRaisesRegex(ValueError, "silnika"):
            with Server("absent", self.cancel, print, Path(self.temp.name) / "missing"):
                pass
        with self.assertRaisesRegex(ValueError, "GGUF"):
            verify(Path(self.temp.name) / "none", self.cancel, print)
        p = Path(self.temp.name) / "wrong"
        p.write_bytes(b"GGUF")
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            verify(p, self.cancel, lambda *_: None)

    def test_invalid_download_keeps_existing_model(self):
        from io import BytesIO
        from wallfice.ai.engine import MODEL

        target = Path(self.temp.name) / "models" / MODEL
        target.parent.mkdir()
        target.write_bytes(b"previous")
        body = BytesIO(b"bad download")
        body.headers = {"Content-Length": "12"}
        with patch("wallfice.ai.engine.urlopen", return_value=body):
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                download(self.temp.name, self.cancel, lambda *_: None)
        self.assertEqual(target.read_bytes(), b"previous")
        self.assertEqual(list(target.parent.glob("*.part")), [])

    def test_ambiguous_price_and_mismatched_term(self):
        self.add("Opłata miesięczna 20 EUR netto. Wdrożenie 120 EUR brutto rocznie.")
        with self.assertRaises(ValueError):
            self.fact("price", 120, "rocznie.", "EUR")
        with self.assertRaises(ValueError):
            self.fact("price", 120, self.doc["parts"][0]["text"], "EUR")
        price = self.fact("price", 20, "20 EUR netto", "EUR")
        wrong = self.fact("period", "rok", "rocznie")
        grouped = {price["part"]: self.doc["parts"][0]}
        self.assertEqual(bind_price_terms([price, wrong], grouped), [price])

    def test_scan_and_chunks(self):
        self.doc["parts"] = [
            {"text": "", "label": "Strona 1"},
            {"text": "Długa oferta. " * 920, "label": "Strona 2"},
        ]
        chunks = list(batches(self.doc, 2500))
        self.assertGreater(len(chunks), 2)
        self.assertEqual(
            "".join(p["text"] for batch in chunks for p in batch),
            self.doc["parts"][1]["text"],
        )
        self.assertTrue(all(x["idx"] == 1 for batch in chunks for x in batch))
        self.doc["parts"] = self.doc["parts"][:1]
        out = analyze(Stub({}), "Porównaj", [self.doc], self.cancel, lambda *_: None)
        self.assertIn("OCR", " ".join(out["reports"][0]["notes"]))

    def test_selected_columns_in_both_exports(self):
        from zipfile import ZipFile
        from xml.etree import ElementTree as ET
        from docx import Document
        from wallfice.exporters.excel import export_project
        from wallfice.exporters.word import export_word

        items = self.entries()
        self.apply(items)
        rows = self.w.rows(self.p)
        selected = ["annual", "unit", "cancel"]
        docs = {self.sid: self.doc}
        word = Path(self.temp.name) / "wybrane.docx"
        excel = word.with_suffix(".xlsx")
        export_word(word, "Test", rows, docs, columns=selected)
        export_project(excel, "Test", rows, docs, False, [], selected)
        cells = Document(word).tables[0].rows[1].cells
        self.assertEqual(len(cells), 3)
        self.assertIn("Wypowiedzenie", cells[2].text)
        with ZipFile(excel) as z:
            xml = ET.fromstring(z.read("xl/worksheets/sheet1.xml"))
            ns = {"s": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
            self.assertTrue(xml.findall(".//s:col[@hidden='1']", ns))
            for address, cached in (("A5", 1068), ("B5", 534)):
                cell = xml.find(f".//s:c[@r='{address}']", ns)
                self.assertIsNotNone(cell.find("s:f", ns))
                self.assertEqual(float(cell.findtext("s:v", namespaces=ns)), cached)
            self.assertIn("Wypowiedzenie", z.read("xl/sharedStrings.xml").decode())

    def test_calendar_evidence_and_existing_rules(self):
        self.add(
            "Decyzję o odnowieniu naszej aktywnej licencji należy podjąć do 2029-03-19.\nTermin odnowienia licencji: 2029-03-19"
        )
        q = self.doc["parts"][0]["text"].splitlines()[0]
        date_fact = self.fact("decision", "2029-03-19", q)
        self.apply([], dates=[date_fact])
        self.assertEqual(len(self.w.reminders(self.p)), 1)
        self.add("Oferta ważna do 2029-04-04.")
        with self.assertRaises(ValueError):
            self.fact("decision", "2029-04-04", self.doc["parts"][0]["text"])

    def test_scenario_and_comparability(self):
        self.assertEqual(requested_seats("Dla trzech stanowisk na rok"), 3)
        row = dict(
            key="O-4",
            price="11.00",
            currency="EUR",
            tax="brutto",
            period="rok",
            scope="stanowisko",
            seats=None,
        )
        r = view_rows([row], {"scenario_seats": 4})[0]
        self.assertEqual((annual(r), per_seat(r)), (44, 11))
        reason = ranking(
            [r, dict(r, key="Inna", period=None, currency="PLN", tax=None)]
        )
        for term in ("okresu", "VAT", "waluty"):
            self.assertIn(term, reason)


class AttachmentTests(unittest.TestCase):
    def test_pdf_page_from_email(self):
        from email.message import EmailMessage
        from wallfice.readers.files import pdf_attachment, read_file

        samples = Path(__file__).resolve().parents[1] / "examples" / "offers"
        msg = EmailMessage()
        msg.set_content("Przekazuję dwie oferty.")
        for name in ("Oferta_A.pdf", "Oferta_B.pdf"):
            msg.add_attachment(
                (samples / name).read_bytes(),
                maintype="application",
                subtype="pdf",
                filename="oferta.pdf",
            )
        with tempfile.TemporaryDirectory() as h:
            mail = Path(h) / "Wiadomość.eml"
            mail.write_bytes(msg.as_bytes())
            src = read_file(mail)
            doc, page = pdf_attachment(mail, src, len(src["parts"]) - 1)
            self.assertEqual(page, 2)
            self.assertIn("110,00", doc["parts"][page - 1]["text"])


class InteractiveJobTests(unittest.TestCase):
    def test_edit_during_background_job_and_single_job_across_windows(self):
        import time
        from PySide6.QtWidgets import QApplication, QProgressDialog
        from PySide6.QtCore import Qt
        from wallfice.__main__ import open_workspace
        from wallfice.ui.window import Window
        from wallfice.ui.comparison import run_job

        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as h:
            store = open_workspace(h, include_examples=True)
            w, other = Window(store), Window(store)
            release = threading.Event()
            completion = []
            try:
                run_job(w, w, "Próba", lambda *_: release.wait(3), completion.append)
                self.assertEqual(
                    w.findChild(QProgressDialog).windowModality(), Qt.NonModal
                )
                run_job(other, other, "Druga próba", lambda *_: True, completion.append)
                self.assertIsNone(getattr(other, "ai_worker", None))
                self.assertIn("Inne okno", other.last_note)
                self.assertTrue(
                    w.grid_model.setData(w.grid_model.index(2, 1), "123", Qt.EditRole)
                )
                release.set()
                until = time.monotonic() + 5
                while w.ai_worker and time.monotonic() < until:
                    app.processEvents()
                    time.sleep(0.01)
                self.assertEqual(completion, [True])
                self.assertEqual(store.row(w.project, "B-17")["price"], "123.00")
            finally:
                release.set()
                w.close()
                other.close()
                store.db.close()


if __name__ == "__main__":
    unittest.main()
