"""Integration with real tabs, temporary projects and disk copy."""

import os, tempfile
from pathlib import Path
from unittest.mock import patch
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox
from PySide6.QtCore import Qt
from PySide6.QtGui import QTextCursor
from PySide6.QtTest import QTest
from wallfice.__main__ import open_workspace, Window
from wallfice.ui import dom, desk_layout, tour, resume
from wallfice.ui.workpanes import hosts, move, editors, set_zoom
from wallfice.office import hub
from wallfice.editors import word
from wallfice.ui.document_editor import show

app = QApplication.instance() or QApplication([])
app.setStyle("Fusion")


def pic(widget, name):
    QTest.qWait(260)
    if os.getenv("DESK_PICTURES"):
        assert widget.grab().save(str(Path(os.environ["DESK_PICTURES"]) / (name + ".png")))
    print(name, flush=True)


def launch(root):
    store = open_workspace(root)
    pid = store.projects()[0]["id"] if store.projects() else store.new_project("Moje dokumenty")
    w = Window(store, dashboard=True, tabbed=True, project=pid)
    w.office.timer.stop()
    h = dom.install(w, True)
    w.resize(1536, 890)
    w.show()
    QTest.qWait(180)
    return w, h, h.start.dashboard


def end(w):
    w.dom.timer.stop()
    w.hide()
    w.office.stop()
    w.store.db.close()
    w.deleteLater()
    QTest.qWait(50)


def test_work(tmp_path):
    root = tmp_path / "desk"
    w, h, d = launch(root)
    keys = list(d.keys)
    dialog = desk_layout.LayoutDialog(d)
    dialog.show()
    dialog.move_by(1)
    dialog.items.item(0).setCheckState(Qt.Unchecked)
    dialog.items.setCurrentRow(2)
    dialog.toggle()
    dialog.items.item(4).setCheckState(Qt.Checked)
    pic(dialog, "01-uklad")
    dialog.apply()
    assert d.arrangement[0] == (1, False, False) and d.arrangement[2][-1]
    saved = d.arrangement
    dlg = desk_layout.LayoutDialog(d)
    dlg.fill(desk_layout.DEFAULT)
    dlg.reject()
    assert desk_layout.read(w.store) == saved
    other = open_workspace(tmp_path / "other")
    other.new_project("Moje dokumenty")
    hub.put(other, 0, desk_layout.KEY, '[[2, true, "broken"],null]')
    assert desk_layout.read(other) == desk_layout.DEFAULT
    other.db.close()
    h.change(False, False)
    t = w.views
    sp = t.space
    a, b = tour.samples()
    show(w.office, "pdf", a, "Cennik")
    pdf = t.currentWidget()
    pdf.list.setCurrentRow(2)
    show(w.office, "docx", b, "Oferta")
    doc = t.currentWidget()
    sp.beside(pdf, doc)
    assert doc.tabhost is sp.other
    set_zoom(pdf, 100)
    assert pdf.zoom.currentText() == "100%"
    set_zoom(doc, 125)
    assert doc.preview.zoom.currentText() == "125%"
    doc.views.setCurrentIndex(0)
    sp.split.setSizes([700, 300])
    pic(w, "02-obok")
    assert pdf.current_index == 2
    doc.edit.moveCursor(QTextCursor.End)
    doc.edit.insertPlainText("\nTekst oferty")
    doc.edit.insertPlainText("\nKolejny akapit")
    text = doc.edit.toPlainText()
    sp.swap()
    before = sp.split.sizes()
    sp.focus_mode(doc.tabhost)
    pic(w, "03-skupienie")
    assert sp.focused is doc.tabhost
    QTest.keyClick(doc.edit, Qt.Key_Escape)
    QTest.qWait(150)
    assert not sp.focused and abs(before[0] - sp.split.sizes()[0]) < 15
    assert move(doc.tabhost, 0, None)
    win = w.satellites[0]
    pic(win, "04-okno")
    assert doc.tabhost is win.tabs
    doc.edit.undo()
    assert doc.edit.toPlainText() != text
    assert move(win.tabs, 0, t)
    doc.edit.redo()
    assert doc.edit.toPlainText() == text and not w.satellites
    assert pdf.current_index == 2
    sp.beside(pdf, doc, Qt.Vertical)
    sp.merge()
    assert t.count() == 4 and len(resume.capture(w)) == 2
    dest = tmp_path / "Oferta.docx"
    with patch.object(QFileDialog, "getSaveFileName", return_value=(str(dest), "")):
        doc.export()
    assert "Kolejny akapit" in "\n".join(x.text for x in word.load(dest.read_bytes()).paragraphs)
    resume.save(w, True)
    end(w)
    w, h, d = launch(root)
    assert d.arrangement == saved and list(d.keys) == keys
    pic(w, "05-pulpit")
    dlg = desk_layout.LayoutDialog(d)
    dlg.fill(desk_layout.DEFAULT)
    dlg.apply()
    assert list(d.keys) == keys
    assert len(resume.previous(w)) == 2
    h.change(False, False)
    resume.restore(w)
    assert len(editors(w.views)) == 2
    assert any("Kolejny akapit" in e.edit.toPlainText() for e in editors(w.views) if e.kind == "docx")
    end(w)


