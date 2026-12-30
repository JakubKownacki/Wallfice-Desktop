"""Ctrl+K study workflow, including real local document reads and AI budget."""

from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from docx import Document
from PySide6.QtCore import Qt, QTimer, QMimeData, QUrl, QPointF
from PySide6.QtGui import QDropEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFileDialog
from wallfice.__main__ import open_workspace, Window
from wallfice.ui import dom, easy_start, edu_quick as quick
from wallfice.office import guard, education as ed


class Questions(unittest.TestCase):
    def test_requests(self):
        for command in [
            "FisZki",
            "zrób mi fiszki",
            "AI: Stwórz 5 fiszek z PDF",
            "prosze przygotuj mi fiszki",
            "Ułóż fiszki z notatek",
        ]:
            self.assertTrue(quick.flash_request(command), command)
        for command in [
            "Nie rób fiszek",
            "Zrób mi CV",
            "przygotuj prezentację o fiszkach",
            "AI: Tekst i notatki | fiszki",
        ]:
            self.assertFalse(quick.flash_request(command), command)

    def test_sampling(self):
        d = quick.prepare("Zrób mi 3 fiszki z biologii", ed.DEMO, "Woda.txt", "Woda")
        self.assertEqual(d.subject, "Biologia")
        self.assertEqual([x.number for x in d.cards], [1, 5, 8])
        with self.assertRaises(ValueError):
            quick.prepare("0 fiszek", ed.DEMO, "", "")

    def test_short_model_pass(self):
        calls = []

        def ask(prompt, data, schema, budget):
            rows = data["materiał"]
            calls.append(len(rows))
            return {
                "questions": ["Ile stopni ma wrząca woda?", "Czy to jest 0°C?"] + ["Brak"] * (len(rows) - 2)
            }

        cards = ed.make_cards(ed.DEMO)
        out, n = ed.improve_questions(SimpleNamespace(ask=ask), cards, "")
        self.assertEqual(calls, [6])
        self.assertEqual(n, 1)
        self.assertEqual([(c.source, c.a) for c in out], [(c.source, c.a) for c in cards])
        self.assertEqual(out[0].q, "Ile stopni ma wrząca woda?")

    def test_timeout_does_not_cancel_material(self):
        from contextlib import contextmanager

        @contextmanager
        def server(home, limit, progress):
            self.assertTrue(limit.is_set())
            yield None

        cancel = Event()
        with patch("wallfice.ui.comparison.server", server):
            result = quick.bounded_ai(
                None, cancel, None, lambda *a: [], lambda why: ed.make_cards(ed.DEMO), seconds=0
            )
            self.assertEqual(len(result), 8)
            self.assertFalse(cancel.is_set())
            cancel.set()
            with self.assertRaises(RuntimeError):
                quick.bounded_ai(None, cancel, None, lambda *a: [], lambda why: [], seconds=0)


class QuickGuide(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        store = open_workspace(root / "profil")
        guard.network(store.home, True)
        self.w = Window(store, dashboard=True, tabbed=True, project=store.new_project("Nauka"))
        self.w.office.timer.stop()
        self.start = dom.install(self.w, True).start
        self.addCleanup(self.w.close)
        self.w.show()
        self.w.activateWindow()
        QTest.qWait(120)
        self.file = root / "Stolice.docx"
        word = Document()
        for row in ["Francja: Paryż", "Polska: Warszawa", "Włochy: Rzym"]:
            word.add_paragraph(row)
        word.save(self.file)

    def wait(self):
        for i in range(300):
            QTest.qWait(30)
            if not getattr(self.w, "ai_worker", None):
                break
        self.assertFalse(getattr(self.w, "ai_worker", None))
        window = self.start.windows["edu-" + str(self.w.project)]
        self.addCleanup(window.close)
        return window

    def test_ctrl_k_docx(self):
        flags = []

        def act():
            dlg = self.app.activeModalWidget()
            if isinstance(dlg, easy_start.Guide):
                dlg.search.setText("zrób mi fiszki")
                flags.extend([dlg.flash, not dlg.list.isVisible(), dlg.add_study.isVisible()])
                with patch.object(QFileDialog, "getOpenFileNames", return_value=([str(self.file)], "")):
                    dlg.add_study.click()
                    QTest.keyClick(dlg.search, Qt.Key_Return)
            if dlg and dlg.isVisible():
                dlg.reject()

        QTimer.singleShot(100, act)
        QTest.keyClick(self.w, Qt.Key_K, Qt.ControlModifier)
        self.assertEqual(flags, [True, True, True])
        edu = self.wait()
        self.assertEqual(edu.state["mode"], "Fiszki")
        self.assertEqual([x.main for x in edu.lib.load(edu.deck.uid).cards], ["Paryż", "Warszawa", "Rzym"])
        self.assertEqual(edu.deck.source, "Stolice.docx")

    def test_drop_clear_and_cancel(self):
        dlg = easy_start.Guide(self.start)
        self.addCleanup(dlg.close)
        dlg.show()
        mime = QMimeData()
        mime.setUrls([QUrl.fromLocalFile(str(self.file))])
        event = QDropEvent(QPointF(45, 25), Qt.CopyAction, mime, Qt.LeftButton, Qt.NoModifier)
        dlg.dropEvent(event)
        self.assertEqual(dlg.study_paths, [self.file])
        dlg.clear_study.click()
        self.assertFalse(dlg.study_paths)
        with patch.object(QFileDialog, "getOpenFileNames", return_value=([], "")):
            dlg.choose()
        self.assertTrue(dlg.isVisible())
        dlg.search.setText("CV")
        self.assertFalse(dlg.flash)
        self.assertTrue(dlg.list.isVisible())

    def test_dashboard_and_quick_draft(self):
        e = self.start.run("quiz")
        e.new("Polska: Warszawa")
        self.start.assign([self.file])
        self.start.input.setText("Zrób mi 2 fiszki z pliku")
        self.start.go()
        self.assertIs(e, self.wait())
        self.assertEqual(e.lib.draft()["material"], "Polska: Warszawa")
        self.assertEqual([x.main for x in e.deck.cards], ["Paryż", "Rzym"])
        e.overview()
        QTest.qWait(50)
        self.assertEqual(e.scroll.horizontalScrollBar().maximum(), 0)
