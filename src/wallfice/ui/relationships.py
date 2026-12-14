from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QFormLayout,QInputDialog,QLineEdit,QComboBox,
    QPlainTextEdit,QMessageBox,QTreeWidget,QTreeWidgetItem,QCheckBox)
from wallfice.office import hub,catalog,quotes
from .results import label,btn


def reprice(office):
    from .word_paper import pdf_bytes
    from .quote import view_package
    w=office.w
    store,p=w.store,w.project
    dlg=QDialog(w)
    dlg.setWindowTitle("Zmiany cen · przelicz powiązane oferty")
    dlg.resize(880,525)
    box=QVBoxLayout(dlg)
    box.addWidget(label("Wybierz pakiety. Każda aktualizacja utworzy nowy XLSX, DOCX, PDF, dwie prezentacje oraz szkic e-maila. Poprzedni komplet pozostanie w archiwum."))
    listing=QTreeWidget()
    listing.setHeaderLabels(["Oferta","Przed","Po","Waluta","Status"])
    listing.setColumnWidth(0,225)
    listing.setRootIsDecorated(False)
    box.addWidget(listing)
    proof=QPlainTextEdit()
    proof.setReadOnly(True)
    proof.setMaximumHeight(145)
    box.addWidget(proof)
    plans=[]
    for row in hub.pending(store,p):
        try:
            plan=hub.preview(store,p,row["sheet"],preserve=True)
            spec=plan["spec"]
            item=QTreeWidgetItem([spec["name"],spec["value"],str(plan["cost"].value),spec["currency"],"Sprawdź"])
            item.setCheckState(0,Qt.Unchecked)
            alt=plan["fixed"]
            item.setData(0,Qt.UserRole,"\n".join(plan["changes"]+[
                f'Zachowaj marżę · {quotes.money(plan["cost"].value)} {spec["currency"]} netto',
                f'Zachowaj cenę · {quotes.money(alt.value)} {spec["currency"]} · różnica {quotes.money(alt.value-alt.material-alt.delivery)} · marża {quotes.money(alt.margin)}%',
                "Miejsce dostawy · "+(plan["place"] or "Do uzgodnienia"),
                "Nowa wersja · arkusz, DOCX, PDF, obie prezentacje i szkic. Poprzednie pliki pozostaną bez zmian.",
                "Szkic po aktualizacji z zachowaniem marży\n"+plan["draft"] if "draft" in plan else ""]))
            plans.append((item,plan))
        except Exception as exc:
            item=QTreeWidgetItem(["Pakiet "+str(row["sheet"]),"","","","Ręczna decyzja"])
            item.setData(0,Qt.UserRole,str(exc))
        item.setData(1,Qt.UserRole,row["sheet"])
        listing.addTopLevelItem(item)
    listing.currentItemChanged.connect(lambda it,_:proof.setPlainText(it.data(0,Qt.UserRole) if it else ""))
    listing.itemDoubleClicked.connect(lambda it,_:view_package(office,it.data(1,Qt.UserRole)))
    if listing.topLevelItemCount():listing.setCurrentItem(listing.topLevelItem(0))
    else:proof.setPlainText("Brak zmian źródeł w połączonych ofertach.")
    keep=QCheckBox("Zachowaj dotychczasowe ceny sprzedaży zamiast marży dla zaznaczonych ofert")
    box.addWidget(keep)
    keep.toggled.connect(lambda fixed:[it.setText(2,str(plan["fixed" if fixed else "cost"].value)) for it,plan in plans])
    def apply():
        for it,plan in plans:
            if it.checkState(0)!=Qt.Checked:continue
            try:
                if keep.isChecked() and plan["fixed"].margin<0 and QMessageBox.question(dlg,"Sprzedaż poniżej kosztów","Kontynuować mimo straty?",QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:continue
                new,*_=hub.regenerate(store,p,plan,pdf_bytes,keep.isChecked())
                it.setText(4,"Utworzono · "+str(new))
                it.setData(1,Qt.UserRole,new)
                it.setCheckState(0,Qt.Unchecked)
                it.setFlags(it.flags() & ~Qt.ItemIsUserCheckable)
            except Exception as exc:
                it.setText(4,"Wymaga uwagi")
                it.setData(0,Qt.UserRole,str(exc))
                proof.setPlainText(str(exc))
        office.refresh()
    box.addWidget(btn("Zatwierdź wybrane pakiety · bez wysyłania",apply))
    dlg.exec()


def clients(office):
    from .simple_home import source_view
    from .quote import view_package
    w=office.w
    store,p=w.store,w.project
    dlg=QDialog(w)
    dlg.resize(950,640)
    dlg.setWindowTitle("Kontrahenci · CRM")
    layout=QVBoxLayout(dlg)
    top=QHBoxLayout()
    layout.addLayout(top)
    combo=QComboBox()
    combo.setEditable(True)
    combo.setInsertPolicy(QComboBox.NoInsert)
    top.addWidget(combo,1)
    terms=label("","sub")
    terms.setTextFormat(Qt.PlainText)
    layout.addWidget(terms)
    search=QLineEdit()
    search.setPlaceholderText("Filtruj po dacie, rodzaju, numerze lub kwocie…")
    layout.addWidget(search)
    table=QTreeWidget()
    table.setHeaderLabels(["Data","Rodzaj","Treść · dwuklik otwiera źródło"])
    table.setColumnWidth(0,115)
    table.setColumnWidth(1,125)
    table.setRootIsDecorated(False)
    layout.addWidget(table)
    detail=QPlainTextEdit()
    detail.setReadOnly(True)
    detail.setMaximumHeight(125)
    layout.addWidget(detail)
    def filter_rows():
        for i in range(table.topLevelItemCount()):
            it=table.topLevelItem(i)
            it.setHidden(search.text().casefold() not in " ".join(it.text(k) for k in range(3)).casefold())
    def refresh():
        table.clear()
        c=combo.currentData()
        if not c:
            terms.setText("Dodaj kontrahenta lub zaimportuj korespondencję.")
            return
        terms.setText((c["mail"]+"   ·   "+c["terms"]).strip(" ·") or "Brak zapisanych warunków")
        rows=hub.timeline(store,p,c)
        detail.setPlainText(f"Powiązane wpisy · {len(rows)}. Poczta jest łączona po adresie. Pozostałe źródła możesz przypisać samodzielnie.")
        for row in rows:
            it=QTreeWidgetItem(list(row[:3]))
            it.setData(0,Qt.UserRole,list(row[3:]))
            table.addTopLevelItem(it)
        filter_rows()
    def fill(key=None):
        combo.blockSignals(True)
        combo.clear()
        for c in hub.contacts(store,p):
            combo.addItem(c["name"]+("  ·  "+c["mail"] if c["mail"] else ""),c)
            if c["code"]==key:combo.setCurrentIndex(combo.count()-1)
        combo.blockSignals(False)
        refresh()
    def edit(new):
        c={} if new else combo.currentData() or {}
        form=QDialog(dlg)
        form.setWindowTitle("Dane kontrahenta")
        grid=QFormLayout(form)
        name=QLineEdit(c.get("name",""))
        mail=QLineEdit(c.get("mail",""))
        body=QPlainTextEdit(c.get("terms",""))
        grid.addRow("Nazwa",name)
        grid.addRow("E-mail",mail)
        grid.addRow("Ustalenia i rabaty",body)
        def save():
            try:
                with store.db:key=hub.contact(store.db,p,name.text(),mail.text(),body.toPlainText(),c.get("code"))
            except ValueError as exc:
                QMessageBox.warning(form,"Dane",str(exc))
                return
            form.accept()
            fill(key)
        grid.addRow(btn("Zapisz",save))
        form.exec()
    def open_item(it,*_):
        kind,ident,index=it.data(0,Qt.UserRole)
        if kind=="źródło":source_view(dlg,store,p,ident,index)
        elif kind=="pakiet":view_package(office,ident)
        else:
            body=store.db.execute("SELECT body FROM hub_note WHERE id=? AND project=?",(ident,p)).fetchone()
            if body:detail.setPlainText(body[0])
    def connect():
        c=combo.currentData()
        if not c:return
        options={f'{r[0]} · {r[1]}':r[0] for r in store.db.execute(f"SELECT s.id,s.name FROM sources s JOIN office_docs d ON d.sid=s.id WHERE d.project=? AND {catalog.ACTIVE} ORDER BY s.name",(p,))}
        if not options:
            detail.setPlainText("Dodaj folder z dokumentami do projektu.")
            return
        name,ok=QInputDialog.getItem(dlg,"Przypisz dokument","Źródło",list(options),0,False)
        if ok:hub.bind(store,p,c["code"],options[name]);refresh()
    def unbind():
        it=table.currentItem()
        if it and combo.currentData():
            kind,sid,_=it.data(0,Qt.UserRole)
            if kind=="źródło":hub.bind(store,p,combo.currentData()["code"],sid,False);refresh()
    def add_note():
        c=combo.currentData()
        if not c:return
        value,ok=QInputDialog.getMultiLineText(dlg,"Nowa notatka","Ustalenia")
        if ok and value.strip():hub.note(store,p,value.strip().splitlines()[0],value,c["code"]);refresh()
    def digest():
        c=combo.currentData()
        if not c:return
        from .editor_ai import ask
        from wallfice.office.guard import allows
        rows=[r for r in hub.timeline(store,p,c) if r[3]=="notatka" or (r[3]=="źródło" and allows(store,p,r[4]))]
        text=c["name"]+"\n"+c["terms"]+"\n"+"\n".join(" · ".join(r[:3]) for r in rows[:40])
        from .studio import summarize
        summarize(dlg,office,text,"Podsumuj współpracę, daty i sprawy do wyjaśnienia. Brak zapisu nie oznacza zaległości.",detail)
    top.addWidget(btn("Nowy",lambda:edit(True)))
    top.addWidget(btn("Dane i warunki",lambda:edit(False)))
    top.addWidget(btn("Notatka",add_note))
    from .preferences import rules
    top.addWidget(btn("Pamięć firmy",lambda:rules(dlg,store,p,combo.currentData())))
    row=QHBoxLayout()
    layout.addLayout(row)
    row.addWidget(btn("Przypisz źródło",connect))
    row.addWidget(btn("Usuń ręczne powiązanie",unbind))
    row.addStretch()
    row.addWidget(btn("Podsumuj lokalnie",digest))
    search.textChanged.connect(filter_rows)
    combo.currentIndexChanged.connect(refresh)
    table.itemDoubleClicked.connect(open_item)
    fill()
    dlg.exec()

