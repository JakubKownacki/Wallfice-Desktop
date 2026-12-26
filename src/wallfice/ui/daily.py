"""Primary decision queue and project tools. Each row points to live project data."""
from datetime import date, datetime, timedelta, timezone
from hashlib import sha256
from pathlib import Path
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (QAbstractItemView,QComboBox,QDialog,QFileDialog,QFormLayout,
    QFrame,QHBoxLayout,QInputDialog,QLineEdit,QListWidget,QMessageBox,QPlainTextEdit,
    QSystemTrayIcon,QTabWidget,QTreeWidget,QTreeWidgetItem,QVBoxLayout,QWidget)
from wallfice.editors.files import write_file,read_file
from wallfice.office import catalog, maildesk, prices, versions
from .results import label,btn
from .word_icons import glyph

class Today(QFrame):
    def __init__(self,home):
        super().__init__(home)
        self.home=home
        self.office=home.office
        self.setObjectName("daily")
        box=QVBoxLayout(self)
        box.setContentsMargins(17,12,17,14)
        top=QHBoxLayout()
        box.addLayout(top)
        top.addWidget(label("Dzisiaj w biurze","paneTitle"),1)
        for text,icon,action in [
            ("Pliki i wersje","History",lambda:library(self.home)),
            ("Koszty roczne","FileStack",lambda:yearly(self.office)),
            ("Pamięć firmy","FileSearch",self.office.open_memory),
            ("Prywatność","Settings2",lambda:privacy(self.office))]:
            button=btn(text,action)
            button.setIcon(glyph(icon,"#126b64"))
            top.addWidget(button)
        self.items=QComboBox()
        self.items.setMinimumWidth(200)
        self.items.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.items.currentIndexChanged.connect(self.select)
        self.action=btn("Sprawdź",self.open_item)
        self.action.setObjectName("dailyAction")
        row=QHBoxLayout()
        row.addWidget(self.items,1)
        row.addWidget(self.action)
        box.addLayout(row)
        self.summary=label("","sub")
        box.addWidget(self.summary)
        self.queue=[]
        self.tray=None
        self.timer=QTimer(self)
        self.timer.setInterval(60000)
        self.timer.timeout.connect(self.notify)
        self.timer.start()

    def notify(self):
        w=self.office.w
        if not w.project or not QSystemTrayIcon.isSystemTrayAvailable():
            return
        now=date.today().isoformat()
        due=[x for x in w.store.reminders(w.project) if x["day"]==now]
        if not due:
            return
        key=sha256(repr([(r["id"],r["title"],now) for r in due]).encode()).hexdigest()
        if w.store.db.execute("SELECT 1 FROM alert_history WHERE project=? AND fingerprint=?",(w.project,key)).fetchone():
            return
        if self.tray is None:
            self.tray=QSystemTrayIcon(glyph("Calendar","#108774"),self)
            self.tray.activated.connect(lambda reason:w.calendar_dialog() if reason==QSystemTrayIcon.Trigger else None)
            self.tray.show()
        self.tray.showMessage("Wallfice · Dzisiaj",f"Liczba terminów w bieżącym projekcie · {len(due)}. Otwórz kalendarz.")
        with w.store.db:
            w.store.db.execute("INSERT OR IGNORE INTO alert_history VALUES(?,?)",(w.project,key))

    def select(self,index):
        if 0<=index<len(self.queue):
            _,description,title,_=self.queue[index]
            self.summary.setText(description)
            self.action.setText(title)
    def open_item(self):
        index=self.items.currentIndex()
        if 0<=index<len(self.queue):
            self.queue[index][3]()
            self.office.refresh()

    def review(self,ident):
        from .sheet_editor import SheetEditor
        from .quote import review_prices
        from wallfice.sheets.workspace import Draft
        w=self.office.w
        try:
            draft=Draft.open(w.store,w.project,ident)
            editor=SheetEditor(self.office,draft)
            if review_prices(editor,w.store,w.project,editor.book):
                editor.exec()
            editor.deleteLater()
        except Exception as exc:
            QMessageBox.warning(self,"Ceny w kosztorysie",str(exc))

    def refresh(self,count,project_name):
        w=self.office.w
        p=w.project
        previous=self.items.currentText() if getattr(self,"project",None)==p else ""
        self.project=p
        queue=[]
        from .operator import rules
        new_events=w.store.db.execute("SELECT COUNT(*) FROM hub_event WHERE project=? AND seen=0",(p,)).fetchone()[0]
        if new_events:
            queue.append((f"Automatyzacje · {new_events} nowych wyników","Sprawdź szkice, pliki oraz alerty.","Zobacz",lambda:rules(self.office)))
        from wallfice.office.annual import duplicates
        dup=duplicates(w.store,p)
        if dup:
            queue.append(("Powtórzone numery faktur · "+str(len(dup)),", ".join(dup[:6])+" · Porównaj źródła przed rozliczeniem.",
                          "Sprawdź faktury",lambda:yearly(self.office)))
        from wallfice.office import hub
        from .relationships import reprice
        packages=hub.pending(w.store,p)
        changed={r["sheet"] for r in packages}
        if packages:
            queue.append((f"Pakiety ofert do sprawdzenia · {len(packages)}","Zmieniono cennik. Porównaj zakup, cenę sprzedaży i źródła.","Przelicz oferty",lambda:reprice(self.office)))
        for row in prices.stale_drafts(w.store.db,p):
            if row["id"] in changed:continue
            queue.append(("Sprawdź ceny · "+row["title"],"Cennik zmienił się lub jest niedostępny. Porównaj źródła przed sporządzeniem oferty.",
                          "Porównaj ceny",lambda ident=row["id"]:self.review(ident)))
        for event in w.store.reminders(p):
            if date.today().isoformat() <= event["day"] <= (date.today()+timedelta(days=30)).isoformat():
                if event["source"] and event["title"].startswith("Wróć do wiadomości ·"):
                    from .inbox import Inbox
                    queue.append((event["day"]+"  ·  "+event["title"],event["quote"] or "Poczta","Otwórz e-mail",
                                  lambda sid=event["source"]:Inbox(self.office,sid).exec()))
                else:
                    queue.append((event["day"]+"  ·  "+event["title"],event["quote"] or "Termin projektu", "Kalendarz",w.calendar_dialog))
        if count:
            queue.append((f"Poczta · {count} do odpowiedzi","Sprawdź propozycje odpowiedzi i załączniki.","Otwórz pocztę",self.office.open_desk))
        for card in self.office.cards:
            queue.append((card.title,card.reason,card.cta,lambda c=card:self.office.open_card(c)))
        if not queue:
            queue.append((project_name+"  ·  Brak pilnych spraw","Dodaj źródła lub wyszukaj plik. Każdy projekt ma oddzielną pamięć.",
                          "Dodaj folder",self.home.folder))
        self.queue=queue
        self.items.blockSignals(True)
        self.items.clear()
        self.items.addItems([str(task[0])[:160] for task in queue])
        self.items.setCurrentIndex(max(0,self.items.findText(previous)))
        self.items.blockSignals(False)
        self.select(self.items.currentIndex())
        self.home.show_recent(versions.recent(w.store,p))

