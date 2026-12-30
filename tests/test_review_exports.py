from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
import unittest
from PySide6.QtWidgets import QApplication
from wallfice.office import director
from pptx import Presentation
from pypdf import PdfReader
from docx import Document
from openpyxl import load_workbook

app=QApplication.instance() or QApplication([])

class Review(unittest.TestCase):
    def generate(self):
        return director.make(None,'AI: Prezentacja XLSX DOCX PDF HTML, styl literacki. Materiał: List: Treść do poprawy. Pierwsze zdanie.; Rower: Koło ma szprychy. Koło obraca się.',[],Event(),print)[1]

    def test_edit_once_for_five_formats(self):
        batch=self.generate()
        text='Napęd przekazuje ruch na tylne koło.'
        batch.revise([('Mechanika',text,'Wypróbuj na stojaku.'),batch.cards[1]])
        self.assertEqual(batch.title,'Mechanika')
        with TemporaryDirectory() as d:
            folder=director.save(d,batch.title,batch)
            self.assertEqual(len(list(folder.iterdir())),5)
            data={p.suffix:p.read_bytes() for p in folder.iterdir()}
        self.assertIn(text,Document(BytesIO(data['.docx'])).paragraphs[1].text+' '.join(p.text for p in Document(BytesIO(data['.docx'])).paragraphs))
        self.assertIn(text,' '.join(' '.join(p.extract_text() for p in PdfReader(BytesIO(data['.pdf'])).pages).split()))
        self.assertIn(text,data['.html'].decode())
        ws=load_workbook(BytesIO(data['.xlsx'])).active
        self.assertEqual(ws['B2'].value,text)
        sl=Presentation(BytesIO(data['.pptx'])).slides[0]
        self.assertEqual(sl.shapes[3].text,text)
        self.assertNotIn('Treść do poprawy',sl.notes_slide.notes_text_frame.text)
    def test_invalid_is_atomic(self):
        batch=self.generate()
        old=dict(batch)
        with self.assertRaises(ValueError):batch.revise([('','a','')]*2)
        with self.assertRaises(ValueError):batch.revise([('test','a','')])
        self.assertEqual(batch,old)
    def test_verified_fragments(self):
        with TemporaryDirectory() as d:
            path=Path(d)/'Wyspa.txt'
            path.write_text('\n'.join(f'Punkt numer {n} zawiera opis różnych gatunków drzew rosnących na wyspie.' for n in range(120)),encoding='utf8')
            title,files=director.make(None,'AI: Prezentacja z fragmentów TXT, 6 slajdów oraz DOCX',[path],Event(),print)
            self.assertEqual(len(files.cards),6)
            self.assertEqual(len(set(row[1] for row in files.cards)),6)
            for _,body,ref in files.cards:
                self.assertIn(body,path.read_text(encoding='utf8'))
                self.assertIn(path.name,ref)
            self.assertEqual(len(Presentation(BytesIO(files['pptx'])).slides),6)
    def test_false_claims(self):
        for value in ('500 zł','21.09.2028','nikt@example.test','„nie mam takiej informacji”'):
            self.assertFalse(director.supported(value,'Moja cena to 1500 zł.'))
            self.assertTrue(director.supported(value,'Potwierdzono '+value))
    def test_empty_source(self):
        with self.assertRaises(ValueError):
            director.make(None,'AI: prezentacja z fragmentów',[],Event(),print)
    def test_dialog_cancel(self):
        from wallfice.ui.director import review
        from PySide6.QtCore import QTimer
        data=self.generate()
        old=dict(data)
        QTimer.singleShot(60,lambda:app.activeModalWidget().reject())
        self.assertFalse(review(None,Path('test'),data.title,data,[]))
        self.assertEqual(data,old)

    def test_correct_in_dialog(self):
        from wallfice.ui.director import review
        from PySide6.QtCore import QTimer
        from PySide6.QtWidgets import QLineEdit,QDialogButtonBox,QTabWidget,QComboBox
        data=self.generate()
        def edit():
            dlg=app.activeModalWidget()
            dlg.findChild(QTabWidget).setCurrentIndex(1)
            dlg.findChild(QLineEdit).setText('Naprawiony tytuł')
            dlg.findChild(QComboBox).setCurrentIndex(1)
            dlg.findChild(QLineEdit).setText('Nowy temat')
            dlg.findChild(QTabWidget).setCurrentIndex(0)
            btns=dlg.findChild(QDialogButtonBox)
            next(b for b in btns.buttons() if b.text()=='Zapisz pliki').click()
        QTimer.singleShot(60,edit)
        self.assertTrue(review(None,Path('test'),data.title,data,[]))
        self.assertEqual(data.title,'Naprawiony tytuł')
        self.assertEqual(data.cards[1][0],'Nowy temat')
        self.assertEqual(data.cards[1][1],'Koło ma szprychy.')


class CopyReview(unittest.TestCase):
    def test_jpeg(self):
        from PIL import Image
        from wallfice.ui.tool_commands import transform
        with TemporaryDirectory() as d:
            src = Path(d) / 'tło.png'
            Image.new('RGBA',(23,47),(0,0,0,0)).save(src)
            _, files = transform('jpg','',(src,),Event(),lambda _:None)
            with Image.open(BytesIO(files['001.jpg'])) as pic:
                self.assertEqual((pic.format,pic.size,pic.getpixel((0,0))),('JPEG',(23,47),(255,255,255)))

    def exercise(self, decision):
        from types import SimpleNamespace
        from unittest.mock import patch, Mock
        from zipfile import ZipFile
        from wallfice.ui import tool_commands
        with TemporaryDirectory() as d:
            src = Path(d) / 'źródło.txt'
            src.write_bytes(b'demo')
            win = SimpleNamespace(project=1, notify=Mock())
            start = SimpleNamespace(h=SimpleNamespace(w=win),paths=[src])
            folder = Path(d) / 'Wallfice'
            def ask(*args):
                self.assertEqual(len(list(folder.glob('Archiwum-*'))), int(start.paths[0].suffix == '.zip'))
                if decision=='stale':win.project=2
                return decision!='cancel'
            def run(win,hub,label,job,done):
                done(job(Event(),lambda _:None))
            with patch('PySide6.QtCore.QStandardPaths.writableLocation',return_value=d), \
                 patch('wallfice.ui.dom_widgets.reveal') as reveal, \
                 patch('wallfice.ui.dom_widgets.notice') as notice, \
                 patch('wallfice.ui.comparison.run_job',run), \
                 patch.object(tool_commands,'confirm',side_effect=ask) as confirm:
                tool_commands.copies(start,'zip','',(src,))
                confirm.assert_called_once()
                if decision=='ok':
                    reveal.assert_called_once()
                    archive, = folder.glob('Archiwum-*/Pliki.zip')
                    with ZipFile(archive) as z:
                        self.assertEqual(z.read(src.name),src.read_bytes())
                    start.paths=[archive]
                    tool_commands.copies(start,'unzip','',(archive,))
                    dst, = folder.glob('Archiwum-*/Pliki/*.txt')
                    self.assertEqual(dst.read_bytes(),src.read_bytes())
                    notice.assert_not_called()
                else:
                    win.notify.assert_not_called()
                    reveal.assert_not_called()
                    self.assertEqual(list(folder.iterdir()),[])
                    self.assertEqual(notice.call_count,int(decision=='stale'))
                self.assertFalse(list(folder.glob('.wallfice-*')))

    def test_cancel_archive(self):self.exercise('cancel')
    def test_save_and_unpack(self):self.exercise('ok')
    def test_project_changed(self):self.exercise('stale')


if __name__=='__main__':unittest.main()
