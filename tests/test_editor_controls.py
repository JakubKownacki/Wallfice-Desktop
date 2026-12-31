"""Cross-editor UI checks with real Qt events and isolated files."""
from pathlib import Path
from unittest.mock import patch
import json

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QFileDialog, QMessageBox
from test_workbench3 import profile

from wallfice.editors import pdf, word
from wallfice.office import decks, templates
from wallfice.ui import template_library as library
from wallfice.ui.edit_actions import ACTIONS, Timeline


def key(field, letter, shift=False):
    field.window().activateWindow()
    field.setFocus()
    QTest.qWait(20)
    mods=Qt.ControlModifier | Qt.ShiftModifier if shift else Qt.ControlModifier
    QTest.keyClick(field,letter,mods)


def test_timeline_branch_and_budget():
    t=Timeline(limit=3,budget=6)
    for i in [1,2,2,3,4]:
        t.record(i,2)
    assert t.size==6 and t.entries[0][0]==2
    seen=[]
    assert t.move(False,seen.append) and seen==[3]
    t.record(5,3)
    assert not t.move(True,seen.append) and t.size==5
    assert t.move(False,seen.append) and not t.move(False,seen.append)


@pytest.mark.parametrize("kind",["docx","pdf","pptx","xlsx"])
def test_editor_keys_and_files(profile,monkeypatch,tmp_path,kind):
    h,w=profile.h,profile.w
    monkeypatch.setattr(h,"ready_to_open",lambda:True)
    p=tmp_path/("Dokument."+kind)
    if kind=="docx":p.write_bytes(word.blank())
    elif kind=="pdf":p.write_bytes(pdf.blank())
    elif kind=="pptx":
        deck=decks.new()
        decks.add(deck,0,"Plan",["Raport"])
        p.write_bytes(decks.dump(deck))
    else:p.write_bytes(templates.sheet_bytes(next(i for i in templates.items() if i.group=="Faktury")))
    original=p.read_bytes()
    h.editor(p)
    from PySide6.QtTest import QTest
    for _ in range(500):
        if not getattr(w,"file_task",None):break
        QTest.qWait(10)
    e=w.views.currentWidget()
    assert set(e.edit_actions)==set(ACTIONS)
    assert "F12" in e.edit_actions["save_as"].toolTip()
    if kind=="docx":
        field=e.edit
        field.insertPlainText("Próba")
        read=lambda:"Próba" in field.toPlainText()
    elif kind=="pdf":
        field=e.list
        e.apply(pdf.insert_text(e.draft.data,0,"Proba",40,50,12))
        read=lambda:e.draft.data!=original
    elif kind=="pptx":
        field=e.pages
        e.select(next(i for i,s in enumerate(e.slide.shapes) if getattr(s,"text","")=="Plan"))
        e.replace("Inny nagłówek")
        read=lambda:e.draft.data!=original
    else:
        field,name,_=e.current()
        e.enter(name,"B30","Próba")
        read=lambda:e.book.display(name,"B30")=="Próba"
    assert read()
    key(field,Qt.Key_Z)
    assert not read()
    e.edit_actions['redo'].click()
    assert read()
    e.edit_actions['undo'].click()
    assert not read()
    key(field,Qt.Key_Z,True)
    assert read()
    new=tmp_path/("Nowa nazwa."+kind)
    with patch.object(QFileDialog,"getSaveFileName",return_value=(str(new),"")) as choose:
        key(field,Qt.Key_S,True)
        assert choose.call_count==1 and new.is_file() and p.read_bytes()==original
        key(field,Qt.Key_S)
        assert choose.call_count==1
        choose.return_value=("","")
        QTest.keyClick(field,Qt.Key_F12)
        assert choose.call_count==2
    if kind=="pptx":
        from wallfice.ui.slides import Editor
        reopened=Editor(w.office,e.draft)
        assert reopened.file==new
        reopened.deleteLater()


