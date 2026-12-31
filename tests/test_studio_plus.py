"""Regression cases for Studio WWW, sheets, local PDF and flashcard import."""
from contextlib import closing
from io import BytesIO
from pathlib import Path
from threading import Event
from types import SimpleNamespace
from unittest.mock import patch
import pytest
import openpyxl
from PySide6.QtWidgets import QApplication,QWidget,QLabel,QTableWidget,QPushButton
from PySide6.QtCore import QTimer,QRect
from PySide6.QtGui import QImage
from wallfice.office import hub,sites_local,webcraft,education,web_projects
from wallfice.office.site_brief import compose
from wallfice.office.site_products import entries,set_rows,parse_list
from wallfice.ui import launchpad,site_studio,site_actions,edu_quick,everyday,sheet_ribbon
from wallfice.storage.workspace import Workspace

BRIEF='Sklep „Pączek”. Produkty: Gwiazdki 12,50 zł, Serca 8,90 zł i Zestawy 30 zł.'
SHOP='Stwórz sklep z piernikami w ciepłym, ciasteczkowym stylu.'

@pytest.fixture(scope='module')
def app():
    return QApplication.instance() or QApplication([])

@pytest.fixture
def studio(app,tmp_path):
    w=QWidget()
    w.store=Workspace(tmp_path/'profile')
    w.project=w.store.new_project('Próba')
    hub.init(w.store.db)
    s=SimpleNamespace(store=w.store,h=SimpleNamespace(w=w),windows={})
    st=site_studio.Studio(s)
    s.windows['code']=st
    st.show()
    st.resize(1366,800)
    app.processEvents()
    yield st
    st.close()
    w.close()
    w.store.db.close()

@pytest.mark.parametrize('word,key',[('excel','sheet'),('word','docx'),('powerpoint','slides'),('tworzenie witryn','code'),('sklep internetowy','code')])
def test_alias(word,key):
    assert launchpad.tool_results(word)[0][0]==key

def test_route():
    assert launchpad.website_request('Zrób mi sklep internetowy z kawą')
    assert launchpad.website_request('Stwórz stronę dla fotografki',['photo.JPG'])
    for text in ['Nie rób sklepu','Zrób prezentację o tym jak zbudować sklep','Zrób stronę i PDF','Stwórz stronę | dane','Zrób stronę i opublikuj']:
        assert not launchpad.website_request(text)
    assert not launchpad.website_request('Zrób stronę',['szkic.xlsx'])

def test_prices():
    d=compose(BRIEF)
    assert entries(d)==[('Gwiazdki','','12,50 zł'),('Serca','','8,90 zł'),('Zestawy','','30 zł')]
    assert parse_list('Usługi: Badanie od 150 zł, Dopłata 4,5 PLN. Adres: Centrum')==[('Badanie','od 150 zł'),('Dopłata','4,5 PLN')]
    assert parse_list('Menu: Chleb i sól 12 zł, Woda 4 zł')==[('Chleb i sól','12 zł'),('Woda','4 zł')]
    assert not parse_list('Usługi: Badanie 20–30 zł')
    with pytest.raises(ValueError):
        parse_list('Menu: Kakao 20 zł, kakao 30 zł')
    d=compose('Zrób mi sklep z kawą: Espresso 9 zł, Latte 14 zł, Cappuccino 12 zł, Frappe 15 zł.')
    assert entries(d)[-1]==('Frappe','','15 zł') and len(entries(d))==4
    assert len(entries(compose('Sklep z mydłami. Produkty: rumianek, lawenda, kokos, miód, szałwia.')))==5

