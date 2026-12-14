import unittest
from datetime import date
from email.message import EmailMessage
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from zipfile import ZipFile
from xml.etree import ElementTree as ET
from docx import Document
from wallfice.office import actions, assistant, catalog, sync
from wallfice.readers.files import read_bytes
from wallfice.storage.workspace import Workspace

INVOICE = """Faktura VAT nr FV/77/2026
Transport z Gdyni do Łodzi.
Data wystawienia: 15.11.2026
Termin płatności: 10.12.2026
Do zapłaty: 1 230,50 PLN"""
TODAY = date(2026, 12, 8)


def mail(
    text="Czy potwierdzisz termin dostawy?",
    subject="Dostawa paczek",
    sender="Ola <ola@example.test>",
    attach=None,
):
    msg = EmailMessage()
    msg["From"] = sender
    msg["To"] = "biuro@example.test"
    msg["Subject"] = subject
    msg["Date"] = "Tue, 8 Dec 2026 10:00:00 +0100"
    msg.set_content(text)
    if attach:
        msg.add_attachment(
            attach,
            maintype="application",
            subtype="octet-stream",
            filename="rachunek.txt",
        )
    return msg.as_bytes()


class Mailbox:
    def __init__(self):
        self.items = {1: (mail(), 9, False)}
        self.calls = []
        self.epoch = b"52"
        self.readonly = None
        self.fail = False

    def login(self, *a):
        return "OK", []

    def list(self):
        return "OK", [b'(\\HasNoChildren \\All) "/" "[Gmail]/Wszystkie"']

    def select(self, name, readonly=False):
        assert name == b'"[Gmail]/Wszystkie"'
        self.readonly = readonly
        return "OK", [b"1"]

    def response(self, name):
        return name, [self.epoch]

    def uid(self, cmd, *args):
        self.calls.append((cmd, *args))
        if cmd == "SEARCH":
            return "OK", [" ".join(map(str, self.items)).encode()]
        raw, thread, sent = self.items[int(args[0])]
        if args[1].startswith("(RFC822.SIZE"):
            return "OK", [
                f"8 (RFC822.SIZE {len(raw)} X-GM-THRID {thread} X-GM-LABELS (".encode()
                + (b"\\Sent" if sent else b"")
                + b"))"
            ]
        assert args[1] == "(BODY.PEEK[])"
        if self.fail:
            raise OSError("przerwane połączenie")
        return "OK", [(b"1 (BODY[]", raw), b")"]

    def logout(self):
        return "BYE", []


class OfficeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.store = Workspace(self.root / "db")
        self.p = self.store.new_project("Biuro")
        self.files = self.root / "dokumenty"
        self.files.mkdir()

    def tearDown(self):
        self.store.db.close()
        self.tmp.cleanup()

    def config(self, kind, value):
        return catalog.subscribe(self.store.db, self.p, kind, str(value))

    def src(self, i):
        return self.store.db.execute(
            "SELECT * FROM office_inputs WHERE id=?", (i,)
        ).fetchone()

    def ingest(self, name, data):
        self.store.ingest(
            self.p, read_bytes(name, data.encode() if isinstance(data, str) else data)
        )

    def test_folder_changes_removal_resume_and_projects(self):
        i = self.config("folder", self.files)
        path = self.files / "rachunek.txt"
        path.write_text(INVOICE, encoding="utf-8")
        run = lambda: sync.folders(
            self.store, self.src(i), lambda: False, lambda _: None
        )
        run()
        run()
        self.assertEqual(len(self.store.sources(self.p)), 1)
        path.write_text(INVOICE.replace("1 230,50", "2 051,88"), encoding="utf-8")
        run()
        a = actions.command(
            self.store,
            self.p,
            "Zrób tabelę faktur za transport z listopada 2026",
            TODAY,
        )
        self.assertEqual([r.values[1] for r in a.rows], [2051.88])
        self.assertEqual(len(self.store.sources(self.p)), 2)
        self.assertEqual(
            actions.suggestions(self.store, self.store.new_project("Inny"), TODAY), []
        )
        path.unlink()
        run()
        self.assertEqual(actions.suggestions(self.store, self.p, TODAY), [])
        self.store.db.close()
        self.store = Workspace(self.root / "db")
        self.assertEqual(len(self.store.sources(self.p)), 2)

    def test_imap_archive_incremental_reply_deleted_and_epoch(self):
        i = self.config("gmail", "biuro@example.test")
        box = Mailbox()

        def run():
            sync.gmail(
                self.store,
                self.src(i),
                "test",
                lambda: False,
                lambda _: None,
                connect=lambda: box,
            )

        run()
        run()
        self.assertTrue(box.readonly)
        self.assertEqual(sum(call[-1] == "(BODY.PEEK[])" for call in box.calls), 1)
        self.assertTrue(
            any(
                a.kind == "reply"
                for a in actions.suggestions(self.store, self.p, TODAY)
            )
        )
        box.items[2] = (
            mail("Potwierdzam dostawę.", sender="biuro@example.test"),
            9,
            True,
        )
        run()
        self.assertFalse(
            any(
                a.kind == "reply"
                for a in actions.suggestions(self.store, self.p, TODAY)
            )
        )
        count = len(self.store.sources(self.p))
        box.epoch = b"53"
        run()
        self.assertEqual(count, len(self.store.sources(self.p)))
        box.items = {}
        run()
        self.assertEqual(actions.suggestions(self.store, self.p, TODAY), [])

    def test_interrupt_resume_and_disconnected_folder(self):
        i = self.config("gmail", "biuro@example.test")
        box = Mailbox()
        box.fail = True
        with self.assertRaises(OSError):
            sync.gmail(
                self.store,
                self.src(i),
                "test",
                lambda: False,
                lambda _: None,
                connect=lambda: box,
            )
        self.assertEqual(len(self.store.sources(self.p)), 0)
        box.fail = False
        sync.gmail(
            self.store,
            self.src(i),
            "test",
            lambda: False,
            lambda _: None,
            connect=lambda: box,
        )
        self.assertEqual(len(self.store.sources(self.p)), 1)
        folder = self.config("folder", self.files)
        (self.files / "r.txt").write_text(INVOICE, encoding="utf-8")
        sync.folders(self.store, self.src(folder), lambda: False, lambda _: None)
        self.files.rename(self.root / "offline")
        with self.assertRaises(OSError):
            sync.folders(self.store, self.src(folder), lambda: False, lambda _: None)
        self.assertTrue(
            any(a.kind == "invoice" for a in actions.actions(self.store, self.p, TODAY))
        )

    def test_invoice_duplicates_filters_deadline_export_and_citation(self):
        self.ingest("transport.txt", INVOICE)
        self.ingest("wątek.eml", mail(attach=INVOICE.encode()))
        self.ingest(
            "inna.txt", INVOICE.replace("Transport", "Meble").replace("FV/77", "FV/78")
        )
        self.ingest(
            "stara.txt", INVOICE.replace("15.11.", "15.10.").replace("FV/77", "FV/79")
        )
        self.assertEqual(len(actions.suggestions(self.store, self.p, TODAY)), 3)
        data = actions.command(
            self.store,
            self.p,
            "Zrób tabelę faktur za transport z listopada 2026",
            TODAY,
        )
        self.assertEqual(len(data.rows), 1)
        r = data.rows[0]
        self.assertEqual(r.values[0], "FV/77/2026")
        self.assertEqual(r.values[1], 1230.50)
        self.assertIn(r.quote, self.store.source(r.sid)["parts"][r.idx]["text"])
        out = self.root / "test.xlsx"
        actions.save_result(out, data)
        with ZipFile(out) as book:
            sheet = ET.fromstring(book.read("xl/worksheets/sheet1.xml"))
            ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
            self.assertIn("1230.5", [v.text for v in sheet.findall(".//m:v", ns)])
        date_task = next(
            a for a in actions.actions(self.store, self.p, TODAY) if a.kind == "dates"
        )
        self.assertTrue(all("Termin płatności" in r.quote for r in date_task.rows))
        reply = next(
            a for a in actions.actions(self.store, self.p, TODAY) if a.kind == "reply"
        )
        path = self.root / "szkic.docx"
        actions.save_result(path, reply, "Potwierdzam poniedziałek.")
        self.assertTrue(
            any(
                "Potwierdzam poniedziałek." in v.text for v in Document(path).paragraphs
            )
        )
        actions.dismiss(self.store, self.p, reply)
        self.assertNotIn(
            reply.fingerprint,
            {a.fingerprint for a in actions.suggestions(self.store, self.p, TODAY)},
        )

    def test_html_mail_request_and_generated_answer_guard(self):
        m = EmailMessage()
        m["Subject"] = "Odbiór"
        m.set_content(
            "<html><script>noise</script><p>Czy potwierdzisz odbiór monitora?</p></html>",
            subtype="html",
        )
        self.ingest("poczta.eml", m.as_bytes())
        self.assertTrue(actions.retrieve(self.store, self.p, "monitor"))
        self.assertFalse(actions.retrieve(self.store, self.p, "noise"))
        self.assertEqual(
            actions.suggestions(self.store, self.p, TODAY)[0].kind, "reply"
        )

        class Model:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                pass

            def ask(self, instruction, data, schema, budget):
                return {
                    "items": [
                        dict(
                            text="Sprawdzić odbiór monitora",
                            source=1,
                            quote="odbiór monitora",
                        ),
                        dict(text="Niepoparte", source=1, quote="300 PLN"),
                    ]
                }

        result = assistant.run(self.store, self.p, "Co z monitorem?", Model, Event())
        self.assertEqual(
            [r.values for r in result.rows], [["Sprawdzić odbiór monitora"]]
        )

    def test_price_correction_ambiguous_invoice_and_paid(self):
        self.ingest(
            "oferta.txt", "Lotus | Oferta LT-4\nCena: 140 PLN netto miesięcznie."
        )
        self.ingest(
            "nowa.eml", mail("Cena: 110 PLN netto miesięcznie.", "Korekta oferty LT-4")
        )
        self.ingest(
            "dwie.txt", "Faktura VAT nr D/11\nDo zapłaty: 5 PLN\nDo zapłaty: 8 PLN"
        )
        self.ingest("oplacona.txt", INVOICE + "\nStatus: opłacona")
        all_ = actions.actions(self.store, self.p, TODAY)
        self.assertEqual(
            next(a for a in all_ if a.kind == "offers").rows[0].values[2:5],
            [110, "miesiąc", 1320],
        )
        offer = next(a for a in all_ if a.kind == "offers").rows[0]
        self.assertEqual(offer.values[1], "Lotus")
        self.assertEqual(offer.values[-1], 140)
        self.assertIn("140", offer.original.quote)
        self.assertTrue(any(a.kind == "check" for a in all_))
        self.assertFalse(any(a.kind == "dates" for a in all_))

    def test_gui_suggestions_custom_and_source(self):
        from PySide6.QtWidgets import QApplication, QDialog, QTableWidget
        from PySide6.QtCore import QTimer
        from wallfice.ui.window import Window

        app = QApplication.instance() or QApplication([])
        self.ingest("oferta.txt", INVOICE.replace("10.12.2026",date.today().strftime("%d.%m.%Y")))
        self.ingest("mail.eml", mail())
        w = Window(self.store, dashboard=True, project=self.p)
        w.office.timer.stop()
        w.show()
        try:
            self.assertEqual(w.views.currentIndex(), 0)
            self.assertGreaterEqual(len(w.office.cards), 2)
            result = {}

            def inspect():
                dlg = app.activeModalWidget()
                if isinstance(dlg, QDialog):
                    grid = dlg.findChild(QTableWidget)
                    result["rows"] = grid.rowCount()
                    result["val"] = grid.item(0, 0).text() if grid.rowCount() else ""
                    dlg.accept()

            w.office.prompt.setText("Tabela faktur za transport z listopada 2026")
            QTimer.singleShot(35, inspect)
            w.office.execute()
            self.assertEqual(result, {"rows": 1, "val": "FV/77/2026"})
        finally:
            w.close()
            app.processEvents()

    def test_spreadsheets_and_csv_attached(self):
        from io import BytesIO
        from openpyxl import Workbook

        out = BytesIO()
        book = Workbook()
        sheet = book.active
        sheet.title = "Dostawy"
        sheet.append(["Zlecenie", "Miasto"])
        sheet.append(["M-88", "Wrocław"])
        book.save(out)
        self.ingest("magazyn.xlsx", out.getvalue())
        self.ingest("trasy.csv", "Miasto;Kierowca\nKłodzko;Olek")
        self.assertIn(
            "wiersz 2", actions.retrieve(self.store, self.p, "Wrocław")[0].label
        )
        self.assertIn("Olek", actions.retrieve(self.store, self.p, "Kłodzko")[0].quote)
        message = EmailMessage()
        message.set_content("Przesyłam arkusz")
        message.add_attachment(
            out.getvalue(),
            maintype="application",
            subtype="octet-stream",
            filename="plan.xlsx",
        )
        self.ingest("plan.eml", message.as_bytes())
        self.assertTrue(
            any(
                "plan.xlsx" in r.label
                for r in actions.retrieve(self.store, self.p, "Wrocław")
            )
        )

    def test_large_mailbox_queue_resumes_and_prioritises_new_mail(self):
        class Large(Mailbox):
            def select(self, name, readonly=False):
                super().select(name, readonly)
                return "OK", [str(2000 + len(self.items)).encode()]

            def uid(self, cmd, *args):
                if cmd == "SEARCH" and args[-1] != "ALL":
                    self.calls.append((cmd, *args))
                    self.assert_incremental = True
                    return "OK", [
                        " ".join(
                            str(k)
                            for k in self.items
                            if k >= int(args[-1].split(":")[0])
                        ).encode()
                    ]
                return super().uid(cmd, *args)

        i = self.config("gmail", "biuro@example.test")
        b = Large()
        b.items = {
            3: (mail(subject="Stara"), 3, False),
            4: (mail(subject="Nowa"), 4, False),
        }
        run = lambda: sync.gmail(
            self.store,
            self.src(i),
            "test",
            lambda: False,
            lambda _: None,
            limit=1,
            connect=lambda: b,
        )
        self.assertTrue(run())
        b.items[5] = (mail(subject="Najnowsza"), 5, False)
        self.assertTrue(run())
        self.assertTrue(b.assert_incremental)
        self.assertEqual(self.store.sources(self.p)[-1]["name"], "Najnowsza.eml")
        self.assertFalse(run())
        self.assertEqual(len(self.store.sources(self.p)), 3)

    def test_timer_indexes_a_folder_on_start_and_again_after_a_change(self):
        from time import monotonic
        from PySide6.QtWidgets import QApplication
        from PySide6.QtTest import QTest
        from wallfice.ui.window import Window

        app = QApplication.instance() or QApplication([])
        self.config("folder", self.files)
        path = self.files / "rachunek.txt"
        path.write_text(INVOICE, encoding="utf-8")
        w = Window(self.store, dashboard=True, project=self.p)
        w.show()

        def wait(count):
            until = monotonic() + 8
            while monotonic() < until:
                QTest.qWait(20)
                if len(self.store.sources(self.p)) == count and w.office.job is None:
                    return
            self.fail("Background import did not finish")

        try:
            wait(1)
            path.write_text(INVOICE.replace("1 230,50", "1 299,00"), encoding="utf-8")
            w.office.schedule(10)
            wait(2)
            result = actions.command(self.store,self.p,"Zrób tabelę faktur",TODAY)
            self.assertEqual([r.values[1] for r in result.rows], [1299.0])
        finally:
            w.close()
            app.processEvents()