def test_tour(tmp_path):
    w, h, d = launch(tmp_path / "main")
    keys = list(d.keys)
    tour.offer(d, True)
    tour.start(d, 0)
    x = d.lesson
    pic(x.w, "06-samouczek")
    x.pin.click()
    x.check()
    assert x.n == 1
    x.action.click()
    assert x.n == 2
    x.stop()
    assert tour.stage(d) == 2
    end(w)
    w, h, d = launch(tmp_path / "main")
    assert tour.stage(d) == 2
    tour.start(d, tour.stage(d))
    x = d.lesson
    x.action.click()
    assert x.w.satellites
    pic(x.w.satellites[0], "07-powrot")
    x.action.click()
    assert x.n == 3
    x.space.focus_btn.click()
    x.check()
    assert x.n == 4
    x.offer.edit.moveCursor(QTextCursor.Start)
    assert x.offer.edit.find("…")
    x.offer.edit.insertPlainText("240")
    x.check()
    dest = tmp_path / "Ćwiczenie.docx"
    with patch.object(QFileDialog, "getSaveFileName", return_value=(str(dest), "")):
        x.action.click()
    assert dest.exists() and x.done and list(d.keys) == keys and not resume.capture(w)
    end(w)


def test_pairs_and_keys(tmp_path):
    from wallfice.ui.design import theme
    from wallfice.ui.workpanes import Drag, finish

    w, h, d = launch(tmp_path / "pairs")
    tour.offer(d, True)
    from PySide6.QtWidgets import QPushButton

    next(b for b in d.banner.findChildren(QPushButton) if b.text() == "Pomiń").click()
    assert hub.get(d.s.store, 0, tour.KEY) == "-1"
    for mode, name in [("Nocny", "08-nocny"), ("Wysoki kontrast", "09-kontrast"), ("Jasny", "10-jasny")]:
        theme.apply(h, mode)
        pic(w, name)
    h.change(False, False)
    t = w.views
    sp = t.space
    w.office.simple.launch("docx")
    a = t.currentWidget()
    a.edit.insertPlainText("Wstęp do prezentacji")
    a.edit.selectAll()
    selection = a.edit.textCursor().selectedText()
    w.office.simple.launch("docx")
    b = t.currentWidget()
    sp.beside(a, b)
    assert a is not b and a.edit.textCursor().selectedText() == selection
    b.edit.setFocus()
    QTest.keyClick(b.edit, Qt.Key_J, Qt.ControlModifier | Qt.AltModifier)
    assert sp.focused is b.tabhost
    from PySide6.QtCore import QTimer

    names = []

    def dismiss():
        dlg = app.activeModalWidget()
        if dlg:
            names.append(dlg.windowTitle())
            QTest.keyClick(dlg, Qt.Key_Escape)

    QTimer.singleShot(200, dismiss)
    QTest.keyClick(b.edit, Qt.Key_K, Qt.ControlModifier)
    assert names == ["Polecenia"] and sp.focused
    QTest.keyClick(b.edit, Qt.Key_Escape)
    assert not sp.focused
    sp.merge()
    drag = Drag(t.tabBar(), t.indexOf(b))
    drag.preview(t.mapToGlobal(t.rect().bottomRight()))
    QTest.keyClick(b.edit, Qt.Key_Escape)
    assert b.tabhost is t and not sp.other.count()
    w.office.simple.launch("xlsx")
    sheet = t.currentWidget()
    sp.beside(sheet, a)
    assert a.tabhost is sp.other and sheet.tabhost is t
    set_zoom(sheet, 125)
    assert sheet.current()[0].model().view_scale == 1.25
    pic(w, "11-arkusz")
    sp.merge()
    from PySide6.QtWidgets import QInputDialog
    from wallfice.office import decks

    with (
        patch.object(QInputDialog, "getText", return_value=("Plan prac", True)),
        patch.object(QInputDialog, "getItem", return_value=(next(iter(decks.STYLES)), True)),
    ):
        w.office.simple.launch("pptx")
    deck = t.currentWidget()
    sp.beside(deck, a)
    assert deck.kind == "pptx" and a.tabhost is sp.other
    set_zoom(deck, 150)
    assert deck.canvas.minimumWidth() > deck.slide_scroll.viewport().width()
    set_zoom(deck, 100)
    pic(w, "12-slajdy")
    sp.merge()
    a.edit.insertPlainText("Anuluj zamknięcie")
    with patch.object(QMessageBox, "question", return_value=QMessageBox.Cancel):
        assert not finish(t)
    assert a.tabhost is t
    end(w)


