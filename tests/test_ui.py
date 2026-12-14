import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from docx import Document
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from wallfice.__main__ import open_workspace
from wallfice.ui.window import Window


class DesktopTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.store = open_workspace(self.temp.name, include_examples=True)
        self.w = Window(self.store)
        self.w.show()
        QTest.qWait(120)

    def tearDown(self):
        QTest.qWait(25)
        self.w.close()
        self.store.db.close()
        self.temp.cleanup()

    def test_select_and_edit(self):
        w = self.w
        m = w.grid_model
        self.assertIn("Korekta oferty A-17", w.paper.toPlainText())
        b = m.index(2, 1)
        w.grid.setCurrentIndex(b)
        self.assertIn("Strona 2", w.paper.toPlainText())
        self.assertTrue(m.setData(b, "150,00", Qt.EditRole))
        QTest.qWait(30)
        self.assertEqual(m.index(2, 3).data(), "1 800 zł")
        self.assertIn("Korekta ręczna", w.paper.toPlainText())
        w.undo()
        self.assertEqual(m.index(2, 3).data(), "1 320 zł")

    def test_command(self):
        self.w.prompt.setText("Dodaj kolumnę z kosztem na osobę")
        QTest.keyClick(self.w.prompt, Qt.Key_Return)
        self.assertEqual(self.w.grid_model.columnCount(), 5)
        self.assertEqual(self.w.grid_model.index(1, 4).data(), "360 zł")

    def test_import_and_export_buttons(self):
        path = Path(self.temp.name) / "Oferta.txt"
        path.write_text(
            "Xpress | Oferta X-72\nCena: 99 zł netto za rok", encoding="utf-8"
        )
        self.w.import_paths([str(path)])
        # Release the Python interpreter while the importer runs on its worker thread.
        # QTest.qWait can keep reacquiring the GIL on the offscreen Qt backend.
        import time
        deadline=time.monotonic()+3
        while self.w.busy and time.monotonic()<deadline:
            self.app.processEvents()
            time.sleep(0.01)
        self.app.processEvents()
        self.assertFalse(self.w.busy)
        self.assertEqual(len(self.w.rows), 4)
        out = Path(self.temp.name) / "window.docx"
        with patch(
            "wallfice.ui.window.QFileDialog.getSaveFileName",
            return_value=(str(out), ""),
        ):
            self.w.export.click()
        self.assertEqual(len(Document(out).tables[0].rows), 5)

    def test_calendar_displays_citation(self):
        from PySide6.QtCore import QTimer
        from PySide6.QtWidgets import QDialog, QLabel, QListWidget

        from wallfice.readers.files import read_bytes

        self.store.ingest(
            self.w.project,
            read_bytes("Umowa.txt", "Licencja ważna do: 31.03.2027".encode()),
        )
        found = {}

        def inspect_dialog():
            dialog = self.app.activeModalWidget()
            if isinstance(dialog, QDialog):
                listing = dialog.findChild(QListWidget)
                found["count"] = listing.count()
                found["first"] = listing.item(0).text()
                found["labels"] = [
                    label.text() for label in dialog.findChildren(QLabel)
                ]
                dialog.accept()

        QTimer.singleShot(60, inspect_dialog)
        self.w.calendar_dialog()
        self.assertEqual(found["count"], 2)
        self.assertIn("2027-03-24", found["first"])
        self.assertTrue(any("31.03.2027" in s for s in found["labels"]))
