"""Render only the application's widgets on a disposable offline demo profile."""
import os
from pathlib import Path
import sys
import tempfile


def main(folder):
    folder.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as work:
        os.environ['WALLFICE_HOME'] = work
        from PySide6.QtCore import Qt
        from PySide6.QtGui import QFont
        from PySide6.QtTest import QTest
        from PySide6.QtWidgets import QApplication
        from wallfice.__main__ import open_workspace, Window
        from wallfice.office import guard
        from wallfice.ui import dom, timeline, caption_studio

        def picture(widget, name, size):
            widget.setAttribute(Qt.WA_DontShowOnScreen)
            widget.resize(*size)
            widget.show()
            QTest.qWait(250)
            if not widget.grab().save(str(folder / (name + '.png'))):
                raise OSError('Failed to save ' + name)

        app = QApplication([])
        app.setStyle('Fusion')
        app.setFont(QFont('Segoe UI', 10))
        store = open_workspace(Path(work) / 'profile')
        guard.network(store.home, True)
        window = Window(store, dashboard=True, tabbed=True, project=store.new_project('Moje dokumenty'))
        window.office.timer.stop()
        home = dom.install(window, True)
        picture(window, 'home', (1440, 900))
        video = timeline.Movie(home.start, [])
        video.setAttribute(Qt.WA_DontShowOnScreen)
        video.show()
        video.demonstration()
        items = video.items()
        if len(items) != 2 or not all(item.get('cues') for item in items):
            raise RuntimeError('No bilingual demo available')
        picture(video, 'video', (1350, 820))
        sheet = caption_studio.CaptionStudio(video, items[0])
        picture(sheet, 'captions', (1120, 560))
        sheet.hide()
        video.stop()
        video.hide()
        window.hide()
        store.db.close()


if __name__ == '__main__':
    main(Path(sys.argv[1]))
