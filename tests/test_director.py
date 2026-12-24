import unittest
from io import BytesIO
from threading import Event
from tempfile import TemporaryDirectory
from PySide6.QtWidgets import QApplication
from pptx import Presentation
from wallfice.office import director as d,project_pack
app=QApplication.instance() or QApplication([])
class Model:
    def ask(self,task,data,schema,n):
        return {k:k+' Mapa nocnego nieba' for k in schema['required']}
class Direct(unittest.TestCase):
    def test_slide(self):
        q='Stwórz profesjonalną prezentację o kosmosie, 15 slajdów, ciemny motyw, ilustracje, ciekawostki i animacje. Zapisz jako PowerPoint.'
        t,f=d.make(Model(),q,[],Event(),print)
        slides=Presentation(BytesIO(f['pptx'])).slides
        self.assertEqual(len(slides),15)
        for s in slides:
            self.assertIn('animEffect',s._element.xml)
            self.assertGreater(len(s.shapes),40)
            self.assertIn('https://science.nasa.gov/',s.notes_slide.notes_text_frame.text)
    def test_multi(self):
        for q,keys in [('AI: przygotuj raport DOCX PDF HTML PPTX',{'docx','pdf','html','pptx'}),('AI: zrób kosztorys 2 szt. okien po 500 zł XLSX PDF',{'xlsx','pdf'})]:
            t,f=d.make(Model(),q,[],Event(),print)
            self.assertEqual(set(f),keys)
            with TemporaryDirectory() as folder:
                self.assertNotEqual(project_pack.save(folder,t,f),project_pack.save(folder,t,f))
    def test_limits(self):
        for q in ['AI: wyślij PDF','Nie rób prezentacji 15 slajdów','AI: usuń pliki','otwórz PPTX']:
            self.assertFalse(d.plan(q))
        self.assertRaises(ValueError,d.count,'40 slajdów')
        e=Event();e.set()
        self.assertRaises(InterruptedError,d.make,Model(),'AI: raport DOCX',[],e,print)
    def test_tracker(self):
        from openpyxl import load_workbook
        t,f=d.make(Model(),'AI: Stwórz plan XLSX DOCX PPTX na piętnaście slajdów',[],Event(),print)
        self.assertEqual(len(Presentation(BytesIO(f['pptx'])).slides),15)
        with TemporaryDirectory() as folder:
            out=d.save(folder,t,f)
            self.assertTrue((out/'Plan.xlsx').is_file())
        wb=load_workbook(BytesIO(d.workbook([('=1+1','https://example.org','z')])))
        self.assertEqual(wb.active['A2'].data_type,'s')
        self.assertIsNone(wb.active['B2'].hyperlink)
        self.assertEqual(wb.active['B4'].data_type,'f')
    def test_rollback(self):
        from pathlib import Path
        with TemporaryDirectory() as folder:
            self.assertRaises(ValueError,d.save,folder,'test',{'001.jpg':b'data','../other':b'no'})
            self.assertFalse(list(Path(folder).iterdir()))
    def test_retry(self):
        class Broken(Model):
            def ask(self,*args):return dict.fromkeys(args[2]['required'],'ten sam tekst')
        self.assertRaises(ValueError,d.make,Broken(),'AI: przygotuj raport PDF',[],Event(),print)
    def test_cv(self):
        import json
        class Bio(Model):
            def ask(self,*args):return dict.fromkeys(args[2]['required'],'Grafika')
        t,f=d.make(Bio(),'AI: CV imię: Ola Maj; stanowisko: Grafik; kontakt: test@example.org; znam Excel',[],Event(),print)
        self.assertEqual(json.loads(f['wcv'])['fields']['name'],'Ola Maj')
        with TemporaryDirectory() as folder:
            out=d.save(folder,t,f)
            self.assertTrue((out/'CV.pdf').is_file())
            self.assertTrue((out/'CV.wcv').is_file())
    def test_dark_preview(self):
        from wallfice.ui.slides import draw
        from PySide6.QtGui import QImage,QPainter
        buf=d.show([('Podróż przez kosmos','Mapa nieba','Światło gwiazd')],'kosmos, ciemny motyw')
        s=Presentation(BytesIO(buf)).slides[0]
        im=QImage(960,540,QImage.Format_RGB32)
        p=QPainter(im)
        try:draw(p,s,960,540,strict=True)
        finally:p.end()
        self.assertGreater(sum(im.pixelColor(x,y).lightness()>170 for x in range(52,535,2)
                               for y in range(100,230,2)),350)
    def test_source_rows(self):
        from pathlib import Path
        with TemporaryDirectory() as folder:
            p=Path(folder)/'karty.txt'
            p.write_text('Moja treść | Tylko mój tekst. | Wniosek A\nDruga | Zapisz 12,45 zł. | Wniosek B',encoding='utf8')
            t,f=d.make(None,'AI: prezentacja z kart PPTX',[p],Event(),print)
            slides=Presentation(BytesIO(f['pptx'])).slides
            self.assertEqual(len(slides),2)
            self.assertEqual(slides[1].shapes[3].text,'Zapisz 12,45 zł.')
    def test_freeform(self):
        t,f=d.make(Model(),'AI: prezentacja o roślinach, 15 slajdów',[],Event(),print)
        slides=Presentation(BytesIO(f['pptx'])).slides
        self.assertEqual(len({s.shapes[2].text for s in slides}),15)
        self.assertTrue(all('nasa.gov' not in s.notes_slide.notes_text_frame.text for s in slides))
