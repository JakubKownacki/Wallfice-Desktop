from io import BytesIO
from unittest import TestCase
from unittest.mock import patch
from types import SimpleNamespace
from pathlib import Path
from tempfile import TemporaryDirectory
from PySide6.QtWidgets import QApplication, QWidget, QPushButton
from docx import Document
from pypdf import PdfReader
from wallfice.ui.design.creation import route
from wallfice.ui.document_editor import WordEditor, PdfEditor
from wallfice.ui.sheet_editor import SheetEditor
from wallfice.ui.writer import Writer
from wallfice.storage.workspace import Workspace
from wallfice.sheets.workspace import estimate_draft
from wallfice.office import books


class Creation(TestCase):
    def test_explicit_target(self):
        for text, expected in [
            ('Napisz mi książkę o morzu w edytorze dokumentów','docx'),
            ('Napisz powieść w PDF','pdf'), ('Napisz książkę o porcie','writer'),
            ('Utwórz mi kosztorys remontu','xlsx'),
            ('Nie twórz kosztorysu',None), ('Szukaj książki',None),
            ('Napisz książkę i wyślij ją','clarify'),
            ('Napisz książkę w PDF i DOCX','clarify'),
            ('Napisz książkę i zrób kosztorys','clarify')]:
            self.assertEqual(route(text), expected, text)

    def test_copy_and_compact_editors(self):
        app=QApplication.instance() or QApplication([])
        with TemporaryDirectory() as home:
            w=QWidget()
            s=w.store=Workspace(Path(home)/'profil')
            p=w.project=s.new_project('Studio')
            office=w.office=SimpleNamespace(w=w)
            b=books.new('„Pracownia”',n=3)
            for i,ch in enumerate(b['chapters']):
                ch['body']=f'Przystań numer {i}'
            books.init(s.db)
            books.save(s.db,b)
            writer=SimpleNamespace(s=SimpleNamespace(h=SimpleNamespace(w=w,ready_to_open=lambda:True)))
            editors=[]
            with patch('wallfice.ui.desktop.present',side_effect=lambda o,e: editors.append(e)):
                for kind in ('docx','pdf'):
                    Writer.to_editor(writer,kind,b)
            self.assertIsInstance(editors[0],WordEditor)
            self.assertIsInstance(editors[1],PdfEditor)
            self.assertIn('Przystań numer 2', '\n'.join(x.text for x in Document(BytesIO(books.export(b,'DOCX'))).paragraphs))
            self.assertGreaterEqual(len(PdfReader(BytesIO(books.export(b,'PDF'))).pages),3)
            self.assertEqual(books.load(s.db,b['id'])['chapters'][2]['body'],'Przystań numer 2')
            editors.append(SheetEditor(office,*estimate_draft(s,p,'Kosztorys remontu')))
            for e in editors:
                e.show()
                app.processEvents()
                if not isinstance(e,PdfEditor):
                    button=e.findChild(QPushButton,'moreTools')
                    self.assertFalse(e.ribbon.isVisible())
                    button.click()
                    self.assertTrue(e.ribbon.isVisible())
                    button.click()
                    self.assertFalse(e.ribbon.isVisible())
                e.close()
            s.db.close()
