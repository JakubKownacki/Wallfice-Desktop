"""Review steps for everyday file tasks. No implicit sending or modification of originals."""
import datetime,io,re,zipfile,os
from pathlib import Path
from PySide6.QtCore import Qt,QTimer,QDate
from PySide6.QtGui import QPixmap,QGuiApplication
from PySide6.QtWidgets import (QApplication,QFileDialog,QDialog,QVBoxLayout,QHBoxLayout,QLineEdit,QPlainTextEdit,
    QInputDialog,QTableWidget,QTableWidgetItem,QHeaderView,QAbstractItemView,QLabel,QCheckBox,QComboBox,QScrollArea)
from .dom_widgets import row,label,btn,save,edit,confirm,guarded,notice,pixmap
from . import comparison
from wallfice.office import handy,quick as q,personal,intent

def table_review(s,text):
    rows=handy.grid(text);d=QDialog(s);d.setWindowTitle("Sprawdź dane przed zapisaniem");d.resize(870,620)
    box=QVBoxLayout(d)
    box.addWidget(label("Podział na kolumny jest przybliżony. Popraw komórki dwuklikiem. Nie uruchamiamy formuł ze zdjęcia.","mini",True))
    grid=QTableWidget(len(rows),max(map(len,rows)));box.addWidget(grid,1)
    for i,r in enumerate(rows):
        for j,t in enumerate(r):grid.setItem(i,j,QTableWidgetItem(t))
    grid.resizeColumnsToContents()
    def data():
        import csv
        out=io.StringIO();w=csv.writer(out,delimiter='\t',lineterminator='\n')
        for i in range(grid.rowCount()):w.writerow([grid.item(i,j).text() if grid.item(i,j) else '' for j in range(grid.columnCount())])
        return handy.spreadsheet(out.getvalue())
    def use():
        from wallfice.sheets.workspace import Draft
        from .sheet_editor import SheetEditor
        if not confirm(d,"Zapisać rozpoznaną tabelę w bieżącym projekcie?"):return
        draft=Draft.create(s.store,s.h.w.project,'Tabela z pliku',data())
        d.draft=draft;d.accept()
    box.addLayout(row(btn('Dodaj kolumnę',lambda:grid.insertColumn(grid.columnCount())),btn('Dodaj wiersz',lambda:grid.insertRow(grid.rowCount())),
                      None,btn("Zapisz XLSX",lambda:save(d,'Tabela','.xlsx',data()),'Save'),btn('Otwórz arkusz',use,'Table2','go')))
    if d.exec() and hasattr(d,'draft'):
        from .sheet_editor import SheetEditor
        from .desktop import present
        s.h.change(False,False);present(s.h.w.office,SheetEditor(s.h.w.office,d.draft))
    d.deleteLater()

def receipts(s,paths):
    if len(paths)>60:raise ValueError("Dodaj maksymalnie 60 dokumentów.")
    def job(c,p):
        result=[]
        for path in paths:
            if c.is_set():raise InterruptedError("Anulowano.")
            p("Odczyt · "+path.name)
            txt=personal.text_from(path,c.is_set)
            amount,day=handy.suggest(txt)
            result.append((path,txt,amount,day))
        return result
    def review(data):
        d=QDialog(s);d.resize(800,580);d.setWindowTitle('Rachunki i terminy');box=QVBoxLayout(d)
        box.addWidget(label("Sprawdź kwoty i daty. Uzupełnij puste pola. Zaznaczone pozycje trafią do Archiwum po zatwierdzeniu.","title",True))
        grid=QTableWidget(len(data),4);grid.setHorizontalHeaderLabels(['Dodaj','Nazwa','Kwota w zł','Termin RRRR-MM-DD'])
        grid.horizontalHeader().setSectionResizeMode(1,QHeaderView.Stretch);grid.setColumnWidth(3,190);box.addWidget(grid)
        for i,(p,t,a,day) in enumerate(data):
            item=QTableWidgetItem();item.setFlags(Qt.ItemIsEnabled|Qt.ItemIsUserCheckable);item.setCheckState(Qt.Checked)
            grid.setItem(i,0,item)
            for j,text in enumerate((p.stem,a,day),1):grid.setItem(i,j,QTableWidgetItem(text))
        preview=QPlainTextEdit();preview.setReadOnly(True);box.addWidget(preview)
        grid.currentCellChanged.connect(lambda i,*_:preview.setPlainText(data[i][1] if i>=0 else ''));grid.setCurrentCell(0,1)
        total=label("","title")
        def plan():
            from decimal import Decimal
            values=[]
            for i,(p,t,*_) in enumerate(data):
                if grid.item(i,0).checkState()!=Qt.Checked:continue
                name,a,day=[grid.item(i,j).text().strip() for j in (1,2,3)]
                if not name or not re.fullmatch(r'\d{1,9}([,.]\d{1,2})?',a):raise ValueError(f"Wiersz {i+1} · sprawdź nazwę i kwotę.")
                if day:
                    try:day=datetime.date.fromisoformat(day).isoformat()
                    except ValueError:raise ValueError(f'Wiersz {i+1} · wpisz termin w formacie RRRR-MM-DD.')
                values.append((name,'Rachunek',str(p),t,day,int(Decimal(a.replace(',','.'))*100),datetime.date.today().isoformat()))
            return values
        def sum_all(*_):
            try:total.setText(('Razem   %.2f zł'%(sum(r[5] for r in plan())/100)).replace('.',','))
            except ValueError as ex:total.setText(str(ex))
        grid.itemChanged.connect(sum_all);sum_all()
        def accept():
            values=plan()
            if not values:raise ValueError("Zaznacz dokument.")
            if any(s.h.db.execute("SELECT id FROM dom_items WHERE path=? AND kind='Rachunek'",(r[2],)).fetchone() for r in values):
                if not confirm(d,'Część plików jest już w archiwum. Zapisać ponownie?'):return
            with s.h.db:s.h.db.executemany("INSERT INTO dom_items VALUES(NULL,?,?,?,?,?,?,?)",values)
            d.accept();s.h.select(3);s.h.deadlines()
        box.addLayout(row(total,None,btn('Anuluj',d.reject),btn('Do archiwum',accept,'Check','go')))
        d.exec();d.deleteLater()
    comparison.run_job(s.h.w,s.h,'Zestawienie rachunków',job,lambda r:guarded(s,lambda:review(r))())

