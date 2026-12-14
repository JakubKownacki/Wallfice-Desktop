import os
os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
import unittest, tempfile, sqlite3, io, zipfile, time, sys
from pathlib import Path
from unittest.mock import patch
from docx import Document
from wallfice.office import law_pl as pl, briefs as b, books
from PySide6.QtWidgets import QApplication, QWidget, QDialog
from PySide6.QtCore import QTimer
from PySide6.QtTest import QTest

def match(raw,mode=0,dpa=False):
    return {f.code for f in pl.scan([b.parse(t,str(i)) for i,t in enumerate(raw.splitlines())],mode=mode,dpa=dpa)}

class Rules(unittest.TestCase):
    def test_intents(self):
        for text,kind in [('Sprawdź umowę',3),('Analiza licencji',3),('Wygeneruj umowę',1),('sporządź umowę licencyjną',2),('Zrób prezentację z umów',0),('Napisz książkę o umowach',None),('Kiedy kończy mi się umowa',None)]:
            self.assertEqual(b.route(text),kind)
    def test_penalty(self):
        self.assertIn('penalty',match('Kara umowna za opóźnienie w zapłacie wynosi 5 zł.'))
        self.assertIn('penalty',match('Za brak zapłaty naliczamy karę umowną.'))
        self.assertNotIn('penalty',match('Kara umowna za brak dostawy wynosi 5 zł.'))
        self.assertNotIn('penalty',match('Nie nalicza się kary umownej za brak zapłaty.'))
    def test_spill(self):
        self.assertIn('penalty',match('Kara umowna za\nbrak zapłaty.'))
    def test_liability(self):
        self.assertIn('intent',match('Wykonawca nie odpowiada za szkody umyślne.'))
        self.assertNotIn('intent',match('Wykonawca nie odpowiada za szkody z wyjątkiem szkód wyrządzonych umyślnie.'))
        self.assertIn('exit',match('Strony wyłączają wypowiedzenie z ważnych powodów.'))
    def test_license(self):
        self.assertIn('exclusive',match('Licencja wyłączna.'))
        self.assertNotIn('exclusive',match('Licencja niewyłączna.'))
        self.assertIn('fields',match('Wszelkie pola eksploatacji.'))
        self.assertIn('future',match('Wszystkie przyszłe utwory.'))
        self.assertIn('personal',match('Autor zrzeka się autorskich praw osobistych.'))
        self.assertIn('transfer',match('Twórca przenosi autorskie prawa majątkowe.'))
        self.assertNotIn('transfer',match('Umowa nie przenosi autorskich praw majątkowych.'))
    def test_pay(self):
        for mode,limit in [(1,60),(2,60),(3,30),(4,60)]:
            self.assertIn('time',match(f'Termin płatności {limit+1} dni od faktury.',mode))
            self.assertNotIn('time',match(f'Termin płatności {limit} dni od faktury.',mode))
        self.assertNotIn('time',match('Płatność 90 dni.',5))
        self.assertNotIn('time',match('Okres wypowiedzenia 90 dni.'))
    def test_consumer(self):
        self.assertTrue({'change','renew','consumer','return'}<=match('Konsument zawiera umowę na odległość.\nUmowa przedłuża się automatycznie.\nSprzedawca może jednostronnie zmienić cenę.'))
    def test_data(self):
        self.assertIn('dpa',match('Umowa powierzenia przetwarzania danych.'))
        self.assertNotIn('dpa',match('Kontakt, imię i telefon służbowy.'))
        self.assertIn('dpa',match('Usługi',dpa=True))
    def test_date(self):
        self.assertIn('date',match('Termin 31.04.2027'))
        self.assertNotIn('date',match('Termin 29.02.2028'))
    def test_empty(self):
        self.assertIn('empty',match(''))
    def test_html(self):
        raw=pl.report([pl.Finding(0,'x','<script>','<img src=x>',quote='<b>')],'<img>',0,False).decode()
        self.assertNotIn('<script>',raw);self.assertNotIn('<img',raw)
        self.assertIn('&lt;b&gt;',raw)
    def test_roundtrip(self):
        for k in (1,2):
            keys=b.LICENSE if k==2 else b.SERVICE
            v={x:'Zażółć '+x for x in keys};v['price']='9 000 zł'
            raw=b.produce(k,[],[],'',0,v,{},True)
            self.assertEqual(len(pl.verify_docx(raw,k,v)),64)
            v['price']='9 100 zł'
            with self.assertRaises(ValueError):pl.verify_docx(raw,k,v)
    def test_transfer(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'Propozycja.txt'
            p.write_text('Wynagrodzenie: 8 000 zł\nKara umowna za brak zapłaty 400 zł.',encoding='utf-8')
            s=b.inspect(p,lambda:False)
            marks=pl.project(1,dict(price='4 000 zł'),[s])+pl.source_review([s])
            self.assertTrue({'delta','omitted','penalty'}<={f.code for f in marks})
            p.write_text('Inna wersja')
            with self.assertRaises(ValueError):b.produce(1,[s],[],'',0,{}, {},False)
    def test_ocr(self):
        s=b.Source(Path('test.pdf'),'abc',(b.Quote('Dane','Strona 1 · OCR'),))
        self.assertIn('ocr',[f.code for f in pl.source_review([s])])
    def test_table(self):
        with tempfile.TemporaryDirectory() as td:
            f=Path(td)/'a.docx'
            d=Document();t=d.add_table(1,2);t.cell(0,0).text='Termin płatności';t.cell(0,1).text='90 dni'
            d.save(f);s=b.inspect(f,lambda:False)
            self.assertIn('Tabela',pl.source_review([s])[0].where)
    def test_no_false_success(self):
        doc=b.contract(1,{},include=False)
        self.assertNotIn('Karta kontroli',str([p.text for p in Document(io.BytesIO(doc)).paragraphs]))
        self.assertTrue(any(f.code=='required' for f in pl.project(1,{})))

class Dialog(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])
    def test_report_and_jump(self):
        from wallfice.ui.law_review import Review
        rows=[b.parse('Termin płatności 45 dni','Akapit 9')]
        selected=[]
        d=Review(None,lambda m,a:pl.scan(rows,mode=m,dpa=a),'test',selected.append)
        d.show();QTest.qWait(20)
        self.assertFalse(d.rows);d.mode.setCurrentIndex(3)
        self.assertEqual(d.current().code,'time')
        d.dpa.setChecked(True);self.assertEqual(len(d.rows),2)
        d.search.setText('45 dni');self.assertEqual(d.lst.count(),1)
        d.locate_row();self.assertEqual(selected[0].where,'Akapit 9')
        d.deleteLater()
