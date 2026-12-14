from unittest import TestCase
from unittest.mock import patch
from threading import Event
from pathlib import Path
import tempfile,hashlib,io,json,zipfile,os,subprocess,sys
from PIL import Image,ImageDraw
from wallfice.office import rescue as r,paperwork as pw,sites_local as sites,books,guard
from wallfice.ai import engine

def picture(fmt='PNG'):
    b=io.BytesIO();Image.new('RGB',(42,60),'red').save(b,fmt);return b.getvalue()
def fixture(fs,kind='delete'):
    raw=bytearray(1024*64)
    def put(n,v,k=4):raw[n:n+k]=v.to_bytes(k,'little')
    p=4096;addr=8192;data=picture()
    raw[510:512]=b'\x55\xaa'
    if fs=='FAT32':
        raw[82:90]=b'FAT32   ';put(11,512,2);raw[13]=1;put(14,6,2);raw[16]=1;put(36,2);put(44,2)
        raw[p:p+11]=b'\xe5AMPLE  PNG';put(p+26,10,2);put(p+28,len(data))
    if fs=='exFAT':
        raw[3:11]=b'EXFAT   ';raw[108]=9;put(88,8);put(96,2)
        raw[p:p+2]=bytes([5,2]);raw[p+32]=64;raw[p+35]=10;put(p+52,10);put(p+56,len(data),8)
        raw[p+64]=65;raw[p+66:p+86]='sample.png'.encode('utf-16le')
    if fs=='NTFS':
        raw[3:11]=b'NTFS    ';put(11,512,2);raw[13]=1
        raw[p:p+6]=b'FILE0\0';put(p+20,56,2);put(p+24,320);put(p+28,1024)
        a=p+56;put(a,48);put(a+4,112);put(a+20,24,2);raw[a+88]=10;raw[a+90:a+110]='sample.png'.encode('utf-16le')
        a+=112;put(a,128);put(a+4,72);raw[a+8]=1;put(a+32,64,2);put(a+48,len(data),8);raw[a+64:a+68]=bytes([17,1,16,0])
    raw[addr:addr+len(data)]=data
    if kind!='delete':raw[p:p+1024]=bytes(1024)
    if kind=='overwritten':raw[addr+50:addr+60]=b'xxxxxxxxxx'
    if kind=='zero':raw[:]=bytes(len(raw))
    return raw,data

class Folder(TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup);self.root=Path(tmp.name)
        self.p=self.root/'obraz.img'

