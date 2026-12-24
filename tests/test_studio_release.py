"""Integration with synthetic inputs only. Also run with the installed Windows runtime."""
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from unittest import TestCase, main
from unittest.mock import patch
from zipfile import ZipFile
from PIL import Image
from PySide6.QtCore import Qt,QPoint
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication,QWidget,QInputDialog
from pptx import Presentation
from wallfice.editors import pdf,pdf_review
from wallfice.office import atelier as art,rescue as disk,sites_local as sites,webcraft
from wallfice.ui import pdf_tools,slides,gallery
from wallfice.ui.cv_print import Book
from wallfice.storage.workspace import Workspace
from wallfice.ui.document_editor import PdfEditor
import pypdfium2 as pdfium

class Studio(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])

    def test_draw_and_notes(self):
        with TemporaryDirectory() as work:
            store=Workspace(Path(work)/'work')
            parent=QWidget()
            e=PdfEditor(parent,store,store.new_project('Test'),'pdf',pdf.blank())
            try:
                e.show()
                self.app.processEvents()
                e.zoom.setCurrentIndex(2)
                e.display(0)
                pdf_tools.mark(e)
                self.assertTrue(e.highlighter.isChecked())
                QTest.mousePress(e.preview,Qt.LeftButton,pos=QPoint(160,160))
                QTest.mouseMove(e.preview,QPoint(110,125))
                QTest.mouseRelease(e.preview,Qt.LeftButton,pos=QPoint(90,120))
                ann=e.doc.pages[0]['/Annots'][0].get_object()
                self.assertIn('/AP',ann)
                self.assertEqual(ann['/Subtype'],'/Highlight')
                self.assertAlmostEqual(float(ann['/Rect'][0]),67.5,delta=1)
                with pdfium.PdfDocument(e.draft.data) as d:
                    im=d[0].render(scale=4/3,draw_annots=True).to_pil()
                    self.assertLess(im.getpixel((115,137))[2],245)
                e.pin_mode.setChecked(True)
                self.assertFalse(e.highlighter.isChecked())
                with patch.object(QInputDialog,'getMultiLineText',return_value=('Pozycja 2\nDo poprawy',True)):
                    QTest.mouseClick(e.preview,Qt.LeftButton,pos=QPoint(204,214))
                self.assertEqual(e.notes.count(),1)
                with patch.object(QInputDialog,'getMultiLineText',return_value=('Zrobione',True)):e.edit_note()
                self.assertIn('Zrobione',e.notes.currentText())
                e.remove_note()
                self.assertEqual(e.notes.count(),0)
                self.assertEqual(len(e.doc.pages[0]['/Annots']),1)
                e.history(False)
                self.assertEqual(e.notes.count(),1)
            finally:
                e.hide()
                parent.deleteLater()
                self.app.processEvents()
                store.db.close()

    def test_export_styles(self):
        for theme in art.THEMES:
            cv=Book(art.SAMPLE_CV,theme)
            self.assertTrue(cv.pdf().startswith(b'%PDF'))
            deck=Presentation(BytesIO(art.presentation(art.SAMPLE_DECK,theme)))
            self.assertEqual(len(deck.slides),4)
            self.assertIn('Mickiewicz',''.join(x.text for x in deck.slides[0].shapes if x.has_text_frame))
            if theme=='Romantyzm':self.assertEqual(len(pdf.reader(slides.pdf_copy(deck)).pages),4)
        long=Book(dict(art.SAMPLE_CV,jobs=art.SAMPLE_CV['jobs']*8),'Błękitny profil')
        self.assertGreater(len(long.pages),1)
        self.assertEqual(len(pdf.reader(long.pdf()).pages),len(long.pages))

    def test_starters_and_long_folio(self):
        from wallfice.office.studio_samples import SLIDES,RESUMES
        for theme,data in SLIDES.values():
            self.assertEqual(len(Presentation(BytesIO(art.presentation(data,theme))).slides),4)
        for theme,data in RESUMES.values():
            self.assertTrue(Book(data,theme).pdf().startswith(b'%PDF'))
        data=dict(art.SAMPLE_DECK,name='Jak założyć ogród – praktyczny start dla uczniów')
        self.assertEqual(len(Presentation(BytesIO(art.presentation(data,'Romantyzm'))).slides),4)

    def test_proposal(self):
        class Model:
            def ask(self,prompt,fields,schema,budget):
                return {k:{'tytul_1':'Próba','tresc_1':'Tekst'}.get(k,'Dane 2026') for k in schema['required']}
        output=art.suggest(Model(),'Dane 2026',False,1,Event(),lambda _:None)
        self.assertEqual(output['pages'],'Próba | Tekst')
        with self.assertRaises(ValueError):art.suggest(Model(),'Bez daty',True,1,Event(),lambda _:None)

    def test_app(self):
        d=sites.plan('Strona aplikacji „Wallfice” instalator: https://example.org/a.exe')
        html=sites.render(d,'Północ','x@example.org')
        self.assertFalse(webcraft.audit(html))
        self.assertIn('class="screen"',html['index.html'])
        self.assertIn('href="https://example.org/a.exe"',html['index.html'])
        with self.assertRaises(ValueError):sites.render(dict(d,weburl='javascript:alert()'),'Kobalt')

    def test_album_and_scan(self):
        with TemporaryDirectory() as temp:
            buf=BytesIO()
            im=Image.new('RGB',(800,480),'#FFA033')
            im.save(buf,'BMP')
            raw=buf.getvalue()
            p=Path(temp)/'album.cbz'
            with ZipFile(p,'w') as z:
                z.writestr('../folder/3.bmp',raw)
                z.writestr('1.txt',b'no')
            image,info=gallery.decode(gallery.members(p)[0])
            self.assertEqual(image.size,im.size)
            copies=list(gallery.copies(image,('JPEG',90,[80,160,320],(1,1))))
            self.assertEqual([Image.open(BytesIO(d)).size for _,d in copies],[(i,i) for i in [80,160,320]])
            p=Path(temp)/'disk.img'
            p.write_bytes(bytes(1024)+raw+raw)
            hits=disk.scan(p)
            self.assertEqual([h.ext for h in hits],['bmp','bmp'])
            self.assertEqual(disk.duplicates(p,disk.fingerprint(p),hits),{1})
            self.assertEqual(p.read_bytes(),bytes(1024)+raw+raw)
            boot=bytearray(512)
            boot[:11]=b'\xebR\x90NTFS    '
            boot[11:14]=b'\x00\x02\x08'
            boot[40:48]=(512).to_bytes(8,'little')
            boot[510:]=b'\x55\xaa'
            f=BytesIO(bytes(4096)+boot+bytes(511*512))
            self.assertEqual(disk.lost_ranges(f,len(f.getvalue()),[]),[(4096,4096+512*512)])

if __name__=='__main__':main()
