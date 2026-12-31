"""A new cost sheet from natural language must stay readable while editing."""
from types import SimpleNamespace
import pytest
from PySide6.QtWidgets import QApplication, QLineEdit, QWidget
from PySide6.QtCore import Qt, QPoint
from PySide6.QtTest import QTest
from wallfice.office.desk_commands import specified
from wallfice.sheets import advanced
from wallfice.sheets.book import Book
from wallfice.sheets.workspace import Draft
from wallfice.storage.workspace import Workspace
from wallfice.ui.sheet_editor import SheetEditor


@pytest.fixture
def cost(tmp_path):
    app = QApplication.instance() or QApplication([])
    parent = QWidget()
    parent.store = Workspace(tmp_path / 'work')
    parent.project = parent.store.new_project('Próba')
    data, _ = specified('Kosztorys 20 m² malowania po 40 zł i 5 l farby po 30 zł')
    draft = Draft.create(parent.store, parent.project, 'Kosztorys', data)
    e = SheetEditor(SimpleNamespace(w=parent), draft)
    e.resize(990, 550)
    e.show()
    e.activateWindow()
    app.processEvents()
    e.focus_cell('Materiały', 'B5')
    grid = e.current()[0]
    grid.setFocus()
    app.processEvents()
    try:
        yield app, e, grid
    finally:
        e.flush()
        e.close()
        parent.store.db.close()


def enter(app, grid, text):
    QTest.keyClicks(grid, text[0])
    editor = app.focusWidget()
    assert isinstance(editor, QLineEdit)
    QTest.keyClicks(editor, text[1:])
    app.processEvents()
    assert editor.text() == text
    return editor


def test_new_cost_edit_save_reopen(cost, tmp_path):
    app, e, grid = cost
    assert e.book.value('Podsumowanie', 'F5') == 950
    assert grid.pinned and not any(view.isVisible() for view, _, _ in grid.pinned)
    field = enter(app, grid, '15')
    assert e.formula.text() == '15'
    assert field.width() <= grid.columnWidth(1) + 2
    assert grid.indexAt(QPoint(2, 2)).row() == 0
    assert all(not view.isVisible() for view, _, _ in grid.pinned)
    QTest.keyClick(field, Qt.Key_Return)
    app.processEvents()
    assert e.book.value('Materiały', 'E5') == 450
    assert e.book.value('Podsumowanie', 'F5') == 1250
    e.history(False)
    assert e.book.value('Podsumowanie', 'F5') == 950
    e.history(True)
    assert e.book.value('Podsumowanie', 'F5') == 1250
    file = tmp_path / 'Kosztorys.xlsx'
    file.write_bytes(advanced.baked(e.book))
    reopened = Book(file.read_bytes())
    assert reopened.value('Podsumowanie', 'F5') == 1250
    assert reopened.sheets['Materiały'].frozen == (4, 1)


def test_escape_tab_and_pinned_headers(cost):
    app, e, grid = cost
    field = enter(app, grid, '88')
    QTest.keyClick(field, Qt.Key_Escape)
    app.processEvents()
    assert e.formula.text() == '5'
    assert e.book.value('Materiały', 'B5') == 5
    e.focus_cell('Materiały', 'D5')
    QTest.keyClick(enter(app, grid, '35'), Qt.Key_Tab)
    app.processEvents()
    assert e.book.value('Materiały', 'E5') == 175
    assert e.book.value('Podsumowanie', 'F5') == 975
    grid.horizontalScrollBar().setValue(320)
    grid.verticalScrollBar().setValue(490)
    app.processEvents()
    for view, row, col in grid.pinned:
        assert view.isVisible()
        assert view.horizontalScrollBar().value() == (0 if col else grid.horizontalScrollBar().value())
        assert view.verticalScrollBar().value() == (0 if row else grid.verticalScrollBar().value())
    e.focus_cell('Materiały', 'B5')
    app.processEvents()
    assert not any(view.isVisible() for view, _, _ in grid.pinned)
    assert grid.indexAt(QPoint(3, 3)).data() == 'Materiały · kosztorys'


def test_click_scrolled_material_name_then_tab(cost):
    app, e, grid = cost
    grid.horizontalScrollBar().setValue(340)
    app.processEvents()
    pin = next(view for view, row, col in grid.pinned if col and not row)
    pos = QPoint(72, pin.rowViewportPosition(4) + 10)
    assert pin.indexAt(pos).data() == 'farby'
    QTest.mouseClick(pin.viewport(), Qt.LeftButton, Qt.NoModifier, pos)
    app.processEvents()
    assert e.current()[2] == 'A5'
    field = enter(app, app.focusWidget(), 'Farba')
    assert field.x() >= 0 and field.isVisible()
    QTest.keyClick(field, Qt.Key_Tab)
    app.processEvents()
    assert e.current()[2] == 'B5'
    assert e.book.value('Materiały', 'A5') == 'Farba'
    assert e.book.value('Materiały', 'B5') == 5
    QTest.keyClick(enter(app, app.focusWidget(), '20'), Qt.Key_Return)
    app.processEvents()
    assert e.book.value('Materiały', 'E5') == 600
    assert e.book.value('Podsumowanie', 'F5') == 1400


def test_scrolled_keyboard_edit_is_visible(cost):
    app, e, grid = cost
    for addr in ('B5', 'A5'):
        e.focus_cell('Materiały', addr)
        grid.setFocus()
        grid.horizontalScrollBar().setValue(340)
        grid.verticalScrollBar().setValue(150)
        app.processEvents()
        field = enter(app, grid, '18')
        assert field.isVisible() and field.x() >= 0 and field.y() >= 0
        assert grid.viewport().childAt(field.geometry().center()) is field
        QTest.keyClick(field, Qt.Key_Escape)
        app.processEvents()


def test_low_viewport_leaves_room_for_input(cost):
    app, e, grid = cost
    grid.setFixedHeight(110)
    app.processEvents()
    e.focus_cell('Materiały', 'B5')
    grid.setFocus()
    app.processEvents()
    field = enter(app, grid, '25')
    assert grid.viewport().rect().contains(field.geometry().center())
    assert grid.viewport().childAt(field.geometry().center()) is field
    QTest.keyClick(field, Qt.Key_Return)
    app.processEvents()
    assert e.book.value('Materiały', 'E5') == 750
    assert e.book.sheets['Materiały'].frozen == (4, 1)