class Rescue(Folder):
    def test_twelve_buffers(self):
        for fs in ('NTFS','FAT32','exFAT'):
            for mode in ('delete','format','overwritten','zero'):
                with self.subTest(fs=fs,case=mode):
                    raw,data=fixture(fs,mode);self.p.write_bytes(raw)
                    hits=r.scan(self.p);self.assertEqual(self.p.read_bytes(),raw)
                    if mode=='zero':self.assertFalse(hits);continue
                    self.assertEqual(len(hits),1);h=hits[0];self.assertEqual(h.ext,'png')
                    self.assertEqual(h.source.startswith(fs),mode=='delete')
                    self.assertEqual(raw[h.at:h.at+h.length]==data,mode!='overwritten')
                    if mode=='overwritten':self.assertIn('Niezweryfikowany',h.status)
    def test_ooxml_pdf_jpeg(self):
        from docx import Document
        from pypdf import PdfWriter
        a,b=io.BytesIO(),io.BytesIO()
        d=Document();d.add_paragraph('Próbka');d.save(a)
        pdf=PdfWriter();pdf.add_blank_page(350,550);pdf.write(b)
        arr=[a.getvalue(),b.getvalue(),picture('JPEG'),picture('WEBP')]
        raw=bytes(4*r.B-4)+bytes(100).join(arr)
        self.p.write_bytes(raw);hits=r.scan(self.p);self.assertEqual([x.ext for x in hits],['docx','pdf','jpg','webp'])
        for h,x in zip(hits,arr):self.assertEqual(raw[h.at:h.at+h.length],x)
    def test_many(self):
        data=picture();self.p.write_bytes((bytes(10)+data)*1005)
        hits=r.scan(self.p);self.assertEqual(len(hits),1005)
        with self.assertRaises(ValueError):r.export(self.p,r.fingerprint(self.p),hits,self.root)
        with tempfile.TemporaryDirectory(dir='/dev/shm' if Path('/dev/shm').exists() else None) as dst:
            if r.drives(dst)==r.drives(self.p):self.skipTest('Brak drugiego systemu plików')
            out=r.export(self.p,r.fingerprint(self.p),hits,dst)
            self.assertEqual(len(list(out.glob('*.png'))),1005)
            self.assertTrue(all(f.read_bytes()==data for f in out.glob('*.png')))
            self.assertEqual(len((out/'Wyniki.jsonl').read_text('utf8').splitlines()),1005)
    def test_resume_and_changed_device(self):
        b=os.urandom(5*r.B);reader=lambda pos,n:b[pos:pos+n]
        stopped=Event()
        with self.assertRaises(InterruptedError):r.copy_sectors(reader,len(b),'test',self.p,stopped.is_set,lambda t:stopped.set())
        self.assertFalse(self.p.exists())
        with self.assertRaises(ValueError):r.copy_sectors(reader,len(b),'inne',self.p)
        r.copy_sectors(reader,len(b),'test',self.p)
        self.assertEqual(self.p.read_bytes(),b)
        with self.assertRaises(ValueError):r.copy_sectors(reader,len(b),'test',self.p)
    def test_locked(self):
        self.p.write_bytes(b'123-FVE-FS-'+picture())
        with self.assertRaises(ValueError):r.scan(self.p)
    def test_worker(self):
        self.p.write_bytes(picture())
        raw=subprocess.check_output([sys.executable,'-B','-P',str(Path(r.__file__).with_name('safe_view.py')),str(self.p),'0','2500','png'])
        self.assertIn('img',json.loads(raw))
    def test_partial(self):
        self.p.write_bytes(picture()[:-10])
        self.assertIn('Niepełny',r.scan(self.p)[0].status)
        self.p.write_bytes(b'\0'*5+b'\0\0\x18ftypisom'+bytes(12)+b'\0\0\0\x10mdat12345678')
        self.assertIn('indeks',r.scan(self.p)[0].status)

