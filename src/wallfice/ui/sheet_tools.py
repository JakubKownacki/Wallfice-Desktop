"""Commands available from the spreadsheet's Data menu."""
from decimal import Decimal
import json
from pathlib import Path
from openpyxl.utils import get_column_letter
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QMessageBox,QDialog,QFileDialog,QInputDialog,QMenu,QPushButton,QTreeWidget,QTreeWidgetItem,QVBoxLayout
from wallfice.editors.word import estimate_lines
from wallfice.sheets import advanced as x
from wallfice.sheets.book import BLANK,valid_addr


def review(editor):
    from .quote import review_prices
    editor.finish_cell()
    editor.flush()
    review_prices(editor,editor.store,editor.project,editor.book)


def menu(editor,layout):
    editor.recording=None
    from .transfer import from_editor
    items=[("Raport wydatków z wykresem",lambda:from_editor(editor,'report')),("Porównaj miesiące",lambda:from_editor(editor,'months')),("Prezentacja z wykresem",lambda:from_editor(editor,'chart_slides')),("Formuła po polsku",lambda:from_editor(editor,'formula')),("Sprawdź ceny w źródłach",lambda:review(editor)),("Sortuj rosnąco",lambda:range_action(editor,"asc")),("Sortuj malejąco",lambda:range_action(editor,"desc")),
           ("Filtruj po wartości",lambda:range_action(editor,"filter")),("Usuń filtr",lambda:range_action(editor,"clear")),
           ("Formatuj jako walutę",lambda:range_action(editor,"currency")),("Formatuj jako datę",lambda:range_action(editor,"date")),
           ("Skala kolorów do XLSX",lambda:range_action(editor,"colorScale")),("Paski danych do XLSX",lambda:range_action(editor,"dataBar")),
           ("Wyróżnij wartości powyżej…",lambda:range_action(editor,"condition")),("Wykres z zaznaczenia",lambda:range_action(editor,"chart")),
           ("Tabela przestawna z zaznaczenia",lambda:range_action(editor,"pivot")),("Odśwież tabelę przestawną",lambda:apply(editor,x.refresh_pivot(editor.book,editor.current()[1]))),("5 najdroższych pozycji",lambda:top5(editor)),
           ("Pokaż wykres raportu",lambda:show_chart(editor)),("Oferta DOCX z kosztorysu",lambda:offer(editor)),
           ("Pobierz i przekształć dane…",lambda:query_import(editor)),
           ("Połącz plik CSV / XLSX",lambda:external(editor)),("Odśwież powiązany plik",lambda:external(editor,True)),
           ("Nagraj / zakończ makro komórek",lambda:record(editor)),("Uruchom makro Wallfice",lambda:replay(editor))]
    drop=QMenu(editor)
    for title,fn in items:
        drop.addAction(title,lambda checked=False,fn=fn:editor.perform(fn))
    b=QPushButton("Dane i dokumenty ▾")
    b.setMenu(drop)
    b.setAutoDefault(False)
    layout.addWidget(b)


def apply(editor,result):
    name=editor.current()[1]
    if isinstance(result,tuple): result,name=result
    editor.book.replace_package(result)
    editor.rebuild(editor.draft)
    editor.focus_cell(name,"A1")
    editor.flush()
    return name


def choose(parent,title,choices):
    choices=list(choices)
    if not choices: raise ValueError("Brak dostępnych pozycji.")
    val,ok=QInputDialog.getItem(parent,title,"Wybierz",choices,0,False)
    return val if ok else None


