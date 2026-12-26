"""Desktop 1.0 acceptance cases. Use the actual search box and isolated documents."""
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QInputDialog, QMessageBox, QFileDialog
from pypdf import PdfReader

from test_multifile import launch, end, move
from wallfice.editors import pdf
from wallfice.ui import context_actions, dom
from wallfice.ui.document_editor import PdfEditor


def test_fit_dialog_with_controls_named_like_qt_geometry_methods():
    from PySide6.QtWidgets import QDialog, QLabel, QPushButton, QSpinBox, QVBoxLayout, QWidget
    from wallfice.ui.viewport import fit

    window = QDialog()
    layout = QVBoxLayout(window)
    window.screen, window.size, window.move = QLabel("Film"), QSpinBox(), QPushButton("Przenieś")
    for control in (window.screen, window.size, window.move):
        layout.addWidget(control)
    window.size.setValue(42)
    area = QWidget.screen(window).availableGeometry()
    try:
        window.show()
        window.resize(area.width() + 200, area.height() + 200)
        QWidget.move(window, area.left() - 150, area.top() - 40)
        fit(window)
        assert area.contains(window.frameGeometry())
        assert window.size.value() == 42 and window.move.isVisible()
    finally:
        window.close()


@pytest.fixture
def home(tmp_path):
    w, h, _ = launch(tmp_path / "context")
    try:
        yield w, h
    finally:
        end(w)


def command(h, text, *paths):
    h.change(True, False)
    h.select(6)
    h.start.assign(list(paths))
    h.start.input.setText(text)
    h.start.go()
    QTest.qWait(120)


@pytest.mark.parametrize("text,action", [
    ("Zakreśl na żółto tekst w PDF", "pdf_highlight"),
    ("AI: zakresl tekst w pdf", "pdf_highlight"),
    ("Dodaj notatkę do tego PDF-a", "pdf_note"),
    ("Przypnij notatke w pliku PDF", "pdf_note"),
    ("Zrób kopię zapasową projektów", "project_backup"),
    ("AI: wykonaj backup wszystkich projektow", "project_backup"),
    ("Rozpakuj to archiwum", "unzip"),
    ("Wypakuj ten plik ZIP", "unzip"),
    ("Otwórz kosztorys w nowym oknie", "detach_estimate"),
    ("przenies kosztorys do osobnego okna", "detach_estimate"),
    ("Dodaj notatkę na jutro", None),
    ("Zrób notatki z filmu", None),
    ("Przygotuj prezentację z PDF", None),
    ("Nie rozpakuj tego archiwum", None),
    ("Nie rób kopii projektów", None),
    ("Archiwum wydatków", None),
    ("Przelicz kosztorys", None),
])
def test_specific(text, action):
    assert context_actions.route(text, []) == action


def test_pdf_roundtrip(home, tmp_path):
    w, h = home
    file = tmp_path / "Próba.pdf"
    original = pdf.insert_text(pdf.blank(), 0, "Test", 25, 55, 15)
    file.write_bytes(original)
    with patch.object(dom, "confirm", return_value=True):
        command(h, "Zakreśl na żółto tekst w PDF", file)
        editor = w.views.currentWidget()
        assert isinstance(editor, PdfEditor)
        assert editor.highlighter.isChecked()
        assert editor.ribbon.tabs.tabText(editor.ribbon.tabs.currentIndex()) == "Notatki"
        editor.zoom.setCurrentIndex(2)
        editor.display(0)
        QTest.mousePress(editor.preview, Qt.LeftButton, pos=QPoint(160,160))
        QTest.mouseMove(editor.preview, QPoint(110,125))
        QTest.mouseRelease(editor.preview, Qt.LeftButton, pos=QPoint(90,120))
        command(h, "Dodaj notatkę do tego PDF-a", file)
        assert w.views.currentWidget() is editor and editor.pin_mode.isChecked()
        assert not editor.highlighter.isChecked()
        with patch.object(QInputDialog, "getMultiLineText", return_value=("Sprawdź kwotę", True)):
            QTest.mouseClick(editor.preview, Qt.LeftButton, pos=QPoint(204,214))
        assert editor.notes.count() == 1
        result = tmp_path / "Kopia.pdf"
        from wallfice.ui.word_save import save
        with patch.object(QFileDialog, "getSaveFileName", return_value=(str(result), "")):
            save(editor, choose=True)
        page = PdfReader(result).pages[0]
        annotations = [entry.get_object() for entry in page["/Annots"]]
        assert [x["/Subtype"] for x in annotations] == ["/Highlight", "/Text"]
        assert annotations[1]["/Contents"] == "Sprawdź kwotę"
        assert file.read_bytes() == original
        command(h, "AI: Zakreśl tekst w PDF")
        assert w.views.currentWidget() is editor and editor.highlighter.isChecked()