class Comparisons(unittest.TestCase):
    def pair(self,a,beta):
        return [b.Source(Path(str(i)+'.txt'),'abc',(b.parse(t,'Akapit 1'),)) for i,t in enumerate((a,beta))]
    def test_examples(self):
        items,err=b.read(sorted((Path(b.__file__).parents[1]/'resources').glob('Album-*.txt')),lambda:False,lambda s:None)
        self.assertEqual(len(items),2);self.assertFalse(err)
        self.assertEqual(len(pl.compare_numbers(items)),5)
        self.assertTrue({'penalty','roles','dpa','time','fields','number','diff'}<={f.code for f in pl.source_review(items)})
    def test_numbers_without_labels(self):
        pair=self.pair('Kwotę 800 zł zapłaci do 01.03.2027.','Kwotę 810 zł zapłaci do 02.03.2027.')
        self.assertEqual(len(pl.compare_numbers(pair)),4)
    def test_term_equivalence(self):
        pair=self.pair('Kwotę 1 800 zł zapłaci do 01.03.2027.','Kwotę 1800,00 PLN zapłaci do 2027-03-01.')
        self.assertFalse(pl.compare_numbers(pair))
    def test_distinct_documents(self):
        self.assertNotIn('dpa',{f.code for f in pl.source_review(self.pair('powierza','przetwarzanie danych.'))})
    def test_quote_field_boundary(self):
        rows=[b.parse('Termin płatności: 90 dni','wiersz 1'),b.parse('Wynagrodzenie: 140 zł','wiersz 2')]
        self.assertNotIn('140',pl.scan(rows)[0].quote)
    def test_both_renewals(self):
        for phrase in ('Umowa automatycznie się przedłuża.','Umowa przedłuża się automatycznie.'):
            self.assertIn('renew',match(phrase))
    def test_no_date_mistaken_for_payment(self):
        self.assertNotIn('time',match('Termin zapłaty określono w załączniku; termin wypowiedzenia 90 dni.'))
    def test_negated_assignment(self):
        self.assertNotIn('transfer',match('Wzór nie przenosi autorskich praw majątkowych.'))
    def test_revisions(self):
        from docx.oxml import OxmlElement
        from docx.oxml.ns import qn
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'test.docx';doc=Document();row=doc.add_paragraph('Umowa')
            ins=OxmlElement('w:ins');ins.set(qn('w:id'),'2');row._p.append(ins);doc.save(p)
            self.assertTrue(b.inspect(p,lambda:False).warnings)
    def test_reference_match(self):
        q=b.parse('Termin płatności: 90 dni','Akapit 1')
        src=b.Source(Path('Zrodlo.txt'),'abc',(q,))
        raw=b.contract(1,{'pay':'30 dni'},{'pay':(src,0)},True)
        self.assertNotIn('Zrodlo.txt',' '.join(p.text for p in Document(io.BytesIO(raw)).paragraphs))

