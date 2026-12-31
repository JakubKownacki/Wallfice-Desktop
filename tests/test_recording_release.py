"""Drive the recording dialog without capturing the desktop or microphone."""
import shutil
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import av
from PIL import Image
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QCheckBox, QPushButton, QWidget

from wallfice.ui import media_lab as lab


class RecordingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.temp = Path(work.name) / "temp"
        self.temp.mkdir()
        self.host = QWidget()
        self.host.h = SimpleNamespace(temp=self.temp)
        self.addCleanup(self.host.deleteLater)

    def capture(self, save, cancel=False):
        errors = []

        def drive():
            dialog = self.app.activeModalWidget()
            try:
                buttons = {b.text(): b for b in dialog.findChildren(QPushButton)}
                start = buttons["Rozpocznij"]
                self.assertFalse(start.isEnabled())
                consent = next(c for c in dialog.findChildren(QCheckBox) if c.text() == "Mam zgodę na nagranie")
                consent.click()
                start.click()
                self.assertTrue(buttons["Zatrzymaj"].isEnabled())
                buttons["Pauza"].click()
                self.assertEqual(buttons["Pauza"].text(), "Wznów")
                buttons["Pauza"].click()
                QTimer.singleShot(180, buttons["Anuluj" if cancel else "Zatrzymaj"].click)
            except Exception as exc:
                errors.append(exc)
                if dialog:
                    dialog.reject()

        with patch.object(lab, "screen_image", return_value=Image.new("RGB", (320, 200), "#157663")), \
             patch.object(lab, "save", side_effect=save), patch.object(lab, "notice") as notices, \
             patch("wallfice.ui.dom_widgets.notice") as warnings:
            QTimer.singleShot(60, drive)
            result = lab.record(self.host, 2)
            if errors:
                raise errors[0]
            notices.assert_not_called()
            warnings.assert_not_called()
            return result

    def test_abort(self):
        self.assertIsNone(self.capture(lambda *_: self.fail("save called"), cancel=True))
        self.assertEqual(list(self.temp.iterdir()), [])

    def test_cancel_save(self):
        self.assertIsNone(self.capture(lambda *_: None))
        self.assertEqual(list(self.temp.iterdir()), [])

    def test_saved_movie_decodes(self):
        target = self.temp.parent / "export.mp4"
        self.assertEqual(self.capture(lambda *args: shutil.copyfile(args[-1], target)), target)
        self.assertEqual(list(self.temp.iterdir()), [])
        with av.open(str(target)) as movie:
            self.assertGreaterEqual(sum(1 for _ in movie.decode(video=0)), 2)

    def test_save_failure_is_recoverable(self):
        with self.assertRaisesRegex(ValueError, "Ekran.*mp4"):
            self.capture(OSError("disk full"))
        files = list(self.temp.iterdir())
        self.assertEqual(len(files), 1)
        with av.open(str(files[0])) as movie:
            self.assertIsNotNone(next(movie.decode(video=0), None))


if __name__ == "__main__":
    unittest.main()