def test_mouse_edge(tmp_path):
    w, h, d = launch(tmp_path / "edge")
    h.change(False, False)
    t = w.views
    w.office.simple.launch("docx")
    a = t.currentWidget()
    w.office.simple.launch("docx")
    b = t.currentWidget()
    QTest.qWait(240)
    bar = t.tabBar()
    start = bar.tabRect(t.indexOf(b)).center()
    from PySide6.QtCore import QPoint

    pos = bar.mapFromGlobal(t.mapToGlobal(QPoint(9, 240)))
    QTest.mousePress(bar, Qt.LeftButton, Qt.NoModifier, start)
    QTest.mouseMove(bar, pos, 50)
    assert bar.gesture.edge == (Qt.Horizontal, True)
    QTest.mouseRelease(bar, Qt.LeftButton, Qt.NoModifier, pos)
    assert t.space.split.widget(0).currentWidget() is b and t.currentWidget() is a
    t.space.merge()
    with (
        patch.object(t.space.other, "add_editor", side_effect=RuntimeError("test")),
        patch.object(QMessageBox, "warning"),
    ):
        assert not move(t, t.indexOf(b), t.space.other)
    assert b.tabhost is t and len(editors(t)) == 2
    end(w)


def test_command_target_and_clipboard(tmp_path):
    from wallfice.ui import word_ribbon, word_tools
    from PySide6.QtCore import QItemSelection, QItemSelectionModel

    w, h, _ = launch(tmp_path / "commands")
    h.change(False, False)
    t = w.views
    w.office.simple.launch("xlsx")
    sheet = t.currentWidget()
    w.office.simple.launch("docx")
    doc = t.currentWidget()
    t.space.beside(sheet, doc)
    doc.edit.setPlainText("Montaż\t240\nProjekt\t300")
    doc.edit.selectAll()
    doc.edit.copy()
    view, name, _ = sheet.current()
    view.setFocus()
    sheet.paste()
    assert sheet.book.display(name, "A1") == "Montaż"
    assert sheet.book.display(name, "B2") == "300"
    model = view.model()
    view.selectionModel().select(
        QItemSelection(model.index(0, 0), model.index(1, 1)), QItemSelectionModel.ClearAndSelect
    )
    sheet.copy()
    doc.edit.setFocus()
    doc.edit.selectAll()
    doc.edit.paste()
    assert "Projekt" in doc.edit.toPlainText() and "240" in doc.edit.toPlainText()
    doc.edit.moveCursor(QTextCursor.End)
    doc.edit.insertPlainText("Podpis")
    QTest.keyClick(doc.edit, Qt.Key_Z, Qt.ControlModifier)
    assert "Podpis" not in doc.edit.toPlainText()
    QTest.keyClick(doc.edit, Qt.Key_Y, Qt.ControlModifier)
    assert "Podpis" in doc.edit.toPlainText()
    with patch.object(word_ribbon, "print_doc") as printer, patch.object(word_tools, "search") as find:
        QTest.keyClick(doc.edit, Qt.Key_P, Qt.ControlModifier)
        printer.assert_called_once_with(doc)
        QTest.keyClick(doc.edit, Qt.Key_F, Qt.ControlModifier)
        find.assert_called_once_with(doc, False)
    path = tmp_path / "Polecenia.docx"
    with patch.object(QFileDialog, "getSaveFileName", return_value=(str(path), "")):
        QTest.keyClick(doc.edit, Qt.Key_S, Qt.ControlModifier)
    assert path.exists()
    assert "Podpis" in "\n".join(p.text for p in word.load(path.read_bytes()).paragraphs)
    assert sheet.book.display(name, "B2") == "300"
    end(w)


