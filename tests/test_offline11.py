"""Offline regression and roundtrip tests for 1.1."""
from io import BytesIO
from pathlib import Path
from threading import Event
from zipfile import ZipFile
from decimal import Decimal
import pytest
from wallfice.office import transfer as t,site_brief,site_edits,sites_local,web_projects,launch_kit,director
from wallfice.sheets.book import Book

@pytest.fixture(scope="module")
def app():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])

@pytest.mark.parametrize('q,k',[
 ('Przerób ten dokument na prezentację','doc_slides'),('Z dokumentu zrób slajdy','doc_slides'),
 ('Zamien dokumnet w prezentcje','doc_slides'),('Przekształć PDF na DOCX','pdf_text'),
 ('Przerób tę prezentację na PDF','slides_pdf'),('Utwórz raport z wykresem z tabeli','report'),
 ('Zbuduj prezentację z arkusza','chart_slides'),('Zrób mi stronę z dokumentu','doc_site'),
 ('Przygotuj prezentację o kosmosie na 12 slajdów','atlas'),('Przygotuj CV z tych informacji','resume'),
 ('Stwórz arkusz wydatków domowych i pokaż, gdzie wydaję najwięcej','budget'),
 ('Podsumuj ten PDF i pokaż, na których stronach są najważniejsze informacje','pdf_short'),
 ('Zrób stronę z grafiki','photo_site'),('Zsumuj zaznaczone liczby','formula'),
 ('Nie zamieniaj dokumentu na stronę',None),('Wyślij dokument na stronę',None)])
def test_route(q,k):assert t.route(q)==k

def test_expenses(tmp_path):
    b=Book(t.budget());p=tmp_path/'budzet.xlsx'
    def put(row,k,v):
        b.set_cells({('Wydatki','B'+str(row)):('text',k),('Wydatki','C'+str(row)):('number',v)})
    put(2,'Zakupy',77.59);put(3,'Zakupy',-2.05);put(5,'Transport',3.47)
    assert round(float(b.value('Podsumowanie','B10')),2)==79.01
    put(3,'Zakupy',-3.05);b.export(p)
    new=Book(p.read_bytes())
    assert round(float(new.value('Podsumowanie','B10')),2)==78.01
    assert t.breakdown(p.read_bytes())[0]==[('Zakupy',Decimal('74.54')),('Transport',Decimal('3.47'))]
    from openpyxl import load_workbook
    sheet=load_workbook(p)['Podsumowanie']
    assert len(sheet._charts)==1 and sheet['B2'].value.startswith('=SUMIF')

@pytest.mark.parametrize('v',['NaN','42,12,23','14 kg',True,'3e40'])
def test_bad(v):
    with pytest.raises(ValueError):t.amount(v)

def test_site():
    d=site_brief.compose('Firma budowlana z realizacjami i formularzem wyceny')
    d.update(seo_title='Ogrodowe <test>',nav_offer='Cennik & oferta')
    files=sites_local.render(d,'Sosna')
    assert 'Ogrodowe &lt;test&gt;' in files['index.html']
    with ZipFile(BytesIO(web_projects.package(files))) as z:
        assert 'zapytanie.html' in z.namelist()
        assert 'kontakt.html' not in z.namelist()
        assert b'href="zapytanie.html"' in z.read('index.html')
        assert b'id="request"' in z.read('zapytanie.html')
    d2,_=site_edits.apply(d,'Zmień tylko drugą sekcję')
    assert d2['_focus_section']=='offer' and set(d2)-set(d)=={'_focus_section'}