def library(home):
    w=home.office.w
    store,p=w.store,w.project
    dlg=QDialog(home)
    dlg.setWindowTitle("Pliki i wersje projektu")
    dlg.resize(835,565)
    box=QVBoxLayout(dlg)
    tabs=QTabWidget()
    box.addWidget(tabs)
    query=QLineEdit()
    query.setPlaceholderText("Filtruj według nazwy pliku…")
    box.insertWidget(0,query)
    listing=store.db.execute("""SELECT kind,id,title,revision FROM editor_files WHERE project=?
        UNION ALL SELECT 'xlsx',id,title,revision FROM sheet_drafts WHERE project=? ORDER BY id DESC""",(p,p)).fetchall()
    packages=store.db.execute("""SELECT q.sheet AS id,d.title FROM quote_exports q JOIN editor_files d
        ON q.document=d.id AND d.project=q.project WHERE q.project=? ORDER BY q.sheet DESC""",(p,)).fetchall()
    widgets=[]
    for title,kind in [("Wszystkie",None),("Dokumenty","docx"),("Arkusze","xlsx"),("PDF","pdf"),("Prezentacje","pptx"),("Oferty i e-maile","bundle")]:
        tree=QTreeWidget()
        widgets.append(tree)
        tree.setHeaderLabels(["Nazwa","Rodzaj","Wersja","Nr"])
        tree.setRootIsDecorated(False)
        tree.setColumnWidth(0,415)
        tabs.addTab(tree,title)
        for row in (packages if kind=="bundle" else listing):
            if kind=="bundle":
                item=QTreeWidgetItem([row["title"],"Pakiet","",str(row["id"])])
                item.setData(0,Qt.UserRole,("bundle",row["id"]))
            else:
                if kind and kind!=row["kind"]:
                    continue
                item=QTreeWidgetItem([row["title"],row["kind"].upper(),str(row["revision"]+1),str(row["id"])])
                item.setData(0,Qt.UserRole,(row["kind"],row["id"]))
            tree.addTopLevelItem(item)
        tree.itemDoubleClicked.connect(lambda *_:open_item())
    def search(text):
        for tree in widgets:
            tree.clearSelection()
            for index in range(tree.topLevelItemCount()):
                item=tree.topLevelItem(index)
                item.setHidden(text.casefold() not in item.text(0).casefold())
    query.textChanged.connect(search)
    def open_item():
        chosen=tabs.currentWidget().selectedItems()
        if chosen:
            k,i=chosen[0].data(0,Qt.UserRole)
            dlg.accept()
            if k=="bundle":
                from .quote import view_package
                view_package(home.office,i)
            else:
                home.open_saved(k,i)
    box.addWidget(label("Poprzednie zapisy, porównanie i odzyskiwanie znajdziesz pod przyciskiem „Wersje” w edytorze.","sub"))
    box.addWidget(btn("Otwórz zaznaczony plik",open_item))
    dlg.exec()

