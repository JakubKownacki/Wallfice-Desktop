"""Regression cases for the 1.2 offline workflows."""
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile
from decimal import Decimal
from threading import Event
from datetime import date
import pytest
from PySide6.QtWidgets import QApplication
app=QApplication.instance() or QApplication([])
from PIL import Image
from docx import Document
from pptx import Presentation
from openpyxl import Workbook
from wallfice.office import transfer as t,quality as q,lesson_pack as lesson,retouch,education,voice,launch_kit,site_brief,site_tasks
from wallfice.office.site_products import set_rows

@pytest.mark.parametrize('command,action',[
 ('Zrób prezentację z PDF i 15 fiszek','lesson'),
 ('Porównaj miesiące wydatków','months'),
 ('Pokaż kwoty i terminy z PDF','facts'),
 ('Nie rób prezentacji z PDF i fiszek',None),
 ('Usuń PDF, przygotuj prezentację i fiszki',None),
 ('Opublikuj prezentację i fiszki',None),
 ('Zrób 3 slajdy i 2 fiszki','lesson')])
def test_command(command,action):assert t.route(command)==action

def test_prices_delete_and_rename():
    old=[('Przelew','18 zł'),('Kawa','10 zł')]
    new={'Latte':'12 zł','KAWA':'15 zł'}
    replaced,changes=q.price_plan(old,new)
    assert replaced==list(new.items()) and changes[-1][0]=='Pomiń'
    assert old[0][0]=='Przelew'
    assert q.price_plan(old,new,True)[0]==[old[0],('Kawa','15 zł'),('Latte','12 zł')]
    with pytest.raises(ValueError):q.price_plan(old,{'Kawa':'9 zł',' kawa ':'11 zł'})
    with pytest.raises(ValueError):q.price_plan(old,{})

def test_price_verification_blocks_wrong_file(tmp_path):
    d=site_brief.compose('Kawiarnia „Młynek” w Krakowie z menu')
    d['brand']='Młynek'
    rows=[('Herbata','','8 zł'),('Latte','','15 zł')]
    d=set_rows(d,rows)
    root=launch_kit.export(tmp_path,d,Event(),lambda _:None)
    files={p.name:p.read_bytes() for p in root.iterdir()}
    assert len(q.verify_offer(files,rows))==5
    with pytest.raises(ValueError):q.verify_offer(files,[('Latte','','12 zł')])
    assert 'Przelew' not in files['Strona.html'].decode()
    for key in ('Oferta.pdf','Cennik.pdf','Prezentacja.pptx','Oferta.docx','Cennik i koszty.xlsx'):
        with pytest.raises(ValueError):q.verify_offer({key:files[key]},[('Przelew','','18 zł')])

def test_wrap():
    raw='Cena pakietu 89 zł\nWymiana oleju 195 zł\nNastępny przegląd\nw uzgodnionym terminie.\nTermin 12.06.2026'
    assert '89 zł' in q.excerpt(raw) and '195 zł' in q.excerpt(raw)
    assert 'w uzgodnionym' not in q.excerpt(raw,True)
    assert '12.06.2026' in q.excerpt(raw,True)
    assert 'Następny przegląd w uzgodnionym terminie.' in q.sentences(raw)

def amounts(val=15):
    wb=Workbook()
    tab=wb.active
    for r in [('Data','Kwota','Kategoria'),('2026-02-01',val,'Biuro'),(date(2026,3,1),20,'Biuro'),('02.03.2026',-5,'Zwrot'),('Razem',999,'Razem')]:tab.append(r)
    tab.row_dimensions[3].hidden=True
    return t.serialize(wb)
def test_formula_and_hidden():
    raw=amounts('=5+10')
    assert q.monthly(raw)[0]==[('2026-02',15),('2026-03',15)]
    assert q.monthly(raw,True)[0][-1][1]==-5
    assert 'suma widoczna 10,00 zł' in t.breakdown(raw)[1]
    assert sum(x[1] for x in t.breakdown(raw,visible_only=True)[0])==10
    with pytest.raises(ValueError):q.monthly(amounts('błąd'))
    with pytest.raises(ValueError):q.monthly(amounts('=5/0'))

