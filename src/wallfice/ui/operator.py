import json
from PySide6.QtCore import Qt,QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QComboBox,QListWidget,QListWidgetItem,
    QPlainTextEdit,QLineEdit,QMessageBox,QApplication,QTabWidget)
from wallfice.office import hub,operator as op,desk_commands as desk
from .results import label,btn
from . import comparison


def rules(office,initial=""):
    w=office.w
    store,p=w.store,w.project
    dlg=QDialog(w)
    dlg.setWindowTitle("Centrum automatyzacji")
    dlg.resize(875,575)
    box=QVBoxLayout(dlg)
    field=QComboBox()
    field.setEditable(True)
    field.addItems(["Każdą nową fakturę zapisuj w folderze miesiąca","Dla każdego klienta utwórz folder",
        "Jeśli zmieni się cena, powiadom mnie","Przy braku odpowiedzi przez 5 dni przygotuj ponaglenie",
        "Powiadom mnie o wzroście kosztów o 15%","W poniedziałek rano zrób raport tygodniowy",
        "Przypomnij 7 dni przed końcem ważności"])
    if initial:field.setEditText(initial)
    box.addWidget(field)
    desc=label("","sub")
    box.addWidget(desc)
    def explain():
        parsed=op.parse_rule(field.currentText())
        if parsed and parsed[0]=="weekly":
            try:
                kind,_,clock,days=op.weekly(field.currentText())
                desc.setText(op.automation.TITLES[kind]+" · czas komputera · "+", ".join(d.strftime("%d.%m.%Y %H:%M") for d in days))
            except ValueError as exc:desc.setText(str(exc))
            return
        desc.setText(("Reguła · "+op.RULES[parsed[0]]+(f" · {parsed[1]}" if parsed[1] else "")) if parsed else "Wybierz przykład i doprecyzuj regułę.")
    field.currentTextChanged.connect(explain)
    explain()
    box.addWidget(label("Reguły działają przy otwartym programie i obejmują też odczytane już źródła. Kopie dotyczą osobnych plików faktur. Ponaglenia pozostają szkicami."))
    top=QHBoxLayout()
    box.addLayout(top)
    tabs=QTabWidget()
    box.addWidget(tabs)
    active,events,log=QListWidget(),QListWidget(),QListWidget()
    for title,page in [("Reguły",active),("Wyniki",events),("Dziennik",log)]:tabs.addTab(page,title)
    output=QPlainTextEdit()
    output.setReadOnly(True)
    output.setMaximumHeight(128)
    box.addWidget(output)
    def refresh():
        for listing,sql in [(active,"SELECT * FROM hub_rule WHERE project=? ORDER BY id DESC"),
            (events,"SELECT * FROM hub_event WHERE project=? ORDER BY id DESC LIMIT 500"),
            (log,"SELECT * FROM hub_log WHERE project=? ORDER BY id DESC LIMIT 500")]:
            listing.clear()
            for row in store.db.execute(sql,(p,)):
                if listing==active:title=("Włączona" if row["enabled"] else "Wyłączona")+"  ·  "+row["text"]
                elif listing==events:title=("Cofnięto · " if row["seen"]==2 else "")+row["stamp"]+"  ·  "+row["title"]
                else:title=row["stamp"]+"  ·  "+row["kind"]+"  ·  "+row["description"]
                item=QListWidgetItem(title)
                item.setData(Qt.UserRole,dict(row))
                listing.addItem(item)
        if events.count():events.setCurrentRow(0)
    def selected():
        return events.currentItem().data(Qt.UserRole) if events.currentItem() else {}
    def execute(action):
        try:
            if action=="create":
                if not op.parse_rule(field.currentText()):raise ValueError("Nie rozpoznano reguły.")
                if QMessageBox.question(dlg,"Uruchomić regułę?",desc.text()+"\nFolder wyników · "+str(op.outputs(store,p)),QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:return
                op.add(store,p,field.currentText())
                tabs.setCurrentIndex(0)
                office.schedule(0)
            elif action=="toggle" and active.currentItem():
                op.toggle(store,p,active.currentItem().data(Qt.UserRole)["id"])
                tabs.setCurrentIndex(0)
            elif action=="review" and selected():
                with store.db:store.db.execute("UPDATE hub_event SET seen=1 WHERE project=? AND id=? AND seen=0",(p,selected()["id"]))
            elif action=="undo" and selected():
                if QMessageBox.question(dlg,"Cofnąć wynik?",selected()["title"]+"\nNiezmieniona kopia lub pusty folder utworzony przez regułę zostanie usunięty.",QMessageBox.Yes|QMessageBox.No,QMessageBox.No)==QMessageBox.Yes:
                    op.undo(store,p,selected()["id"])
            elif action=="open":
                path=op.outputs(store,p)
                if path.exists():QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))
                else:raise ValueError("Nie utworzono jeszcze folderów wynikowych.")
            refresh()
            office.refresh()
        except Exception as exc:QMessageBox.warning(dlg,"Reguły",str(exc))
    top.addWidget(btn("Dodaj regułę",lambda:execute("create")))
    top.addWidget(btn("Włącz / wyłącz zaznaczoną",lambda:execute("toggle")))
    top.addWidget(btn("Raporty i harmonogramy",office.open_automation))
    top.addWidget(btn("Odśwież",refresh))
    tools=QHBoxLayout()
    box.addLayout(tools)
    for name,key in [("Oznacz przeczytany","review"),("Cofnij wynik","undo"),("Folder wyników","open")]:
        b=btn(name,lambda key=key:execute(key))
        if key!="open":tabs.currentChanged.connect(lambda i,b=b:b.setEnabled(i==1));b.setEnabled(False)
        tools.addWidget(b)
    tools.addWidget(btn("Kopiuj",lambda:QApplication.clipboard().setText(output.toPlainText())))
    events.currentItemChanged.connect(lambda *_:output.setPlainText(selected().get("content","")))
    refresh()
    if events.count() and not initial:tabs.setCurrentIndex(1)
    dlg.exec()


