import unittest
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from unittest.mock import patch,MagicMock
from PySide6.QtWidgets import QApplication
from PIL import Image
from pptx import Presentation
from wallfice.ui import launchpad,tool_commands as tc
from wallfice.office import director,slide_art
app=QApplication.instance() or QApplication([])

class Commands(unittest.TestCase):
    def test_all(self):
        self.assertEqual(len(launchpad.ALL),119)
        s=MagicMock()
        s.paths=[]
        with patch.object(tc,'confirm',return_value=True):
            for key,name in launchpad.ALL.items():
                with self.subTest(key=key):
                    s.input.text.return_value='AI: '+name
                    launchpad.Start.go(s)
                    s.run.assert_called_once_with(key,'')
                    s.run.reset_mock()
                    self.assertEqual(tc.resolve('AI: otwórz '+name+' | abc',launchpad.ALL),(key,'abc'))
    def test_guard(self):
        s=MagicMock()
        with patch.object(tc,'confirm',return_value=False):
            tc.execute(s,'project_restore')
            tc.execute(s,'mail')
            tc.execute(s,'find','szukaj',True)
        s.run.assert_not_called()
        self.assertRaises(ValueError,tc.execute,s,'not-a-tool')
        self.assertIsNone(tc.resolve('AI: nie otwieraj poczty',launchpad.ALL))
    def test_examples(self):
        self.assertEqual(tc.resolve('AI: znajdź plik Kosztorys',launchpad.ALL),('find','Kosztorys'))
        self.assertEqual(director.plan('Stwórz prezentację o książkach'),{'pptx'})
        self.assertEqual(director.plan('AI: prezentacja o CV, 9 slajdów'),{'pptx'})
        self.assertEqual(director.plan('AI: prezentacja o wodzie bez animacji'),{'pptx'})
        self.assertFalse(director.plan('AI: wyślij prezentację'))
    def test_input_and_output(self):
        attached=[Path('opis.pdf')]
        self.assertFalse(director.plan('Zrób prezentację na podstawie tego PDF',attached))
        self.assertEqual(director.plan('AI: Zrób prezentację na podstawie tego PDF',attached),{'pptx'})
        self.assertEqual(director.plan('AI: prezentacja z pliku PDF oraz DOCX',attached),{'pptx','docx'})
        self.assertEqual(director.plan('AI: prezentacja o HTML, 8 slajdów'),{'pptx'})
        self.assertEqual(director.plan('AI: prezentacja o poezji, 8 slajdów oraz DOCX'),{'pptx','docx'})
    def test_formats(self):
        with TemporaryDirectory() as root:
            im=Path(root)/'test.png'
            Image.new('RGB',(140,90),'green').save(im)
            for k in ['png','webp','improve','doc','scan']:
                out=tc.transform(k,'',[im],Event(),print)
                self.assertTrue(director.save(Path(root),*out).is_dir())
            for k in ['learn','quiz','text_pdf','merge','meeting']:
                out=tc.transform(k,'Planeta to ciało niebieskie.',[],Event(),print)
                self.assertTrue(director.save(Path(root),*out).is_dir())
    def test_art(self):
        motifs=list(slide_art.TOPICS)
        cards=[(m,'Wprowadzenie','Wniosek') for m in motifs]
        slides=Presentation(BytesIO(director.show(cards,'ciemny',[],motifs))).slides
        self.assertEqual(len(slides),16)
        self.assertTrue(all('animEffect' in s._element.xml for s in slides))
        self.assertNotIn('animEffect',Presentation(BytesIO(director.show(cards[:1],'bez animacji'))).slides[0]._element.xml)
    def test_literal(self):
        q='AI: Prezentacja o romantyzmie, styl literacki oraz DOCX. Materiał: Pierwszy: To jest PDF. Nie usuwaj!; Drugi: Zostało 12,45 zł. Dziękuję!'
        title,files=director.make(None,q,[],Event(),print)
        self.assertEqual(set(files),{'pptx','docx'})
        slides=Presentation(BytesIO(files['pptx'])).slides
        self.assertEqual(len(slides),2)
        self.assertEqual(slides[0].shapes[3].text,'To jest PDF.')
        self.assertEqual(slides[0].shapes[5].text,'Nie usuwaj!')
        self.assertEqual(slides[1].shapes[3].text,'Zostało 12,45 zł.')
        self.assertEqual(slides[0].shapes[2].text_frame.paragraphs[0].runs[0].font.name,'Georgia')
        self.assertRaises(ValueError,director.make,None,q.replace('styl literacki','3 slajdy'),[],Event(),print)
        self.assertRaises(ValueError,director.make,None,q,[Path('duplicate.txt')],Event(),print)
        with TemporaryDirectory() as root:
            p=Path(root)/'lekcja.txt'
            p.write_text('Odcinek: Ma dwa końce.\nProsta: Możesz przedłużać ją bez końca.',encoding='utf-8')
            t,f=director.make(None,'AI: Prezentacja z notatek dosłownie',[p],Event(),print)
            self.assertEqual(t,'Odcinek')
            self.assertEqual(len(Presentation(BytesIO(f['pptx'])).slides),2)
    def test_language_retry(self):
        class Mixed:
            calls=0
            def ask(self,task,data,schema,n):
                self.calls+=1
                return {k:k+(' temat 产量' if self.calls in (1,3) else ' bez obcych liter') for k in schema['required']}
        m=Mixed()
        result=director.compose(m,'AI: prezentacja o sporcie',2,'',Event(),print)
        self.assertEqual(m.calls,4)
        self.assertNotIn('产量',str(result))
        self.assertTrue(director.slide_notes.language_ok('水','Napisz o 水',''))
