"""Simulate typing a command, accepting a correction and exporting a clip."""
from pathlib import Path
import tempfile,os
from unittest.mock import patch
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication,QFileDialog,QMessageBox
from PySide6.QtTest import QTest
from wallfice.__main__ import open_workspace,Window
from wallfice.ui import dom,timeline,caption_studio
from wallfice.office import guard,speech
import av

def main():
    with tempfile.TemporaryDirectory() as tmp:
        os.environ["WALLFICE_HOME"]=tmp
        app=QApplication([])
        app.setStyle("Fusion")
        store=open_workspace(Path(tmp)/"profile")
        guard.network(store.home,True)
        w=Window(store,dashboard=True,project=store.new_project("Dom"),tabbed=True)
        h=dom.install(w,True)
        w.show()
        h.start.assign([speech.ROOT.parent/"examples"/"Napisy"/"english.mp4"])
        h.start.input.setText("Daj mi polskie i angielskie napisy do tego filmu")
        seen=[]
        target=Path(tmp)/"Próba 1.mp4"
        def step():
            d=QApplication.activeModalWidget()
            if isinstance(d,QMessageBox):
                seen.append(d.text())
                d.reject()
            elif isinstance(d,caption_studio.CaptionStudio):
                seen.append("Tabela")
                d.table.item(0,2).setText("Cześć wszystkim!")
                d.apply()
            elif isinstance(d,timeline.Movie) and seen:
                x=d.items()[0]
                seen.append("Korekta" if "Cześć wszystkim!" in x["sub"] else "Błąd korekty")
                with patch.object(QFileDialog,"getSaveFileName",return_value=(str(target),"")):
                    d.finish()
                seen.append("MP4")
                d.accept()
                return
            QTimer.singleShot(100,step)
        QTimer.singleShot(150,step)
        h.start.go()
        assert seen==["Tabela","Korekta","MP4"],seen
        with av.open(str(target)) as media:
            assert media.streams.video and media.streams.audio
            assert next(media.decode(video=0)).width==960
        print("OK • pulpit → polecenie → rozpoznanie EN → poprawa PL → film z obrazem i dźwiękiem")
        w.hide()
        store.db.close()
if __name__=="__main__":main()
