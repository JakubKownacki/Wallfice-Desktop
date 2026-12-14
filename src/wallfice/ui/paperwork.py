from pathlib import Path
from PySide6.QtWidgets import QDialog,QVBoxLayout,QTableWidget,QTableWidgetItem,QFileDialog,QPlainTextEdit,QListWidget,QHBoxLayout,QAbstractItemView
from PySide6.QtCore import Qt
from .dom_widgets import row,label,btn,save,confirm,guarded,notice
from . import comparison
from wallfice.office import planner,personal,paperwork as pw,organizer
def reviewed(s,rows):
    if not rows:return notice(s,'Nie znaleziono rachunków w tym okresie. Sprawdź daty lub wybierz inne pliki.')
    dlg=QDialog(s);dlg.setWindowTitle('Rachunki  ·  potwierdź kwoty przed zapisem');dlg.resize(960,532);v=QVBoxLayout(dlg)
    v.addWidget(label('Sprawdź daty i kwoty. Puste pole oznacza niepewny odczyt. Wpisz kwotę lub wyłącz wiersz.','mini',True))
    t=QTableWidget(len(rows),4);t.setHorizontalHeaderLabels(['Dokument','Daty w treści','Kwota w zł','Podstawa odczytu']);v.addWidget(t)
    for i,(name,dates,cents,quote) in enumerate(rows):
        for j,x in enumerate((name,dates,('%.2f'%(cents/100)).replace('.',',') if cents is not None else '',quote)):
            item=QTableWidgetItem(x)
            if j!=2:item.setFlags(item.flags()&~Qt.ItemIsEditable)
            if not j:item.setCheckState(Qt.Checked if cents is not None else Qt.Unchecked)
            t.setItem(i,j,item)
        t.setRowHeight(i,74)
    t.setColumnWidth(0,196);t.setColumnWidth(1,150);t.horizontalHeader().setStretchLastSection(True)
    total=label('','title');v.addWidget(total)
    def values():
        out=[]
        for i,row0 in enumerate(rows):
            if t.item(i,0).checkState()==Qt.Unchecked:continue
            val=t.item(i,2).text().strip()
            if not val:raise ValueError('Uzupełnij kwotę w wierszu '+str(i+1))
            cents=planner.amount(val);name,day,original,quote=row0
            out.append((name,day,cents,('Ręczna korekta · ' if original!=cents else '')+quote))
        if not out:raise ValueError('Zaznacz rachunki.')
        return out
    def update():
        try:total.setText(('Rachunki.xlsx   ·   suma %.2f zł'%(sum(x[2] for x in values())/100)).replace('.',','))
        except ValueError as exc:total.setText(str(exc))
    t.itemChanged.connect(update);update()
    def finish():
        if save(dlg,'Rachunki','.xlsx',pw.workbook(values())):dlg.accept()
    v.addLayout(row(btn('Anuluj',dlg.reject),None,btn('Zapisz XLSX',finish,'Save','go')));dlg.exec();dlg.deleteLater()
def bills(s,paths,text):
    if not paths:
        root=QFileDialog.getExistingDirectory(s,'Wskaż folder rachunków. Odczyt obejmie pliki w folderze bez podfolderów.')
        if not root:return
        paths=[p for p in personal.files(organizer.check_root(s.store,Path(root))) if p.suffix.lower() in ('.pdf','.txt','.docx','.jpg','.png','.jpeg')]
    if len(paths)>100:raise ValueError('Zaznacz do 100 rachunków.')
    period=pw.month(text)
    def job(cancel,p):
        found=[]
        for path in paths:
            if cancel.is_set():raise InterruptedError('Anulowano.')
            p('Odczytuję  ·  '+path.name)
            try:r=pw.bill(path,personal.text_from(path,cancel.is_set),period)
            except InterruptedError:raise
            except Exception:r=(path.name,'',None,'Nie odczytano dokumentu. Sprawdź go ręcznie.')
            if r:found.append(r)
        return found
    def choose(rows):
        from PySide6.QtWidgets import QInputDialog
        years=sorted({day[:4] for _,day,cents,_ in rows if cents is not None and day[:4].isdigit()},reverse=True)
        if len(years)>1 and not isinstance(period,tuple):
            year,ok=QInputDialog.getItem(s,'Wybierz rok','Wyniki obejmują różne lata. Który rok podsumować?',years+['Wszystkie lata'],0,False)
            if not ok:return
            if year in years:rows=[r for r in rows if r[1].startswith(year) or r[2] is None]
        reviewed(s,rows)
    comparison.run_job(s.h.w,s.h,'Zestawienie rachunków',job,lambda rows:guarded(s,lambda:choose(rows))())