def test_standalone_and_catalog():
    rows=[('Towar '+str(i),'Opis <b> & "cytat"',str(i)+'.5') for i in range(500)]
    data=set_rows(compose(BRIEF),rows)
    files=sites_local.render(data,'Sosna','kontakt@example.com')
    page=sites_local.standalone(files).decode()
    assert '<style>' in page and 'src="app.js"' not in page and 'href="style.css"' not in page
    assert 'product-search' in page and page.count('class="add"')==500
    assert '499,5 zł' in page and '&lt;b&gt;' in page and 'href="style.css"' in files['index.html']
    assert webcraft.audit(files)==[]
    with pytest.raises(ValueError):
        sites_local.standalone(dict(files,**{'app.js':'</script><script>alert(1)'}))
    with pytest.raises(ValueError):
        set_rows(data,rows+[('Inny','','')])
    with pytest.raises(ValueError):
        set_rows(data,[('Jabłko','','1'),('JABŁKO','','2')])

def test_store_history(studio):
    st=studio
    st.prompt.setText(SHOP)
    st.ai()
    html=st.files()['index.html']
    assert 'index.html' in st.deferred and 'Koszyk' in html
    with patch.object(site_studio,'save') as save:
        st.single()
        assert save.call_args.args[-1]==html.encode()
    st.toggle()
    assert not st.deferred and st.edits['index.html'].toPlainText()==html
    st.toggle()
    st.prompt.setText(BRIEF)
    st.ai()
    st.undo_design()
    assert st.prompt.text()==SHOP and st.files()['index.html']==html
    st.undo_design(True)
    assert st.prompt.text()==BRIEF and len(entries(st.data))==3
    st.designer.inputs['first'].setText('Gwiazdki lukrowane')
    assert st.ensure()
    assert entries(st.data)[0]==('Gwiazdki lukrowane','','12,50 zł')
    assert 'Gwiazdki' not in st.data['_prices']
    assert site_actions.apply_offer(st,[('Nowy','Opis','19.99')])
    assert entries(st.data)==[('Nowy','Opis','19,99 zł')]
    st.undo_design()
    assert len(entries(st.data))==3
    st.toggle()
    st.edits['style.css'].appendPlainText('/* edit */')
    before=st.files()
    with patch.object(site_actions,'diff',return_value=None):
        assert not site_actions.apply_offer(st,[('Test','','99')])
    assert st.files()==before and st.manual_change

def test_price_dialog(studio,app):
    st=studio
    st.prompt.setText(BRIEF)
    st.ai()
    def enter():
        dialog=app.activeModalWidget()
        table=dialog.findChild(QTableWidget)
        table.item(2,1).setText('22,99')
        next(b for b in dialog.findChildren(QPushButton) if b.text()=='Zastosuj').click()
    QTimer.singleShot(60,enter)
    site_actions.edit_offer(st)
    assert entries(st.data)[2][2]=='22,99 zł'
    assert '22,99 zł' in st.files()['index.html']

def test_attachments(studio,tmp_path):
    from PIL import Image
    p=tmp_path/'private.jpg'
    Image.new('RGB',(90,70),'blue').save(p)
    st=studio
    s=st.s
    s.paths=[p]
    s.open_window=lambda *args:st
    s.assign=lambda v:setattr(s,'paths',v)
    s.input=SimpleNamespace(clear=lambda:None)
    everyday.run(s,'code',SHOP)
    assert len(st.data['_photos'])==1 and st.data['_photos'][0][0] in st.files()['index.html']
    assert p.name not in st.files()['index.html']
    assert not s.paths

def test_sparse_range(app):
    tab=SimpleNamespace(base={'A1':10,'C1':2000,'A20':70},changes={'A20':-5,'B44777':65,'B37':None})
    merged=tab.base|tab.changes
    book=SimpleNamespace(sheets={'Próba':tab},raw=lambda name,a:('blank' if merged[a] is None else 'number',merged[a]),value=lambda name,a:merged[a])
    view=SimpleNamespace(selectionModel=lambda:SimpleNamespace(selection=lambda:[QRect(0,0,2,1000000)]))
    editor=SimpleNamespace(current=lambda:(view,'Próba',None),book=book,stats=QLabel())
    sheet_ribbon.summary(editor)
    assert 'Suma: 70' in editor.stats.text() and 'Licznik: 3' in editor.stats.text()
    assert 'Minimum: -5' in editor.stats.toolTip() and 'Maksimum: 65' in editor.stats.toolTip()