class Data(Folder):
    def test_year(self):
        month=pw.month('kwoty za marzec 2030')
        self.assertIsNone(pw.bill(self.p,'Data 12.03.2029\nRazem 140 zł',month))
        self.assertIsNone(pw.bill(self.p,'Data wystawienia 12.02.2030\nPłatność 12.03.2030\nDo zapłaty 140 zł',month))
        self.assertEqual(pw.bill(self.p,'Data 12.03.2030\nRazem 140 zł',month)[2],14000)
        self.assertIsNone(pw.bill(self.p,'Razem 140 zł',month)[2])
    def test_sites(self):
        for p,items in [('Kawiarnia „Młynek”. Adres Lipowa 14, otwarte 08–16. Espresso 11 zł.',['Lipowa 14','11 zł','08–16']),('Kawiarnia „Młynek”. Tylko kawa na wynos.',['na wynos']),('Warsztat „Śruba”, wymiana opon od 85 zł. Zadzwoń 500 123 000.',['500 123 000','85 zł']),('Wydarzenie „Piknik”, 15 maja 2030, Park Miejski o 16:00.',['15 maja 2030','Park Miejski','16:00'])]:
            result=sites.render(sites.plan(p),'Sosna')['index.html']
            for text in items:self.assertIn(text,result[:25000])
            if 'wynos' in p:self.assertNotIn('oknie z książką',result)
    def test_long_book(self):
        b=books.new();ch=b['chapters'][0];ch['body']='XYZ '*1490+'KONIEC';received=[]
        class E:
            def ask(self,rules,data,*args):
                received.append(data['tekst']);return {'uwagi':'test'}
        result=books.generate(b,0,E(),r.quiet,'review')
        self.assertEqual(''.join(received),ch['body']);self.assertIn('2/2',result)
        b['words']=3000
        class Novel:
            def ask(self,rules,data,*args):
                return {'tekst':str(data['fragment'])+' '+'słowo '*60,'fakty':'fakt'}
        def abort(index):
            if len(ch['pending']['items'])==2:raise InterruptedError()
        with self.assertRaises(InterruptedError):books.generate(b,0,Novel(),r.quiet,checkpoint=abort)
        self.assertIn('KONIEC',ch['body']);self.assertEqual(len(ch['pending']['items']),2)
        books.generate(b,0,Novel(),r.quiet)
        self.assertEqual(ch['body'].count('słowo'),300)
        self.assertIn('KONIEC',ch['versions'][0]['body'])
    def test_response(self):
        class Fake:
            def ask(self,*args):return dict(data='2030-03-12',kwota='147,32',cytat='Rata 147,32')
        with self.assertRaises(ValueError):engine.probe_answer(Fake())
    def test_range(self):
        payload=b'GGUF'+os.urandom(7000)
        class Response(io.BytesIO):
            def __init__(self,pos,wrong=False):
                super().__init__(payload[pos:]);self.status=206 if pos else 200
                self.headers={'Content-Length':str(len(payload)-pos),'ETag':'"one"','Content-Range':f'bytes {pos+int(wrong)}-{len(payload)-1}/{len(payload)}'}
        for pct in [10,50,99]:
            pos=len(payload)*pct//100;home=self.root/str(pct)
            class Broken(Response):
                def read(self,n):
                    if self.tell():raise ConnectionResetError()
                    return super().read(pos)
            with patch.object(engine,'urlopen',return_value=Broken(0)),patch.object(guard,'offline',True):
                with self.assertRaises(RuntimeError):engine.download(home,Event(),r.quiet,consent=True)
                self.assertTrue(guard.offline)
            with patch.object(engine,'SHA',hashlib.sha256(payload).hexdigest()),patch.object(engine,'urlopen',side_effect=[Response(pos,True),Response(0)] if pct==99 else [Response(pos)]) as m:
                p=engine.download(home,Event(),r.quiet,consent=True)
                self.assertEqual(m.call_args_list[0].args[0].get_header('Range'),f'bytes={pos}-')
                self.assertEqual(p.read_bytes(),payload)
                self.assertEqual(engine.download(home,Event(),r.quiet,consent=True),p)
    def test_wrong_local(self):
        self.p.write_bytes(b'GGUF error')
        with self.assertRaises(ValueError):engine.download(self.root,Event(),r.quiet,local=self.p)
        self.assertFalse((self.root/'models'/engine.MODEL).exists())