def planner(office,prompt=""):
    from . import relationships,daily,quote,studio
    from .simple_home import CommandProgress
    w=office.w
    store,p=w.store,w.project
    dlg=QDialog(w)
    dlg.setWindowTitle("Asystent · plan pracy")
    dlg.resize(810,620)
    box=QVBoxLayout(dlg)
    prompt_key="last_task"
    field=QPlainTextEdit(prompt or hub.get(store,p,prompt_key))
    field.setPlaceholderText("Porównaj oferty, napisz raport i przygotuj ofertę na 100 palet dla firmy Delta…")
    field.setMaximumHeight(95)
    box.addWidget(field)
    tools=QHBoxLayout()
    box.addLayout(tools)
    listing=QListWidget()
    listing.setDragDropMode(QListWidget.InternalMove)
    box.addWidget(listing)
    note=QPlainTextEdit()
    note.setReadOnly(True)
    note.setMaximumHeight(135)
    box.addWidget(note)
    def add(key):
        item=QListWidgetItem(op.ACTIONS[key])
        item.setData(Qt.UserRole,key)
        item.setCheckState(Qt.Checked)
        listing.addItem(item)
    def fill(items):
        listing.clear()
        for key in items:add(key)
        note.setPlainText("Zaznacz kroki i przeciągnij je w wybranej kolejności. Pliki trafią do projektu. Kwoty oferty wymagają osobnego zatwierdzenia.")
    def persist():
        data=[[listing.item(i).data(Qt.UserRole),listing.item(i).checkState()==Qt.Checked] for i in range(listing.count())]
        hub.put(store,p,"plan_progress",json.dumps([field.toPlainText().strip(),data]))
    def plan(ai=False):
        text=field.toPlainText()
        if not ai:return fill(op.steps(text))
        if not comparison.model_path(store.home).is_file():
            note.setPlainText("Wskaż model GGUF w ustawieniach AI lub użyj planu z reguł.")
            return
        def apply_plan(items):
            if w.project==p and field.toPlainText().strip()==text:
                fill(items)
            else:
                note.setPlainText("Zmieniono polecenie lub projekt. Poprzedni plan odrzucono.")
        def job(cancel,progress):
            with comparison.server(store.home,cancel,progress) as engine:return list(dict.fromkeys(op.steps(text,engine)+op.steps(text)))
        comparison.run_job(w,dlg,"Plan lokalnego AI",job,apply_plan)
    tools.addWidget(btn("Rozpisz kroki",plan))
    tools.addWidget(btn("Zaplanuj z AI",lambda:plan(True)))
    choice=QComboBox()
    for k,title in op.ACTIONS.items():choice.addItem(title,k)
    tools.addWidget(choice,1)
    tools.addWidget(btn("Dodaj",lambda:add(choice.currentData())))
    def run():
        text=field.toPlainText().strip()
        if not text or p!=w.project:return
        if any(listing.item(i).checkState()==Qt.Checked and listing.item(i).data(Qt.UserRole) not in op.steps(text)
                for i in range(listing.count())) and op.model_guard(text):
            note.setPlainText("Przy ograniczeniach wykonaj tylko kroki wynikające z polecenia.")
            return
        if not op.steps(text):
            note.setPlainText("Działanie wstrzymane. Doprecyzuj polecenie.")
            return
        hub.put(store,p,prompt_key,text)
        persist()
        note.clear()
        for i in range(listing.count()):
            it=listing.item(i)
            if it.checkState()!=Qt.Checked:continue
            key=it.data(Qt.UserRole)
            try:
                result=""
                if op.constraints(text)[1] and key not in ("report","presentation"):
                    raise ValueError("Przy ograniczeniu cen użyj tylko raportu lub prezentacji.")
                if key in ("compare","report","estimate","bundle","presentation"):
                    if key=="bundle" and "bundle" in op.steps(text) and not getattr(desk.plan(text),"quantity",0):
                        if not office.simple.offer_wizard():
                            note.appendPlainText("Wstrzymano przygotowanie pakietu. Brak zatwierdzonej wyceny.")
                            return
                        request=None
                    else:
                        request=op.request(text,key)
                    if key=="bundle":
                        if request is not None and not quote.prepare_quote(office,text,request):
                            note.appendPlainText("Wstrzymano przygotowanie pakietu.")
                            return
                    else:
                        progress=CommandProgress(office.simple)
                        progress.work(lambda local,stop:desk.create(local,p,request,stop),progress.complete)
                        progress.exec()
                        if not progress.output:return
                        kind,ident=progress.output
                        result=f" · {kind.upper()} nr {ident} · Pliki i wersje"
                        progress.deleteLater()
                elif key=="event":
                    from .events import propose
                    if not propose(w,text):return
                elif key=="calendar":w.calendar_dialog()
                elif key=="client":relationships.clients(office)
                elif key=="review":relationships.reprice(office)
                elif key=="finance":daily.yearly(office)
                elif key=="summary":
                    from wallfice.office import assistant
                    from contextlib import nullcontext
                    from wallfice.storage.workspace import Workspace
                    has_model=comparison.model_path(store.home).is_file()
                    def job(cancel,progress):
                        local=Workspace(store.home)
                        try:return assistant.run(local,p,text,(lambda:comparison.server(store.home,cancel,progress)) if has_model else None,cancel,progress)
                        finally:local.db.close()
                    def show(result):
                        if w.project==p:
                            if listing.row(it)>=0:
                                it.setCheckState(Qt.Unchecked)
                                persist()
                            office.result(result)
                    comparison.run_job(w,dlg,"Analiza projektu",job,show)
                    note.appendPlainText("Trwa wyszukiwanie. Po analizie możesz wznowić pozostałe kroki.")
                    return
                with store.db:hub.log(store.db,p,"Asystent",it.text()+result)
                it.setCheckState(Qt.Unchecked)
                persist()
                note.appendPlainText(it.text()+result)
            except Exception as exc:
                note.appendPlainText("Wstrzymano · "+str(exc))
                return
        office.refresh()
    box.addWidget(btn("Wykonaj zaznaczone kroki",run))
    plan()
    saved=hub.get(store,p,"plan_progress")
    if saved and not prompt:
        text,data=json.loads(saved)
        if text==field.toPlainText().strip() and any(x[1] for x in data):
            listing.clear()
            for key,checked in data:
                if key in op.ACTIONS:
                    add(key)
                    if not checked:listing.item(listing.count()-1).setCheckState(Qt.Unchecked)
            note.setPlainText("Wznowiono plan. Zaznaczone kroki czekają na wykonanie.")
    field.textChanged.connect(lambda:plan())
    dlg.exec()

