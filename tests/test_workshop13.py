"""Regression cases for 1.3. All fixtures are local and synthetic."""
import pytest,os,json
from pathlib import Path
from datetime import date,timedelta
from decimal import Decimal
from wallfice.office import workshop as a,atelier_art as art,atelier_media as media,atelier_web as web
from PySide6.QtWidgets import QApplication
from PIL import Image
from xml.etree import ElementTree
from io import BytesIO

qt=QApplication.instance() or QApplication([])
@pytest.mark.parametrize('i,command',list(enumerate([
    'Zaprojektuj logo dla firmy „Lato”','Stwórz grafikę na Instagram','Zrób kalkulator malowania mieszkań. Cena za metr 25 zł, gruntowanie 8 zł, dojazd 50 zł.',
    'Centrum firmy','Stwórz aplikację do rezerwacji','Logo na kubku','Naklejki do druku',
    'Zmontuj film reklamowy','Przeczytaj na głos 17 zł','Napraw stronę HTML'])))
def test_commands(i,command):
    assert a.route(command)==i
    assert a.route('Nie '+command) is None
    d=a.from_prompt(i,command)
    if i==0:assert d['brand']=='Lato'
    if i==2:
        assert d['extra']=='8' and d['fee']=='50' and d['rate']=='25'
        assert a.quote(dict(d,area='40',include=True,vat=23,discount=10))[-1][1]==Decimal('1516.59')
@pytest.mark.parametrize('value',['NaN','-1','1,222','1e44','1.2.3','Inf','%','<script>'])
def test_bad_amount(value):
    with pytest.raises(ValueError):a.amount(value)
@pytest.mark.parametrize('purpose',range(7))
def test_offline_app(tmp_path,purpose):
    d=dict(purpose=purpose,title='</script><script>window.bad=true</script>')
    web.app(tmp_path,d,{})
    html=(tmp_path/'index.html').read_text('utf8')
    assert html.count('<script>')==1 and 'window.bad=true</script>' not in html and 'localStorage' in html
    assert all((tmp_path/item['src']).exists() for item in json.loads((tmp_path/'app.webmanifest').read_text('utf8'))['icons'])
    assert 'cache' in (tmp_path/'sw.js').read_text()
def test_marks():
    svg=set()
    for i in range(12):
        im,s=art.mark(dict(brand='<HTML>'),i)
        assert im.getpixel((0,0))[3]==0
        assert ElementTree.fromstring(s).tag.endswith('svg')
        svg.add(s)
    assert len(svg)==12
def test_customer_copy(tmp_path):
    from pypdf import PdfReader
    d=dict(client='Pracownia',title='Praca',deposit='20',value='100',cost='33',status=1)
    assert a.balance(d)[2][1]==80
    a.financial(tmp_path,3,d,{})
    text=PdfReader(tmp_path/'Rozliczenie.pdf').pages[0].extract_text()
    assert 'Koszty' not in text and '33,00' not in text and '80,00' in text
    assert a.due(dict(d,deadline=(date.today()-timedelta(days=1)).isoformat()))
    with pytest.raises(ValueError):a.balance(dict(d,status=4))
    with pytest.raises(ValueError):a.balance(dict(d,paid='94'))
def test_web_audit(tmp_path):
    src=tmp_path/'site';src.mkdir()
    raw='<html><style>p{font-size:11px;background:#fff;color:#eee;width:580px}</style><h1>Tytuł</h1><p>Opis</p><img src="absent.png"></html>'
    (src/'index.html').write_text(raw,encoding='utf8')
    (src/'.env').write_text('test')
    old=tmp_path/'elsewhere.txt';old.write_text('leave me alone')
    if os.name!='nt':(src/'bad.txt').symlink_to(old)
    d=dict(paths=[str(src)])
    result=a.export(tmp_path,9,d,{},lambda:False,lambda msg:None)
    output=(result/'Strona/index.html').read_text('utf8')
    assert 'viewport' in output and 'wf-mobile' in output
    assert (src/'index.html').read_text('utf8')==raw
    assert not (result/'Strona/.env').exists() and not (result/'Strona/bad.txt').exists()
    msg=(result/'Raport.txt').read_text('utf8')
    for word in ('kontrast','Mały tekst','Brak pliku','szerokości'):assert word in msg
    with pytest.raises(ValueError):a.export(src,9,d,{},lambda:False,lambda msg:None)
def test_voice_and_cache():
    assert media.pronounce('WF 25,50 zł','WF = łolfis')=='łolfis dwadzieścia pięć złotych i pięćdziesiąt groszy'
    assert media.pronounce('1 zł, 14 zł i 22 zł')=='jeden złoty, czternaście złotych i dwadzieścia dwa złote'
    with pytest.raises(ValueError):media.pronounce('ABC','ABC')
    if os.name!='nt':pytest.importorskip('espeakng_loader')
    called=[]
    media.narration({'text':'Towar. Cena 14 zł.'},lambda:False,called.append)
    assert len(called)==2
    called.clear()
    media.narration({'text':'Towar. Cena 19 zł.'},lambda:False,called.append)
    assert len(called)==1
def test_cancel(tmp_path):
    def cancel():raise InterruptedError()
    with pytest.raises(InterruptedError):a.export(tmp_path,4,{}, {},cancel,lambda _:None)
    assert not list(tmp_path.iterdir())
@pytest.mark.parametrize('paper',range(8))
def test_print(paper):
    dims=list(a.PRINTS.values())[paper];n=art.print_card(dict(title='Test',paper=paper,qr='https://example.org'),{})
    assert n.size==tuple(round((v+6)*300/25.4) for v in dims)
@pytest.mark.parametrize('surface',[1,2,3])
def test_product(tmp_path,surface):
    profile=art.profile(dict(brand='Próba'),{})
    f=tmp_path/'photo.png';Image.new('RGB',(480,500),'white').save(f)
    data=f.read_bytes()
    pic=art.product(f,dict(surface=surface),profile)
    assert pic.getextrema()[0][0]<240 and f.read_bytes()==data

@pytest.mark.parametrize('i',range(10))
def test_guide(i):
    from wallfice.ui.easy_start import Guide
    from PySide6.QtWidgets import QWidget,QLineEdit
    start=QWidget();start.paths=[];start.input=QLineEdit(start);start.h=start;start.w=start
    guide=Guide(start)
    guide.search.setText(a.NAMES[i])
    assert guide.key=='workshop' and guide.workshop==i and guide.title.text()==a.NAMES[i]
    assert guide.command()==a.NAMES[i]
    guide.search.setText('prezentacja')
    assert guide.key!='workshop'
    guide.reject();start.close()