class Publication(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])
    def setUp(self):
        from wallfice.office.print_run import sample
        from wallfice.office import book_tools
        self.novel=sample();self.tools=book_tools
    def test_pdf(self):
        from pypdf import PdfReader
        raw=books.export(self.novel,'PDF')
        pages=PdfReader(io.BytesIO(raw)).pages
        self.assertGreaterEqual(len(pages),15)
        full=' '.join(' '.join(p.extract_text() for p in pages).split())
        self.assertNotIn(self.novel['ending'],full)
        self.assertIn('Olek',full)
    def test_book(self):
        self.assertEqual(len(self.novel['chapters']),13)
        self.assertFalse(books.check(self.novel))
        self.assertGreater(self.tools.reading(self.novel)[0],3300)
    def test_reorder(self):
        old=self.novel['chapters'].copy()
        self.novel['chapters'].insert(0,books.chapter('Prolog',''))
        self.tools.rearrange(self.novel,old)
        self.assertEqual(self.novel['cards']['Tropy'][0][1:3],['2','9'])
        self.assertEqual(self.novel['cards']['Wiedza'][0][2:4],['9','11'])
        self.assertFalse(any('brakuje cytatu' in t for t in books.check(self.novel)))
    def test_delete(self):
        old=self.novel['chapters'].copy();self.novel['chapters'].pop(7)
        self.tools.rearrange(self.novel,old);self.assertIn('?',self.novel['cards']['Wiedza'][0])
        self.assertTrue(books.check(self.novel))
    def test_search(self):
        i,k,n,*_=next(self.tools.overview(self.novel,'ROWER jadący'))
        self.assertEqual(i,9);self.assertEqual(self.novel['chapters'][i]['body'][k:k+n],'rower jadący')
    def test_map(self):
        self.novel['chapters'][1]['body']=self.novel['chapters'][0]['body']
        self.assertIn('Powtórzony akapit',str(list(self.tools.overview(self.novel))))
    def test_epub(self):
        from xml.etree import ElementTree as ET
        self.novel['dedication']='Dla Łucji & Niny.'
        with zipfile.ZipFile(io.BytesIO(books.export(self.novel,'EPUB'))) as z:
            self.assertIn('OPS/cover.jpg',z.namelist())
            self.assertIn(b'&amp;',z.read('OPS/c1.xhtml'))
            self.assertIn(b'<a href="https://eli.gov.pl',z.read('OPS/c13.xhtml'))
            for name in z.namelist():
                if name.endswith(('.xml','.xhtml','.opf')):ET.fromstring(z.read(name))
                self.assertNotIn(self.novel['ending'].encode(),z.read(name))
    def test_read_back(self):
        from wallfice.ui.library_view import pages
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'test.epub';p.write_bytes(books.export(self.novel,'EPUB'))
            self.assertIn('Sześć palców',[x[0] for x in pages(p)])
            self.assertIn('rower jadący',str(pages(p)))