def test_pdf_cancel_and_ambiguity(home, tmp_path):
    w, h = home
    count = w.views.count()
    pdf1, pdf2 = tmp_path/"a.pdf", tmp_path/"b.pdf"
    pdf1.write_bytes(pdf.blank())
    pdf2.write_bytes(pdf.blank())
    with patch.object(dom, "confirm", return_value=False), patch.object(h, "ready_to_open", return_value=False):
        command(h, "Dodaj notatkę do PDF", pdf1)
    assert w.views.count() == count and h.start.paths == [pdf1]
    with pytest.raises(ValueError, match="jeden plik PDF"):
        command(h, "Zakreśl tekst w PDF", pdf1, pdf2)
    assert w.views.count() == count and h.start.paths == [pdf1, pdf2]
    with pytest.raises(ValueError, match="załączniki"):
        command(h, "Zrób kopię zapasową projektów", pdf1)


def test_archive(home, tmp_path):
    w, h = home
    src = tmp_path / "Dokumenty.ZIP"
    with ZipFile(src, "w") as archive:
        archive.writestr("praca.txt", b"test")
    before = src.read_bytes()
    command(h, "Rozpakuj to archiwum", src)
    assert h.files.key == "unzip" and h.files.go.isEnabled()
    h.files.destination = tmp_path
    h.files.go.click()
    for _ in range(120):
        if not getattr(w, "ai_worker", None):
            break
        QTest.qWait(100)
    extracted = list(Path(h.files.outputs[0]).rglob("praca.txt"))
    assert len(extracted) == 1 and extracted[0].read_bytes() == b"test"
    assert src.read_bytes() == before
    with pytest.raises(ValueError, match="jeden plik ZIP"):
        command(h, "Rozpakuj to archiwum", src, extracted[0])


def test_backup(home, tmp_path):
    w, h = home
    dst = tmp_path / "Projekt.wallbackup"
    with patch.object(QFileDialog, "getSaveFileName", return_value=(str(dst), "")), \
            patch.object(QMessageBox, "information", return_value=QMessageBox.Ok):
        command(h, "Zrób kopię zapasową projektów")
        for _ in range(120):
            if not getattr(w, "ai_worker", None):
                break
            QTest.qWait(100)
        assert dst.stat().st_size
        with ZipFile(dst) as archive:
            assert archive.testzip() is None


def test_detach_live_estimate(home):
    w, h = home
    h.change(False, False)
    w.office.estimate_demo()
    QTest.qWait(350)
    sheet = w.views.currentWidget()
    draft = sheet.draft
    assert sheet.is_estimate
    command(h, "Otwórz kosztorys w nowym oknie")
    assert sheet.tabhost is not w.views
    assert sheet.draft is draft and sheet.window().isVisible()
    command(h, "Przenieś kosztorys do osobnego okna")
    assert len(w.satellites) == 1
    assert move(sheet.tabhost, 0, w.views)


def test_assistant_exposes_specific_action(home):
    from wallfice.ui.easy_start import Guide
    from wallfice.ui import tool_commands
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication
    w, h = home
    cases = {
        "Zakreśl na żółto tekst w PDF": "pdf_highlight",
        "Dodaj notatkę do tego PDF-a": "pdf_note",
        "Zrób kopię zapasową projektów": "project_backup",
        "Rozpakuj to archiwum": "unzip",
        "Otwórz kosztorys w nowym oknie": "detach_estimate",
    }
    for text, action in cases.items():
        def accept():
            guide = QApplication.activeModalWidget()
            if isinstance(guide, Guide):
                guide.search.setText(text)
                if guide.action == action and guide.open.isEnabled() and guide.command() == text:
                    guide.open.click()
                else:
                    guide.reject()

        with patch.object(h.start, "run") as run:
            QTimer.singleShot(60, accept)
            tool_commands.catalog_dialog(h.start)
            run.assert_called_once_with(action, text)