@pytest.mark.parametrize("kind",["cv","pptx"])
def test_studio_history_and_save(profile,tmp_path,kind):
    w=library.studio(profile.h.start,next(x for x in templates.items() if x.kind==kind))
    try:
        name=w.inputs["name"]
        before=name.text()
        original=w.output
        w.ready()
        assert w.output is original
        name.setText("Nowy projekt")
        key(name,Qt.Key_Z)
        assert name.text()==before
        key(name,Qt.Key_Y)
        assert name.text()=="Nowy projekt" and w.output is not original
        w.theme.setCurrentIndex((w.theme.currentIndex()+1)%w.theme.count())
        w.render()
        new_theme=w.theme.currentText()
        w.edit_actions["undo"].click()
        assert w.theme.currentText()!=new_theme
        name.setText("Kolejna zmiana")
        w.history(True)
        assert name.text()=="Kolejna zmiana" and w.theme.currentText()!=new_theme
        p=tmp_path/("Projekt.wcv" if w.cv else "Projekt.wslides")
        with patch.object(QFileDialog,"getSaveFileName",return_value=(str(p),"")) as choose:
            key(name,Qt.Key_S)
            assert json.loads(p.read_bytes())["fields"]["name"]=="Kolejna zmiana"
            name.setText("Jeszcze jedna")
            assert w.store() and choose.call_count==1
            assert json.loads(p.read_bytes())["fields"]["name"]=="Jeszcze jedna"
            p.write_bytes(b"zewnetrzny plik")
            choose.return_value=("","")
            with patch.object(QMessageBox,"information"):
                assert not w.store()
            assert p.read_bytes()==b"zewnetrzny plik"
    finally:
        w.dirty=False
        w.close()


def test_site_history(profile,tmp_path):
    from wallfice.ui.site_studio import Studio
    w=Studio(profile.h.start)
    w.show()
    try:
        brand=w.designer.inputs['brand']
        original=brand.text()
        brand.setText("Pierwsza wersja")
        assert w.ensure()
        brand.setText("Druga wersja")
        key(brand,Qt.Key_Z)
        assert brand.text()=="Pierwsza wersja"
        w.undo_design()
        assert brand.text()==original
        w.undo_design(True)
        w.edit_actions['save'].click()
        assert profile.store.db.execute('SELECT name FROM web_versions ORDER BY id DESC').fetchone()[0]=="Pierwsza wersja"
        w.toggle()
        p=tmp_path/"dodatkowy.txt"
        p.write_text("Treść",encoding="utf-8")
        w.import_source(p)
        w.undo_design()
        assert p.name not in w.files()
        w.undo_design(True)
        assert w.files()[p.name]=="Treść"
        code=w.edits[p.name]
        code.insertPlainText("Próba")
        key(code,Qt.Key_Z)
        assert code.toPlainText()=="Treść"
    finally:
        w.dirty=False
        w.close()


def test_photo_history_per_path(profile,tmp_path):
    from PIL import Image
    from wallfice.ui.retouch import Retouch
    photos=[tmp_path/"Jeden.png",tmp_path/"Dwa.png"]
    for p in photos:Image.new("RGB",(20,30),"red").save(p)
    w=Retouch(profile.w)
    w.add(photos)
    w.apply(("turn",1))
    w.edit_actions['undo'].click()
    w.files.setCurrentRow(1)
    w.edit_actions['redo'].click()
    assert not w.ops
    w.files.setCurrentRow(0)
    w.edit_actions['redo'].click()
    assert w.ops==[("turn",1)]
    with patch.object(QFileDialog,"getSaveFileName",return_value=(str(tmp_path/"Projekt"),"")):
        w.store()
    assert (tmp_path/"Projekt.wfoto").is_file()
    with patch("wallfice.ui.retouch.confirm",return_value=False) as confirm:
        assert w.close() and not confirm.called


MOVIE=Path(__file__).resolve().parents[1]/"examples/Napisy/polski.mp4"


def test_media_cue_roundtrip(profile,tmp_path):
    from wallfice.ui.design.media import Media
    from wallfice.office import media_tracks
    w=Media(profile.h,MOVIE)
    w.show()
    try:
        w.review("pl",[{"a":0,"b":1000,"pl":"Cześć"}],["pl"])
        with patch.object(w,"read",side_effect=AssertionError("full table read")):
            w.write_caption("Tekst")
        w.seek(100)
        w.move_caption(.45,.7)
        w.edit_actions["undo"].click()
        assert w.read()==[{"a":0,"b":1000,"pl":"Tekst"}]
        key(w.line,Qt.Key_Z)
        assert w.line.text()=="Cześć"
        w.restore_cues(True)
        w.restore_cues(True)
        assert w.read()[0]["xy"]==[.45,.7]
        p=tmp_path/"Napisy.json"
        with patch.object(QFileDialog,"getSaveFileName",return_value=(str(p),"")):
            w.save_cues()
        assert media_tracks.resume(p,MOVIE,w.seconds)[1]==w.read()
        w.write_caption("")
        assert not w.strip.rows
        w.restore_cues(False)
        assert w.line.text()=="Tekst"
    finally:
        w.modified=False
        w.reject()