def history(editor,kind):
    if kind=="xlsx":
        editor.finish_cell()
        editor.flush()
    else:
        editor.commit()
    draft=editor.draft
    store,p=editor.store,editor.project
    dlg=QDialog(editor)
    dlg.resize(860,570)
    dlg.setWindowTitle("Wersje i porównanie")
    box=QVBoxLayout(dlg)
    box.addWidget(label("Historia · "+draft.title,"paneTitle"))
    rows=versions.history(store,p,kind,draft.id)
    choice=QComboBox()
    choice.addItems([f'Wersja {r["revision"]+1} · {r["stamp"]}' for r in rows])
    target=QComboBox()
    target.addItem("Bieżąca wersja")
    target.addItems([choice.itemText(i) for i in range(choice.count())])
    pair=QHBoxLayout()
    for caption,widget in [("Od",choice),("Do",target)]:
        widget.setAccessibleName(caption+" · wersja")
        pair.addWidget(label(caption))
        pair.addWidget(widget,1)
    box.addLayout(pair)
    from PySide6.QtWidgets import QTextBrowser
    from html import escape
    result=QTextBrowser()
    result.setOpenLinks(False)
    result.setReadOnly(True)
    box.addWidget(result,1)
    result.setPlainText("Zachowujemy do 12 poprzednich zapisów. Odzyskany plik otworzy się jako osobna kopia.")
    def action(method):
        try:
            if method=="file":
                ext="*.xlsx *.xlsm" if kind=="xlsx" else "*."+kind
                path,_=QFileDialog.getOpenFileName(dlg,"Porównaj z plikiem","","Dokumenty ("+ext+")")
                if not path:
                    return
                before=(read_file(path),None)
            else:
                selected=rows[choice.currentIndex()]["id"]
                if method=="restore":
                    copy=versions.copy_version(store,p,kind,draft.id,selected,draft.title)
                    if kind=="xlsx":
                        editor.rebuild(copy)
                    else:
                        if kind=="pptx":editor.file=editor.file_hash=None
                        editor.draft=copy
                        editor.refresh()
                    dlg.accept()
                    return
                old=versions.snapshot(store,p,kind,draft.id,selected)
                before=(old["data"],old["state"])
            current=(draft.book.data,draft.book.snapshot()) if kind=="xlsx" else (draft.data,None)
            if method!="file" and target.currentIndex():
                newer=versions.snapshot(store,p,kind,draft.id,rows[target.currentIndex()-1]["id"])
                current=(newer["data"],newer["state"])
            diff=versions.compare(kind,before,current)
            lines=diff.splitlines()
            if lines and lines[0].startswith("--- "):
                lines=lines[2:]
            output=[]
            for line in lines:
                color={"+":"#dcfce7","-":"#fee2e2","@":"#e0e7ff"}.get(line[:1],"#f8fafc")
                output.append(f'<tr><td bgcolor="{color}" style="color:#142237;white-space:pre-wrap">{escape(line)}</td></tr>')
            result.setHtml('<table cellspacing="1" cellpadding="5" width="100%">'+''.join(output)+'</table>')
        except Exception as exc:
            result.setPlainText(str(exc))
    box.addWidget(label("− Usunięto    + Dodano    ·    Porównujemy tekst i wartości. Odzyskasz wersję „Od” jako kopię."))
    if rows:
        choice.currentIndexChanged.connect(lambda *_:action("compare"))
        target.currentIndexChanged.connect(lambda *_:action("compare"))
        action("compare")
    row=QHBoxLayout()
    box.addLayout(row)
    for title,method in [("Porównaj wersje","compare"),("Porównaj z plikiem…","file"),("Odzyskaj jako kopię","restore")]:
        b=btn(title,lambda m=method:action(m))
        b.setEnabled(method=="file" or bool(rows))
        row.addWidget(b)
    dlg.exec()

