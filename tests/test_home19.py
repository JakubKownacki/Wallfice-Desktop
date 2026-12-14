"""Release workflows through the desktop, actual files and background scheduler."""
from email.message import EmailMessage
from io import BytesIO
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import time
import unittest
from unittest.mock import patch

from docx import Document
from openpyxl import load_workbook
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QFileDialog, QPushButton

from wallfice.editors import pdf
from wallfice.office import backup, catalog, guidance, inbox, memory, organizer, sync
from wallfice.storage.workspace import Workspace
from wallfice.ui.inbox import Inbox, Reply
from wallfice.ui.office import SyncJob
from wallfice.ui.simple_home import HelpDialog, PdfText, SortDialog
from wallfice.ui.window import Window


class Flow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.temp = TemporaryDirectory()
        self.base = Path(self.temp.name)
        self.store = Workspace(self.base/"profil")
        self.p = self.store.new_project("Biuro")
        self.folder = self.base/"Dokumenty"
        self.folder.mkdir()
        self.windows = []

    def tearDown(self):
        for window in reversed(self.windows):
            window.close()
        self.store.db.close()
        self.temp.cleanup()

    def desktop(self):
        w = Window(self.store,dashboard=True,project=self.p)
        w.office.timer.stop()
        w.show()
        self.windows.append(w)
        return w.office

    def write(self, name, text):
        path = self.folder/name
        path.write_text(text, encoding="utf-8")
        return path

    def index(self):
        ident = catalog.subscribe(self.store.db,self.p,"folder",str(self.folder))
        row = self.store.db.execute("SELECT * FROM office_inputs WHERE id=?",(ident,)).fetchone()
        while sync.folders(self.store,row,lambda:False,lambda *_:None):
            pass

    def message(self, subject, body):
        mail = EmailMessage()
        mail["Subject"],mail["From"],mail["To"] = subject, "klient@example.test", "biuro@example.test"
        mail.set_content(body)
        path = self.base/"Pytanie.eml"
        path.write_bytes(mail.as_bytes())
        self.store.import_path(self.p,path)
        return inbox.messages(self.store,self.p)[0][0]

    def wait_dialog(self, dlg):
        end = time.monotonic()+6
        while dlg.worker and time.monotonic()<end:
            self.app.processEvents()
            time.sleep(.005)
        self.assertIsNone(dlg.worker, "Worker did not finish")

    def test_move_preview_collision_undo_no_repeat(self):
        f = self.write("Faktura_17.pdf","nowa")
        old = self.folder/organizer.OUTPUT/"Faktury"/f.name
        old.parent.mkdir(parents=True)
        old.write_text("poprzednia")
        self.write("gra.exe","pomiń")
        (self.folder/"inne").mkdir()
        self.write("inne/stara.pdf","pomiń")
        organizer.configure(self.store,self.p,self.folder)
        plans = organizer.preview(self.store,self.p)
        self.assertEqual([(i.name,i.group) for i in plans],[(f.name,"Faktury")])
        self.assertTrue(f.exists())
        self.assertEqual(organizer.apply(self.store,self.p,plans).count,1)
        self.assertEqual((old.parent/"Faktura_17 (2).pdf").read_text(),"nowa")
        self.assertEqual(old.read_text(),"poprzednia")
        self.assertEqual(organizer.undo(self.store,self.p).count,1)
        self.assertEqual(f.read_text(),"nowa")
        self.assertFalse(organizer.preview(self.store,self.p))
        f.write_text("kolejna wersja")
        self.assertEqual(len(organizer.preview(self.store,self.p)),1)

    def test_changed_files_are_kept_at_both_locations(self):
        f = self.write("Umowa.txt","oryginalna")
        organizer.configure(self.store,self.p,self.folder)
        plan = organizer.preview(self.store,self.p)
        f.write_text("nowa wersja")
        self.assertEqual(organizer.apply(self.store,self.p,plan).errors,1)
        self.assertEqual(organizer.apply(self.store,self.p).count,1)
        target = self.folder/organizer.OUTPUT/"Umowy"/f.name
        target.write_text("edytowana")
        self.assertEqual(organizer.undo(self.store,self.p).errors,1)
        self.assertEqual(target.read_text(),"edytowana")
        target.write_text("nowa wersja")
        f.write_text("zajęta nazwa")
        self.assertEqual(organizer.undo(self.store,self.p).errors,1)
        self.assertEqual(f.read_text(),"zajęta nazwa")

    def test_automatic_sort_runs_only_after_opt_in_and_survives_restart(self):
        f = self.write("Oferta 22.txt","Kosztorys dla biura")
        organizer.configure(self.store,self.p,self.folder)
        def run():
            job=SyncJob(self.store.home,{},None)
            job.run()
            self.assertFalse(job.error,job.error)
        run()
        self.assertTrue(f.exists())
        organizer.configure(self.store,self.p,self.folder,True)
        run()
        self.assertTrue(f.exists())  # files still being written are deferred
        old = time.time()-120
        os.utime(f,(old,old))
        run()
        self.assertFalse(f.exists())
        self.assertTrue((self.folder/organizer.OUTPUT/"Oferty"/f.name).is_file())
        other = self.store.new_project("Druga firma")
        with self.assertRaises(ValueError):
            organizer.configure(self.store,other,self.folder,True)
        archive = self.base/"Kopia.zip"
        backup.create(self.store,archive)
        other_store = Workspace(backup.restore(self.base/"Przywrócona",archive))
        try:
            self.assertFalse(organizer.settings(other_store,self.p))
        finally:
            other_store.db.close()

    def test_source_links_and_interrupted_move(self):
        f = self.write("Notatka.txt","materiał")
        organizer.configure(self.store,self.p,self.folder)
        with patch.object(organizer,"state",side_effect=RuntimeError("test")):
            with self.assertRaises(RuntimeError):
                organizer.apply(self.store,self.p)
        self.assertFalse(f.exists())
        self.assertEqual(organizer.undo(self.store,self.p).count,1)
        self.assertEqual(f.read_text(),"materiał")
        with self.assertRaises(ValueError):
            organizer.configure(self.store,self.p,self.store.home)

    @unittest.skipIf(os.name=="nt","Creating symlinks requires a Windows developer capability")
    def test_directory_link_and_source_link_are_never_followed(self):
        elsewhere=self.base/"Inne"
        elsewhere.mkdir()
        original=elsewhere/"Umowa.txt"
        original.write_text("obca")
        (self.folder/original.name).symlink_to(original)
        self.write("lokalny.txt","lokalny")
        (self.folder/organizer.OUTPUT).symlink_to(elsewhere,target_is_directory=True)
        organizer.configure(self.store,self.p,self.folder)
        self.assertEqual([x.name for x in organizer.preview(self.store,self.p)],["lokalny.txt"])
        self.assertEqual(organizer.apply(self.store,self.p).errors,1)
        self.assertEqual(list(elsewhere.iterdir()),[original])

    def test_folder_to_suggestion_source_then_restore_manual_draft(self):
        self.write("Serwis PX-42.txt","Karta PX-42\nAdres serwisu: Lipowa 8, Kraków")
        self.index()
        sid = self.message("Serwis PX-42","Jaki jest adres serwisu?")
        office=self.desktop()
        reader=Inbox(office,sid)
        reply=Reply(reader,sid)
        self.assertIn("Lipowa 8",reply.body.toPlainText())
        self.assertEqual(reply.refs[0]["name"],"Serwis PX-42.txt")
        self.assertIn("Lipowa 8",reply.proof.currentText())
        reply.body.setPlainText("Moja odpowiedź po rozmowie.")
        reply.close()
        reopened=Reply(reader,sid)
        self.assertEqual(reopened.body.toPlainText(),"Moja odpowiedź po rozmowie.")
        reopened.close()
        reader.close()

    def test_specific_address_price_and_procedure_from_indexed_file(self):
        self.write("Instrukcja PX-42.txt","Adres dostawy: Leśna 4\nCena netto: 40 PLN\nAby zresetować licznik, przytrzymaj START przez pięć sekund.")
        self.index()
        sid=self.message("PX-42","Jaki jest adres serwisu?")
        text,refs,_=guidance.reply_suggestion(self.store,self.p,sid)
        self.assertNotIn("Leśna 4",text)
        self.assertEqual(refs,[])
        src=self.store.source(sid)
        facts,refs=guidance.documented_field(self.store,self.p,src,"Jaka jest cena netto?")
        self.assertIn("40 PLN",facts[0])
        facts,refs=guidance.documented_field(self.store,self.p,src,"Jak zresetować licznik?")
        self.assertIn("START",facts[0])
        self.assertEqual(refs[0]["name"],"Instrukcja PX-42.txt")

    def test_conflicting_general_policy_and_project_isolation(self):
        self.write("Regulamin firmy.txt","Termin zwrotu: 14 dni")
        self.index()
        sid=self.message("Pytanie","Jaki jest termin zwrotu?")
        text,refs,_=guidance.reply_suggestion(self.store,self.p,sid)
        self.assertIn("14 dni",text)
        self.assertEqual(len(refs),1)
        self.write("Zasady ogólne.txt","Termin zwrotu: 30 dni")
        self.index()
        text,refs,_=guidance.reply_suggestion(self.store,self.p,sid)
        self.assertIn("różne informacje",text)
        self.assertNotIn("14 dni",text)
        self.assertEqual(len(refs),2)
        other=self.store.new_project("Inny")
        with self.assertRaises(ValueError):
            guidance.reply_suggestion(self.store,other,sid)
        self.assertFalse(guidance.find_material(self.store,other,"termin zwrotu"))

    def test_no_evidence_does_not_invent(self):
        self.write("Losowa umowa.txt","Adres serwisu: Polna 31")
        self.index()
        sid=self.message("PX-901","Proszę o adres serwisu.")
        text,refs,hint=guidance.reply_suggestion(self.store,self.p,sid)
        self.assertFalse(refs)
        self.assertNotIn("Polna",text)
        self.assertIn("Brak potwierdzenia",hint)
        self.assertIn("Dzień dobry",text)

    def test_search_for_instructions_procedure_and_real_source(self):
        self.write("Procedura.txt","Przy reklamacji należy zachować numer zgłoszenia.")
        self.index()
        office=self.desktop()
        dialog=HelpDialog(office.simple)
        dialog.query.setText("Jak zrobić kosztorys?")
        dialog.search()
        self.wait_dialog(dialog)
        self.assertEqual(dialog.task[2],"estimate")
        dialog.query.setText("numer zgłoszenia")
        dialog.search()
        self.wait_dialog(dialog)
        self.assertIn("numer zgłoszenia",dialog.entries[0].quote)
        self.assertTrue(dialog.open.isEnabled())
        dialog.close()

    def test_sort_dialog_preview_move_and_undo(self):
        f=self.write("Oferty.txt","Moje oferty")
        office=self.desktop()
        dlg=SortDialog(office.simple)
        with patch.object(QFileDialog,"getExistingDirectory",return_value=str(self.folder)):
            dlg.choose()
        self.wait_dialog(dlg)
        self.assertEqual(dlg.list.count(),1)
        self.assertTrue(f.exists())
        dlg.move.click()
        self.wait_dialog(dlg)
        self.assertFalse(f.exists())
        dlg.back.click()
        self.wait_dialog(dlg)
        self.assertTrue(f.exists())
        self.assertFalse(dlg.move.isEnabled())
        office.timer.stop()
        dlg.close()

    def test_first_launch_exports_new_word_and_excel_files(self):
        office=self.desktop()
        self.assertIs(office.pages.currentWidget(),office.simple)
        def export(kind, button):
            out=self.base/("Utworzony."+kind)
            errors=[]
            def save():
                dialog=self.app.activeModalWidget()
                try:
                    with patch.object(QFileDialog,"getSaveFileName",return_value=(str(out),"")):
                        if kind=="xlsx":
                            model=dialog.tabs.currentWidget().model()
                            model.setData(model.index(0,0),'Wynik')
                            dialog.download()
                        else:
                            dialog.edit.setPlainText("Nowe pismo")
                            dialog.export()
                except Exception as exc:
                    errors.append(exc)
                finally:
                    dialog.accept()
            QTimer.singleShot(0,save)
            next(b for b in office.simple.findChildren(QPushButton) if b.text()==button).click()
            self.assertFalse(errors,errors)
            self.assertTrue(out.is_file())
            return out
        doc=export("docx","Dokument DOCX")
        self.assertIn("Nowe pismo",[p.text for p in Document(doc).paragraphs])
        book=export("xlsx","Arkusz XLSX")
        self.assertEqual(load_workbook(book).active["A1"].value,"Wynik")
        export("xlsx","Arkusz XLSX")
        self.assertEqual(self.store.db.execute("SELECT COUNT(*) FROM sheet_drafts WHERE project=?",(self.p,)).fetchone()[0],2)

    def test_long_pdf_text_from_simple_desktop(self):
        office=self.desktop()
        form=PdfText(office.simple)
        form.title.setText("Pismo <test>")
        form.body.setPlainText("\n".join(f"Zażółć gęślą jaźń {i}" for i in range(120)))
        out=self.base/"Pismo.pdf"
        def save():
            editor=self.app.activeModalWidget()
            with patch.object(QFileDialog,"getSaveFileName",return_value=(str(out),"")):
                editor.export()
            editor.accept()
        QTimer.singleShot(0,save)
        form.continue_edit()
        parsed=pdf.reader(out.read_bytes())
        self.assertGreater(len(parsed.pages),1)
        self.assertIn("119",parsed.pages[-1].extract_text())
