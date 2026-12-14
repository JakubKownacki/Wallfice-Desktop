from unittest import TestCase
from unittest.mock import patch
from threading import Event
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
import hashlib,sqlite3,tempfile,zipfile,os
from PIL import Image
from wallfice.office import fala,life,portrait,quick,planner,personal,books,webcraft,preservation,assist_home
from pypdf import PdfReader

class Local(TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.p=Path(t.name);self.flash=Event()
        self.db=sqlite3.connect(':memory:');self.db.row_factory=sqlite3.Row
        personal.init(self.db);planner.init(self.db);self.addCleanup(self.db.close)
        self.store=SimpleNamespace(db=self.db)
        self.editor=SimpleNamespace(store=self.store,project=12)
        self.im=Image.new('RGB',(1400,1800),'white')
        self.img=self.p/'Zdjęcie.jpg';self.im.save(self.img)
    def test_commands(self):
        for phrase,k in [('odtworz mp3','fala'),('zdjecie do dowodu','portrait'),('co wysylam','outbox'),
                         ('domowa gwarancja','devices'),('teczka','casepack'),('kiedy konczy mi sie abonament','subs'),
                         ('film ze zdjec','memories'),('stan z wczoraj','trace')]:
            self.assertEqual(assist_home.route(phrase),k)
        self.assertNotEqual(assist_home.route('wyciagnij muzyke z filmu'),'fala')
    def test_photo(self):
        c=portrait.Crop(self.im);self.assertEqual(c.rect(),(0.,0.,1400.,1800.))
        c.frame((670,180),(720,1370));self.assertAlmostEqual(1190/c.rect()[3],.75)
        out=c.jpg();self.assertLessEqual(len(out),2500000)
        with Image.open(BytesIO(out)) as im:
            self.assertEqual(im.size,(700,900));self.assertFalse(im.getexif())
        self.assertTrue(c.inspect()[1])
    def test_print(self):
        pdf=PdfReader(BytesIO(portrait.Crop(self.im).sheet()));page=pdf.pages[0]
        self.assertAlmostEqual(float(page.mediabox.width)*25.4/72,100,4)
        self.assertAlmostEqual(float(page.mediabox.height)*25.4/72,150,4)
        codes=[op for op,cmd in page.get_contents().operations if cmd==b'cm']
        self.assertEqual(len(codes),6)
        for mat in codes:
            self.assertAlmostEqual(float(mat[0])*25.4/72,35,4)
            self.assertAlmostEqual(float(mat[3])*25.4/72,45,4)
    def test_small(self):
        c=portrait.Crop(self.im);c.zoom=5
        with self.assertRaises(ValueError):c.jpg()
        c.w,c.h=320,415
        self.assertEqual(Image.open(BytesIO(c.jpg(False,100000))).size,(320,415))
    def test_audio(self):
        for t in fala.demos():
            self.assertGreater(fala.info(t['path'])['length'],20)
            raw=next(fala.pcm(t['path'],offset=2,speed=1.5,gains=(3,1,-1)))
            self.assertGreater(len(raw),256);self.assertEqual(len(raw)%4,0)
    def test_tape(self):
        d=fala.tape(fala.demos(),self.p,20000000)
        paths=list(fala.sources([d/'Fala.m3u8']))
        self.assertEqual(len(paths),3)
        for p,t in zip(paths,fala.demos()):self.assertEqual(p.read_bytes(),Path(t['path']).read_bytes())
        self.assertRaises(ValueError,fala.tape,fala.demos(),self.p,1)
        self.assertRaises(InterruptedError,fala.tape,fala.demos(),self.p,20000000,lambda:True)
        self.assertEqual(len(list(self.p.glob('Fala-*'))),1)
    def test_playlist(self):
        p=self.p/'test.m3u8';p.write_text('#EXTM3U\nhttps://host/a.mp3\n//host/b.mp3\n'+fala.demos()[0]['path'])
        self.assertEqual(len(list(fala.sources([p]))),1)
    def test_memories(self):
        import av
        from pptx import Presentation
        files=[self.img,self.img]
        self.assertEqual(life.similar(files,self.flash,str),[(0,1)])
        def run(ext):return BytesIO(life.album(files,ext,fala.demos()[1]['path'],1,self.flash,str))
        self.assertEqual(len(PdfReader(run('.pdf')).pages),2)
        self.assertEqual(len(Presentation(run('.pptx')).slides),2)
        with av.open(run('.mp4')) as video:
            self.assertEqual([round(s.duration*s.time_base,1) for s in video.streams],[2,2])
            self.assertEqual(len(list(video.decode(video=0))),20)
        self.flash.set();self.assertRaises(ValueError,run,'.pdf')
    def test_bundle(self):
        p=self.p/'Paragon.txt';p.write_text('Gwarancja do 2030-12-24')
        report,dates,digests=life.read_for_review([p],self.flash,str)
        self.assertIn('2030-12-24',report);self.assertEqual(dates[0][0],'2030-12-24')
        with zipfile.ZipFile(BytesIO(life.bundle([p],digests))) as z:
            self.assertEqual(z.namelist(),['01 - Paragon.txt','Spis.txt'])
            self.assertNotIn(str(self.p),z.read('Spis.txt').decode())
        p.write_text('nowa treść');self.assertRaises(ValueError,life.bundle,[p],digests)
    def test_private_sheet(self):
        from openpyxl import Workbook
        w=Workbook();w.create_sheet('Prywatne').sheet_state='veryHidden'
        w.active['B4']='Test';w.active.row_dimensions[4].hidden=True
        p=self.p/'Budżet.xlsx';w.save(p);s=life.review(p)
        self.assertIn('Prywatne',s);self.assertIn('ukryta treść',s)
    def test_reminders(self):
        item=dict(key='123',name='Umowa')
        def setday(field,d):return life.event(self.store,item,field,d,'§ '+d,'dokument',5,0)
        i=setday('Płatność','2030-12-01')
        self.assertEqual(i,setday('Płatność','2030-12-03'))
        setday('Wypowiedzenie','2030-11-15');setday('Odnowienie','2030-12-15')
        rows=planner.entries(self.db);self.assertEqual(len(rows),3)
        self.assertEqual(rows[1]['body'],'§ 2030-12-03')
    def test_write_fault(self):
        p=self.p/'Umowa.txt';p.write_bytes(b'old')
        with patch.object(os,'replace',side_effect=OSError('device offline')):
            self.assertRaises(OSError,preservation.checked_write,self.editor,p,b'new')
        self.assertEqual(p.read_bytes(),b'old');self.assertEqual(len(list(self.p.iterdir())),2)
    def test_external_change(self):
        p=self.p/'Umowa.txt';p.write_bytes(b'first')
        with patch.object(preservation,'validate',side_effect=lambda *_:p.write_bytes(b'other')):
            self.assertRaises(ValueError,preservation.checked_write,self.editor,p,b'new')
        self.assertEqual(p.read_bytes(),b'other')
    def test_corrupt(self):
        p=self.p/'Umowa.docx'
        with zipfile.ZipFile(p,'w') as z:
            for n in ('word/document.xml','[Content_Types].xml','_rels/.rels'):z.writestr(n,b'<oops>')
        self.assertRaises(ValueError,preservation.checked_write,self.editor,self.p/'wynik.docx',p.read_bytes())
        self.assertFalse((self.p/'wynik.docx').exists())
    def test_signature(self):
        from pypdf import PdfWriter
        f=self.p/'a.pdf';w=PdfWriter();w.add_blank_page(80,100);w.add_metadata({'/Note':'/ByteRange'});w.write(str(f))
        raw=f.read_bytes().replace(b'\\057ByteRange',b'/ByteRange   ')
        f.write_bytes(raw)
        self.assertRaises(ValueError,preservation.checked_write,self.editor,f,portrait.Crop(self.im).sheet())
        self.assertEqual(f.read_bytes(),raw)
    def test_cards(self):
        b=books.new();b['cards']={'Wiedza':[['Ala','zna kod','1','2','Znała kod.','123']]}
        self.assertIn('brakuje cytatu',' '.join(books.check(b)))
        self.assertIn('zna kod',books.context(b,2)['kartoteka'])
    def test_form(self):
        errors=webcraft.audit({'index.html':'<form><input type="password"></form>','style.css':'x'})
        for fragment in ('Hasło','etykiety','telefonu'):self.assertIn(fragment,' '.join(errors))

