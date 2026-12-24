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
            self.assertIn('Mapa',s.notes_slide.notes_text_frame.text)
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