def range_action(e,action):
    e.flush()
    area=e.rect()
    bounds=(area.top()+1,area.left()+1,area.bottom()+1,area.right()+1)
    r,c,rr,cc=bounds
    _,name,addr=e.current()
    book=e.book
    if action in ("currency","date"):
        code="yyyy-mm-dd"
        if action=="currency":
            cur=choose(e,"Waluta",["PLN","EUR","USD","GBP","CHF","CZK"])
            if cur is None:return
            code='#,##0.00 "'+cur+'"'
        return apply(e,x.format_cells(book,name,bounds,code))
    if action in ("colorScale","dataBar"):
        apply(e,x.scale(book,name,bounds,action))
        QMessageBox.information(e,"Formatowanie warunkowe","Reguła zapisana w arkuszu. Nie wszystkie efekty są widoczne na siatce.")
        return
    if action=="condition":
        amount,ok=QInputDialog.getDouble(e,"Formatowanie warunkowe","Wyróżnij wartości powyżej",0,-1e10,1e10,2)
        if ok: apply(e,x.conditional(book,name,bounds,amount))
        return
    if action=="clear":
        tab=book.sheets[name]
        return apply(e,x.filter_rows(book,name,(1,1,max(2,tab.last_row),tab.last_col),1,None))
    headers={get_column_letter(j)+"  "+book.display(name,get_column_letter(j)+str(r)):j for j in range(c,cc+1)}
    group=choose(e,"Kolumna grupująca" if action in ("pivot","chart") else "Kolumna sortowania lub filtra",headers)
    if group is None:return
    g=headers[group]
    if action in ("asc","desc"):
        if e.is_estimate:
            from wallfice.sheets.estimate import CATEGORIES
            if name in CATEGORIES:
                if r!=4: raise ValueError("Zaznacz nagłówek pozycji w wierszu 4 i dane poniżej.")
                bounds=(4,1,rr,max(cc,book.sheets[name].last_col))
            elif name=="Podsumowanie": raise ValueError("Sortowanie pozycji jest dostępne w zakładkach kategorii.")
        return apply(e,x.sort_rows(book,name,bounds,g,action=="desc"))
    if action=="filter":
        values=dict.fromkeys(str(v) if v is not None else "" for v in (book.value(name,get_column_letter(g)+str(i)) for i in range(r+1,rr+1)))
        selected=choose(e,"Pokaż tylko wiersze z wartością",values)
        if selected is not None:apply(e,x.filter_rows(book,name,bounds,g,selected))
        return
    metric=choose(e,"Kolumna wartości",[k for k in headers if k!=group])
    if metric is None:return
    m=headers[metric]
    if action=="pivot":
        choices={v:k for k,v in x.PIVOT_AGGREGATES.items()}
        operation=choose(e,"Podsumuj wartości",choices)
        if operation is not None:apply(e,x.pivot(book,name,bounds,g,m,choices[operation]))
        return
    pairs=[(book.display(name,get_column_letter(g)+str(i)),book.value(name,get_column_letter(m)+str(i))) for i in range(r+1,rr+1)]
    pairs=[(k,v) for k,v in pairs if isinstance(v,(Decimal,int,float)) and k]
    kinds={"Słupkowy":"bar","Kolumnowy":"column","Liniowy":"line","Kołowy":"pie","Warstwowy":"area","Pierścieniowy":"ring"}
    choice=choose(e,"Typ wykresu w XLSX",kinds)
    if choice is None:return
    apply(e,x.chart_report(book,"Wykres",[book.display(name,get_column_letter(g)+str(r)),book.display(name,get_column_letter(m)+str(r))],pairs,kinds[choice]))
    if kinds[choice]=="bar":show_chart(e)


def top5(e):
    e.flush()
    lines,_=estimate_lines(e.book)
    groups=sorted({curr+" "+base for *_,curr,base in lines})
    if not groups:raise ValueError("Kosztorys nie ma kompletnych pozycji wliczonych do sumy.")
    group=groups[0] if len(groups)==1 else choose(e,"Porównywalne pozycje",groups)
    if not group:return
    pairs=sorted([(t[0],t[4]) for t in lines if t[5]+" "+t[6]==group],key=lambda t:t[1],reverse=True)[:5]
    apply(e,x.chart_report(e.book,"Najdroższe pozycje",["Pozycja","Wartość · "+group],pairs))
    show_chart(e)


def show_chart(e):
    from PySide6.QtCore import QRectF
    from PySide6.QtGui import QColor,QPainter,QPixmap
    from PySide6.QtWidgets import QLabel,QScrollArea
    _,name,_=e.current()
    tab=e.book.sheets[name]
    if not (tab.has_chart and (name.startswith("Najdroższe pozycje") or name.startswith("Wykres"))):
        raise ValueError("Wybierz zakładkę wykresu utworzoną przez Wallfice.")
    vals=[(e.book.display(name,"A"+str(i)),e.book.value(name,"B"+str(i))) for i in range(2,tab.last_row+1)]
    vals=[(k,float(v)) for k,v in vals if isinstance(v,(int,float,Decimal))]
    if not vals:raise ValueError("Brak wartości liczbowych.")
    # Keep the preview responsive even for very long ranges.
    shown=vals[:150]
    pix=QPixmap(760,len(shown)*28+48)
    pix.fill(QColor("#ffffff"))
    p=QPainter(pix)
    try:
        p.setPen(QColor("#132d40"))
        p.drawText(10,26,e.book.display(name,"B1"))
        lo=min(0,min(v for _,v in shown))
        hi=max(0,max(v for _,v in shown))
        scale=330/(hi-lo or 1)
        zero=265-lo*scale
        for i,(k,v) in enumerate(shown):
            y=40+i*28
            p.drawText(QRectF(8,y,248,24),int(Qt.AlignVCenter),k)
            p.fillRect(QRectF(min(zero,zero+v*scale),y+3,max(1,abs(v*scale)),16),QColor("#167a78"))
            p.drawText(610,y+18,f"{v:,.2f}".replace(","," ").replace(".",","))
    finally:p.end()
    dlg=QDialog(e)
    dlg.setWindowTitle(name)
    dlg.resize(810,min(660,pix.height()+80))
    layout=QVBoxLayout(dlg)
    label=QLabel()
    label.setPixmap(pix)
    scroll=QScrollArea()
    scroll.setWidget(label)
    layout.addWidget(scroll)
    if len(shown)<len(vals):layout.addWidget(QLabel("Podgląd pierwszych 150 pozycji · plik zawiera pełny wykres."))
    dlg.exec()