def privacy(office):
    from .comparison import model_path
    store,p=office.w.store,office.w.project
    dlg=QDialog(office.w)
    dlg.setWindowTitle("Prywatność i pamięć lokalna")
    dlg.resize(715,510)
    box=QVBoxLayout(dlg)
    box.addWidget(label("Dane bieżącego projektu","title"))
    info=QPlainTextEdit()
    info.setReadOnly(True)
    box.addWidget(info)
    def refresh():
        enabled,style=maildesk.settings(store,p)
        notes=store.db.execute("""SELECT COUNT(DISTINCT n.sid) FROM desk_notes n
            JOIN sources s ON n.sid=s.id WHERE s.project=?""",(p,)).fetchone()[0]
        lines=[f"Profil lokalny · {store.home}",
               "Model · "+(model_path(store.home).name if model_path(store.home).is_file() else "brak, działają reguły"),
               "Analiza AI w tle · "+("włączona" if enabled else "wyłączona"),
               "Styl na podstawie wysłanych wiadomości · "+("włączony" if style else "wyłączony"),
               f"Dokumenty z notatkami AI · {notes}","", "Foldery i poczta"]
        for row in store.db.execute("SELECT kind,address,paused,last_run FROM office_inputs WHERE project=?",(p,)):
            state="wstrzymano" if row["paused"] else "włączono"
            lines.append(f'{row["address"]} · {state} · {row["last_run"] or "przed odczytem"}')
        lines.extend(["","Poczta łączy się z serwerem skrzynki. Model działa lokalnie. Jego pobieranie wymaga internetu. Funkcje telefonu korzystają z sieci lokalnej.",
                      "Odłączenie folderu zatrzymuje odczyt. Wcześniejsze kopie plików nadal są w archiwum projektu."])
        info.setPlainText("\n".join(lines))
    def erase():
        if office.job or getattr(office.w,"ai_worker",None):
            QMessageBox.information(dlg,"Analiza trwa","Poczekaj na zakończenie odczytu i ponów operację.")
            return
        if QMessageBox.question(dlg,"Usuń notatki AI","Wyłączyć analizę w tle i usunąć notatki AI oraz automatyczne propozycje odpowiedzi z tego projektu? Twoje szkice i archiwum pozostaną.",
                QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:
            return
        with store.db:
            store.db.execute("INSERT OR REPLACE INTO desk_options VALUES(?,0,0)",(p,))
            for table in ("desk_notes","desk_attempts"):
                store.db.execute(f"DELETE FROM {table} WHERE sid IN (SELECT id FROM sources WHERE project=?)",(p,))
            store.db.execute("DELETE FROM desk_replies WHERE project=? AND edited=0",(p,))
        maildesk.clear_style(store,p)
        refresh()
        office.refresh()
    def connections():
        office.connections()
        refresh()
    from .guard import settings
    box.addWidget(btn("Ochrona, tryb offline, uprawnienia AI i szyfrowane kopie…",lambda:settings(dlg,office)))
    box.addWidget(btn("Zarządzaj połączeniami i wstrzymaj odczyt",connections))
    box.addWidget(btn("Wyłącz analizę i usuń notatki AI…",erase))
    refresh()
    dlg.exec()

def calendar_file(event, days):
    date_text=event["day"].replace("-","")
    raw=event["title"]
    title=raw.replace("\\","\\\\").replace(",","\\,").replace(";","\\;").replace("\r","").replace("\n","\\n")
    uid=dict(event).get("event_uid") or sha256((str(dict(event).get("project",""))+"/"+str(event["id"])).encode()).hexdigest()[:32]
    stamp=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    lines=["BEGIN:VCALENDAR","VERSION:2.0","PRODID:-//Wallfice//Kalendarz//PL","BEGIN:VEVENT",
           "UID:"+uid+"@wallfice.local","DTSTAMP:"+stamp,"DTSTART;VALUE=DATE:"+date_text,"SUMMARY:"+title]
    if days:
        lines.extend(["BEGIN:VALARM","ACTION:DISPLAY",f"TRIGGER:-P{days}D","DESCRIPTION:"+title,"END:VALARM"])
    lines.extend(["END:VEVENT","END:VCALENDAR",""])
    output=[]
    for line in lines:
        current=""
        for char in line:
            if len((current+char).encode())>75:
                output.append(current)
                current=" "
            current+=char
        output.append(current)
    return "\r\n".join(output).encode()

def export_date(parent,store,p,ident):
    event=next((r for r in store.reminders(p) if r["id"]==ident),None)
    if not event:
        return
    days,ok=QInputDialog.getInt(parent,"Przypomnienie","Ile dni wcześniej? 0 oznacza sam termin.",7,0,365)
    if not ok:
        return
    path,_=QFileDialog.getSaveFileName(parent,"Dodaj do kalendarza","Termin.ics","Kalendarz (*.ics)")
    if path:
        try:
            write_file(path if path.lower().endswith(".ics") else path+".ics",calendar_file(event,days))
        except OSError as exc:
            QMessageBox.warning(parent,"Eksport",str(exc))


def yearly(office,year=None,topic=""):
    from PySide6.QtWidgets import QSpinBox
    from wallfice.office import annual,quotes
    from wallfice.sheets.workspace import Draft
    w=office.w
    store,p=w.store,w.project
    dlg=QDialog(w)
    dlg.setWindowTitle("Roczne zestawienie faktur")
    dlg.resize(875,520)
    box=QVBoxLayout(dlg)
    filters=QHBoxLayout()
    box.addLayout(filters)
    period=QSpinBox()
    period.setRange(1900,2200)
    period.setValue(year or date.today().year)
    search=QLineEdit(topic)
    search.setPlaceholderText("Opcjonalny temat lub kontrahent")
    filters.addWidget(period)
    filters.addWidget(search,1)
    totals=label("","paneTitle")
    box.addWidget(totals)
    box.addWidget(label("Według daty wystawienia · kwoty brutto lub do zapłaty. Płatności wymagają osobnego potwierdzenia.","sub"))
    table=QTreeWidget()
    table.setHeaderLabels(["Data","Numer","Kwota","Źródło","Fragment"])
    table.setColumnWidth(1,145)
    table.setColumnWidth(2,155)
    table.setColumnWidth(3,200)
    table.setRootIsDecorated(False)
    box.addWidget(table)
    def refresh():
        try:
            rows,issues,amounts=annual.summary(store,p,period.value(),search.text().strip())
        except Exception as exc:
            QMessageBox.warning(dlg,"Faktury",str(exc))
            return
        table.clear()
        totals.setText(("   /   ".join(quotes.money(v)+" "+c for c,v in sorted(amounts.items())) or "Brak kwot do zsumowania")+
                       "    ·    Do sprawdzenia "+str(len(issues)))
        for r in sorted(rows,key=lambda x:x["day"]):
            line=QTreeWidgetItem([r["day"],r["ref"],r["amount"]+" "+r["unit"],r["file"],r["label"]])
            line.setToolTip(4,r["quote"])
            line.setData(0,Qt.UserRole,(r["sid"],r["idx"]))
            table.addTopLevelItem(line)
        for file,fragment,why in issues:
            line=QTreeWidgetItem(["Sprawdź",why,"",file,fragment])
            line.setToolTip(1,why)
            table.addTopLevelItem(line)
        make.setEnabled(bool(rows or issues))
        dlg.results=(period.value(),search.text().strip(),rows,issues)
    def source(*args):
        line=table.currentItem()
        if line and line.data(0,Qt.UserRole):
            from .simple_home import source_view
            source_view(dlg,store,p,*line.data(0,Qt.UserRole))
    def create():
        if w.project!=p:return
        try:
            data=annual.workbook(*dlg.results)
            draft=Draft.create(store,p,"Faktury · "+str(dlg.results[0])+" "+dlg.results[1],data)
        except Exception as exc:
            QMessageBox.warning(dlg,"Zestawienie",str(exc))
            return
        dlg.accept()
        office.simple.open_saved("xlsx",draft.id)
        office.refresh()
    filters.addWidget(btn("Przelicz",refresh))
    make=btn("Utwórz arkusz z wykresem i źródłami",create)
    make.setEnabled(False)
    table.itemDoubleClicked.connect(source)
    box.addWidget(make)
    search.returnPressed.connect(refresh)
    search.textChanged.connect(lambda _:make.setEnabled(False))
    period.valueChanged.connect(lambda _:make.setEnabled(False))
    refresh()
    dlg.exec()
