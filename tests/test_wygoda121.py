"""Protect the empty start, direct editing, local recovery and cancellation contract."""
from PySide6.QtCore import Qt, QEventLoop, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QAbstractButton, QMessageBox, QInputDialog, QFileDialog
from test_workbench3 import profile
from wallfice.office import decks
from wallfice.ui import resume, slides
from time import monotonic


def ready(w):
    end=monotonic()+30
    while getattr(w,"file_task",None) and monotonic()<end:
        loop=QEventLoop()
        QTimer.singleShot(20,loop.quit)
        loop.exec()
    assert not getattr(w,"file_task",None)
    return w.views.currentWidget()


def test_start_without_examples(profile,monkeypatch):
    w=profile.w
    def forbidden(*args):raise AssertionError(str(args))
    for widget,action in [(QMessageBox,'question'),(QMessageBox,'warning'),(QFileDialog,'getSaveFileName'),
                          (QInputDialog,'getText'),(QInputDialog,'getItem')]:
        monkeypatch.setattr(widget,action,forbidden)
    buttons=[b for b in w.findChildren(QAbstractButton) if b.isVisible()]
    assert not any('przykład' in b.text().lower() for b in buttons)
    slides_button=next(b for b in buttons if b.objectName()=='create_slides')
    QTest.mouseClick(slides_button,Qt.LeftButton)
    profile.app.processEvents()
    e=w.views.currentWidget()
    assert isinstance(e,slides.Editor) and len(e.prs.slides)==1
    assert not any(getattr(sh,'text','') for sh in e.slide.shapes)
    assert e.typing and e.typing.parentWidget() is e.canvas
    assert profile.app.activeModalWidget() is None
    e.typing.insertPlainText("Próba 1")
    resume.checkpoint(w)
    e.typing.insertPlainText(" i 2")
    e.commit()
    assert e.shape.text=="Próba 1 i 2"
    e.undo()
    assert e.slide.shapes[0].text==""
    e.undo(True)
    e.select(0)
    e.edit()
    e.typing.selectAll()
    e.typing.insertPlainText("Cofnij to")
    resume.checkpoint(w)
    QTest.keyClick(e.typing,Qt.Key_Escape)
    assert e.shape.text=="Próba 1 i 2"
    e.quick_slide()
    e.typing.insertPlainText("Drugi slajd")
    ident=e.draft.id
    w.views.close_at(w.views.currentIndex())
    w.office.simple.open_saved('pptx',ident)
    assert ready(w).prs.slides[1].shapes[0].text=="Drugi slajd"


def test_file_reuse_and_conflict(profile,tmp_path):
    w,h=profile.w,profile.h
    path=tmp_path/'P.pptx'
    data=decks.slides("Tytuł","Notatki")
    path.write_bytes(data)
    h.editor(path)
    e=ready(w)
    ident=e.draft.id
    e.select(next(i for i,sp in enumerate(e.slide.shapes) if sp.has_text_frame and sp.text=='Tytuł'))
    e.edit()
    e.typing.selectAll()
    e.typing.insertPlainText("Korekta")
    e.commit()
    w.views.close_at(w.views.currentIndex())
    assert path.read_bytes()==data
    h.editor(path)
    again=ready(w)
    assert again.draft.id==ident
    assert "Korekta" in [s.text for s in again.slide.shapes if s.has_text_frame]
    again.save_file()
    assert path.read_bytes()==again.draft.data
    path.write_bytes(data)
    h.editor(path)
    assert ready(w).draft.id!=ident and path.read_bytes()==data


def test_cancel_invalid_file_and_fresh_tools(profile,tmp_path):
    w,h=profile.w,profile.h
    p=tmp_path/'broken.pptx'
    p.write_bytes(b'Not a presentation')
    total=w.views.count()
    h.editor(p)
    w.file_task.cancel()
    assert w.views.count()==total and not w.file_task
    h.editor(p)
    ready(w)
    assert 'Nie udało' in w.last_note and w.views.count()==total
    assert not profile.app.activeModalWidget()
    for kind in ('docx','xlsx','pdf'):
        h.new_doc(kind)
        e=w.views.currentWidget()
        assert getattr(e,'kind','xlsx')==kind
        if kind=='docx':assert not e.edit.toPlainText().strip()
        if kind=='xlsx':assert not any(sheet.base for sheet in e.book.sheets.values())
        if kind=='pdf':assert not e.doc.pages[0].extract_text().strip()
        w.views.close_at(w.views.currentIndex())


def test_independent_home_notes(profile):
    h,w=profile.h,profile.w
    h.select(2)
    assert not h.form.toPlainText()
    h.form.setPlainText("Poufna notatka")
    resume.checkpoint(w)
    w.project=profile.store.new_project('Inne materiały')
    w.refresh()
    assert not h.form.toPlainText()
    w.project=profile.p
    w.refresh()
    assert h.form.toPlainText()=="Poufna notatka"