def offer(e):
    from .document_editor import from_estimate
    e.flush()
    from_estimate(e.office,e.book,e)


def external(e,refresh=False):
    e.flush()
    db=e.store.db
    if refresh:
        name=e.current()[1]
        row=db.execute("SELECT path FROM sheet_connections WHERE draft=? AND sheet=?",(e.draft.id,name)).fetchone()
        if not row:raise ValueError("Wybierz zakładkę powiązaną z plikiem.")
        data=x.import_rows(row[0])
        config=db.execute("SELECT options FROM sheet_transform WHERE draft=? AND sheet=?",(e.draft.id,name)).fetchone()
        if config:
            data=x.transform(data,json.loads(config[0]))
            if QMessageBox.question(e,"Odśwież zapytanie",f"Zastąpić dane w tej zakładce? Nowa liczba wierszy bez nagłówka · {len(data)-1}",QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:return
        tab=e.book.sheets[name]
        if tab.last_row*tab.last_col>50000:raise ValueError("Zakładka przekracza limit odświeżania.")
        edits={(name,addr):BLANK for addr in tab.base.keys()|tab.changes.keys()}
        for i,line in enumerate(data,1):
            for j,v in enumerate(line,1):
                if v is not None:edits[name,get_column_letter(j)+str(i)]=("number",float(v)) if isinstance(v,(int,float,Decimal)) else ("text",str(v))
        e.edit(edits)
        e.flush()
    else:
        path,_=QFileDialog.getOpenFileName(e,"Powiąż lokalny plik","","Dane (*.csv *.tsv *.xlsx *.xlsm)")
        if not path:return
        data=x.import_rows(path)
        parts,_,name=x.new_tab(e.book,"Dane z pliku",data)
        apply(e,(x.packed(parts),name))
        with db:
            db.execute("DELETE FROM sheet_transform WHERE draft=? AND sheet=?",(e.draft.id,name))
            db.execute("INSERT OR REPLACE INTO sheet_connections VALUES(?,?,?)",(e.draft.id,name,str(Path(path).resolve())))


def record(e):
    e.flush()
    if e.recording is None:
        e.recording={}
        e.status.setText("Nagrywanie makra · edytuj komórki i ponownie wybierz polecenie nagrywania.")
        return
    edits=e.recording
    if not edits:
        e.recording=None
        e.status.setText("Zakończono puste nagranie.")
        return
    name,ok=QInputDialog.getText(e,"Zapisz makro","Nazwa makra")
    if ok and name.strip():
        with e.store.db:
            e.store.db.execute("INSERT OR REPLACE INTO sheet_macros VALUES(?,?,?)",(e.project,name.strip(),json.dumps(list(edits.values()),ensure_ascii=False)))
        e.recording=None
        e.status.setText("Zapisano makro · "+name)


def replay(e):
    rows=e.store.db.execute("SELECT name,steps FROM sheet_macros WHERE project=? ORDER BY name",(e.project,))
    macros={r[0]:r[1] for r in rows}
    name=choose(e,"Uruchom makro zapisane w tym projekcie",macros)
    if name:
        edits={(sheet,addr):tuple(value) for sheet,addr,value in json.loads(macros[name])}
        if any(s not in e.book.sheets for s,a in edits):raise ValueError("Brak zakładki potrzebnej temu makru.")
        e.edit(edits)
        e.flush()


def findings(book):
    from wallfice.sheets.formula import CalcError,Unsupported
    for name,tab in book.sheets.items():
        for addr in sorted(tab.base.keys()|tab.changes.keys(),key=valid_addr):
            typ,data=book.raw(name,addr)
            if typ not in ("formula","error"):continue
            try:book.value(name,addr)
            except Unsupported as exc:yield name,addr,"Poza zakresem kalkulatora · "+str(exc),data
            except CalcError as exc:yield name,addr,str(exc),data


def audit(e):
    from PySide6.QtWidgets import QLabel
    from .results import btn
    e.finish_cell()
    dlg=QDialog(e)
    dlg.setWindowTitle("Kontrola formuł")
    dlg.resize(780,450)
    layout=QVBoxLayout(dlg)
    tree=QTreeWidget()
    tree.setHeaderLabels(["Arkusz","Komórka","Problem","Formuła lub wartość"])
    tree.setRootIsDecorated(False)
    tree.setColumnWidth(0,130)
    tree.setColumnWidth(2,240)
    for name,addr,error,value in findings(e.book):
        tree.addTopLevelItem(QTreeWidgetItem([name,addr,error,str(value)]))
        if tree.topLevelItemCount()>=1000:break
    layout.addWidget(QLabel("Wykryte problemy · "+str(tree.topLevelItemCount())+" (do 1000 wyników)"))
    layout.addWidget(tree)
    layout.addWidget(btn("Przejdź do komórki",dlg.accept))
    tree.itemDoubleClicked.connect(lambda *_:dlg.accept())
    if dlg.exec() and tree.currentItem():
        item=tree.currentItem()
        e.focus_cell(item.text(0),item.text(1))

def query_import(e):
    from PySide6.QtWidgets import QCheckBox,QLineEdit,QLabel,QListWidget,QDialogButtonBox
    e.flush()
    path,_=QFileDialog.getOpenFileName(e,"Wybierz dane","","Dane (*.csv *.tsv *.xlsx *.xlsm)")
    if not path:return
    rows=x.import_rows(path)
    headers=[str(v or "").strip() for v in rows[0]]
    dlg=QDialog(e)
    dlg.setWindowTitle("Przekształć i połącz dane")
    dlg.resize(480,470)
    box=QVBoxLayout(dlg)
    box.addWidget(QLabel("Kolumny do zachowania · pierwszy wiersz to nagłówki"))
    cols=QListWidget()
    cols.addItems(headers)
    for i in range(cols.count()):cols.item(i).setCheckState(Qt.Checked)
    box.addWidget(cols)
    trim=QCheckBox("Usuń zbędne spacje z początku i końca")
    trim.setChecked(True)
    distinct=QCheckBox("Pomiń powtarzające się wiersze")
    box.addWidget(trim)
    box.addWidget(distinct)
    match=QLineEdit()
    match.setPlaceholderText("Zachowaj wiersze zawierające ten tekst (opcjonalnie)")
    box.addWidget(match)
    stats=QLabel()
    stats.setWordWrap(True)
    box.addWidget(stats)
    def config():
        return dict(columns=[n for i,n in enumerate(headers) if cols.item(i).checkState()==Qt.Checked],
            match=match.text().strip(),trim=trim.isChecked(),distinct=distinct.isChecked())
    def preview():
        try:
            data=x.transform(rows,config())
            stats.setText(f"Wiersze po filtracji · {len(data)-1} z {len(rows)-1}. Pierwszy wynik\n"+(" | ".join(map(str,data[1]))[:220] if len(data)>1 else "—"))
        except ValueError as exc:stats.setText(str(exc))
    buttons=QDialogButtonBox(QDialogButtonBox.Ok|QDialogButtonBox.Cancel)
    buttons.accepted.connect(dlg.accept)
    buttons.rejected.connect(dlg.reject)
    box.addWidget(buttons)
    cols.itemChanged.connect(preview)
    trim.toggled.connect(preview)
    distinct.toggled.connect(preview)
    match.editingFinished.connect(preview)
    preview()
    if not dlg.exec():return
    opt=config()
    data=x.transform(rows,opt)
    parts,_,name=x.new_tab(e.book,"Zapytanie",data)
    apply(e,(x.packed(parts),name))
    with e.store.db:
        e.store.db.execute("INSERT OR REPLACE INTO sheet_connections VALUES(?,?,?)",(e.draft.id,name,str(Path(path).resolve())))
        e.store.db.execute("INSERT OR REPLACE INTO sheet_transform VALUES(?,?,?)",(e.draft.id,name,json.dumps(opt)))
