"""Per-project desk state. Only saved drafts, never external paths or mail actions."""
import json
from PySide6.QtGui import QTextCursor
from datetime import date
from .workpanes import hosts
from PySide6.QtCore import QTimer,QItemSelection,QItemSelectionModel
from PySide6.QtWidgets import QDialog,QVBoxLayout,QHBoxLayout,QListWidget,QCheckBox,QMessageBox
from wallfice.office import hub
from .results import label,btn

KEY="workbench_rc3"
def capture(w):
    entries=[]
    for host in hosts(w):
        for idx in range(host.fixed,host.count()):
            e=host.widget(idx)
            if e.project!=w.project or not e.draft.id:continue
            kind=getattr(e,"kind","xlsx")
            item=dict(kind=kind,id=e.draft.id,title=e.draft.title,active=host is w.views.space.active and idx==host.currentIndex())
            if kind=="xlsx":
                view,item["sheet"],item["cell"]=e.current()
                if view and view.selectionModel():
                    item['ranges']=[[r.top(),r.left(),r.bottom(),r.right()] for r in view.selectionModel().selection()][:64]
            elif kind=="docx":
                cursor=e.edit.textCursor()
                item["cursor"]=cursor.position()
                item["anchor"]=cursor.anchor()
            elif kind=="pdf":item["page"]=e.current_index
            elif kind=="pptx":item["page"]=e.index
            entries.append(item)
    return entries

def save(w,final=False):
    if not w.tabbed or getattr(w,"resuming",False) or w.store.db.in_transaction:return
    items=capture(w)
    if not items and not final:return
    payload=json.dumps(items,ensure_ascii=False)
    if hub.get(w.store,w.project,KEY)!=payload:
        hub.put(w.store,w.project,KEY,payload)

def previous(w):
    try:
        entries=json.loads(hub.get(w.store,w.project,KEY,"[]"))
        return [r for r in entries if isinstance(r,dict) and r.get("kind") in ("docx","pdf","pptx","xlsx") and isinstance(r.get("id"),int)]
    except (ValueError,TypeError):return []

def restore(w):
    if getattr(w,"resuming",False):return
    w.resuming=True
    count,failed=0,0
    selected=None
    try:
        opened={}
        for host in hosts(w):
            for idx in range(host.fixed,host.count()):
                node=host.widget(idx)
                if node.project==w.project:opened[(getattr(node,'kind','xlsx'),node.draft.id)]=(node,host)
        for item in previous(w):
            kind,i=item["kind"],item["id"]
            table="sheet_drafts" if kind=="xlsx" else "editor_files"
            rec=w.store.db.execute(f"SELECT title FROM {table} WHERE id=? AND project=?",(i,w.project)).fetchone()
            if rec is None or rec[0]!=item.get("title"):
                failed+=1
                continue
            try:
                if (kind,i) in opened:
                    e,host=opened[kind,i]
                else:
                    w.office.simple.open_saved(kind,i)
                    host=w.views
                    e=host.currentWidget()
                if not hasattr(e,"draft") or e.draft.id!=i or getattr(e,"kind","xlsx")!=kind:
                    failed+=1
                    continue
                count+=1
                if kind=="xlsx" and item["sheet"] in e.book.sheets:
                    e.focus_cell(item["sheet"],item["cell"])
                    view=e.current()[0];selection=QItemSelection()
                    for r,c,y,x in item.get('ranges',[])[:64]:
                        if not (0<=r<=y<1048576 and 0<=c<=x<16384):continue
                        view.model().ensure(y+1,x+1)
                        selection.select(view.model().index(r,c),view.model().index(y,x))
                    if not selection.isEmpty():view.selectionModel().select(selection,QItemSelectionModel.ClearAndSelect)
                if kind=="docx":
                    c=e.edit.textCursor()
                    last=e.edit.document().characterCount()-1
                    c.setPosition(max(0,min(item.get("anchor",item["cursor"]),last)))
                    c.setPosition(max(0,min(item["cursor"],last)),QTextCursor.KeepAnchor)
                    e.edit.setTextCursor(c)
                    e.edit.ensureCursorVisible()
                if kind=="pdf":e.refresh(item["page"])
                if kind=="pptx":e.pages.setCurrentRow(max(0,min(item["page"],e.pages.count()-1)))
                if item.get("active"):selected=(host,e)
            except (ValueError,AttributeError,TypeError,KeyError,IndexError,OSError):failed+=1
        if selected is not None:selected[0].setCurrentWidget(selected[1])
        if count or failed:w.notify(f"Przywrócono karty · {count}   /   Pominięto · {failed}")
    finally:w.resuming=False

