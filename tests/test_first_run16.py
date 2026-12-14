"""First-run tests with a real folder and local files. Google consent is simulated."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import shutil
import unittest
from unittest.mock import patch

from openpyxl import load_workbook
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication,QFileDialog,QDialog
from wallfice.storage.workspace import Workspace
from wallfice.office.folder_index import folders
from wallfice.ui.window import Window
from wallfice.ui.sheet_editor import SheetEditor
from wallfice.ui.mail_connect import MailAccess,configured_client
from wallfice.sheets.workspace import estimate_draft

ROOT=Path(__file__).resolve().parents[1]
OFFER=ROOT/"examples/Kosztorys-0.14/Oferta-remontu-biura.csv"


class FirstRunTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])

    def setUp(self):
        self.temp=TemporaryDirectory()
        self.path=Path(self.temp.name)
        self.store=Workspace(self.path/"profil")
        self.project=self.store.new_project("Moje biuro")
        self.window=Window(self.store,dashboard=True,project=self.project)
        self.window.show()
        self.office=self.window.office
        self.office.timer.stop()
        self.office.pages.setCurrentIndex(1)  # legacy first-cost-estimate screen
        self.panel=self.office.first_run

    def tearDown(self):
        self.office.timer.stop()
        self.window.close()
        self.store.db.close()
        self.temp.cleanup()

    def test_folder_to_download_and_reopen_setup(self):
        self.assertTrue(self.panel.isVisible())
        root=self.path/"Oferty"
        root.mkdir()
        shutil.copyfile(OFFER,root/OFFER.name)
        with patch.object(QFileDialog,"getExistingDirectory",return_value=str(root)):
            self.panel.folder_button.click()
            self.office.timer.stop()
        src=self.store.db.execute("SELECT * FROM office_inputs WHERE project=?",(self.project,)).fetchone()
        self.assertEqual(src["address"],str(root))
        self.assertFalse(self.panel.estimate_button.isEnabled())
        folders(self.store,src,lambda:False,lambda *_:None)
        self.office.refresh()
        self.assertTrue(self.panel.estimate_button.isEnabled())
        self.assertIn("1.",self.panel.message.text())
        out=self.path/"Pierwszy.xlsx"
        errors=[]
        def download():
            dlg=self.app.activeModalWidget()
            try:
                self.assertIsInstance(dlg,SheetEditor)
                with patch.object(QFileDialog,"getSaveFileName",return_value=(str(out),"")):
                    dlg.download()
            except Exception as exc:
                errors.append(exc)
            finally:
                dlg.close()
        QTimer.singleShot(0,download)
        self.panel.estimate_button.click()
        if errors: raise errors[0]
        self.assertEqual(load_workbook(out,data_only=True)["Podsumowanie"]["F5"].value,1645)
        self.assertFalse(self.panel.isVisible())
        self.office.refresh()
        self.assertFalse(self.panel.isVisible())
        self.panel.reopen()
        self.assertTrue(self.panel.isVisible())
        self.panel.dismiss()
        self.window.project=self.store.new_project("Nowy projekt")
        self.window.refresh()
        self.assertTrue(self.panel.isVisible())

    def test_cancel_invalid_folder_and_empty_result(self):
        for selected in ("",str(self.store.home)):
            with patch.object(QFileDialog,"getExistingDirectory",return_value=selected):
                self.panel.folder()
        self.assertEqual(self.store.db.execute("SELECT count(*) FROM office_inputs").fetchone()[0],0)
        self.assertIn("poza katalogiem",self.panel.message.text())
        with self.assertRaisesRegex(ValueError,"brak pozycji"):
            estimate_draft(self.store,self.project,"Zrób kosztorys",require_rows=True)
        self.assertEqual(self.store.db.execute("SELECT count(*) FROM sheet_drafts").fetchone()[0],0)

    def test_defaults_do_not_interrupt_existing_project(self):
        self.store.import_path(self.project,OFFER)
        self.office.refresh()
        self.assertFalse(self.panel.isVisible())
        self.panel.reopen()
        self.assertTrue(self.panel.estimate_button.isEnabled())

    def test_password_option_without_publisher_account(self):
        with patch("wallfice.ui.mail_connect.configured_client",return_value=None):
            d=MailAccess(self.window,self.office,self.project)
            d.show()
            self.assertTrue(d.password.isVisible())
            d.email.setText("tester@example.com")
            d.password.setText("short")
            d.connect_password()
            self.assertIsNone(d.source_id)
            d.password.setText("aaaa bbbb cccc dddd")
            d.remember.setChecked(False)
            d.connect_password()
            saved=self.store.db.execute("SELECT kind,secret FROM office_inputs WHERE id=?",(d.source_id,)).fetchone()
            self.assertEqual((saved[0],saved[1]),("gmail",None))
            self.assertEqual(self.office.sessions[d.source_id],"aaaabbbbccccdddd")
            self.assertEqual(d.password.text(),"")

    def test_publisher_consent_and_cancel(self):
        cfg=self.path/"desktop.json"
        cfg.write_text(json.dumps({"installed":{"client_id":"test.apps.googleusercontent.com","client_secret":"example"}}))
        with patch("wallfice.ui.mail_connect.CLIENT_FILE",cfg):
            self.assertEqual(configured_client(self.store.db)["client_id"],"test.apps.googleusercontent.com")
            def authorize(params,stop,progress):
                progress("Zgoda testowa")
                return "alice@example.com","test-refresh"
            with patch("wallfice.office.google_mail.authorize",side_effect=authorize) as run:
                d=MailAccess(self.window,self.office,self.project)
                self.assertEqual(d.exec(),QDialog.DialogCode.Accepted)
                self.assertEqual(run.call_count,1)
                row=self.store.db.execute("SELECT project,address,kind FROM office_inputs WHERE id=?",(d.source_id,)).fetchone()
                self.assertEqual(tuple(row),(self.project,"alice@example.com","google"))
                self.assertIsNotNone(self.store.db.execute("SELECT 1 FROM work_oauth WHERE input=?",(d.source_id,)).fetchone())
            calls=self.store.db.total_changes
            d=MailAccess(self.window,self.office,self.project)
            d.reject()
            self.app.processEvents()
            self.assertIsNone(d.worker)
            self.assertEqual(self.store.db.total_changes,calls)
