from io import BytesIO
from pathlib import Path
from threading import Event
from decimal import Decimal
import copy, json
from PySide6.QtWidgets import QApplication
import pytest
from wallfice.office import launch_kit as kit, site_edits, site_brief, sites_local, web_projects as wp, site_products, site_tasks, webcraft, project_pack,hub
from wallfice.sheets import estimate
from wallfice.sheets.workspace import Draft
from wallfice.ui.drop_choices import choices
from wallfice.storage.workspace import Workspace

@pytest.fixture
def store(tmp_path):
    app=QApplication.instance() or QApplication([])
    w=Workspace(tmp_path/'profile')
    hub.init(w.db)
    yield w
    w.db.close()

@pytest.mark.parametrize('trade,location,expected',[('hydraulika','Rybniku','Rybnik'),('fryzjera','Płocku','Płock'),('mechanika','Toruniu','Toruń'),('elektryka','Radomiu','Radom'),('stolarza','Gdańsku','Gdańsk')])
def test_service(trade,location,expected):
    d=site_brief.compose('Zrób mi stronę dla '+trade+' w '+location+' z cennikiem i formularzem wyceny')
    assert d['location']==expected and d['heading']=='Cennik'
    assert 'formularz' not in d['brand']+d['intro']+d['line']
    assert len(site_products.entries(d))==3
    d['phone']='+48 000 000 000'
    f=sites_local.render(d,'Sosna','test@example.org')
    assert 'id="request"' in f['index.html'] and not webcraft.audit(f)
    assert 'toISOString' in f['app.js']

def test_atomic_edits():
    d=site_brief.compose('Strona kawiarni w Krakowie. Menu: Espresso 11 zł, Latte 14 zł')
    was=copy.deepcopy(d)
    d2,_=site_edits.apply(d,'Zmień tło na czarne i dodaj galerię zdjęć oraz zmień cenę espresso na 13 zł')
    assert d==was and d2['_black'] and 'gallery' in d2['_order']
    assert site_products.entries(d2)[0][-1]=='13 zł'
    d3,_=site_edits.apply(d2,'Zmień tylko kolor przycisków na zielony')
    assert d3['_button_hue']==147 and d3['_art']==d2['_art']
    d4,_=site_edits.apply(d3,'Przenieś kontakt nad galerię')
    page=sites_local.render(d4,'Sosna')['index.html']
    assert page.index('id="kontakt"')<page.index('id="gallery"')
    with pytest.raises(ValueError):site_edits.apply(d,'Zmień kolor na czerwony i zmień cenę gruszki na 9 zł')
    assert d==was

def test_scope_and_migrate(store):
    db=store.db
    db.execute('CREATE TABLE IF NOT EXISTS web_versions(id INTEGER PRIMARY KEY,name TEXT,created TEXT,content TEXT)')
    db.execute("INSERT INTO web_versions(name,created,content) VALUES('Dawny','wczoraj','{}')")
    assert len(wp.versions(store,0))==1 and not wp.versions(store,2)
    for project in (10,20):
        for i in range(12):
            hub.put(store,project,'site_scratch',json.dumps({'project':project,'i':i}))
            wp.save_project(store,'A',project)
        assert len(wp.versions(store,project))==10
    key=wp.versions(store,10)[0][0]
    assert wp.read_version(store,10,key)['i']==11
    with pytest.raises(ValueError):wp.read_version(store,20,key)
    hub.put(store,10,'brand_local','{"brand":"A"}')
    assert not kit.load(store,20)
    assert kit.apply_profile(site_brief.compose('Strona dla hydraulika'),kit.load(store,10),'Strona')['brand']=='A'

def test_package(tmp_path,store):
    from PIL import Image
    from pptx import Presentation
    path=tmp_path/'lokalnie.png'
    Image.new('RGB',(140,70),'orange').save(path)
    d=kit.suggested('Pakiet dla firmy „Fala” salon fryzjerski w Gdańsku z rezerwacją wizyt',{})
    d['_local_paths']=[path];d['phone']='+48 000 000 000'
    e=Event()
    out=kit.export(tmp_path,d,e,lambda x:None)
    assert len(list(out.iterdir()))==12
    assert 'type="date"' in (out/'Strona.html').read_text('utf-8')
    assert Image.open(out/'Plakat.png').size==(1080,1350)
    assert len(Presentation(out/'Prezentacja.pptx').slides)>1
    with pytest.raises(ValueError):kit.export(tmp_path,d,e,lambda msg:e.set())
    assert len(list(tmp_path.glob('Materiały*')))==1 and not list(tmp_path.glob('.wallfice-*'))

def test_estimate(store,tmp_path):
    project=store.new_project('Próba')
    entries=project_pack.items([('Drzwi',2,'szt.','99,95',estimate.CATEGORIES[0])])
    sheet=Draft.create(store,project,'Drzwi',project_pack.spreadsheet(entries,'netto'))
    q='Weź ostatni kosztorys, podnieś ceny o 10%, zrób PDF i przygotuj mail'
    assert kit.route(q)=='estimate'
    data=kit.adjusted(store,project,q)
    assert data[3][0].price==Decimal('109.95')
    out=kit.export(tmp_path,data,Event(),lambda m:None,True)
    assert len(list(out.iterdir()))==3
    assert kit.adjusted(store,project,q)[2][0].price==Decimal('99.95')
    with pytest.raises(ValueError):kit.adjusted(store,project,q+' i zmniejsz o 5%')
    with pytest.raises(ValueError):kit.adjusted(store,store.new_project('Oddzielny'),q)

@pytest.mark.parametrize('file,key',[('faktura.pdf','bill'),('zdjecie.png','kit'),('skan.jpg','ocr'),('film.mp4','timeline'),('lista.xlsx','open'),('lekcja.md','reader')])
def test_drop(file,key):
    assert choices([Path(file)])[0][0]==key

def test_no_facts():
    d=site_brief.compose('Strona dla hydraulika w Bydgoszczy z przyciskiem Zadzwoń i galerią realizacji')
    assert not d.get('phone') and not d.get('_mail')
    assert 'tel:' not in sites_local.render(d,'Sosna')['index.html']
    assert len(site_tasks.checks(d,''))>=2
