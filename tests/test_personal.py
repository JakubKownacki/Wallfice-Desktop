"""Desktop integration on a temporary workspace, never on a real user profile."""
from pathlib import Path
from time import monotonic

import pytest
from PySide6.QtCore import QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QComboBox, QTextBrowser, QDialog, QPushButton
from test_workbench3 import profile

from wallfice.editors import pdf
from wallfice.office import hub, templates, cv_request, versions
from wallfice.ui import (personalize, desk_layout, template_library as library, file_choices,
                         studio_recovery, resume, daily)
from wallfice.ui.design.dashboard import activate
from wallfice.ui.launchpad import ALL

BRIEF="Zrób mi CV do pracy w sklepie. Mam 19 lat, skończyłem technikum i pracowałem przez wakacje w restauracji."


def test_roles(profile):
    start=profile.h.start
    d=start.dashboard
    hub.put(start.store,0,"role_pending","1")
    personalize.offer(d,first=True)
    combo=d.role_panel.findChild(QComboBox)
    assert combo.count()==5 and combo.currentIndex()==-1
    combo.setCurrentIndex(0)
    next(b for b in d.role_panel.findChildren(QPushButton) if b.text()=="Dopasuj pulpit").click()
    assert hub.get(start.store,0,"role_pending")=="0"
    for role,(tools,order) in personalize.PROFILES.items():
        personalize.apply(d,role)
        assert [i for i,on,_ in desk_layout.read(start.store) if on]==list(order)
        assert d.keys==tools.split()[:4]
        assert personalize.starter(start.store,())==set(tools.split())<=set(ALL)
        assert len(personalize.starter(start.store,()))==8
    assert start.store.db.execute("SELECT COUNT(*) FROM hub_setting WHERE project=0 AND key='quick3'").fetchone()[0]==1


def test_gallery_preview_and_search(profile):
    entries=list(templates.items())
    assert len({(x.group,x.title) for x in entries})==len(entries)>=100
    assert len({x.group for x in entries})==11
    for template in entries:
        picture=library.preview(template)
        assert picture.width()>200 and picture.height()>100,template.title
    dialog=library.Library(profile.h.start)
    dialog.show()
    dialog.filter.setCurrentText("Faktury")
    dialog.query.setText("malowanie")
    QTest.qWait(170)
    assert dialog.apply.isEnabled() and dialog.chosen.title=="Malowanie mieszkania"
    dialog.query.setText("zzzzzzzz")
    assert not dialog.apply.isEnabled() and dialog.chosen is None
    dialog.reject()


def test_editable_gallery(profile,monkeypatch):
    s=profile.h.start
    monkeypatch.setattr(s.h,"ready_to_open",lambda:True)
    for group in ("Listy motywacyjne","Faktury","Prezentacje","CV","Strony internetowe"):
        item=next(x for x in templates.items() if x.group==group)
        opened=library.use(s,item)
        if item.kind in ("docx","xlsx"):
            active=profile.w.views.currentWidget()
            assert active.draft.id==opened.id
            if item.kind=="xlsx":
                name=next(iter(active.book.sheets))
                assert "276,75" in active.book.display(name,"F5")
        elif item.kind=="site":
            assert opened.data["_style"]==item.title and opened.palette.currentText()==item.theme
        else:
            assert opened.values()["name"]==item.data["name"]
            assert opened.current and opened.output
            opened.dirty=False
            opened.close()


def test_cv_from_dashboard_and_recovery(profile,monkeypatch,tmp_path):
    from wallfice.ui import comparison
    monkeypatch.setattr(comparison,"model_path",lambda *_:tmp_path/"absent")
    for excluded in ("Nie zrób mi CV do sklepu","Wyślij CV do firmy","AI: CV imię: Anna, PDF"):
        assert not cv_request.matches(excluded)
    assert not cv_request.matches(BRIEF,[tmp_path/"input.txt"])
    s=profile.h.start
    s.input.setText(BRIEF)
    win=activate(profile.h)
    assert win.editing and win.current and win.theme.currentText()=="Przystań"
    values=win.values()
    assert values["role"]=="Sprzedaż i obsługa klienta"
    assert values["school"]=="Technikum" and "restauracji" in values["jobs"]
    assert not values["name"] and not values["contact"] and "19" not in values["bio"]
    win.inputs["name"].setText("Jan Testowy")
    studio_recovery.checkpoint(win)
    assert studio_recovery.entries(s)==[]
    win.check_timer.stop()
    s.windows.clear()
    recovered=studio_recovery.restore(s,win.recovery_key)
    assert recovered.values()==win.values() and recovered.dirty
    studio_recovery.clear(recovered)
    assert not hub.get(s.store,profile.p,win.recovery_key)


def test_cv_model_cannot_overwrite_manual_changes(profile,monkeypatch,tmp_path):
    from wallfice.ui import comparison, dom_tools
    monkeypatch.setattr(comparison,"model_path",lambda *_:Path(__file__))
    done=[]
    monkeypatch.setattr(dom_tools,"ai",lambda home,title,job,callback:done.append(callback))
    win=library.from_brief(profile.h.start,BRIEF)
    win.inputs["jobs"].setPlainText("Moja korekta")
    done[0]({"bio":"Tekst modelu","jobs":"Konflikt","name":"Nieznane"})
    assert win.values()["bio"]=="Tekst modelu"
    assert win.values()["jobs"]=="Moja korekta" and not win.values()["name"]


