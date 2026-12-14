"""An explicitly enabled desktop session. No service or startup registration."""
from PySide6.QtWidgets import QSystemTrayIcon,QMenu,QMessageBox
from PySide6.QtCore import QTimer
from wallfice.office import hub

def minimize(w):
    if (getattr(w,"quitting",False) or not w.tabbed or w.office.closing or
        hub.get(w.store,w.project,"tray")!="1" or not QSystemTrayIcon.isSystemTrayAvailable()):
        return False
    if not hasattr(w,"tray"):
        tray=w.tray=QSystemTrayIcon(w.windowIcon(),w)
        menu=QMenu(w)
        def show():
            w.showNormal()
            w.raise_()
            w.activateWindow()
        def pause(checked):
            w.office.suspended=checked
            if checked:
                w.office.timer.stop()
                if w.office.job:w.office.job.stop.set()
                if w.office.index_job:w.office.index_job.cancel.set()
            else:w.office.schedule(0)
            tray.setToolTip("Wallfice · "+("wstrzymano" if checked else "działa w tle"))
        def quit_app():
            show()
            w.quitting=True
            if not w.close() and not w.office.closing:w.quitting=False
        menu.addAction("Otwórz Wallfice",show)
        action=menu.addAction("Wstrzymaj odczyt i reguły")
        action.setCheckable(True)
        action.toggled.connect(pause)
        menu.addAction("Zakończ Wallfice",quit_app)
        tray.setContextMenu(menu)
        tray.activated.connect(lambda event:show() if event==QSystemTrayIcon.Trigger else None)
        tray.setToolTip("Wallfice · działa w tle")
    w.tray.show()
    w.hide()
    return True