def compare(s,paths):
    if len(paths)!=2:paths=list(map(Path,QFileDialog.getOpenFileNames(s,'Wybierz dwie wersje','','Pisma (*.docx)')[0]))
    if len(paths)!=2:return
    a,b=map(pw.paragraphs,paths);changes=list(pw.changes(a,b))
    d=QDialog(s);d.setWindowTitle('Porównaj pisma  ·  tekst i tabele');d.resize(970,595);v=QVBoxLayout(d)
    v.addWidget(label(f'Różnice w treści  ·  {len(changes)}','title'))
    ls=QListWidget();ls.setMaximumHeight(160);v.addWidget(ls);pair=QHBoxLayout();v.addLayout(pair)
    fields=[]
    for path in paths:
        col=QVBoxLayout();col.addWidget(label(path.name,'accent'));t=QPlainTextEdit();t.setReadOnly(True);col.addWidget(t);pair.addLayout(col);fields.append(t)
    for name,i,j,old,new in changes:ls.addItem(f'{name}   ·   akapity {i} / {j}     '+(old or new)[:75])
    def display(n):
        if n>=0:
            for t,txt in zip(fields,changes[n][3:]):t.setPlainText(txt)
    ls.currentRowChanged.connect(display);ls.setCurrentRow(0)
    v.addLayout(row(btn('Otwórz pierwsze',lambda:(d.accept(),s.h.editor(paths[0]))),btn('Otwórz drugie',lambda:(d.accept(),s.h.editor(paths[1]))),None,btn('Zamknij',d.accept)))
    d.exec();d.deleteLater()
def mailing(s,paths):
    def one(ext):
        p=next((str(f) for f in paths if f.suffix.lower()==ext),None)
        return p or QFileDialog.getOpenFileName(s,'Wybierz '+('szablon pisma' if ext=='.docx' else 'listę adresatów'),'',f'Pliki (*{ext})')[0]
    doc=one('.docx')
    if not doc:return
    sheet=one('.xlsx')
    if not sheet:return
    d=QDialog(s);d.setWindowTitle('Korespondencja seryjna');d.resize(730,540);v=QVBoxLayout(d)
    v.addWidget(label('Zwykły tekst z DOCX. Wpisz {{Imię}} dla kolumny Imię. Wynik zawiera osobny PDF i DOCX dla każdego wiersza.','mini',True))
    body=QPlainTextEdit();body.setPlainText('\n'.join(pw.paragraphs(Path(doc))));v.addWidget(body)
    def preview():
        items=pw.letters(body.toPlainText(),Path(sheet))
        p=QDialog(d);p.setWindowTitle(f'{len(items)} pism  ·  pierwsze i ostatnie');p.resize(850,500);box=QVBoxLayout(p);bar=QHBoxLayout();box.addLayout(bar)
        for txt in [items[0],items[-1]]:
            t=QPlainTextEdit();t.setReadOnly(True);t.setPlainText(txt);bar.addWidget(t)
        box.addLayout(row(btn('Wróć',p.reject),None,btn('Przygotuj ZIP',p.accept,'FileStack','go')))
        if p.exec() and save(d,'Pisma','.zip',pw.letter_zip(items)):d.accept()
        p.deleteLater()
    v.addLayout(row(btn('Anuluj',d.reject),None,btn('Sprawdź pisma',preview,'Eye','go')));d.exec();d.deleteLater()

