from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QComboBox,QTableWidget,QTableWidgetItem,
    QPlainTextEdit,QAbstractItemView,QMessageBox)
from PySide6.QtCore import Qt,QTimer
import json
from .results import label,btn
from wallfice.office import hub,cart,guard,quotes
from wallfice.sheets.workspace import Draft

KEYS="vendor name unit qty pack minimum price threshold rebate shipping code until".split()
DEFAULT=["","","szt.","1","1","0","","0","0","0","PLN",""]
def orders(w):
    store,p=w.store,w.project
    dlg=QDialog(w)
    dlg.setWindowTitle("Zakupy · pełny koszt zamówienia")
    dlg.resize(1140,645)
    layout=QVBoxLayout(dlg)
    layout.addWidget(label("Porównaj całe zamówienie","title"))
    info=label("Wpisz te same produkty i potrzebne ilości dla każdego dostawcy. Cena za jedną jednostkę netto. Opakowanie i minimum podaj w jednostkach produktu. Wspólny transport wpisz przy każdej pozycji dostawcy. Zostanie doliczony raz.")
    info.setWordWrap(True)
    layout.addWidget(info)
    bar=QHBoxLayout()
    layout.addLayout(bar)
    choices=QComboBox()
    choices.setMinimumContentsLength(25)
    choices.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
    choices.addItem("Pozycja wpisana ręcznie",None)
    try:
        for src in cart.offers(store,p):
            choices.addItem(src["file"]+" · "+src["name"]+" · "+src["price"]+" "+src["code"]+"/"+src["unit"],src)
    except Exception as exc:QMessageBox.warning(dlg,"Odczyt cenników",str(exc))
    bar.addWidget(choices,1)
    table=QTableWidget(0,len(KEYS))
    table.setHorizontalHeaderLabels(["Dostawca","Produkt","Jedn.","Potrzeba","Opak.","Min.","Cena netto","Próg od","Rabat %","Transport","Waluta","Do RRRR-MM-DD"])
    for col,size in enumerate([146,163,61,73,60,55,91,75,70,88,68,132]):table.setColumnWidth(col,size)
    table.setAlternatingRowColors(True)
    table.setSelectionMode(QAbstractItemView.SingleSelection)
    layout.addWidget(table,1)
    source=label("")
    source.setTextFormat(Qt.PlainText)
    source.setWordWrap(True)
    layout.addWidget(source)
    result=QPlainTextEdit()
    result.setReadOnly(True)
    result.setMaximumHeight(120)
    layout.addWidget(result)
    def append(row):
        idx=table.rowCount()
        table.insertRow(idx)
        for col,key in enumerate(KEYS):
            cell=QTableWidgetItem(row[key])
            if not col:cell.setData(Qt.UserRole,row.get("source"))
            table.setItem(idx,col,cell)
        table.setCurrentCell(idx,0)
    def items():
        return [dict({key:table.item(i,j).text().strip() for j,key in enumerate(KEYS)},source=table.item(i,0).data(Qt.UserRole))
                for i in range(table.rowCount())]
    def add():
        row=dict(zip(KEYS,DEFAULT))
        src=choices.currentData()
        if src:
            row.update({k:src[k] for k in ("name","price","code","unit")})
            row.update(vendor=src["file"],source=src)
        append(row)
    def proof():
        i=table.currentRow()
        src=table.item(i,0).data(Qt.UserRole) if i>=0 and table.item(i,0) else None
        source.setText(("Źródło · "+src["file"]+"   /   "+src["quote"][:300]) if src else "Pozycja ręczna. Dane wejściowe możesz zmieniać bez modyfikowania cenników.")
    def saved():
        hub.put(store,p,"order_cart_v1",json.dumps(items(),ensure_ascii=False))
    def compare():
        data=items()
        cart.verify(store,p,data)
        groups=cart.calculate(data)
        lines=[f'{g["vendor"]}   ·   {quotes.money(g["total"])} {g["code"]} netto   ·   w tym transport {quotes.money(g["shipping"])}   ·   '+", ".join(x["name"]+" × "+str(x["actual"]) for x in g["lines"]) for g in groups]
        if len(groups)>1:
            difference=groups[1]["total"]-groups[0]["total"]
            lines.insert(0,"Równe najniższe koszty" if difference==0 else f'Najtaniej · {groups[0]["vendor"]}   /   przewaga nad kolejną ofertą {quotes.money(difference)} {groups[0]["code"]}')
        result.setPlainText("\n".join(lines))
        return groups
    def calculate(save=False):
        try:
            groups=compare()
            saved()
            if save:
                data=cart.workbook(groups)
                chart=Draft.create(store,p,"Porównanie całego zamówienia",data)
                with store.db:guard.link(store.db,p,"xlsx",chart.id,{r["source"]["sid"] for r in items() if r.get("source")})
                dlg.accept()
                QTimer.singleShot(0,lambda:w.office.simple.open_saved("xlsx",chart.id) if w.project==p else None)
        except Exception as exc:result.setPlainText("Sprawdź dane · "+str(exc))
    def slides():
        from wallfice.office import decks
        from wallfice.editors.files import DocumentDraft
        try:
            groups=compare()
            if len(groups)<2:raise ValueError("Dodaj co najmniej dwóch dostawców do porównania.")
            prs=decks.new()
            code=groups[0]["code"]
            title="Porównanie kosztów zamówienia"
            decks.add(prs,0,title,["Wewnętrzne · koszty netto z dostawą"])
            for i in range(0,len(groups),5):
                data=groups[i:i+5]
                points=[(g["vendor"],g["total"]) for g in data]
                slide=decks.add(prs,6,"Całkowity koszt netto w "+code,
                          [f'{g["vendor"]} · {quotes.money(g["total"])}' for g in data],points=points)
                slide.notes_slide.notes_text_frame.text="\\n".join(
                    g["vendor"]+" · "+item["name"]+" · "+(item.get("source") or {}).get("file","ręcznie")
                    for g in data for item in g["lines"])
            delta=groups[1]["total"]-groups[0]["total"]
            decks.add(prs,10,"Wniosek kosztowy",[groups[0]["vendor"] if delta else "Oferty równorzędne",
                      ("Różnica wobec drugiej oferty · "+quotes.money(delta)+" "+code) if delta else "Najniższy koszt uzyskano u kilku dostawców.",
                      "Przed wyborem potwierdź dostępność i datę dostawy."])
            ident=DocumentDraft(store,p,"pptx","Wewnętrzne · "+title,decks.dump(prs)).id
            with store.db:guard.link(store.db,p,"pptx",ident,{r["source"]["sid"] for r in items() if r.get("source")})
            saved()
            dlg.accept()
            QTimer.singleShot(0,lambda:w.office.simple.open_saved("pptx",ident) if w.project==p else None)
        except Exception as exc:result.setPlainText(str(exc))
    def remove():
        if table.currentRow()>=0:table.removeRow(table.currentRow())
        result.clear()
        proof()
    def example():
        if table.rowCount() and QMessageBox.question(dlg,"Przykład","Zastąpić bieżącą tabelę przykładem?",QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:return
        table.setRowCount(0)
        for firm,rate,cost in [("Alfa","45","100"),("Beta","49","0")]:
            append(dict(zip(KEYS,[firm,"Paleta EUR","paleta","10","1","0",rate,"0","0",cost,"PLN",""])))
        calculate()
    bar.addWidget(btn("Dodaj pozycję",add))
    bar.addWidget(btn("Usuń wiersz",remove))
    bar.addWidget(btn("Przykład 10 palet",example))
    actions=QHBoxLayout()
    layout.addLayout(actions)
    actions.addWidget(btn("Porównaj",calculate))
    create=btn("Utwórz arkusz z formułami",lambda:calculate(True))
    create.setObjectName("primary")
    actions.addWidget(create)
    actions.addWidget(btn("Prezentacja kosztów",slides))
    actions.addWidget(btn("Zamknij",dlg.reject))
    table.currentCellChanged.connect(lambda *_:proof())
    table.itemChanged.connect(lambda *_:result.clear())
    for entry in json.loads(hub.get(store,p,"order_cart_v1","[]")):append(entry)
    if table.rowCount():calculate()
    else:result.setPlainText("Wybierz pozycję z cennika lub dodaj własną. Możesz też wczytać przykład.")
    dlg.finished.connect(lambda *_:saved())
    dlg.exec()