def rename(s,paths):
    d=QDialog(s);d.setWindowTitle('Nazwy w nowym archiwum');d.resize(700,510)
    box=QVBoxLayout(d);box.addWidget(label("Dwuklik zmienia nazwę kopii. Oryginały pozostaną na miejscu.","mini",True))
    grid=QTableWidget(len(paths),2);grid.setHorizontalHeaderLabels(['Oryginał','Nazwa bez rozszerzenia'])
    grid.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch);box.addWidget(grid)
    for i,p in enumerate(paths):
        v=QTableWidgetItem(p.name);v.setFlags(Qt.ItemIsEnabled);grid.setItem(i,0,v)
        day=datetime.date.fromtimestamp(p.stat().st_mtime).isoformat()
        grid.setItem(i,1,QTableWidgetItem(f'{day} - {p.stem}'))
    def suggest():
        def job(c,p):
            names=[]
            for i,f in enumerate(paths):
                if c.is_set():raise InterruptedError("Anulowano.")
                p(f"Odczyt {i+1} z {len(paths)}")
                try:line=next(x for x in personal.text_from(f,c.is_set).splitlines() if len(x.strip())>=4)
                except Exception:line=f.stem
                names.append(f'{i+1:02} - '+q.clean(line[:85]))
            return names
        def done(names):
            if d.isVisible():
                for i,n in enumerate(names):grid.item(i,1).setText(n)
        comparison.run_job(s.h.w,d,'Nazwy z treści',job,done)
    def export():
        if sum(p.stat().st_size for p in paths)>200000000:raise ValueError("Wybierz łącznie do 200 MB.")
        buf=io.BytesIO();seen=set()
        with zipfile.ZipFile(buf,'w',zipfile.ZIP_DEFLATED) as z:
            for i,p in enumerate(paths):
                key=q.clean(grid.item(i,1).text())+p.suffix
                if key.casefold() in seen:raise ValueError("Wpisz różne nazwy kopii.")
                seen.add(key.casefold());z.write(p,key)
        if save(d,'Kopie','.zip',buf.getvalue()):d.accept()
    box.addLayout(row(btn('Zaproponuj z treści',suggest,'Scan'),None,btn('Zapisz ZIP',export,'Save','go')))
    d.exec();d.deleteLater()

