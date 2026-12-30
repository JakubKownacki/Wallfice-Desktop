"""Regression cases for the new desktop, editing commands and small previews."""
from types import SimpleNamespace
from io import BytesIO
from unittest.mock import patch
from zipfile import ZipFile
from PySide6.QtWidgets import QApplication,QWidget,QFrame
from PySide6.QtCore import QBuffer,QIODevice
from PySide6.QtGui import QImage
import pytest
from wallfice.office import hub,sites_local,site_edits
from wallfice.office.site_brief import compose
from wallfice.ui import launchpad,site_studio
from wallfice.ui.design import thumbnails
from wallfice.storage.workspace import Workspace

CAFE='Stwórz nowoczesną stronę internetową dla kawiarni w Krakowie w ciepłych brązowych kolorach'

@pytest.fixture
def studio(tmp_path):
    app=QApplication.instance() or QApplication([])
    w=QWidget()
    w.store=Workspace(tmp_path/'profile')
    w.project=w.store.new_project('Próba')
    hub.init(w.store.db)
    s=SimpleNamespace(store=w.store,h=SimpleNamespace(w=w),windows={},paths=[])
    st=site_studio.Studio(s)
    s.windows['code']=st
    st.show()
    app.processEvents()
    yield st
    st.close()
    w.close()
    w.store.db.close()


@pytest.mark.parametrize('phrase,expected',[
    ('Zmień kolory na bardziej eleganckie','color'),
    ('Dodaj galerię zdjęć','gallery'),
    ('Uprość ten projekt','simple'),
    ('Popraw wygląd na telefonie','mobile'),
    ('Cofnij ostatnią zmianę','undo'),
    ('Ponów ostatnią zmianę','redo'),
    ('Ustaw opis na Styl i jakość','copy'),
    ('Zrób mi sklep internetowy w stylu minimalistycznym',''),
    ('Nie zmieniaj kolorów',''),
    ('Utwórz zestawienie faktur',''),
])
def test_command(phrase,expected):
    assert site_edits.action(phrase)==expected


def test_city_and_contact():
    d=compose(CAFE)
    assert d['location']=='Kraków'
    page=sites_local.render(d,'Sosna')['index.html']
    assert 'Kraków' in page and 'mailto:' not in page and 'tel:' not in page
    assert 'Pobierz' not in page and 'Zobacz więcej' in page
    assert site_edits.place('we Wrocławiu w sobotę')=='Wrocław'
    assert site_edits.place('w ciepłych brązach')==''


def test_changes_independent():
    d=compose(CAFE)
    new,_=site_edits.apply(d,'Zmień kolory na bardziej eleganckie')
    assert new['_art']!=d['_art'] and new['intro']==d['intro']
    new,_=site_edits.apply(new,'Dodaj galerię zdjęć')
    assert 'gallery' in new['_order'] and 'gallery' not in d['_order']
    assert 'id="gallery"' in sites_local.render(new,'Sosna')['index.html']
    simple,_=site_edits.apply(new,'Uprość ten projekt')
    assert 'gallery' not in simple['_order'] and simple['_art']['media']==d['_art']['media']
    mobile,_=site_edits.apply(simple,'Popraw wygląd na telefonie')
    assert 'touch' in sites_local.render(mobile,'Sosna')['index.html']
    assert not simple.get('_mobile')
    rename,_=site_edits.apply(mobile,'Zmień nazwę na „Kawa i styl”')
    assert rename['brand']=='Kawa i styl'


def test_bad_edit_unchanged():
    d=compose('Portfolio artysty bez zdjęć')
    for s in ('Dodaj galerię zdjęć','zrób coś','Ustaw opis na '+'x'*960):
        with pytest.raises(ValueError):site_edits.apply(d,s)
    with pytest.raises(ValueError):site_edits.apply({},'Uprość')
    assert not d.get('_mobile')


