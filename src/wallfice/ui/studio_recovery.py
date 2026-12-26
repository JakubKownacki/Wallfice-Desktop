"""Per-window checkpoints. Only the original window may clear its recovery record."""
from datetime import datetime
import json
from uuid import uuid4

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QInputDialog, QMessageBox
from wallfice.office import hub

PREFIX="studio_recovery_"


def attach(win):
    win.recovery_key=PREFIX+uuid4().hex
    win.saved_checkpoint=None
    win.check_timer=QTimer(win)
    win.check_timer.timeout.connect(lambda: checkpoint(win))
    win.check_timer.start(4000)


def checkpoint(win):
    if not win.dirty or win.s.store.db.in_transaction:
        return
    try:
        raw=win.serialize()
        if win.saved_checkpoint==raw:
            return
        value=json.dumps([datetime.now().strftime("%d.%m.%Y %H:%M:%S"),win.cv,raw.decode()],ensure_ascii=False)
        hub.put(win.s.store,win.project,win.recovery_key,value)
        win.saved_checkpoint=raw
    except Exception as exc:
        win.status.setText("Nie zapisano kopii awaryjnej · "+str(exc))


def clear(win):
    if win.saved_checkpoint is not None:
        with win.s.store.db:
            win.s.store.db.execute("DELETE FROM hub_setting WHERE project=? AND key=?",(win.project,win.recovery_key))
        win.saved_checkpoint=None


def entries(start):
    live={getattr(w,"recovery_key",None) for w in start.windows.values()}
    rows=start.store.db.execute("SELECT key FROM hub_setting WHERE project=? AND key GLOB ? ORDER BY rowid DESC",
                                (start.h.w.project,PREFIX+"*"))
    return [r[0] for r in rows if r[0] not in live]


def restore(start,key):
    from .atelier import Studio
    if key not in entries(start):
        raise ValueError("Szkic jest już otwarty lub należy do innego projektu.")
    stamp,cv,data=json.loads(hub.get(start.store,start.h.w.project,key))
    def create():
        win=Studio(start,cv)
        try:
            win.load_data(data.encode())
        except Exception:
            win.deleteLater()
            raise
        win.recovery_key=key
        win.saved_checkpoint=data.encode()
        win.dirty=True
        win.status.setText("Odzyskano szkic z "+stamp+". Zapisz projekt, aby zachować kopię.")
        return win
    return start.open_window(object(),create)


def choose(start):
    keys=entries(start)
    labels=[]
    for index,key in enumerate(keys,1):
        try:
            stamp,cv,raw=json.loads(hub.get(start.store,start.h.w.project,key))
            title=json.loads(raw)["fields"].get("name","")[:65]
            labels.append(f"{index}. {stamp}   /   {'CV' if cv else 'Prezentacja'}   {title}")
        except (ValueError,TypeError,KeyError,AttributeError):
            labels.append(f"{index}. Nieczytelny szkic")
    if not labels:
        return QMessageBox.information(start,"Szkice","Nie ma zamkniętych szkiców do odzyskania w tym projekcie.")
    selected,ok=QInputDialog.getItem(start,"Wznów pracę","Wybierz zapisany szkic",labels,0,False)
    if ok:
        restore(start,keys[labels.index(selected)])


def offer(start):
    if not entries(start):
        return
    from .dom_widgets import btn
    panel=QFrame()
    bar=QHBoxLayout(panel)
    bar.addWidget(QLabel("Znaleziono niezapisane szkice CV lub prezentacji."),1)
    def resume():
        choose(start)
        panel.setVisible(bool(entries(start)))
    bar.addWidget(btn("Odzyskaj szkic",resume))
    bar.addWidget(btn("Później",panel.hide))
    start.dashboard.layout().insertWidget(0,panel)