def clipboard(s):
    d=QDialog(s);d.setWindowTitle('Co zrobić ze schowkiem?');d.resize(540,370);box=QVBoxLayout(d)
    clip=QApplication.clipboard();m=clip.mimeData();image=clip.image();text=clip.text()
    box.addWidget(label('Narzędzia schowka','heading'))
    def run(k):
        d.accept()
        if k=='history':s.h.select(5);return
        if k=='screen':
            s.h.w.showMinimized()
            def take():
                screen=s.h.w.screen();im=screen.grabWindow(0).toImage();s.h.w.showNormal();s.h.w.raise_()
                if im.isNull():return notice(s,'Nie można pobrać zrzutu ekranu.')
                p=q.free_path(s.h.temp,'Ekran','.png')
                if im.save(str(p)):s.assign([p]);s.run('actions')
            QTimer.singleShot(500,take);return
        if k=='both':return s.paste()
        if k=='text':s.h.put_text(text);return
        if k=='mail':
            matches=re.findall(r'[\w.+-]+@[\w.-]+\.\w+|(?<!\d)(?:\+\d{2}[\s-]?)?(?:\d[\s-]?){8}\d(?!\d)',text)
            if not matches:raise ValueError("Brak telefonu lub adresu e-mail.")
            clip.setText('\n'.join(dict.fromkeys(matches)));return
        if k=='table':return table_review(s,text)
        if k=='study':
            from .school import study
            return study(s,text)
    if not image.isNull() or m and m.hasUrls():box.addWidget(btn('Wybierz działanie dla obrazu lub pliku',lambda:run('both'),'Image','go'))
    elif text:
        for t,k in [('Otwórz tekst do tłumaczenia lub streszczenia','text'),('Utwórz quiz','study'),('Tabela do arkusza','table'),('Skopiuj tylko telefony i adresy e-mail','mail')]:
            box.addWidget(btn(t,lambda k=k:run(k)))
    else:box.addWidget(label('Najpierw skopiuj plik, tekst lub obraz.','mini'))
    box.addWidget(btn('Zrób zrzut całego ekranu',lambda:run('screen'),'Scan'))
    box.addWidget(btn('Otwórz historię schowka',lambda:run('history'),'History'));d.exec();d.deleteLater()

def apply(s,k,paths,text):
    from .everyday import paths_for,read_for
    if k=='cv':
        from .atelier import launch
        return launch(s,True,text)
    if k=='clip':return clipboard(s)
    if k=='compare':
        from .pdf_compare import compare
        if not paths:paths=paths_for(s)
        if not paths:return
        if len(paths)>2 or any(p.suffix.lower()!='.pdf' for p in paths):raise ValueError('Wybierz dwa dokumenty PDF.')
        from wallfice.editors.files import read_file
        from wallfice.editors.pdf import reader
        first=read_file(paths[0]);reader(first)
        return compare(s,str(paths[1]) if len(paths)>1 else None,first)
    if not paths:paths=paths_for(s,k in ('scan','names','bill','check'))
    if not paths:return
    if k=='bill':return receipts(s,paths)
    if k=='names':return rename(s,paths)
    if k=='picture_table':return read_for(s,paths,lambda t:table_review(s,t))
    if k=='scan':
        if not all(p.suffix.lower() in q.PHOTOS for p in paths):raise ValueError("Dodaj zdjęcia dokumentów.")
        return comparison.run_job(s.h.w,s.h,'Skan A4',lambda c,p:handy.scan_pdf(paths,c.is_set,p),
                 lambda data:guarded(s,lambda:save(s,'Skan A4','.pdf',data))())
    if k=='check':
        d=QDialog(s);d.setWindowTitle("Przegląd przed wysłaniem");d.resize(730,560);box=QVBoxLayout(d)
        box.addWidget(label('Wykryte informacje','heading'));view=QPlainTextEdit();view.setReadOnly(True)
        box.addWidget(view)
        for file in paths:
            try:lines=handy.inspect(file)
            except Exception as e:lines=[file.name,'Błąd odczytu · '+str(e)[:150]]
            view.appendPlainText('\n'.join(lines)+'\n')
        box.addWidget(label("Przegląd jest częściowy. Nie wykrywa wszystkich danych prywatnych. Sprawdź treść, obrazy i załączniki.","mini",True))
        box.addLayout(row(None,btn("Zamknij",d.accept)));d.exec();d.deleteLater();return
    if len(paths)>1:raise ValueError('Wybierz jeden plik.')
    p=paths[0]
    if k=='improve':
        img=q.pic(p) if 'metadan' in intent.clean(text) else handy.enhance(p)
        return save(s,p.stem+' - kopia','.png',q.encode(img))
    if k=='recover':
        t=handy.restore(p)
        if not t.strip():raise ValueError("Nie udało się odczytać tekstu.")
        s.h.put_text(t);s.h.status.setText("Odzyskano fragmenty. Sprawdź kolejność i kompletność danych.");return
    if k=='pages':
        rows=q.pages([p])
        if len(rows)>80:raise ValueError("Wybierz dokument do 80 stron.")
        b=io.BytesIO();fmt='JPEG' if 'jpg' in text.lower() else 'PNG'
        with zipfile.ZipFile(b,'w') as z:
            for i,page in enumerate(rows):
                z.writestr(f'Strona-{i+1:03}.'+('jpg' if fmt=='JPEG' else 'png'),q.encode(q.page_image(page,1800),fmt))
                if b.tell()>180000000:raise ValueError('Podziel dokument na mniejsze części.')
        return save(s,p.stem+' - strony','.zip',b.getvalue())
    raise ValueError('Wybierz format wyniku.')