class Extras(Folder):
    def test_limit_roundtrip(self):
        from wallfice.sheets import rules,advanced
        from wallfice.sheets.book import Book,blank_bytes
        from openpyxl import load_workbook
        b=Book(blank_bytes());n=next(iter(b.sheets))
        b=Book(rules.set_validation(b,n,(1,1,3,1),'list','Tak;Nie;Może'))
        self.assertEqual(rules.rule(b.sheets[n],'A2')[1],['Tak','Nie','Może'])
        b.set_cells({(n,'A1'):('text','Tak')})
        with self.assertRaises(ValueError):b.set_cells({(n,'A1'):('text','Nie'),(n,'A2'):('text','Błąd')})
        self.assertEqual(b.value(n,'A1'),'Tak')
        b=Book(rules.set_validation(b,n,(1,2,2,2),'whole','0;10'))
        b.set_cells({(n,'B1'):('number',8)})
        with self.assertRaises(ValueError):b.set_cells({(n,'B1'):('number',1.25)})
        with self.assertRaises(ValueError):rules.set_validation(b,n,(2,2,5,2),'whole','0;5')
        result=advanced.conditional(b,n,(1,2,2,2),'10','lessThan')
        b=Book(result)
        self.assertEqual(b.sheets[n].more_colors[0][1],'lessThan')
        w=load_workbook(io.BytesIO(result));self.assertEqual(w.active['B1'].value,8)
        self.assertEqual(len(w.active.data_validations.dataValidation),2)
        b=Book(rules.set_validation(b,n,(1,2,2,2),''))
        self.assertIsNone(rules.rule(b.sheets[n],'B1'))
    def test_xlsx_chart(self):
        from wallfice.ui.cross_office import chart_source
        from wallfice.sheets.book import Book,blank_bytes,user_value
        from wallfice.sheets.advanced import baked
        b=Book(blank_bytes());n=next(iter(b.sheets))
        b.set_cells({(n,k):user_value(v) for k,v in dict(A1='Dzień',B1='Suma',A2='Poniedziałek',B2='=E4*C2',E4='10',C2='12,50').items()})
        data=chart_source(baked(b),n,'A1:B2')
        self.assertIn('Poniedziałek | 125',data)
    def test_photo(self):
        from wallfice.office import retouch,quick
        p=self.root/'obraz.png';im=Image.new('RGB',(101,101),'white');d=ImageDraw.Draw(im);d.ellipse((17,17,83,83),fill='red');d.ellipse((34,34,66,66),fill='white')
        im.save(p);before=r.digest(p);ops=[['cut',['auto',36,None]]]
        a=retouch.render(im,ops)
        self.assertEqual(a.getpixel((50,50))[3],0)
        self.assertEqual(a.getpixel((50,20))[3],255)
        ops.extend([['stroke',['keep',.07,[[.5,.5],[.4,.4]]]],['turn',1],['contrast',1.1]])
        b=retouch.render(im,retouch.load(p,retouch.project(p,ops)))
        self.assertEqual(b.getpixel((50,50))[3],255)
        c=retouch.output(b,'JPEG','white',2)
        self.assertEqual(Image.open(io.BytesIO(c)).size,(1200,1500))
        self.assertEqual(before,r.digest(p))
        scan=retouch.render(im,[['scan',[[.1,.1],[.9,.1],[.9,.9],[.1,.9]]]])
        self.assertEqual(scan.size,(80,80))
        im=Image.effect_noise((160,160),25).convert('RGB');ImageDraw.Draw(im).ellipse((40,40,120,120),fill='green')
        self.assertEqual(retouch.cut(im).size,im.size)
    def test_pack(self):
        from wallfice.office import assist_home as ah
        paths=[self.root/f'plik{i}.txt' for i in range(3)]
        for p in paths:p.write_bytes(b'A'*61000)
        out=ah.packs(paths,100000,r.running,r.quiet)
        self.assertEqual(len(out),3)
        for t in out:
            self.assertLessEqual(len(t),100000);self.assertIsNone(zipfile.ZipFile(io.BytesIO(t)).testzip())
    def test_migration(self):
        from wallfice.office import assist_home as ah
        folder=self.root/'pliki';folder.mkdir()
        (folder/'a.txt').write_text('Łódź');(folder/'b.txt').write_text('Łódź')
        items,errors=ah.inventory(folder,r.running,r.quiet)
        self.assertFalse(errors);self.assertEqual(len(ah.duplicates(items,r.running,r.quiet)),1)
        with self.assertRaises(ValueError):ah.migrate(folder,items,folder,r.running,r.quiet)
        copy=ah.migrate(folder,items,self.root,r.running,r.quiet)
        self.assertEqual((copy/'Pliki/b.txt').read_text(),'Łódź')
        self.assertTrue((folder/'a.txt').is_file())
    def test_ics(self):
        import base64,re
        event=sites.render(sites.plan('Wydarzenie „Piknik”, 15 maja 2030, Park Miejski o 16:00.'),'Sosna')['index.html']
        raw=base64.b64decode(re.search('text/calendar;base64,([^"]+)',event)[1]).decode()
        self.assertIn('DTSTART;TZID=Europe/Warsaw:20300515T160000',raw)
        self.assertIn('LOCATION:Park Miejski',raw)
    def test_finder(self):
        from wallfice.ui.finder import matches
        import datetime
        today=datetime.date.today();last=today-datetime.timedelta(days=today.weekday()+1)
        records=[(str(i)+'.txt',22,int(datetime.datetime.combine(dt,datetime.time(12)).timestamp()*1e9),'[["w1","Wyjazd"]]',None,0,0) for i,dt in enumerate([last,today])]
        self.assertEqual(len(matches(records,'wyjazd z zeszłego tygodnia',0)),1)
    def test_pdf(self):
        from wallfice.ui.cross_office import pdf_summary
        from wallfice.editors.pdf import blank
        self.assertIn('pozostałe 1',pdf_summary(blank())[0])
    def test_assist(self):
        from wallfice.office.assist_home import route
        from wallfice.office.intent import clean
        for txt,k in [('Co mogę jeszcze zwrócić?','returns'),('Przenoszę się na nowy komputer','migrate'),('Dokończ to jutro','tomorrow'),('Co jest na tym ekranie?','explain'),('Nie mogę wysłać załącznika','send_pack')]:
            self.assertEqual(route(clean(txt)),k)