def test_pdf_owned_pixels():
    import pypdfium2 as pdfium
    from pypdf import PdfWriter
    from pypdf.generic import DecodedStreamObject, NameObject
    from wallfice.ui.pdf_tools import qt_image
    raw=BytesIO()
    writer=PdfWriter()
    page=writer.add_blank_page(width=111,height=73)
    commands=DecodedStreamObject()
    commands.set_data(b"q 1 .2 .3 rg 2 4 50 62 re B Q")
    page[NameObject("/Contents")]=writer._add_object(commands)
    writer.write(raw)
    with pdfium.PdfDocument(raw.getvalue()) as pdf,closing(pdf[0]) as page:
        for options in ({},{'rev_byteorder':True},{'grayscale':True},{'fill_color':(255,255,255,0)}):
            with closing(page.render(**options)) as bitmap:
                expected=bitmap.to_pil().convert('RGBA').tobytes()
                assert len(set(expected))>2
                image=qt_image(bitmap)
            rgba=image.convertToFormat(QImage.Format_RGBA8888)
            assert bytes(rgba.constBits())==expected

def test_paste_pairs():
    cards=education.make_cards('Pytanie\tOdpowiedź\nCo to np. DNA?\tSkrót. Dalsza część.\n2+2=\t4\n2+2=\t4')
    assert [(c.q,c.a) for c in cards]==[('Co to np. DNA?','Skrót. Dalsza część.'),('2+2=','4')]

@pytest.mark.parametrize('suffix,body,encoding',[('.tsv','Front\tBack\nżaba\tfrog','utf-8-sig'),('.csv','Słówko;Tłumaczenie\nżaba;frog','cp1250'),('.csv','"żaba","frog"','utf-8')])
def test_import_text_tables(tmp_path,suffix,body,encoding):
    p=tmp_path/('tabela'+suffix)
    p.write_text(body,encoding=encoding)
    assert edu_quick.read_material([p],Event(),lambda _:None)=='żaba\tfrog'

def test_read_xlsx(tmp_path):
    p=tmp_path/'Quiz.xlsx'
    book=openpyxl.Workbook()
    for pair in [('Pytanie','Odpowiedź'),('Ile?',0),('Kiedy?','Dziś. Jutro.'),('Kiedy?','Dziś. Jutro.')]:
        book.active.append(pair)
    book.save(p)
    raw=edu_quick.read_material([p],Event(),lambda _:None)
    cards=edu_quick.prepare('zrób fiszki',raw,p.name,p.stem).cards
    assert [(c.q,c.a) for c in cards]==[('Ile?','0'),('Kiedy?','Dziś. Jutro.')]
    book.active.append(('Brak odpowiedzi',None))
    book.save(p)
    with pytest.raises(ValueError,match='Wiersz 5'):
        edu_quick.read_material([p],Event(),lambda _:None)
    event=Event()
    event.set()
    with pytest.raises(InterruptedError):
        edu_quick.read_material([p],event,lambda _:None)

