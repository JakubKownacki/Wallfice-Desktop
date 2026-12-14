"""Drive the real desktop widgets, using a new profile and an isolated output directory."""
import argparse
import os
from pathlib import Path
import tempfile
from time import perf_counter
import traceback
from unittest.mock import patch
from zipfile import ZipFile
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QApplication, QComboBox, QDialog, QDialogButtonBox, QFileDialog, QListWidget, QPlainTextEdit, QPushButton
from wallfice import __main__ as desktop
from wallfice.ui.window import Window
from wallfice.ui.delivery import Delivery


def exercise(out):
    out.mkdir(parents=True, exist_ok=True)
    errors = []
    metrics = []
    original = Window.show
    def show(win):
        original(win)
        scale = win.devicePixelRatioF()
        win.resize(round(1366 / scale), round(768 / scale))
        win.office.timer.stop()
        def step(fn):
            def action():
                try:
                    fn()
                except Exception:
                    errors.append(traceback.format_exc())
                    QApplication.exit(1)
            QTimer.singleShot(60, action)
        def modal():
            return QApplication.activeModalWidget()
        def b(w, name):
            return next((x for x in w.findChildren(QPushButton) if x.text() == name))
        def ok():
            box = modal().findChild(QDialogButtonBox)
            box.button(QDialogButtonBox.Ok).click()
        def select(text):
            combo = modal().findChild(QComboBox)
            index = next((i for i in range(combo.count()) if text in combo.itemText(i)))
            combo.setCurrentIndex(index)
            ok()
        def close():
            modal().accept()
        def drive(actions, launch):
            actions = iter(actions)
            def process():
                fn = next(actions, None)
                if fn:
                    step(process)
                    fn()
            step(process)
            launch()
        def demo():
            def main():
                dlg = modal()
                assert isinstance(dlg, Delivery)
                assert dlg.l['item'] == 'PK-4'
                def pick_excel():
                    checklist = modal().findChild(QListWidget)
                    assert checklist.count() == 2
                    checklist.item(0).setCheckState(Qt.Checked)
                    ok()
                drive([ok, lambda: select('Uzgodnienie-LT-4'), ok, pick_excel, close], lambda: b(dlg, 'Zatwierdź zmianę').click())
                assert dlg.store.db.execute("SELECT COUNT(*) FROM dl_effect WHERE status='Zapisano'").fetchone()[0] == 1
                def check():
                    text = modal().findChild(QPlainTextEdit).toPlainText()
                    assert '30 PLN netto' in text and 'FV-pakiet.txt' in text and ('Uzgodnienie-LT-4' in text)
                    close()
                drive([ok, lambda: select('FV-pakiet'), ok, check], lambda: b(dlg, 'Zarejestruj dokument').click())
                start = perf_counter()
                def select_proofs():
                    w = modal().findChild(QListWidget)
                    assert sum((w.item(i).checkState() == Qt.Checked for i in range(w.count()))) == 2
                    ok()
                with patch.object(QFileDialog, 'getSaveFileName', return_value=(str(out / 'Reklamacja-testowa.zip'), '')):
                    drive([ok, select_proofs, ok, ok, close], lambda: b(dlg, 'Przygotuj reklamację').click())
                with ZipFile(out / 'Reklamacja-testowa.zip') as archive:
                    assert len(archive.namelist()) == 3
                metrics.append(('Przygotowanie teczki z dwoma dowodami', 7, perf_counter() - start))
                dlg.tabs.setCurrentIndex(1)
                def type_note():
                    modal().findChild(QPlainTextEdit).setPlainText('Rozmowa po polsku. Proszę potwierdzić godzinę montażu.')
                    ok()
                def verify_note():
                    assert 'godzinę montażu' in modal().findChild(QPlainTextEdit).toPlainText()
                    close()
                drive([type_note, verify_note], lambda: b(dlg, 'Zapisz rozmowę').click())
                dlg.accept()
            step(main)
            win.office.delivery_demo()
            win.office.refresh()
            QApplication.processEvents()
            win.grab().save(str(out / 'Dzisiaj-LT-4.png'))
            start = perf_counter()
            card = next((x for x in win.office.cards if x.kind == 'delivery'))
            assert '30 PLN netto' in card.reason
            price_button = b(win, 'Sprawdź rozliczenie')
            def view():
                dlg = modal()
                assert isinstance(dlg, Delivery)
                assert '30 PLN netto' in dlg.detail.toPlainText()
                metrics.append(('Otwarcie kolejnego działania wraz ze źródłami na przygotowanym pulpicie', 1, perf_counter() - start))
                start_proof = perf_counter()
                dlg.grab().save(str(out / 'Roznica-LT-4.png'))
                def source():
                    w = modal()
                    assert any(('140 PLN' in edit.toPlainText() for edit in w.findChildren(QPlainTextEdit)))
                    metrics.append(('Otworzenie oryginału faktury z rozbieżności', 1, perf_counter() - start_proof))
                    w.grab().save(str(out / 'Zrodlo-faktury.png'))
                    w.accept()
                drive([source], lambda: b(dlg, 'Otwórz źródło').click())
                dlg.accept()
            step(view)
            price_button.click()
            win.close()
        step(demo)
    Window.show = show
    try:
        with tempfile.TemporaryDirectory() as home, patch.dict(os.environ, {'WALLFICE_HOME': home}):
            desktop.main()
    finally:
        Window.show = original
    if errors:
        raise AssertionError('\n'.join(errors))
    for title, steps, elapsed in metrics:
        print(f'{title} | liczba działań {steps} | {elapsed:.3f} s')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('out', type=Path)
    exercise(parser.parse_args().out)
