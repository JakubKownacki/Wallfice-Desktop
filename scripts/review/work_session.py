"""Destructive crash simulation in an isolated process and synthetic workspace only."""

import os, subprocess, sys, tempfile
from pathlib import Path


def child(path, mode):
    from PySide6.QtWidgets import QApplication, QFileDialog
    from PySide6.QtTest import QTest
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QTextCursor
    from unittest.mock import patch
    from wallfice.__main__ import open_workspace, Window
    from wallfice.ui import dom, resume, tour
    from wallfice.ui.workpanes import Drag, move, hosts, editors
    from wallfice.ui.document_editor import show
    from wallfice.editors import word

    app = QApplication([])
    store = open_workspace(path / "profile")
    pid = store.projects()[0]["id"] if store.projects() else store.new_project("Moje dokumenty")
    w = Window(store, dashboard=True, tabbed=True, project=pid)
    w.office.timer.stop()
    h = dom.install(w, False)
    w.resize(1366, 768)
    w.show()
    t = w.views
    sp = t.space
    dest = path / "Oferta.docx"
    if mode == "open":
        a, b = tour.samples()
        show(w.office, "pdf", a, "Przykładowy cennik")
        price = t.currentWidget()
        price.list.setCurrentRow(2)
        show(w.office, "docx", b, "Oferta")
        doc = t.currentWidget()
        sp.beside(price, doc)
        resume.start(w)
        QTest.qWait(300)
        cur = doc.edit.textCursor()
        cur.movePosition(QTextCursor.End)
        doc.edit.setTextCursor(cur)
        doc.edit.insertPlainText("\nMontaż 240 zł")
        drag = Drag(doc.tabhost.tabBar(), 0)
        drag.preview(t.mapToGlobal(t.rect().bottomRight()))
        QTest.keyClick(doc.edit, Qt.Key_Escape)
        assert doc.tabhost is sp.other
        assert move(doc.tabhost, 0, None)
        win = w.satellites[0]
        win.tabs.space.focus_mode(win.tabs)
        minutes = int(os.environ.get("WALLFICE_TEST_MINUTES", "0"))
        for i in range(minutes):
            doc.edit.insertPlainText(f"\nPozycja {i+1}")
            QTest.qWait(30000)
            doc.edit.insertPlainText(" + 1")
            QTest.qWait(30000)
            assert not doc.dirty
            print("minute", i + 1, flush=True)
        doc.edit.insertPlainText("\nSprawdzono termin")
        QTest.qWait(1400)
        assert not doc.dirty
        assert move(doc.tabhost, 0, t)
        assert price.current_index == 2
        with patch.object(QFileDialog, "getSaveFileName", return_value=(str(dest), "")):
            doc.export()
        assert dest.is_file()
        doc.edit.insertPlainText("\nTylko w szkicu")
        QTest.qWait(1800)
        assert not doc.dirty
        resume.save(w, True)
        print("abrupt exit after autosave", flush=True)
        os._exit(73)
    resume.restore(w)
    QTest.qWait(500)
    items = [e for tabs in hosts(w) for e in editors(tabs)]
    assert len(items) == 2
    doc = next(e for e in items if e.kind == "docx")
    pdf = next(e for e in items if e.kind == "pdf")
    assert pdf.current_index == 2
    assert "Tylko w szkicu" in doc.edit.toPlainText()
    disk = "\n".join(p.text for p in word.load(dest.read_bytes()).paragraphs)
    assert "Tylko w szkicu" not in disk and "Sprawdzono termin" in disk
    print("recovery OK", flush=True)


if __name__ == "__main__":
    if len(sys.argv) > 1:
        child(Path(os.environ["WALLFICE_HOME"]), sys.argv[1])
    else:
        with tempfile.TemporaryDirectory() as root:
            env = dict(os.environ, WALLFICE_HOME=root, QT_QPA_PLATFORM="offscreen")
            for phase, code in [("open", 73), ("restore", 0)]:
                result = subprocess.run([sys.executable, __file__, phase], env=env)
                assert result.returncode == code, result.returncode
