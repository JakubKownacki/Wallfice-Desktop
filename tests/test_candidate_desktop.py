"""Desktop integrations with a disposable profile and fictional documents."""
import os
import json
import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile
from PySide6.QtWidgets import QApplication,QPushButton,QPlainTextEdit,QTableWidget,QListWidget,QInputDialog,QMessageBox
from PySide6.QtCore import QTimer
from PySide6.QtTest import QTest
from wallfice.__main__ import open_workspace,Window,active_home
from wallfice.office import hub,guard
from wallfice.office.assist_home import return_rows
from wallfice.ui import dom,utility,assist_home,launchpad

class Desktop(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])

    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        env=patch.dict(os.environ,WALLFICE_HOME=tmp.name)
        env.start()
        self.addCleanup(env.stop)
        self.store=open_workspace(self.root)
        self.addCleanup(self.store.db.close)
        guard.network(self.root,True)
        self.p=self.store.new_project('Próba')
        self.w=Window(self.store,dashboard=True,tabbed=True,project=self.p)
        self.w.office.timer.stop()
        self.h=dom.install(self.w,True)
        self.start=self.h.start
        self.w.show()
        QTest.qWait(20)
        self.addCleanup(self.w.close)

    def dialog(self,run,work):
        completed=[]
        errors=[]
        def execute():
            d=QApplication.activeModalWidget()
            try:
                work(d)
                completed.append(True)
            except Exception as error:
                errors.append(error)
            finally:
                if d and d.isVisible():
                    d.reject()
        QTimer.singleShot(30,execute)
        run()
        if errors:
            raise errors[0]
        self.assertEqual(completed,[True])

    @staticmethod
    def press(d,text):
        next(b for b in d.findChildren(QPushButton) if b.text()==text).click()

    def test_theme_and_scale_preferences(self):
        before=self.w.grab().toImage()
        with patch.object(QInputDialog,'getItem',return_value=('Nocny',True)):
            self.start.run('appearance')
        self.assertEqual(hub.get(self.store,0,'theme10'),'Nocny')
        self.assertNotEqual(self.w.grab().toImage(),before)
        with patch.object(QInputDialog,'getItem',return_value=('Powiększ tekst',True)):
            self.start.run('project_text_size')
        self.assertEqual(self.store.db.execute("SELECT value FROM office_prefs WHERE name='text_scale'").fetchone()[0],'110')

    def test_save_note_and_profile(self):
        def remember(d):
            d.findChild(QPlainTextEdit).setPlainText('Wrócić do planu')
            self.press(d,'Zapamiętaj bieżące karty i notatkę')
        self.dialog(lambda:self.start.run('tomorrow'),remember)
        self.assertEqual(json.loads(hub.get(self.store,self.p,'tomorrow_v1'))['note'],'Wrócić do planu')
        with patch.object(QInputDialog,'getItem',return_value=('Podstawowy',True)),patch.object(QMessageBox,'information'):
            self.start.run('project_profile')
        self.assertEqual((self.root/'active-profile.txt').read_text().strip(),'default')
        self.assertEqual(active_home(self.root),self.root)

    def test_new_archive_names_and_file_actions(self):
        files=[self.root/x for x in ('A.txt','B.txt')]
        for p in files:
            p.write_text(p.name)
        def rename(d):
            table=d.findChild(QTableWidget)
            for i in range(2):
                table.item(i,1).setText('Łódź '+str(i))
            self.press(d,'Zapisz ZIP')
        with patch.object(utility,'save',return_value=True) as saved:
            self.dialog(lambda:utility.rename(self.start,files),rename)
            with ZipFile(BytesIO(saved.call_args.args[-1])) as z:
                self.assertEqual(z.read('Łódź 0.txt'),b'A.txt')
                self.assertEqual(z.read('Łódź 1.txt'),b'B.txt')
        self.assertEqual([p.read_text() for p in files],['A.txt','B.txt'])
        self.assertEqual(launchpad.actions([Path('A.zip')]),['unzip','check'])
        self.assertIn('letters',launchpad.actions([Path('A.xlsx'),Path('B.docx')]))
        self.assertIn('captions',launchpad.actions([Path('A.mp4')]))

    def test_visit_and_return_dates(self):
        proof=self.root/'Paragon.txt'
        proof.write_text('Numer zamówienia Z-123\nTermin zwrotu: 15.01.2027',encoding='utf8')
        row=return_rows([proof],lambda:False,str)[0]
        self.assertEqual(row[1:3],('2027-01-15','Z-123'))
        def save(d):
            d.findChild(QPlainTextEdit).setPlainText('Sprawdzić numer')
            self.press(d,'Zapisz teczkę…')
        with patch.object(assist_home.QFileDialog,'getExistingDirectory',return_value=str(self.root)),patch.object(assist_home,'reveal'):
            self.dialog(lambda:assist_home.visit(self.start,[proof]),save)
        folder=next(self.root.glob('Wizyta-*'))
        self.assertIn('Sprawdzić numer',(folder/'Wizyta.txt').read_text('utf8'))
        self.assertEqual(proof.read_bytes(),(folder/'1-Paragon.txt').read_bytes())

    def test_storage_actual_size(self):
        hub.put(self.store,0,'site_scratch','X'*3600)
        def inspect(d):
            items=d.findChild(QListWidget)
            labels=[items.item(i).text() for i in range(items.count())]
            self.assertTrue(any('Szkic WWW' in text and '3.6 kB' in text for text in labels))
        self.dialog(lambda:self.start.run('storage'),inspect)

if __name__=='__main__':
    unittest.main(verbosity=2)