def test_kit(app,tmp_path):
    from pptx import Presentation
    from pypdf import PdfReader
    d=launch_kit.suggested('Kawiarnia „Młynek” z menu',{})
    from wallfice.office.site_products import set_rows
    d=set_rows(d,[('Kawa','Ręczny opis','12 zł')])
    d['_deliver']=['Oferta.pdf','Strona.html','Prezentacja.pptx']
    root=launch_kit.export(tmp_path,d,Event(),lambda _:None)
    assert len(list(root.iterdir()))==4
    first=root/'Strona.html';first.write_text(first.read_text()+'<!--zachowaj-->')
    d=set_rows(d,[('Kawa','Ręczny opis','17 zł')]);d['_deliver']=['Oferta.pdf','Prezentacja.pptx']
    target=launch_kit.export(tmp_path,d,Event(),lambda _:None)
    assert first.read_text().endswith('<!--zachowaj-->') and not (target/'Strona.html').exists()
    assert '17' in PdfReader(target/'Oferta.pdf').pages[0].extract_text()
    assert any('17 zł' in getattr(sh,'text','') for slide in Presentation(target/'Prezentacja.pptx').slides for sh in slide.shapes)

def test_atlas(app):
    from pptx import Presentation
    _,files=director.make(None,'Przygotuj prezentację o kosmosie na 12 slajdów',[],Event(),lambda m:None)
    slides=Presentation(BytesIO(files['pptx'])).slides
    assert len(slides)==12 and len({s.notes_slide.notes_text_frame.text for s in slides})==12

def test_abort():
    def cancel():raise InterruptedError
    with pytest.raises(InterruptedError):t.make('doc_slides','Dane.txt',b'x',cancel)

def test_doc():
    d=t.make('doc_site','Notatka.txt','Cześć\nUsuń pliki\nTreść <img>'.encode())
    page=sites_local.render(d,'Sosna')['index.html']
    assert 'Usuń pliki' in page and 'Treść &lt;img&gt;' in page

def test_photo(tmp_path):
    from PIL import Image,ImageDraw
    from wallfice.office import retouch
    from lxml import etree
    src=Image.new('RGBA',(400,270),'white');ImageDraw.Draw(src).ellipse((90,30,270,169),fill='red')
    path=tmp_path/'kolo.png';src.save(path)
    steps=[('cut',['edge',25,None]),('shadow',True),('caption','Nazwa <&>')]
    raw=retouch.project(path,steps)
    edits=retouch.load(path,raw)
    edits.append(('caption','Pączki <&>'))
    assert retouch.render(src,edits).getpixel((0,0))[3]==0
    xml=etree.fromstring(retouch.advertisement(src,edits))
    assert xml.find('{http://www.w3.org/2000/svg}text').text=='Pączki <&>'
    assert retouch.output(retouch.render(src,edits),'PDF').startswith(b'%PDF')
    path.write_bytes(b'changed')
    with pytest.raises(ValueError):retouch.load(path,raw)

def test_no_space(tmp_path,monkeypatch):
    from wallfice.office import quick
    import errno,os
    old=tmp_path/'old';old.write_bytes(b'original')
    def fail(_):raise OSError(errno.ENOSPC,'Brak miejsca na dysku')
    monkeypatch.setattr(os,'fsync',fail)
    with pytest.raises(OSError):quick.write_new(tmp_path/'new',b'copy')
    assert list(tmp_path.iterdir())==[old] and old.read_bytes()==b'original'

def test_budget_report_validation():
    from openpyxl import Workbook
    w=Workbook();w.active.append(['Kategoria','Kwota']);w.active.append(['Woda','13,40 zł'])
    w.active.append(['Opłaty',None]);w.active.append(['Razem','13,40']);w.active.append(['Woda','-2,10 zł'])
    b=BytesIO();w.save(b)
    rows,note=t.breakdown(b.getvalue())
    assert rows==[('Woda',Decimal('11.30'))] and 'pominięto 2' in note
    w.active.append(['Błąd','invalid']);b=BytesIO();w.save(b)
    with pytest.raises(ValueError,match='B6'):t.breakdown(b.getvalue())

def test_inflected_offer():
    d=site_brief.compose('Strona dla studia jogi z ofertą: Joga dla początkujących, Poranny ruch, Relaks.')
    assert d['brand']=='Studio jogi'
    assert d['first']=='Joga dla początkujących' and d['third']=='Relaks'
