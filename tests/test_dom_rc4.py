from unittest import TestCase
from unittest.mock import patch
from tempfile import TemporaryDirectory
from pathlib import Path
from io import BytesIO
from PIL import Image,ImageDraw
from pypdf import PdfReader,PdfWriter
from docx import Document
import os,json,sqlite3,sys,zipfile,hashlib,time
from wallfice.office import quick as q, personal
from wallfice.storage.workspace import Workspace

class Core(TestCase):
    def setUp(self):
        tmp=TemporaryDirectory();self.addCleanup(tmp.cleanup);self.root=Path(tmp.name)
        self.store=Workspace(self.root/'home');self.db=self.store.db;self.addCleanup(self.db.close)
        personal.init(self.db);self.path=self.root/'obraz.jpg'
        im=Image.new("RGB",(1200,820),"white")
        ImageDraw.Draw(im).rectangle((380,215,840,603),fill="navy")
        im.save(self.path,quality=98,exif=Image.Exif())
    def test_requirements(self):
        self.assertEqual(q.requirements("JPG do 500 KB 1200 × 800"),('jpg',500,(1200,800)))
        self.assertEqual(q.requirements("pdf do 1,5 MB"),('pdf',1500,None))
        for t in ('do 30 KB lub 2 MB','minimum 3 MB','jpeg lub png','pdf 123456789 MB'):
            with self.assertRaises(ValueError):q.requirements(t)
    def test_copies(self):
        for fmt in ('jpg','webp','png'):
            data=q.photo_bytes(q.pic(self.path),fmt,500000,(750,510),'pad')
            self.assertLessEqual(len(data),500000)
            im=Image.open(BytesIO(data));self.assertEqual(im.size,(750,510));self.assertFalse(im.getexif());im.close()
        with self.assertRaises(ValueError):q.photo_bytes(q.pic(self.path),'jpg',10,(600,400),'crop')
    def test_bg(self):
        im=q.clear_bg(q.pic(self.path))
        self.assertEqual(im.getpixel((0,0))[3],0)
        self.assertEqual(im.getpixel((600,400))[3],255)
    def test_heif(self):
        import pillow_heif
        pillow_heif.register_heif_opener()
        path=self.root/'phone.heic'
        Image.new("RGB",(128,96),"red").save(path,'HEIF')
        self.assertEqual(q.pic(path).size,(128,96))
    def test_pdf(self):
        data,flat=q.pdf_bundle([q.Page(self.path),q.Page(self.path,0,90)],500000)
        self.assertFalse(flat)
        doc=PdfReader(BytesIO(data));self.assertEqual(len(doc.pages),2)
        self.assertLess(doc.pages[1].mediabox.width,doc.pages[1].mediabox.height)
        f=self.root/'input.pdf';f.write_bytes(data)
        pages=q.pages([f]);self.assertEqual(len(pages),2)
        with self.assertRaises(ValueError):q.pdf_bundle(pages,50)
        self.assertTrue(q.render(f,0,180).width)
        reduced,is_flat=q.pdf_job(pages,len(data)-500,True,lambda:False,lambda msg:None)
        self.assertTrue(is_flat)
        self.assertLessEqual(len(reduced),len(data)-500)
    def test_encrypted(self):
        w=PdfWriter();w.add_blank_page(10,10);w.encrypt('demo')
        p=self.root/'haslo.pdf';w.write(p)
        with self.assertRaises(ValueError):q.pages([p])
    def test_zip(self):
        z=self.root/'z.zip';q.pack([self.path],z,"Urlop")
        target=self.root/'target'
        self.assertEqual(q.unpack(z,target),1)
        self.assertEqual((target/'Zdjęcia/Urlop_01.jpg').read_bytes(),self.path.read_bytes())
        with self.assertRaises(ValueError):q.unpack(z,target)
        with self.assertRaises(FileExistsError):q.write_new(self.path,b'')
    def test_zip_bad_names(self):
        for name in ('../poza.txt','sub/../../poza.txt','/poza.txt','A:/poza.txt','COM1.txt','folder\\..\\x.txt'):
            z=self.root/'z.zip'
            with zipfile.ZipFile(z,'w') as archive:archive.writestr(name,b'')
            with self.assertRaises(ValueError):q.unpack(z,self.root/'dest')
            self.assertFalse((self.root/'dest').exists())
    def test_duplicates(self):
        p=self.root/'folder';p.mkdir()
        (p/'a.txt').write_text('abc');(p/'b.txt').write_text('abc');(p/'c.txt').write_text('def')
        rows=personal.scan(p,False,lambda:False,lambda v:None)
        self.assertEqual([x[0].name for x in rows if x[3]],['b.txt'])
        self.assertEqual(personal.transfer(self.db,p,rows),3)
        self.assertTrue((p/'Wallfice - odłożone/b.txt').exists())
        self.assertEqual(personal.transfer(self.db,p,personal.last_moves(self.db,p),True),3)
        self.assertEqual((p/'b.txt').read_text(),'abc')
    def test_changed(self):
        p=self.root/'folder';p.mkdir();(p/'a.txt').write_text('abc')
        personal.transfer(self.db,p,personal.scan(p,False,lambda:False,lambda v:None))
        (p/'Dokumenty/a.txt').write_text('other')
        with self.assertRaises(ValueError):personal.transfer(self.db,p,personal.last_moves(self.db,p),True)
    def test_records(self):
        personal.keep(self.db,"Słuchawki","Paragon",text='Sklep Test',day='2027-01-03',price="129,99")
        results=personal.search(self.db,'znajdź słuchawki')
        self.assertEqual(results[0]['cents'],12999)
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM sources").fetchone()[0],0)
        import openpyxl
        wb=openpyxl.load_workbook(BytesIO(personal.ledger(results)),data_only=True)
        self.assertEqual(wb.active.cell(3,5).value,129.99)
        with self.assertRaises(ValueError):personal.keep(self.db,'x','y',price="nan")
    def test_study(self):
        t="Fotosynteza – proces zachodzący w chloroplastach."
        self.assertIn("Fotosynteza",personal.study(t));self.assertIn("KLUCZ",personal.study(t,'Test'))
        doc=personal.document("Notatki",t)
        path=self.root/'zeszyt.docx';path.write_bytes(doc)
        self.assertIn("Fotosynteza",personal.text_from(path))
    def test_subtitles(self):
        from wallfice.office.dom_media import captions
        self.assertEqual(captions('1\n00:00:02,100 --> 00:00:05,200\nDzień dobry'),[(2.1,5.2,'Dzień dobry')])