def test_clip_split_history(profile,tmp_path):
    from wallfice.ui.timeline import Movie
    w=Movie(profile.h,[MOVIE],"")
    try:
        w.slider.setValue(500)
        w.split()
        assert len(w.items())==2
        w.travel(False)
        assert len(w.items())==1 and w.items()[0]["end"]>.5
        w.travel(True)
        assert len(w.items())==2
        p=tmp_path/"Film.wfvideo"
        with patch.object(QFileDialog,"getSaveFileName",return_value=(str(p),"")):
            w.store()
        assert len(json.loads(p.read_bytes()))==2
    finally:
        w.dirty=False
        w.reject()


def test_book_local_copy(profile):
    from PySide6.QtWidgets import QInputDialog
    from wallfice.ui.writer import Writer
    from wallfice.office import books
    w=Writer(profile.h.start)
    w.show()
    w.body.setFocus()
    w.body.insertPlainText("Rozdział")
    key(w.body,Qt.Key_Z)
    assert w.body.toPlainText()==""
    w.edit_actions["redo"].click()
    assert w.body.toPlainText()=="Rozdział"
    old=w.b["id"]
    with patch.object(QInputDialog,"getText",return_value=("Kopia",True)):
        key(w.body,Qt.Key_S,True)
    assert w.b["id"]!=old and w.title.text()=="Kopia"
    w.body.insertPlainText(" drugi")
    w.manual()
    assert books.load(w.db,old)["chapters"][0]["body"]=="Rozdział"
    w.close()


def test_template_preview_reuse_and_clear(profile):
    w=library.Library(profile.h.start)
    try:
        w.filter.setCurrentText("Faktury")
        with patch.object(library,"preview",wraps=library.preview) as preview:
            for i in [0,1,0]:
                w.list.setCurrentRow(i)
                w.timer.stop()
                w.render()
                assert w.pix and not w.pix.isNull()
            assert preview.call_count==2
        w.query.setText("nieistniejący-wzorzec-xyz")
        assert w.pix is None and not w.apply.isEnabled() and w.chosen is None
        assert w.cache_bytes<=24*1024**2
    finally:
        w.close()


def test_shortcuts_only_affect_focused_editor(profile,monkeypatch):
    s=profile.h.start
    monkeypatch.setattr(s.h,"ready_to_open",lambda:True)
    editors=[]
    for group in ("Podania","Zaproszenia"):
        library.use(s,next(x for x in templates.items() if x.group==group))
        for _ in range(500):
            if not getattr(profile.w,"file_task",None):break
            QTest.qWait(10)
        e=profile.w.views.currentWidget()
        e.edit.insertPlainText("ZMIANA")
        editors.append(e)
    key(editors[1].edit,Qt.Key_Z)
    assert "ZMIANA" in editors[0].edit.toPlainText()
    assert "ZMIANA" not in editors[1].edit.toPlainText()


def test_implicit_suffix_never_overwrites(tmp_path):
    from wallfice.ui.edit_actions import chosen_path
    p=tmp_path/"Wycena.xlsx"
    assert chosen_path(str(p.with_suffix("")),".xlsx")==p
    p.write_bytes(b"wersja na dysku")
    with pytest.raises(ValueError):
        chosen_path(str(p.with_suffix("")),".xlsx")
    assert p.read_bytes()==b"wersja na dysku"


def test_small_editor_actions_stay_visible(profile):
    from wallfice.ui.writer import Writer
    from wallfice.ui.retouch import Retouch
    from wallfice.ui.timeline import Movie
    for w in (Writer(profile.h.start),Retouch(profile.w),Movie(profile.h,[MOVIE],"")):
        try:
            w.show()
            for width,height in [(1092,614),(683,384)]:
                w.resize(width,height)
                profile.app.processEvents()
                assert w.width()<=width and w.height()<=height
                for button in w.edit_actions.values():
                    assert button.isVisible() and w.rect().contains(button.mapTo(w,button.rect().bottomRight()))
                if isinstance(w,Writer) and width==683:
                    assert w.rail.isHidden() and w.body.width()>350
                    w.focus_btn.click()
                    assert not w.rail.isHidden()
        finally:
            w.close()
