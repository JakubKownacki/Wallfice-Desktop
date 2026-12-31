"""Regression cases for the restored desktop and the one-photo website brief."""
from unittest.mock import Mock
from PySide6.QtWidgets import QPushButton, QDialog, QWidget, QVBoxLayout, QLabel
from PySide6.QtTest import QTest
from test_workbench3 import profile
from wallfice.ui.design import theme
from wallfice.ui import personalize, tour
from wallfice.office import hub, site_brief

def test_classic_desktop(profile):
    d=profile.h.start.dashboard
    assert d.heading.text()=='Twoje biuro'
    assert [b.accessibleName() for b in d.tiles]==['Dokument','Arkusz','Prezentacja','PDF','Strona WWW']
    assert d.grid.itemAtPosition(0,1).widget() is d.panels[1]
    assert d.grid.itemAtPosition(1,1).widget() is d.panels[3]
    assert profile.h.search.isVisible() and profile.h.execute.isVisible()

def test_navigation_repaint(profile):
    for mode in ('Nocny','Wysoki kontrast','Jasny'):
        theme.apply(profile.h,mode)
        profile.app.processEvents()
        for button,title,key in profile.h.routes.values():
            assert not button.icon().isNull(),title
            if not button.isChecked():
                im=button.icon().pixmap(21,21).toImage()
                assert any(im.pixelColor(x,y).alpha()>100 and im.pixelColor(x,y).lightness()>215
                           for x in range(im.width()) for y in range(im.height())),title

def test_fit_conflicting_attributes(profile):
    win=QDialog(profile.w)
    win.size=win.screen=win.move=QLabel(win)
    layout=QVBoxLayout(win)
    label=QLabel("Test")
    label.setMinimumSize(2500,1700)
    layout.addWidget(label)
    win.show()
    QTest.qWait(30)
    assert QWidget.size(win).width() < QWidget.screen(win).availableGeometry().width()
    assert win.property('wfScrollHost') and label.isVisible()
    win.close()

def test_one_skip(profile):
    d=profile.h.start.dashboard
    hub.put(profile.store,0,'role_pending','1')
    personalize.offer(d,first=True)
    next(b for b in d.role_panel.findChildren(QPushButton) if b.text()=='Pomiń').click()
    assert d.role_panel.isHidden() and hub.get(profile.store,0,tour.KEY)=='-1'
    assert hub.get(profile.store,0,'role_pending')=='0' and d.guide.isVisible()

def test_single_photo_budget():
    model=Mock()
    for photos in ([],['foto'],['foto','inne']):
        site_brief.direct(model,'kawa',photos)
        _,_,schema,budget=model.ask.call_args.args
        assert ('c' in schema['required'])==(len(photos)<2)
        assert budget>=(200 if len(photos)<2 else 160)

def test_no_duplicate_offer_or_repeated_header():
    model=Mock()
    site_brief.direct(model,'kawa',['zdjęcie'],offer=['Espresso','Latte'])
    _,data,schema,budget=model.ask.call_args.args
    assert data['oferta']==['Espresso','Latte'] and 'a' not in schema['required']
    assert budget<200
    title='Kawa z mlekiem w porannym świetle'
    assert 'wstep' not in site_brief.usable({'haslo':title,'wstep':title+'.'},'kawa')
    assert 'wstep' not in site_brief.usable({'wstep':'Wybierz swój najbardziej ulubiony napój spośród propozycji.'},'kawiarnia')
