from pathlib import Path
import tempfile,unittest,sqlite3,io,zipfile,datetime as dt
from lxml import etree
from PIL import Image
from wallfice.office import webcraft,sites_local as sites,books,planner,personal,intent,book_sample
from wallfice.ui import formula_lab,library_view
from wallfice.sheets.book import Book,blank_bytes
from docx import Document

class Personal(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(':memory:');self.db.row_factory=sqlite3.Row
        personal.init(self.db);planner.init(self.db);books.init(self.db)
        self.addCleanup(self.db.close)
    def test_route(self):
        for text,tool in [('napisz mi książkę','writer'),('Kiedy kończy mi się umowa','agenda'),('czytaj książkę','reader'),('zrób mi stronę','code'),('przypomnij jutro','agenda'),('napisz kryminał','writer'),('E4*B2','sheet')]:
            self.assertEqual(intent.understand(text),tool,text)
    def test_alarm_before_due_restart(self):
        db=self.db;planner.put(db,'Próba','Termin','2028-02-29','13:30',1)
        for day,hour,count in [(27,15,0),(28,13,0),(28,14,1),(28,18,0),(29,10,0),(29,14,1),(29,19,0)]:
            due=planner.pending(db,dt.datetime(2028,2,day,hour))
            self.assertEqual(len(due),count);planner.acknowledge(db,due)
        planner.complete(db,planner.entries(db)[0])
        self.assertFalse(planner.pending(db,dt.datetime(2029,1,1)))
    def test_snooze(self):
        d=dt.datetime(2026,1,1,10,1)
        personal.keep(self.db,'Próba','Umowa',day='2026-01-01')
        planner.snooze(self.db,planner.entries(self.db)[0],d)
        self.assertFalse(planner.pending(self.db,d))
        self.assertEqual(len(planner.pending(self.db,d+dt.timedelta(hours=1))),1)
    def test_renewal(self):
        db=self.db;planner.put(db,'Karnet','Subskrypcja','2028-01-31',cycle=1)
        for day in ['2028-02-29','2028-03-31','2028-04-30']:
            planner.complete(db,planner.entries(db)[0])
            self.assertEqual(planner.entries(db)[0]['day'],day)
    def test_archive_delete_and_update(self):
        k=planner.put(self.db,'Rower','Gwarancja','2028-03-04',lead=5)
        with self.db:self.db.execute("UPDATE dom_items SET day='2029-01-01' WHERE id=?",(k,))
        self.assertFalse(self.db.execute("SELECT item FROM home_alarm").fetchall())
        planner.complete(self.db,planner.entries(self.db)[0])
        with self.db:self.db.execute('DELETE FROM dom_items WHERE id=?',(k,))
        self.assertFalse(self.db.execute("SELECT item FROM home_alarm").fetchall())
    def test_ics(self):
        planner.put(self.db,'Łódź, serwis; próba\n'+('Ż'*96),'Licencja','2027-01-02',lead=7,body='POUFNY FRAGMENT',path='D:/sekret')
        ics=planner.ics(planner.entries(self.db))
        self.assertIn(b'TRIGGER:-P7D',ics);self.assertNotIn(b'POUFNY',ics);self.assertNotIn(b'sekret',ics)
        self.assertLessEqual(max(map(len,ics.splitlines())),75)
        self.assertIn(r'\, serwis\;',ics.decode())
    def test_extract(self):
        rows=planner.candidates('Gwarancja ważna do 26-03-2027\nUmowa od 01.01.2027 do 31.12.2028\nRachunek 31.02.2029')
        self.assertEqual([x[0] for x in rows],['2027-03-26','2027-01-01','2028-12-31'])
        self.assertEqual(planner.candidates('Przypomnij jutro o 13:15',dt.date(2026,12,31))[0][::3],('2027-01-01','13:15'))
    def test_duplicate(self):
        planner.put(self.db,'Termin','Termin','2027-04-05')
        with self.assertRaises(ValueError):planner.put(self.db,'Termin','Termin','2027-04-05')
        self.assertEqual(len(planner.entries(self.db)),1)
    def test_private_export(self):
        b=book_sample.sample();b['title']='A & B <C>';b['author']='Ania & Jan';b['ending']='POUFNA NOTATKA';b['chapters'][0]['review']='ZABRONIONY DETAL'
        with zipfile.ZipFile(io.BytesIO(books.export(b,'EPUB'))) as z:
            self.assertEqual(z.infolist()[0].filename,'mimetype')
            self.assertEqual(z.infolist()[0].compress_type,zipfile.ZIP_STORED)
            for name in z.namelist():
                if name.endswith(('.xml','.xhtml','.opf')):etree.fromstring(z.read(name))
                self.assertNotIn(b'POUFNA',z.read(name));self.assertNotIn(b'ZABRONIONY',z.read(name))
        body=' '.join(k.text for k in Document(io.BytesIO(books.export(b,'DOCX'))).paragraphs)
        self.assertIn('Oryginał wezmę',body);self.assertNotIn('POUFNA',body)
        self.assertNotIn(b'POUFNA',books.export(b,'TXT'))
    def test_open_book(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'test.epub';p.write_bytes(books.export(book_sample.sample(),'EPUB'))
            self.assertEqual([x[0] for x in library_view.pages(p)],['Ostatni seans','Puste miejsce','Dźwięk','Podpis'])
    def test_history(self):
        b=book_sample.sample();c=b['chapters'][0];original=c['body'];books.history(c);c['body']='Test.';books.save(self.db,b)
        c=books.load(self.db,b['id'])['chapters'][0]
        c['lock']=True
        with self.assertRaises(ValueError):books.restore(c)
        c['lock']=False;books.restore(c);self.assertEqual(c['body'],original)
    def test_book_guard(self):
        b=books.new('Bajka o kocie');self.assertEqual(b['genre'],'Baśń')
        self.assertGreater(len(books.check(b)),5)
        with self.assertRaises(ValueError):books.export(b,'EPUB')
        with self.assertRaises(ValueError):books.ask(type('Bad',(),{'ask':lambda *a: {'a':''}})(),'test',{},books.schema('a'),200)
    def test_context(self):
        b=book_sample.sample();v=books.context(b,2)
        self.assertIn('Wycinek usunięto',str(v['fakty_z_poprzednich']))
        self.assertNotIn(b['chapters'][3]['body'],str(v))
    def test_book_quality(self):
        b=book_sample.sample();b['chapters'][1]['body']=b['chapters'][0]['body']
        self.assertTrue(any('Powtórzenie' in x for x in books.check(b)))
    def test_website_variations(self):
        for style in sites.STYLES:
            data=sites.plan('„Test”',style)
            for color in sites.PALETTES:
                page=sites.render(data,color,'x@example.invalid')
                self.assertEqual(webcraft.audit(page),[])
                self.assertIn('aria-controls',page['index.html'])
                self.assertNotIn('https://',page['index.html'])
    def test_website_sections(self):
        data=sites.plan('Portfolio');data['_order']=['questions','offer']
        html=sites.render(data,'Sosna')['index.html']
        self.assertLess(html.index('id="questions"'),html.index('id="offer"'))
        self.assertNotIn('id="story"',html)
    def test_website_check(self):
        page=sites.render(sites.plan('Kawiarnia'),'Sosna')
        self.assertIn('telefonu',webcraft.audit(page)[0])
        page['index.html']+='<a href="#x">Z</a><img src="a.jpg">'
        self.assertGreaterEqual(len(webcraft.audit(page)),4)
    def test_html_escapes(self):
        d=sites.plan('Test');d['intro']='<img src="x" onload="bad()">';d['about']='</div><script>bad()</script>'
        page=sites.render(d,'Sosna')['index.html']
        self.assertNotIn('<script>bad()',page);self.assertNotIn(d['intro'],page)
    def test_local_photos(self):
        with tempfile.TemporaryDirectory() as td:
            f=Path(td)/'x.jpg';Image.new('RGB',(1400,800),'blue').save(f)
            photo=webcraft.photo(f,'Zdjęcie 1');d=sites.plan('Pracownia')
            d['_photos']=[photo,photo]
            h=sites.render(d,'Sosna')['index.html']
            self.assertIn('id="gallery"',h);self.assertNotIn(str(f),h)
            with self.assertRaises(ValueError):webcraft.photo(f,'')
    def test_formula_isolation(self):
        b=Book(blank_bytes());n=next(iter(b.sheets));b.set_cells({(n,'E4'):('number',10),(n,'B2'):('number',12.5)})
        before=(b.raw(n,'C4'),len(b.undo_stack),list(b.sheets[n].changes))
        self.assertEqual(formula_lab.preview(b,n,'C4','E4*B2')[:2],('=E4*B2','125'))
        self.assertEqual(before,(b.raw(n,'C4'),len(b.undo_stack),list(b.sheets[n].changes)))
    def test_formula_error(self):
        b=Book(blank_bytes());n=next(iter(b.sheets))
        with self.assertRaisesRegex(ValueError,'dzielnik'):formula_lab.preview(b,n,'A1','=1/0')
        with self.assertRaisesRegex(ValueError,'własnej'):formula_lab.preview(b,n,'A1','=A1+1')

