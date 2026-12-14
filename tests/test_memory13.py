"""Regression cases for ranked local search, resumable indexing and the desktop entry point."""

from datetime import datetime, timezone
from email.message import EmailMessage
from io import BytesIO
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic
import unittest
from unittest.mock import patch

from PySide6.QtCore import QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFileDialog, QPushButton
from docx import Document
from openpyxl import Workbook

from wallfice.office import catalog, memory, sync
from wallfice.storage.workspace import Workspace
from wallfice.ui.window import Window


QUESTION = "Gdzie jest ostatnia wycena remontu?"


class ComputerMemory(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.base = Path(self.temp.name)
        self.root = self.base / "Zażółć"
        self.root.mkdir()
        self.home = self.base / "profil"
        self.store = Workspace(self.home)
        self.pid = self.store.new_project("Biuro")
        self.input = catalog.subscribe(self.store.db, self.pid, "folder", str(self.root))

    def tearDown(self):
        self.store.db.close()
        self.temp.cleanup()

    def scan(self, limit=35, stop=lambda: False):
        source = self.store.db.execute("SELECT * FROM office_inputs WHERE id=?", (self.input,)).fetchone()
        return sync.folders(self.store, source, stop, lambda _: None, limit)

    def find(self, question=QUESTION):
        return memory.search(self.store.db, self.pid, question)

    def letter(self, name, filename, data, subject="Potwierdzenie"):
        msg = EmailMessage()
        msg["Subject"], msg["From"], msg["To"] = subject, "Ola <ola@example.test>", "biuro@example.test"
        msg["Date"] = datetime(2026, 12, 4, 12, tzinfo=timezone.utc)
        msg.set_content("Przesyłam uzgodniony dokument.")
        msg.add_attachment(data, maintype="application", subtype="octet-stream", filename=filename)
        (self.root / name).write_bytes(msg.as_bytes())

    def test_latest_date_before_import_order_best_part_and_exact_related_mail(self):
        doc = Document()
        doc.add_paragraph("Informacje organizacyjne.")
        doc.add_paragraph("Wycena remontu recepcji wynosi 21 000 zł.")
        current = self.root / "AAA.docx"
        doc.save(current)
        old = self.root / "ZZZ.txt"
        old.write_text("Starsza wycena remontu.", encoding="utf-8")
        os.utime(current, (1742000000,1742000000))
        os.utime(old, (1692000000,1692000000))
        self.letter("list.eml","kosztorys.docx",current.read_bytes())
        self.letter("inna.eml","kosztorys.docx",b"odmienna zawartosc", "Inne ustalenia")
        self.scan()
        hits = self.find()
        self.assertEqual([h.name for h in hits], ["AAA.docx","ZZZ.txt"])
        hit = hits[0]
        self.assertEqual(hit.idx, 1)
        self.assertIn("Akapit 2", hit.label)
        self.assertEqual(Path(hit.location),current)
        self.assertIn("21 000",memory.evidence(self.store, hit, QUESTION).quote)
        self.assertEqual([m["subject"] for m in memory.related(self.store.db, self.pid, hit.digest)], ["Potwierdzenie"])
        mails = self.find("Znajdź mail z wyceną remontu")
        self.assertEqual([h.name for h in mails], ["list.eml"])
        self.assertIn("kosztorys.docx",mails[0].label)
        other = self.store.new_project("Inny")
        self.assertEqual(memory.search(self.store.db, other, QUESTION), [])
        self.assertEqual(memory.related(self.store.db, other, hit.digest), [])

    def test_search_spreadsheet_row_diacritics_and_path_alias(self):
        book = Workbook()
        sheet = book.active
        sheet.title = "Płatności"
        sheet.append(["Dostawca","Opis"])
        sheet.append(["Łódź","montaż żaluzji"])
        data = BytesIO()
        book.save(data)
        for name in ("A.xlsx","Arkusz-Łódź.xlsx"):
            (self.root / name).write_bytes(data.getvalue())
        self.scan()
        hit, = self.find("montaz zaluzji")
        self.assertEqual(hit.label,"Płatności, wiersz 2")
        alias, = self.find("arkusz lodz")
        self.assertEqual(alias.name, "Arkusz-Łódź.xlsx")
        (self.root / alias.name).unlink()
        self.scan()
        self.assertFalse(self.find("arkusz lodz"))
        self.assertEqual(len(self.find("montaz zaluzji")),1)

    def test_old_filename_after_rename_and_real_second_pdf_page_ocr(self):
        from pypdf import PdfReader, PdfWriter
        project_dir = Path(__file__).resolve().parents[1]
        writer = PdfWriter()
        writer.add_page(PdfReader(project_dir / "src/wallfice/resources/Oferta_B.pdf").pages[0])
        writer.add_page(PdfReader(project_dir / "examples/ocr/Oferta-skan.pdf").pages[0])
        old = self.root / "zabytkowy.pdf"
        with old.open("wb") as stream:
            writer.write(stream)
        self.scan()
        hit, = self.find("Pracownia Łąka")
        evt = memory.evidence(self.store, hit, "Pracownia Łąka")
        self.assertEqual(evt.label, "Strona 2 · OCR")
        self.assertIn("Pracownia",evt.quote)
        old.rename(self.root / "nowy.pdf")
        self.scan()
        self.assertFalse(self.find("zabytkowy"))
        self.assertEqual(self.find("nowy")[0].name,"nowy.pdf")

    def test_restart_resume_then_remove_and_replace(self):
        for i in range(8):
            sub = self.root / str(i)
            sub.mkdir()
            (sub / "notatka.txt").write_text(f"Kawiarnia numer {i}")
        self.assertTrue(self.scan(2))
        self.assertEqual(len(self.find("kawiarnia")),2)
        with self.assertRaises(InterruptedError):
            self.scan(2,lambda:True)
        self.store.db.close()
        self.store = Workspace(self.home)
        while self.scan(2):
            pass
        self.assertEqual(len(self.find("kawiarnia")),8)
        (self.root / "0/notatka.txt").unlink()
        (self.root / "1/notatka.txt").write_text("Magazyn")
        self.scan()
        self.assertEqual(len(self.find("kawiarnia")),6)
        self.assertEqual(len(self.find("magazyn")),1)
        with self.store.db:
            self.store.db.execute("DELETE FROM office_inputs WHERE id=?", (self.input,))
        self.assertFalse(self.find("magazyn"))

    def test_upgrade_v5_rebuilds_index_without_rereading_sources(self):
        (self.root / "oferta.txt").write_text("Wycena remontu.", encoding="utf-8")
        self.scan()
        db = self.store.db
        db.execute("DELETE FROM memory_text")
        db.execute("DELETE FROM memory_name")
        db.execute("PRAGMA user_version=5")
        db.commit()
        self.store.db.close()
        (self.root / "oferta.txt").unlink()
        self.store = Workspace(self.home)
        self.assertEqual(self.find()[0].name,"oferta.txt")
        self.assertEqual(self.find("oferta")[0].name,"oferta.txt")
        self.store.db.execute("VACUUM")
        self.assertEqual(len(self.find()),1)

    def test_desktop_folder_query_preview_and_mail(self):
        from wallfice.ui.memory import MemoryDialog
        app = QApplication.instance() or QApplication([])
        w = Window(self.store,dashboard=True,project=self.pid)
        w.show()
        w.office.timer.stop()
        (self.root / "kwota.txt").write_text("Wycena remontu 7200 PLN",encoding="utf-8")
        self.letter("ustalenia.eml","wizyta.txt",(self.root / "kwota.txt").read_bytes())
        errors = []

        def wait_until(check):
            until = monotonic()+10
            while not check() and monotonic() < until:
                QTest.qWait(20)
            self.assertTrue(check())

        def click(widget, name):
            next(b for b in widget.findChildren(QPushButton) if b.text()==name).click()

        def run():
            dlg = app.activeModalWidget()
            try:
                self.assertIsInstance(dlg, MemoryDialog)
                with patch.object(QFileDialog,"getExistingDirectory",return_value=str(self.root)):
                    click(dlg,"Dodaj folder")
                wait_until(lambda: bool(self.find()) and w.office.job is None)
                click(dlg,"Szukaj")
                wait_until(lambda: bool(dlg.hits) and dlg.worker is None)
                self.assertEqual(dlg.table.item(0,0).text(),"kwota.txt")
                self.assertIn("7200",dlg.proof.text.textCursor().selectedText())
                self.assertTrue(dlg.mail.isEnabled())
                def verify_mail():
                    child = app.activeModalWidget()
                    try:
                        self.assertIn("Potwierdzenie",child.windowTitle())
                    except AssertionError as exc:
                        errors.append(exc)
                    child.accept()
                QTimer.singleShot(0,verify_mail)
                click(dlg,"Otwórz powiązany mail")
            except Exception as exc:
                errors.append(exc)
            dlg.accept()

        try:
            w.office.prompt.setText(QUESTION)
            QTimer.singleShot(0,run)
            w.office.execute()
            if errors:
                raise errors[0]
        finally:
            w.close()
            app.processEvents()