def test_multiple_uses(tmp_path):
    command='Zrób prezentację i 2 fiszki'
    data='Komórka to podstawowa jednostka budowy organizmów.\nFotosynteza to proces wytwarzania związków organicznych.\nTlen jest gazem.'.encode()
    args=(tmp_path,'Biologia.txt',data,command,lambda:None,lambda _:None)
    root=lesson.export(*args);copy=lesson.export(*args)
    assert root!=copy and len(list(root.iterdir()))==6
    text=(root/'Fiszki.txt').read_text()
    assert len(education.make_cards(text))==2
    assert [tuple(x.split('\t')) for x in text.splitlines()]==[(x.q,x.a) for x in education.make_cards(text)]
    assert len(Presentation(root/'Prezentacja.pptx').slides)>1
    assert 'Klucz odpowiedzi' in [p.text for p in Document(root/'Sprawdzian.docx').paragraphs]
    with pytest.raises(ValueError):lesson.plan('Zrób 1000 fiszek')
    with pytest.raises(ValueError):lesson.build('brak.txt',b'',command,lambda:None,lambda _:None)

def test_cancel_removes_partial(tmp_path):
    cancel=Event()
    def stop():
        if cancel.is_set():raise InterruptedError
    with pytest.raises(InterruptedError):
        lesson.export(tmp_path,'Test.txt','Kometa to obiekt zbudowany z lodu i pyłu.'.encode(),'Zrób prezentację i 2 fiszki',stop,lambda s:cancel.set() if s.startswith('4 z 4') else None)
    assert not list(tmp_path.iterdir())

def test_illustration():
    doc=Document()
    doc.add_heading('Plan wydarzenia',1)
    doc.add_paragraph('Wybieramy trasę wycieczki szkolnej.')
    doc.add_table(rows=1,cols=1).cell(0,0).text='Trasa'
    data=BytesIO();Image.new('RGB',(140,70),'blue').save(data,'PNG')
    doc.add_picture(data)
    raw=t.serialize(doc)
    result=t.make('doc_slides','Plan.docx',raw)
    assert any('media/' in n for n in ZipFile(BytesIO(result)).namelist())
    assert len(q.conversion_notes('doc_slides','Plan.docx',raw,result))>=3

def test_photo_portable(tmp_path):
    path=tmp_path/'moje prywatne.jpg'
    Image.new('RGB',(120,85),'teal').save(path)
    steps=[['turn',1]]
    z=ZipFile(BytesIO(retouch.portable(path,steps)))
    assert 'moje' not in str(z.namelist())
    dst=tmp_path/'inne.jpg';dst.write_bytes(z.read('Oryginal.jpg'))
    assert retouch.load(dst,z.read('Edycja.wfoto'))==steps
    assert retouch.render(Image.open(dst),steps).size==(85,120)
    dst.write_bytes(b'changed')
    with pytest.raises(ValueError):retouch.load(dst,z.read('Edycja.wfoto'))

@pytest.mark.parametrize('idx,size',[(5,(1080,1920)),(6,(1280,720)),(7,(1080,1080))])
def test_photo_post(idx,size):
    raw=retouch.output(Image.new('RGBA',(125,115),'white'),preset=idx)
    assert Image.open(BytesIO(raw)).size==size

def test_clip():
    rows=[dict(a=0,b=1400,pl='A'),dict(a=6400,b=13000,pl='B'),dict(a=15400,b=17000,pl='C')]
    assert voice.sample_rows(rows,1000,11000)==[dict(a=0,b=400,pl='A'),dict(a=5400,b=10000,pl='B')]
    assert rows[-2]['b']==13000

def test_workshop():
    d=site_brief.compose('Strona warsztatu samochodowego z zakresem napraw')
    assert d['_request'] and site_tasks.checks(d,'')