def checkpoint(w):
    if getattr(w, "resuming", False) or w.store.db.in_transaction:
        return
    if getattr(w,"dom",None):
        from .text_drafts import save as save_text
        save_text(w.dom)
    # Bound the debounce delay even when typing continuously. Never write to the original.
    for host in hosts(w):
        for i in range(host.fixed, host.count()):
            e = host.widget(i)
            if e.project != w.project:
                continue
            try:
                if getattr(e, "kind", "") == "docx" and e.dirty:
                    e.commit()
                elif getattr(e,"typing",None):e.typing.checkpoint()
                elif hasattr(e, "pending_bar") and e.timer.isActive() and not e.pending_bar:
                    e.flush()
            except Exception as exc:
                w.notify("Nie zapisano szkicu · " + str(exc))
    save(w)


def start(w,restore_previous=True):
    if restore_previous and hub.get(w.store,w.project,"resume_enabled","1")=="1":
        QTimer.singleShot(0,lambda:restore(w))
    w.session_timer=QTimer(w)
    def tick():
        try:checkpoint(w)
        except Exception as exc:w.notify("Nie zapisano układu kart · "+str(exc))
    w.session_timer.timeout.connect(tick)
    w.session_timer.start(4000)

def desk(w):
    dlg=QDialog(w)
    dlg.setWindowTitle("Wróć do pracy")
    dlg.resize(680,500)
    box=QVBoxLayout(dlg)
    entries=previous(w)
    box.addWidget(label("Ostatnia sesja projektu","title"))
    listing=QListWidget()
    for e in entries:
        at=(str(e.get("sheet"))+" · "+str(e.get("cell"))) if e["kind"]=="xlsx" else ("pozycja "+str(e["cursor"]) if "cursor" in e else "strona "+str(1+e.get("page",0)))
        listing.addItem(e["kind"].upper()+"   "+e["title"]+"   ·   "+at)
    if not entries:listing.addItem("Po zamknięciu programu pojawią się tu zapisane karty tego projektu.")
    box.addWidget(listing)
    opt=QCheckBox("Otwieraj poprzednie karty po uruchomieniu programu")
    opt.setChecked(hub.get(w.store,w.project,"resume_enabled","1")=="1")
    opt.toggled.connect(lambda yes:hub.put(w.store,w.project,"resume_enabled",int(yes)))
    box.addWidget(opt)
    dates=[r for r in w.store.reminders(w.project) if r["day"]>=date.today().isoformat()]
    summary=label("Najbliższy termin · "+(dates[0]["day"]+" · "+dates[0]["title"] if dates else "brak")+
                  "\nOferty do przeliczenia · "+str(len(hub.pending(w.store,w.project))))
    from PySide6.QtCore import Qt
    summary.setTextFormat(Qt.PlainText)
    summary.setWordWrap(True)
    box.addWidget(summary)
    box.addWidget(label("Zapisane odpowiedzi · otwarcie nie wysyła wiadomości","kicker"))
    drafts=QListWidget()
    ids=[]
    for row in w.store.db.execute("""SELECT slot,draft FROM local_drafts WHERE project=? AND slot LIKE 'mail-reply/%' ORDER BY rowid DESC""",(w.project,)):
        sid=int(row[0].split("/")[1])
        from wallfice.office import guard
        if not guard.allows(w.store,w.project,sid,"document"):continue
        draft=json.loads(row[1])
        ids.append(sid)
        drafts.addItem(draft.get("to","")+"  ·  "+draft.get("subject",""))
    if not ids:drafts.addItem("Brak szkiców w tym projekcie")
    box.addWidget(drafts)
    row=QHBoxLayout()
    box.addLayout(row)
    action=btn("Wznów karty",lambda:(dlg.accept(),QTimer.singleShot(0,lambda:restore(w))))
    action.setEnabled(bool(entries))
    action.setObjectName("primary")
    row.addWidget(action)
    def reply():
        from .inbox import Inbox,Reply
        if drafts.currentRow()<0:return
        sid=ids[drafts.currentRow()]
        reader=Inbox(w.office,sid)
        try:Reply(reader,sid).exec()
        finally:reader.deleteLater()
    drafts.itemDoubleClicked.connect(lambda *_:reply() if ids else None)
    if ids:
        drafts.setCurrentRow(0)
        row.addWidget(btn("Edytuj odpowiedź",reply))
    row.addWidget(btn("Zamknij",dlg.reject))
    dlg.exec()