def test_reuse_verified_install_files(tmp_path,monkeypatch):
    from scripts.windows import components as installer
    import hashlib
    import json
    from io import BytesIO
    from zipfile import ZipFile
    root=tmp_path/'current'
    old=tmp_path/'previous'
    root.mkdir()
    (old/'engine').mkdir(parents=True)
    pack=BytesIO()
    files=[]
    sha=lambda data:hashlib.sha256(data).hexdigest()
    with ZipFile(pack,'w') as archive:
        for i,data in enumerate((b'abc',b'def')):
            filename=f'engine/p{i}.bin'
            (old/filename).write_bytes(data)
            archive.writestr(filename,data)
            files.append([filename,filename,len(data),sha(data)])
    data=pack.getvalue()
    meta=dict(size=len(data),sha256=sha(data),files=files,project='Test')
    plan=json.dumps({'example.zip':meta})
    (root/'components.json').write_text(plan)
    with patch.object(installer,'download',side_effect=AssertionError('unexpected network')):
        installer.assemble(root,previous=old)
    assert (root/'engine/p0.bin').read_bytes()==b'abc'
    (old/'engine/p1.bin').write_bytes(b'bad')
    retry=tmp_path/'retry'
    retry.mkdir()
    (retry/'components.json').write_text(plan)
    with patch.object(installer,'download',side_effect=lambda spec,p:p.write_bytes(data)) as get:
        installer.assemble(retry,previous=old)
        get.assert_called_once()
    assert (retry/'engine/p0.bin').read_bytes()==b'abc'
    assert (retry/'engine/p1.bin').read_bytes()==b'def'
    assert (old/'engine/p1.bin').read_bytes()==b'bad'
    (old/'models').mkdir()
    (old/'models'/installer.MODEL).write_bytes(b'model')
    monkeypatch.setattr(installer,'MODEL_META',{'size':5,'sha256':sha(b'model')})
    with patch.object(installer,'download',side_effect=AssertionError('unexpected network')):
        installer.install_model(root,previous=old)
    assert (root/'models'/installer.MODEL).read_bytes()==b'model'

def test_price_import_and_restore(studio,tmp_path,app,monkeypatch):
    from PySide6.QtWidgets import QFileDialog,QDialog
    p=tmp_path/'cennik.xlsx'
    book=openpyxl.Workbook()
    book.active.append(['Produkt','Cena (PLN)'])
    for i in range(1,9):
        book.active.append([f'Ser {i}',i+.50])
    book.save(p)
    st=studio
    st.prompt.setText(BRIEF)
    st.ai()
    monkeypatch.setattr(QFileDialog,'getOpenFileName',lambda *args:(str(p),''))
    monkeypatch.setattr(QDialog,'exec',lambda dialog:1)
    site_actions.catalog(st)
    assert len(entries(st.data))==8
    assert entries(st.data)[0]==('Ser 1','','1,50 zł')
    assert 'Gwiazdki' not in st.data['_prices']
    assert 'Ser 8' in st.files()['index.html']
    st.undo_design()
    assert len(entries(st.data))==3
    assert entries(st.data)[0]==('Gwiazdki','','12,50 zł')
    book.active['A1200']='Niepełny wiersz'
    book.save(p)
    with pytest.raises(ValueError,match='1200'):
        web_projects.prices(p)

def test_late_ai_cannot_replace_offer(studio,monkeypatch,tmp_path):
    from wallfice.ui import comparison
    model=tmp_path/'test.gguf'
    model.touch()
    callbacks=[]
    monkeypatch.setattr(comparison,'model_path',lambda _:model)
    monkeypatch.setattr(comparison,'run_job',lambda w,p,t,job,done,**opts:callbacks.append(done))
    st=studio
    st.prompt.setText(SHOP)
    st.ai()
    assert len(callbacks)==1
    assert site_actions.apply_offer(st,[('Piernik','Z imbirem','5,25')])
    callbacks[0](dict(compose(SHOP),_ai=True))
    assert entries(st.data)==[('Piernik','Z imbirem','5,25 zł')]

def test_preserve_project_on_reopen(studio):
    st=studio
    st.prompt.setText(BRIEF)
    st.ai()
    site_actions.apply_offer(st,[(str(i),'Dowolny opis',str(i)) for i in range(1,12)])
    st.snapshot()
    other=site_studio.Studio(st.s)
    try:
        assert other.prompt.text()==BRIEF and other.applied_prompt==BRIEF
        assert entries(other.data)==entries(st.data)
        assert other.files()==st.files()
    finally:
        other.close()
