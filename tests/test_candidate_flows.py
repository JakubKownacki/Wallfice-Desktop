"""Cross-module workflows with visible data checks, no account and no user files."""
from pathlib import Path
from io import BytesIO
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import patch,Mock
from zipfile import ZipFile

import av
from docx import Document
from openpyxl import load_workbook
from PIL import Image,ImageDraw,ImageFont
from pypdf import PdfReader
from PySide6.QtWidgets import QApplication
from wallfice.editors import pdf,word
from wallfice.office import assist_home,dom_media,handy,life,paperwork,personal,quick
from wallfice.readers.files import read_bytes
from wallfice.storage.workspace import Workspace
from wallfice.ui import dom_tools,utility,everyday
from wallfice.ui.word_paper import pdf_bytes

ROOT=Path(__file__).resolve().parents[1]

class Flows(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])

    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.profile=self.root/'Profil Łódź'
        self.s=Workspace(self.profile)
        self.addCleanup(self.s.db.close)

    def test_scanned_invoice_to_database_sheet_and_pdf(self):
        p=self.s.new_project('Wydatki')
        image=Image.new('RGB',(1654,1200),'white')
        painter=ImageDraw.Draw(image)
        try:
            font=ImageFont.truetype('DejaVuSans.ttf',53)
        except OSError:
            font=ImageFont.truetype('arial.ttf',53)
        for i,s in enumerate(['Faktura VAT nr FV/88/2026','Data wystawienia: 18.11.2026','Do zapłaty: 1230,50 PLN','Termin płatności: 22.12.2026']):
            painter.text((100,100+i*110),s,fill='black',font=font)
        buf=BytesIO()
        image.save(buf,format='PNG')
        parsed=read_bytes('Faktura.png',buf.getvalue())
        text=parsed['parts'][0]['text']
        self.assertIn('1230,50',text)
        self.s.ingest(p,parsed)
        saved=self.s.source(self.s.sources(p)[0]['id'])
        text=saved['parts'][0]['text']
        self.assertEqual(handy.suggest(text),('1230,50','2026-12-22'))
        row=paperwork.bill(Path('Faktura.png'),text,0)
        self.assertEqual(row[2],123050)
        wb=load_workbook(BytesIO(paperwork.workbook([row])),data_only=True)
        amount=wb['Rachunki']['C3'].value
        self.assertEqual(amount,1230.50)
        wb.close()
        body=personal.document('Wydatki',f'{row[0]} · {amount:.2f} PLN')
        page=PdfReader(BytesIO(pdf_bytes(word.load(body)))).pages[0]
        self.assertIn('1230.50',page.extract_text())

    def test_templates_text_comparison_and_independent_pdf(self):
        self.assertIn('CV',dom_tools.FORMS)
        for name,(title,body) in dom_tools.FORMS.items():
            raw=personal.document(title,body+'\nŁódź 2026')
            doc=Document(BytesIO(raw))
            self.assertIn('Łódź 2026',' '.join(p.text for p in doc.paragraphs))
            self.assertTrue(PdfReader(BytesIO(pdf_bytes(word.load(raw)))).pages)
        files=[]
        for n in (110,140):
            f=self.root/f'Wycena {n}.docx'
            f.write_bytes(personal.document('Cena',f'{n} PLN'))
            files.append(paperwork.paragraphs(f))
        change=list(paperwork.changes(*files))
        self.assertEqual(len(change),1)
        self.assertEqual(change[0][-2:],('110 PLN','140 PLN'))

    def test_photo_conversions_metadata_and_images_to_pdf(self):
        images=[]
        for ext,output in [('png','PNG'),('jpg','JPEG'),('webp','WEBP')]:
            img=Image.new('RGB',(800,480),'white')
            ImageDraw.Draw(img).rectangle((170,120,390,290),fill='blue')
            f=self.root/('Zdjęcie.'+ext)
            f.write_bytes(quick.photo_bytes(img,ext,bounds=(400,240)))
            with Image.open(f) as im:
                self.assertEqual((im.format,im.size),(output,(400,240)))
            self.assertIn('400 × 240 px',handy.inspect(f))
            self.assertIn(f.name,life.review(f))
            self.assertEqual(handy.enhance(f).size,(400,240))
            images.append(f)
        self.assertEqual(len(PdfReader(BytesIO(pdf.blank())).pages),1)
        pages=quick.pages(images)
        raw,_=quick.pdf_bundle(pages,0)
        self.assertEqual(len(PdfReader(BytesIO(raw)).pages),3)
        scanned=handy.scan_pdf(images[:2],lambda:False,str)
        f=self.root/'Łódź.pdf'
        f.write_bytes(scanned)
        self.assertEqual(len(PdfReader(BytesIO(scanned)).pages),2)
        with patch.object(utility,'save') as save:
            utility.apply(Mock(),'pages',[f],'png')
            archive=save.call_args.args[-1]
        with ZipFile(BytesIO(archive)) as z:
            self.assertEqual(z.namelist(),['Strona-001.png','Strona-002.png'])
            for name in z.namelist():
                with Image.open(BytesIO(z.read(name))) as im:
                    self.assertEqual(im.format,'PNG')
                    im.verify()

    def test_home_ledger_recent_and_study_after_restart(self):
        personal.init(self.s.db)
        personal.keep(self.s.db,'Farba','Rachunek',price='123,45')
        for action in ['pdf','docx','pdf']:
            everyday.recent(SimpleNamespace(store=self.s),action)
        self.s.db.close()
        s=Workspace(self.profile)
        self.addCleanup(s.db.close)
        owner=SimpleNamespace(store=s,pick=Mock())
        everyday.recent(owner)
        self.assertEqual(owner.pick.call_args.args[0],['pdf','docx'])
        rows=personal.search(s.db,'Farba')
        wb=load_workbook(BytesIO(personal.ledger(rows)),data_only=True)
        self.assertEqual(wb.active['E2'].value,123.45)
        wb.close()
        notes=personal.study('Na spotkaniu ustalono odbiór w piątek. Zakupiono 7 litrów farby.','Notatki')
        self.assertIn('piątek',notes)
        self.assertIn('7 litrów',notes)
        self.assertIn('miejsca',assist_home.explain('Disk full'))
        self.assertIn('uprawnień',assist_home.explain('Access denied'))

    def test_mp3_from_movie_real_stream(self):
        source=ROOT/'examples/Napisy/polski.mp4'
        out=self.root/'Dźwięk.mp3'
        dom_media.convert(source,out,'mp3',start=1,end=4)
        with av.open(str(out)) as result:
            self.assertEqual(len(result.streams.video),0)
            audio=result.streams.audio[0]
            self.assertTrue(audio.codec_context.name.startswith('mp3'))
            seconds=sum(block.samples/block.sample_rate for block in result.decode(audio=0))
            self.assertAlmostEqual(seconds,3,delta=.18)

if __name__=='__main__':
    unittest.main(verbosity=2)
