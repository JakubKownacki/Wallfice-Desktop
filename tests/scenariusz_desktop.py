"""Run three independent GUI sessions in a private WALLFICE_HOME, preserving state."""

import os
from pathlib import Path
import subprocess
import sys
import tempfile
import traceback

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QDialog, QLabel, QPushButton
from wallfice import __main__ as desktop
from wallfice.ui.window import Window

ROOT = Path(__file__).resolve().parents[1]
EDIT = "Dzień dobry, proszę o potwierdzenie ceny dla naszego działu."


def session(step, screenshot):
    failures = []
    original = Window.show

    def show(w):
        original(w)
        w.resize(1366, 768)
        w.office.timer.stop()

        def guarded(action):
            def run():
                try:
                    action()
                except Exception:
                    failures.append(traceback.format_exc())
                    modal = QApplication.activeModalWidget()
                    if modal:
                        modal.reject()
                    w.close()

            return run

        def press(name, widget=w):
            next(
                b
                for b in widget.findChildren(QPushButton)
                if b.isVisible() and b.text().strip() == name
            ).click()

        def exercise():
            # Since the unified launcher the detailed dashboard is two clicks away.
            if w.mode_stack.currentIndex()==1:
                press("Projekty")
                assert w.mode_stack.currentIndex()==0
            if w.office.pages.currentIndex()==0:
                press("Więcej narzędzi")
            QApplication.processEvents()
            if step == "pierwszy":
                assert not w.office.cards
                QTimer.singleShot(0, lambda: QApplication.activeModalWidget().accept())
                w.office.demo()  # Load the test fixture without a demo button in the product.
                assert {card.title for card in w.office.cards} == {
                    "Potwierdź cenę dostawy LT-4",
                    "Ustal termin dostawy LT-4",
                }
                QApplication.processEvents()
                assert (
                    w.office.pages.currentWidget().verticalScrollBar().maximum() == 0
                )
                assert not any(
                    label.isVisible()
                    and label.text().startswith("Brak nowych rozbieżności")
                    for label in w.office.findChildren(QLabel)
                )
                assert w.grab().save(screenshot)
            if step in ("pierwszy", "ponowny"):

                def read():
                    dlg = QApplication.activeModalWidget()
                    assert isinstance(dlg, QDialog)
                    if step == "pierwszy":
                        dlg.sources.setCurrentIndex(0)
                        assert "110" in dlg.proof.text.textCursor().selectedText()
                        dlg.sources.setCurrentIndex(1)
                        assert "140" in dlg.proof.text.textCursor().selectedText()
                        dlg.editor.setPlainText(EDIT)
                    else:
                        assert dlg.editor.toPlainText() == EDIT
                    dlg.accept()

                QTimer.singleShot(0, guarded(read))
                press("Otwórz szkic")
            if step == "ponowny":
                from wallfice.ui.window import QFileDialog
                from unittest.mock import patch

                path = ROOT / "examples/Kolejny-mail-LT-4/Prosba-o-piatek.eml"
                w.views.setCurrentIndex(1)
                with patch.object(
                    QFileDialog, "getOpenFileNames", return_value=([str(path)], "")
                ):
                    w.add.click()
                # Wait for the real file-import job, including final GUI updates.
                from PySide6.QtTest import QTest
                from time import monotonic

                end = monotonic() + 15
                while w.jobs and monotonic() < end:
                    QTest.qWait(20)
                assert not w.jobs
                w.views.setCurrentIndex(0)
                assert any("piątek" in card.reason for card in w.office.cards)
            if step == "sprawdzenie":
                assert len(w.store.sources(w.project)) == 5

                def review():
                    dlg = QApplication.activeModalWidget()
                    assert dlg.editor.toPlainText() == EDIT
                    assert "zmieni" in dlg.alert.text().lower()
                    dlg.accept()

                QTimer.singleShot(0, guarded(review))
                press("Otwórz szkic")
            w.close()

        QTimer.singleShot(0, guarded(exercise))

    Window.show = show
    # The test output PNG becomes an existing file after session one.
    # Do not let the application treat the runner's arguments as files to open.
    from unittest.mock import patch
    with patch.object(sys,'argv',[sys.argv[0]]):
        code = desktop.main()
    if failures:
        raise AssertionError("\n".join(failures))
    return code


if __name__ == "__main__":
    if len(sys.argv) > 2:
        raise SystemExit(session(*sys.argv[1:]))
    screenshot = str(
        Path(sys.argv[1] if len(sys.argv) > 1 else "Dzisiaj.png").resolve()
    )
    with tempfile.TemporaryDirectory() as home:
        env = dict(os.environ, WALLFICE_HOME=home, QT_QPA_PLATFORM="offscreen")
        for step in ("pierwszy", "ponowny", "sprawdzenie"):
            subprocess.run(
                [sys.executable, "-B", __file__, step, screenshot],
                env=env,
                check=True,
                timeout=45,
            )
            print("OK · " + step, flush=True)