def test_return_to_site(studio):
    st=studio
    assert not launchpad.Start.site_change(st.s,'Zmień kolory na granatowe')
    st.prompt.setText(CAFE)
    st.ai()
    assert not st.designer.canvas.first_use
    assert launchpad.Start.site_change(st.s,'Dodaj galerię zdjęć')
    assert not launchpad.Start.site_change(st.s,'Zmień kolory w prezentacji')
    assert not launchpad.Start.site_change(st.s,'Zrób stronę w stylu retro')
    st.revise('Dodaj galerię zdjęć')
    page=st.files()
    st.revise('Uprość ten projekt')
    simpler=st.files()
    assert page!=simpler
    st.revise('Cofnij ostatnią zmianę')
    assert page==st.files()
    st.revise('Ponów ostatnią zmianę')
    assert simpler==st.files()
    reopened=site_studio.Studio(st.s)
    assert reopened.files()==simpler
    reopened.close()


def test_save_and_cancel(studio,tmp_path):
    st=studio
    st.prompt.setText(CAFE)
    st.ai()
    with patch('wallfice.ui.site_studio.confirm',return_value=True),patch('wallfice.ui.dom_widgets.QFileDialog.getSaveFileName',return_value=('','')):
        from PySide6.QtCore import QTimer
        from PySide6.QtWidgets import QApplication,QMessageBox
        def approve_checked_copy():
            box=QApplication.activeModalWidget()
            if isinstance(box,QMessageBox) and box.windowTitle()=="Sprawdź przed udostępnieniem":
                next(b for b in box.buttons() if b.text()=="Zapisz mimo to").click()
        QTimer.singleShot(0,approve_checked_copy)
        st.export()
    assert not (tmp_path/'witryna.zip').exists()
    with patch('wallfice.ui.site_studio.confirm',return_value=True),patch('wallfice.ui.dom_widgets.QFileDialog.getSaveFileName',return_value=(str(tmp_path/'witryna'),'')):
        from PySide6.QtCore import QTimer
        from PySide6.QtWidgets import QApplication,QMessageBox
        def approve_checked_copy():
            box=QApplication.activeModalWidget()
            if isinstance(box,QMessageBox) and box.windowTitle()=="Sprawdź przed udostępnieniem":
                next(b for b in box.buttons() if b.text()=="Zapisz mimo to").click()
        QTimer.singleShot(0,approve_checked_copy)
        st.export()
    with ZipFile(tmp_path/'witryna.zip') as archive:
        assert all(archive.read(k)==v.encode() for k,v in st.files().items())
    assert st.findChild(QFrame,'savedOutcome') is not None
    original=st.files()
    st.toggle()
    st.editor('style.css').appendPlainText('/* moja zmiana */')
    with patch('wallfice.ui.site_actions.diff',return_value=None):
        assert not st.revise('Zmień kolory na jasne')
    assert st.files()!=original and 'moja zmiana' in st.files()['style.css']


def test_small_previews():
    from docx import Document
    d=Document()
    d.add_heading('Spotkanie wspólników',0)
    buf=BytesIO()
    d.save(buf)
    assert 'Spotkanie wspólników' in thumbnails.excerpt(buf.getvalue(),'docx')
    assert thumbnails.picture(b'not a file').isNull()
    image=QImage(800,600,QImage.Format_ARGB32)
    image.fill(0xff223344)
    payload=QBuffer()
    payload.open(QIODevice.WriteOnly)
    assert image.save(payload,'PNG')
    result=thumbnails.picture(bytes(payload.data()))
    assert not result.isNull() and result.width()<=112 and result.height()<=72


def test_guide_website(tmp_path):
    from wallfice.ui.easy_start import Guide
    from PySide6.QtWidgets import QLineEdit
    app=QApplication.instance() or QApplication([])
    parent=QWidget()
    parent.store=Workspace(tmp_path/'guide')
    hub.init(parent.store.db)
    parent.paths=[]
    parent.input=QLineEdit()
    parent.site_change=lambda query:query.startswith('Dodaj galerię')
    guide=Guide(parent)
    guide.search.setText(CAFE)
    assert guide.action=='code' and guide.command()==CAFE and guide.open.text()=='Zrób z AI'
    guide.search.setText('Dodaj galerię zdjęć')
    assert guide.key=='code' and guide.open.text()=='Zmień stronę'
    guide.close()
    parent.close()
    parent.store.db.close()