def test_reset_preserves_file_and_favourites(tmp_path):
    import json
    from wallfice.ui.design.library import remember
    w, h, d = launch(tmp_path / "layout")
    project = w.project
    path = tmp_path / "Kopia.docx"
    original = word.blank()
    path.write_bytes(original)
    remember(w.store, project, path)
    pinned = json.dumps([str(path)])
    hub.put(w.store, project, "pinned3", pinned)
    hub.put(w.store, 0, "favorite3", '["docx"]')
    dlg = desk_layout.LayoutDialog(d)
    dlg.fill([(i, True, False) for i in range(7)])
    dlg.apply()
    QTest.qWait(120)
    assert d.pins.topLevelItemCount() == 1
    assert "Kopia" in d.pins.topLevelItem(0).text(0)
    with patch.object(w.office.simple, "open_path") as opened:
        d.pins.open(d.pins.topLevelItem(0))
        assert opened.called
    assert d.favbox.count() == 3
    dlg = desk_layout.LayoutDialog(d)
    dlg.fill(desk_layout.DEFAULT)
    dlg.apply()
    assert hub.get(w.store, project, "pinned3") == pinned
    assert hub.get(w.store, 0, "favorite3") == '["docx"]'
    assert path.read_bytes() == original
    end(w)


def test_detach_estimate(tmp_path):
    w,h,_=launch(tmp_path / "estimate")
    try:
        h.change(False,False)
        w.office.simple.launch("xlsx")
        t=w.views
        sheet=t.currentWidget()
        draft=sheet.draft
        QTest.qWait(260)
        bar=t.tabBar()
        start=bar.tabRect(t.indexOf(sheet)).center()
        pos=bar.mapFromGlobal(t.mapToGlobal(t.rect().center()))
        QTest.mousePress(bar, Qt.LeftButton, Qt.NoModifier, start)
        QTest.mouseMove(bar, pos, 60)
        assert "nowym oknie" in bar.gesture.label.text()
        QTest.mouseRelease(bar, Qt.LeftButton, Qt.NoModifier, pos)
        QTest.qWait(160)
        assert sheet.tabhost is not t and sheet.draft is draft
        assert move(sheet.tabhost,0,t)
        QTest.qWait(100)
        QTest.mouseDClick(bar,Qt.LeftButton,Qt.NoModifier,bar.tabRect(t.indexOf(sheet)).center())
        assert sheet.tabhost is not t and sheet.draft is draft
        assert move(sheet.tabhost,0,t)
    finally:end(w)