def test_pdf_and_windows(profile,monkeypatch,tmp_path):
    h=profile.h
    monkeypatch.setattr(h,"ready_to_open",lambda:True)
    path=tmp_path/"załącznik do pisma.pdf"
    data=pdf.insert_text(pdf.blank(),0,"Testowa tresc",40,50,12)
    path.write_bytes(data)
    assert set(file_choices.choices([path])) >= {"edit","translate","summary","sign","word","compress"}
    file_choices.dispatch(h.start,[path],"sign")
    for _ in range(600):
        if not getattr(profile.w,"file_task",None):break
        QTest.qWait(10)
    editor=profile.w.views.currentWidget()
    tabs=editor.ribbon.tabs
    assert tabs.tabText(tabs.currentIndex())=="Edycja i podpis"
    h.change(True,False)
    file_choices.dispatch(h.start,[path],"compress")
    assert h.files.key=="pdf" and h.files.limit.value()==2000
    h.files.clear()
    file_choices.dispatch(h.start,[path],"word")
    assert h.files.key=="merge"
    h.files.destination=tmp_path/"wynik"
    h.files.go.click()
    deadline=monotonic()+15
    while profile.w.ai_worker is not None and monotonic()<deadline:
        QTest.qWait(30)
    from docx import Document
    assert any("Testowa tresc" in p.text for p in Document(h.files.outputs[0]).paragraphs)
    with pytest.raises(ValueError):
        h.external([path],"--wf-cutout")
    assert path.read_bytes()==data


def test_checkpoint_and_visual_history(profile,monkeypatch):
    h,w=profile.h,profile.w
    monkeypatch.setattr(h,"ready_to_open",lambda:True)
    item=next(x for x in templates.items() if x.group=="Podania")
    library.use(h.start,item)
    editor=w.views.currentWidget()
    for word in ("Pierwszy tekst","Druga zmiana"):
        editor.edit.insertPlainText(word)
        assert editor.dirty
        resume.checkpoint(w)
        assert not editor.dirty
    assert resume.previous(w)[0]["id"]==editor.draft.id
    assert len(versions.history(profile.store,profile.p,"docx",editor.draft.id))>=2
    checks=[]
    def inspect():
        dialog=profile.app.activeModalWidget()
        try:
            a,b=dialog.findChildren(QComboBox)
            a.setCurrentIndex(1)
            b.setCurrentIndex(1)
            body=dialog.findChild(QTextBrowser)
            checks.append((body.toPlainText(),body.toHtml()))
        finally:
            dialog.reject()
    QTimer.singleShot(100,inspect)
    daily.history(editor,"docx")
    assert "Pierwszy tekst" in checks[0][0] and "Druga zmiana" not in checks[0][0]
    assert "#dcfce7" in checks[0][1].lower()


def test_installer_registers_and_removes():
    installer=(Path(__file__).parents[1]/"scripts/windows/Wallfice.nsi").read_text()
    assert "ExplorerActions install" in installer and "ExplorerActions remove" in installer
    for ext,verb in [(".png","cutout"),(".mp4","captions"),(".docx","pdf"),(".pdf","summary"),(".pdf","combine")]:
        assert verb in file_choices.choices([Path("a"+ext)])
        assert "--wf-"+verb in file_choices.FLAGS
        assert ext in installer


def test_drop_and_explorer_share_summary(profile,monkeypatch,tmp_path):
    from PySide6.QtCore import QMimeData, QUrl, QPointF, Qt
    from PySide6.QtGui import QDropEvent
    from wallfice.ui import dom_tools
    path=tmp_path/"test z odstępem.pdf"
    path.write_bytes(pdf.insert_text(pdf.blank(),0,"Zapis testowy",40,50,12))
    h=profile.h
    got=[]
    monkeypatch.setattr(dom_tools,"ai",lambda home,title,job,done:done("Skrót"))
    def inspect():
        dialog=profile.app.activeModalWidget()
        buttons=dialog.findChildren(QPushButton)
        got.extend(b.text() for b in buttons)
        next(b for b in buttons if b.text()=="Streść z AI").click()
    mime=QMimeData()
    mime.setUrls([QUrl.fromLocalFile(str(path))])
    event=QDropEvent(QPointF(5,5),Qt.CopyAction,mime,Qt.LeftButton,Qt.NoModifier)
    QTimer.singleShot(100,inspect)
    h.dropEvent(event)
    assert event.isAccepted() and len(got)>=6
    deadline=monotonic()+15
    while profile.w.ai_worker is not None and monotonic()<deadline:
        QTest.qWait(20)
    assert "Zapis testowy" in h.source.toPlainText() and h.output.toPlainText()=="Skrót"


def test_session_restore_then_close_last_tab(profile,monkeypatch):
    s=profile.h.start
    monkeypatch.setattr(s.h,"ready_to_open",lambda:True)
    draft=library.use(s,next(x for x in templates.items() if x.group=="Zaproszenia"))
    w=profile.w
    resume.checkpoint(w)
    active=w.views.currentWidget()
    w.views.removeTab(w.views.currentIndex())
    active.deleteLater()
    resume.restore(w)
    assert w.views.currentWidget().draft.id==draft.id
    w.views.close_at(w.views.currentIndex())
    assert resume.previous(w)==[]
