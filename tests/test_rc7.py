"""Offline acceptance checks for RC7."""
import hashlib, http.client, io, ssl, tempfile, time, unittest, zipfile
from pathlib import Path
from PIL import Image
from wallfice.office import handy,intent,sites_local as sites,decks
from wallfice.ui import relay,school,library_view,finder

class Everyday(unittest.TestCase):
    def setUp(self):
        td=tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.root=Path(td.name)

    def test_requests(self):
        for text,key in [('Zrób mi stronę dla kawiarni','code'),('Chcę poczytać książkę','reader'),
                ('Zrób quiz z notatek','quiz'),('Stwórz prezentację z notatek','gift'),
                ('Połącz zdjęcia w PDF do 2 MB','pdf'),('Znajdź mój rachunek','find'),
                ('Zrób tabelę ze zdjęcia','picture_table'),('Nagraj ekran','record'),
                ('Zrób GIF z filmu','video'),('Sprawdź plik przed wysłaniem','check')]:
            with self.subTest(text=text):
                self.assertEqual(intent.understand(text),key)

    def test_media_modes(self):
        for text,key in [('Wycisz film','mute'),('Połącz filmy','join'),('GIF z nagrania','gif'),
            ('Usuń szum','noise'),('Klatka z filmu','still'),('Wygeneruj napisy','words'),
            ('Film pionowy','portrait'),('Rozmyj środek filmu','blur')]:
            self.assertEqual((intent.understand(text),intent.video_action(text)),('video',key))

    def test_epub_sequence(self):
        p=self.root/'test.epub'
        with zipfile.ZipFile(p,'w') as z:
            z.writestr('META-INF/container.xml','<container><rootfiles><rootfile full-path="OPS/book.opf"/></rootfiles></container>')
            z.writestr('OPS/book.opf','<package><manifest><item id="a" href="a.xhtml"/><item id="b" href="b.xhtml"/></manifest><spine><itemref idref="b"/><itemref idref="a"/></spine></package>')
            for n in ('a','b'):
                z.writestr('OPS/'+n+'.xhtml',f'<html xmlns="http://www.w3.org/1999/xhtml"><body><h1>{n}</h1><p>Zażółć <i>gęślą</i> jaźń.</p><script>hidden</script></body></html>')
        parts=library_view.pages(p)
        self.assertEqual([x[0] for x in parts],['b','a'])
        self.assertIn('gęślą',parts[1][1])
        self.assertNotIn('hidden',parts[0][1])

    def test_book_pages(self):
        t='Ala ma kota.\n'*1527
        parts=list(library_view.split_text(t))
        self.assertGreater(len(parts),4)
        self.assertEqual(''.join(''.join(parts).split()),''.join(t.split()))

    def test_local_site_files(self):
        data=sites.plan('Stwórz stronę dla kawiarni „Na Rynku”')
        self.assertEqual(data['brand'],'Na Rynku')
        for p in sites.PALETTES:
            files=sites.render(data,p)
            with zipfile.ZipFile(io.BytesIO(sites.archive(files))) as z:
                self.assertEqual(set(z.namelist()),set(sites.FILES))
                self.assertIn('Na Rynku',z.read('index.html').decode())
                self.assertIn('sandbox="allow-scripts"',sites.preview(files))

    def test_site_copy_escaped(self):
        data=sites.plan('Portfolio')
        data['brand']='<script>bad()</script>'
        self.assertNotIn(data['brand'],sites.render(data,'Sosna')['index.html'])
        with self.assertRaises(ValueError):sites.render(data,'Sosna','niepoprawny')

    def test_amount_review(self):
        self.assertEqual(handy.suggest('RAZEM 1 203,40 PLN\nTermin płatności 02.03.2027'),('1203,40','2027-03-02'))
        self.assertEqual(handy.suggest('Razem 78,94\nRazem 99,50\nTermin płatności 30.02.2027'),('',''))

    def test_sheet_from_scan(self):
        import openpyxl
        buf=io.BytesIO(handy.spreadsheet('Opis;Kod;Cena\n=2+2;00001;3,50'))
        wb=openpyxl.load_workbook(buf)
        self.assertEqual(wb.active['A2'].data_type,'s')
        self.assertEqual(wb.active['B2'].value,'00001')
        self.assertEqual(wb.active['C2'].value,3.5)
        wb.close()

    def test_study_and_deck(self):
        text='Wisła: rzeka\nWarszawa: stolica Polski\nTatry: góry\nBałtyk: morze'
        self.assertEqual(school.cards(text)[1][:2],('Warszawa','stolica Polski'))
        data=school.slideshow(text,'Polska',next(iter(decks.STYLES)))
        f=self.root/'test.pptx';f.write_bytes(data)
        self.assertIn('Bałtyk',handy.restore(f))
        with zipfile.ZipFile(f) as z:
            self.assertIn('ppt/slides/slide3.xml',z.namelist())
            self.assertIn('Warszawa',z.read('ppt/notesSlides/notesSlide1.xml').decode())

    def test_folder_refresh(self):
        f=self.root/'dane.txt';f.write_text('Wymiana akumulatora',encoding='utf8')
        scan=lambda cache:finder.collect(self.root,True,False,cache,lambda:False,lambda msg:None)[0]
        rows=scan({})
        self.assertEqual(len(finder.matches(rows,'akumulatora',0)),1)
        self.assertEqual(rows,scan({r[0]:r for r in rows}))
        f.write_text('Nowy tekst',encoding='utf8')
        self.assertFalse(finder.matches(scan({r[0]:r for r in rows}),'akumulatora',0))

    def test_photo_match(self):
        for i in range(2):Image.new('RGB',(26,20),'green').save(self.root/f'f{i}.jpg')
        rows,n=finder.collect(self.root,False,False,{},lambda:False,lambda msg:None)
        self.assertEqual((len(finder.matches(rows,'',2)),n),(2,0))

    def session(self,mode,share=None):
        s=relay.Session('127.0.0.1',mode,share)
        self.addCleanup(s.close)
        return s

    def post(self,s,data=b'abc',name='abc.txt',auth=True):
        ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        ctx.check_hostname=False;ctx.verify_mode=ssl.CERT_NONE
        c=http.client.HTTPSConnection('127.0.0.1',s.server.server_port,context=ctx,timeout=3)
        try:
            c.connect()
            self.assertEqual(hashlib.sha256(c.sock.getpeercert(binary_form=True)).hexdigest(),s.fingerprint.replace(':',''))
            c.request('POST','/task',body=data,headers={'Authorization':'Bearer '+(s.token if auth else ''),'X-Name':name})
            r=c.getresponse()
            return r.status,r.read()
        finally:c.close()

    def test_single_file_transfer(self):
        s=self.session('receive')
        self.assertEqual(self.post(s,auth=False)[0],403)
        self.assertEqual(self.post(s,name='x.exe')[0],415)
        self.assertEqual(self.post(s)[0],200)
        self.assertEqual(s.items.get_nowait(),('abc.txt',b'abc'))
        self.assertEqual(self.post(s)[0],409)

    def test_one_download(self):
        s=self.session('send',(Path('raport.pdf'),b'plik'))
        self.assertEqual(self.post(s,b''),(200,b'plik'))
        self.assertEqual(self.post(s,b'')[0],409)

    def test_presenter_commands(self):
        s=self.session('remote')
        for k in ('next','back','dark'):
            self.assertEqual(self.post(s,k.encode())[0],200)
            self.assertEqual(s.items.get_nowait(),k)
        self.assertEqual(self.post(s,b'other')[0],400)
        s.until=time.monotonic()-1
        self.assertEqual(self.post(s,b'next')[0],403)

    def test_text_transfer(self):
        s=self.session('text')
        self.assertEqual(self.post(s,b'a'*50001)[0],413)
        self.assertEqual(self.post(s,'Łąka'.encode())[0],200)
        self.assertEqual(s.items.get_nowait(),'Łąka')

