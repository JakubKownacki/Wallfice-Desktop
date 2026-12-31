"""Drive the real Settings UI in a disposable profile. Optional argument saves screenshots."""
from pathlib import Path
import tempfile, os, sys, traceback

def exercise():
    with tempfile.TemporaryDirectory() as tmp:
        base=Path(tmp)
        os.environ.update(LOCALAPPDATA=tmp, WALLFICE_HOME="", QT_QPA_PLATFORM="offscreen")
        from wallfice.__main__ import main, open_workspace, Window
        from wallfice.ui.design.dashboard import show_settings
        from PySide6.QtWidgets import QApplication, QMessageBox, QPushButton
        from PySide6.QtCore import QTimer
        from wallfice.ui import alarm_task
        from types import SimpleNamespace
        alarm_task.scheduled=lambda args:SimpleNamespace(returncode=1)
        root=base/"Wallfice"
        db=open_workspace(root)
        db.new_project("Kontrola")
        db.db.close()
        outer=base/"Arkusz.xlsx"
        outer.write_bytes(b"keep")
        out=Path(sys.argv[1]) if len(sys.argv)>1 else None
        if out:out.mkdir(exist_ok=True,parents=True)
        sys.argv=sys.argv[:1]
        actual=QApplication.exec
        seen=[]
        def safe(fn):
            def run():
                try:fn()
                except BaseException:
                    traceback.print_exc()
                    os._exit(5)
            return run
        def start(app):
            QTimer.singleShot(800,safe(settings))
            QTimer.singleShot(18000,lambda:os._exit(6))
            return actual()
        def settings():
            w=next(w for w in QApplication.topLevelWidgets() if isinstance(w,Window))
            w.resize(1366,768)
            s=w.dom.start
            show_settings(s,"Prywatność")
            def click():
                if out:w.grab().save(str(out/"prywatnosc.png"))
                s.settings_query.setText("usuń dane")
                button=next(b for b in s.prefs.findChildren(QPushButton) if b.text()=="Usuń dane")
                assert button.isVisible()
                for remove in (False,True):
                    def press():
                        box=QApplication.activeModalWidget()
                        assert isinstance(box,QMessageBox) and str(root) in box.informativeText()
                        assert box.defaultButton().text()=="Anuluj"
                        if out:box.grab().save(str(out/"potwierdzenie.png"))
                        chosen="Usuń dane" if remove else "Anuluj"
                        seen.append(chosen)
                        next(b for b in box.buttons() if b.text()==chosen).click()
                    QTimer.singleShot(150,safe(press))
                    button.click()
                    if not remove:
                        assert (root/"workspace.sqlite").is_file() and w.isVisible()
            QTimer.singleShot(350,safe(click))
        QApplication.exec=start
        try:assert main()==0
        finally:QApplication.exec=actual
        assert seen==["Anuluj","Usuń dane"]
        assert not root.exists(), list(root.iterdir())
        assert outer.read_bytes()==b"keep"
        fresh=open_workspace(root)
        assert not any(row["name"]=="Kontrola" for row in fresh.projects())
        fresh.db.close()
        print("Settings: cancel, confirm, exit, removal and clean reopen OK")

if __name__=="__main__":exercise()