from wallfice.office import retouch
class PhotoTransfer(Folder):
    def test_mask_studio_slides_docx(self):
        from wallfice.office import webcraft,web_projects,decks,sites_local
        from docx import Document
        from pptx import Presentation
        from PIL import Image,ImageDraw
        from io import BytesIO
        im=Image.new('RGB',(800,480),'#faffa3')
        ImageDraw.Draw(im).ellipse((150,90,650,400),fill='#e12251')
        meta=Image.Exif();meta[270]='PRYWATNA_NOTKA';meta[315]='NADAWCA_TESTOWY'
        photo=self.root/'prywatny.png'
        im.save(photo,exif=meta)
        original=photo.read_bytes()
        with Image.open(photo) as raw:
            copy=retouch.render(raw,[('cut',['auto',36,None])])
        data=retouch.output(copy)
        self.assertNotEqual(copy.getpixel((0,0))[:3],(0,0,0))
        def verify(content):
            self.assertNotIn(b'PRYWATNA_NOTKA',content);self.assertNotIn(b'NADAWCA_TESTOWY',content)
            with Image.open(BytesIO(content)) as pic:
                self.assertEqual(pic.mode,'RGBA')
                self.assertEqual(pic.getpixel((0,0)),(0,0,0,0))
                self.assertEqual(pic.getpixel((pic.width//2,pic.height//2))[3],255)
                self.assertFalse(pic.getexif())
        verify(data)
        for fmt in ['JPEG','WEBP']:
            buf=retouch.output(copy,fmt)
            self.assertFalse(Image.open(BytesIO(buf)).getexif())
            self.assertNotIn(b'PRYWATNA_NOTKA',buf)
        self.assertEqual(photo.read_bytes(),original)
        result=self.root/'wynik.png';result.write_bytes(data)
        site=sites_local.plan('Studio','Portfolio');site['_photos']=[webcraft.photo(result,'Produkt')]
        page=sites_local.render(site,'Sosna')
        self.assertIn('data:image/png;base64,',page['index.html'])
        for mode in [True,False]:
            with zipfile.ZipFile(BytesIO(web_projects.package(page,mode))) as z:
                self.assertNotIn(b'data:image/',z.read('index.html'))
                images=[x for x in z.namelist() if x.endswith('.png')]
                self.assertEqual(len(images),2)
                for name in images:verify(z.read(name))
        prs=Presentation();slide=prs.slides.add_slide(prs.slide_layouts[6])
        decks.photo(slide,data)
        doc=Document();doc.add_picture(BytesIO(data))
        for document,subdir in [(doc,'word/media/'),(prs,'ppt/media/')]:
            stream=BytesIO();document.save(stream)
            with zipfile.ZipFile(stream) as z:
                names=[n for n in z.namelist() if n.startswith(subdir)]
                self.assertEqual(len(names),1);verify(z.read(names[0]))
    def test_stripes(self):
        from PIL import Image,ImageDraw
        img=Image.new('RGB',(210,189));draw=ImageDraw.Draw(img)
        for j in range(210):
            draw.line((j,0,j,189),fill=('#9dbebc' if j%7<3 else '#294850'))
        draw.ellipse((23,13,170,155),fill=(202,45,65))
        mask=retouch.cut(img)
        self.assertGreater(mask.getpixel((100,90)),125)
        self.assertLess(mask.getpixel((200,30)),125)