class UI(TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app=QApplication.instance() or QApplication([])
    def setUp(self):
        from wallfice.ui import dom
        from wallfice.ui.window import Window
        tmp=TemporaryDirectory();self.addCleanup(tmp.cleanup);self.root=Path(tmp.name)
        self.store=Workspace(self.root/'profile')
        self.addCleanup(self.store.db.close)
        self.w=Window(self.store,dashboard=True,project=self.store.new_project('Próba'),tabbed=True)
        self.h=dom.install(self.w,True)
        self.w.show();self.app.processEvents()
        self.f=self.h.files;self.f.destination=self.root
        self.p=self.root/'obraz.jpg';Image.new('RGB',(1400,850),'green').save(self.p)
    def tearDown(self):
        self.w.close();self.w.deleteLater();self.app.processEvents()
    def finish(self):
        end=time.time()+40
        while self.w.ai_worker is not None and time.time()<end:
            self.app.processEvents();time.sleep(.02)
        self.app.processEvents()
        self.assertIsNone(self.w.ai_worker)
    def test_desktop(self):
        for i in range(6):
            self.h.select(i);self.app.processEvents()
            self.assertEqual(self.h.tabs.currentIndex(),i)
        self.h.change(False);self.assertTrue(self.w.views.isVisible())
        self.h.change(True);self.assertTrue(self.h.isVisible())
    def test_quick(self):
        self.h.receive([self.p]);self.f.preset(2000);self.finish()
        self.assertEqual(len(PdfReader(self.f.outputs[0]).pages),1)
        self.assertEqual(self.store.db.execute("SELECT COUNT(*) FROM sources").fetchone()[0],0)
        self.f.want.setText("JPG 500 KB 1200 x 800");self.f.parse();self.f.generate();self.finish()
        with Image.open(self.f.outputs[0]) as im:self.assertEqual(im.size,(1200,800))
        self.f.setmode('rename');self.f.generate();self.finish()
        with zipfile.ZipFile(self.f.outputs[0]) as z:self.assertEqual(z.read(z.namelist()[0]),self.p.read_bytes())
    def test_join(self):
        doc=self.root/'d.docx';doc.write_bytes(personal.document("Tytuł","Zestawienie próbne"))
        self.h.receive([doc,self.p]);self.assertEqual(self.f.key,'doc')
        self.f.generate();self.finish()
        doc=PdfReader(self.f.outputs[0]);self.assertEqual(len(doc.pages),2)
        self.assertIn('Zestawienie',doc.pages[0].extract_text())
    def test_paste(self):
        self.app.clipboard().setText("Przykładowy materiał");self.h.paste()
        self.assertEqual(self.h.source.toPlainText(),"Przykładowy materiał")
        self.app.clipboard().clear()

    def test_shortcuts(self):
        before=self.p.read_bytes()
        self.h.external([self.p],'--pdf2');self.finish()
        result=self.f.outputs[0]
        self.assertEqual(len(PdfReader(result).pages),1)
        self.assertLessEqual(result.stat().st_size,2000000)
        self.f.clear()
        self.h.external([self.p],'--jpg500');self.finish()
        self.assertLessEqual(self.f.outputs[0].stat().st_size,500000)
        self.assertEqual(before,self.p.read_bytes())
        self.f.clear()
        self.h.external([self.p],'--pdf2');self.finish()
        self.assertNotEqual(self.f.outputs[0],result)
    def test_demo(self):
        self.f.demo()
        self.assertEqual(len(self.f.rows),3)
        self.f.items.setCurrentRow(0);self.f.rotate()
        self.f.setmode('jpg')
        self.assertEqual(self.f.rows[0].rotation,90)
        self.f.preset(500);self.finish()
        self.assertEqual(len(self.f.outputs),3)
        self.assertTrue(all(x.stat().st_size<=500000 for x in self.f.outputs))
    def test_clipboard_opt_in(self):
        from PySide6.QtWidgets import QCheckBox,QListWidget
        self.h.select(5)
        tab=self.h.tabs.widget(5)
        box=tab.findChild(QCheckBox);listing=tab.findChild(QListWidget)
        self.app.clipboard().setText("test 1");self.app.processEvents()
        self.assertEqual(listing.count(),0)
        box.setChecked(True);self.app.clipboard().setText("test 2");self.app.processEvents()
        self.assertEqual(listing.count(),1)
        self.h.change(False)
        self.assertEqual(listing.count(),0)
        self.app.clipboard().clear()
    def test_archive_roundtrip(self):
        from PySide6.QtWidgets import QPushButton
        self.h.toarchive("Moje dane z paragonu")
        tab=self.h.tabs.widget(3)
        button=next(b for b in tab.findChildren(QPushButton) if b.text()=="Zapamiętaj")
        button.click()
        self.assertEqual(len(personal.search(self.store.db,"paragonu")),1)
    def test_recipe(self):
        self.f.setmode("jpg")
        self.f.limit.setValue(275)
        with patch("PySide6.QtWidgets.QInputDialog.getText",return_value=("Szkoła",True)):
            self.f.recipe()
        self.f.setmode("pdf")
        self.f.recipes.setCurrentIndex(1);self.f.load_recipe()
        self.assertEqual(self.f.key,"jpg")
        self.assertEqual(self.f.limit.value(),275)

