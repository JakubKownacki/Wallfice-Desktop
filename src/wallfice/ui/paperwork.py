from pathlib import Path
from PySide6.QtWidgets import QDialog,QVBoxLayout,QTableWidget,QTableWidgetItem,QFileDialog,QPlainTextEdit,QListWidget,QHBoxLayout,QAbstractItemView
from PySide6.QtCore import Qt
from .dom_widgets import row,label,btn,save,confirm,guarded,notice
from . import comparison
from wallfice.office import planner,personal,paperwork as pw,organizer
def reviewed(s,rows,calendar=None):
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
    if calendar is not None:
        v.addWidget(label('Po zapisie XLSX pokażę wybrane dokumenty w kalendarzu. Zatwierdzisz terminy osobno.','mini',True))
    def finish():
        if not save(dlg,'Rachunki','.xlsx',pw.workbook(values())):return
        dlg.accept()
        if calendar is not None:
            checked=[calendar[i] for i in range(len(rows)) if t.item(i,0).checkState()==Qt.Checked]
            from .agenda import Agenda
            window=s.open_window('agenda',lambda:Agenda(s))
            candidates=[(path,*event) for path,events in checked for event in events]
            if candidates:window.proposals(candidates)
            else:notice(window,'Arkusz zapisany. Brak jednoznacznych terminów płatności. Dodaj termin ręcznie.')
    v.addLayout(row(btn('Anuluj',dlg.reject),None,btn('Zapisz XLSX',finish,'Save','go')));dlg.exec();dlg.deleteLater()
def bills(s,paths,text):
    if not paths:
        root=QFileDialog.getExistingDirectory(s,'Wskaż folder rachunków. Odczyt obejmie pliki w folderze bez podfolderów.')
        if not root:return
        paths=[p for p in personal.files(organizer.check_root(s.store,Path(root))) if p.suffix.lower() in ('.pdf','.txt','.docx','.jpg','.png','.jpeg')]
    if len(paths)>100:raise ValueError('Zaznacz do 100 rachunków.')
    from ..office.intent import clean
    import re
    period=pw.month(text)
    with_dates=bool(re.search(r'termin|kalendar|przypomn',clean(text)) and not re.search(r'\b(?:bez|nie|pomin)\b',clean(text)))
    calendar={}
    def job(cancel,p):
        found=[]
        for path in paths:
            if cancel.is_set():raise InterruptedError('Anulowano.')
            p('Odczytuję  ·  '+path.name)
            try:
                raw=personal.text_from(path,cancel.is_set)
                r=pw.bill(path,raw,period)
                if with_dates and r:
                    events=[event for event in planner.candidates(raw) if re.search(r'platnos|zaplac|zaplata|uregulow|wplac',clean(event[2])) and 'wystawi' not in clean(event[2])]
                    calendar[id(r)]=(str(path),events)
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
        reviewed(s,rows,[calendar.get(id(r),('',[])) for r in rows] if with_dates else None)
    comparison.run_job(s.h.w,s.h,'Zestawienie rachunków',job,lambda rows:guarded(s,lambda:choose(rows))())
def compare(s,paths):
    if len(paths)!=2:paths=list(map(Path,QFileDialog.getOpenFileNames(s,'Wybierz dwie wersje','','Pisma (*.docx)')[0]))
    if len(paths)!=2:return
    changes=pw.compare_parts(paths)
    d=QDialog(s);d.setWindowTitle('Porównaj pisma  ·  tekst i tabele');d.resize(970,595);v=QVBoxLayout(d)
    v.addWidget(label(f'Różnice w treści  ·  {len(changes)}','title'))
    v.addWidget(label(pw.SCOPE,'mini',True))
    if not changes:v.addWidget(label('Brak różnic w sprawdzonym zakresie.','accent',True))
    ls=QListWidget();ls.setMaximumHeight(160);v.addWidget(ls);pair=QHBoxLayout();v.addLayout(pair)
    fields=[]
    for path in paths:
        col=QVBoxLayout();col.addWidget(label(path.name,'accent'));t=QPlainTextEdit();t.setReadOnly(True);col.addWidget(t);pair.addLayout(col);fields.append(t)
    for name,i,j,old,new in changes:ls.addItem(f'{name}   ·   akapity {i} / {j}     '+(old or new)[:75])
    def display(n):
        if n>=0:
            for t,txt in zip(fields,changes[n][3:]):t.setPlainText(txt)
    ls.currentRowChanged.connect(display);ls.setCurrentRow(0)
    def export():
        result=save(d,'Porównanie','.docx',pw.report(paths,changes))
        if result:s.h.w.notify(f'Zapisano raport · {result} · {result.stat().st_size} B')
    v.addLayout(row(btn('Zapisz raport DOCX',export,'Save','go'),None))
    v.addLayout(row(btn('Otwórz pierwsze',lambda:(d.accept(),s.h.editor(paths[0]))),btn('Otwórz drugie',lambda:(d.accept(),s.h.editor(paths[1]))),None,btn('Zamknij',d.accept)))
    d.exec();d.deleteLater()
def mailing(s,paths):
    from PySide6.QtWidgets import QComboBox,QCheckBox
    from ..editors.files import read_file
    from hashlib import sha256
    paths=list(map(Path,paths))
    if any(p.suffix.lower() not in ('.docx','.xlsx') for p in paths) or any(
            sum(p.suffix.lower()==ext for p in paths)>1 for ext in ('.docx','.xlsx')):
        raise ValueError('Wskaż tylko jeden szablon DOCX i jedną listę XLSX.')
    def one(ext,title):
        path=next((x for x in paths if x.suffix.lower()==ext),None)
        if path:return path
        selected=QFileDialog.getOpenFileName(s,title,'',f'Pliki (*{ext})')[0]
        if selected:return Path(selected)
    doc=one('.docx','Wybierz szablon pisma')
    if not doc:return
    book=one('.xlsx','Wybierz listę adresatów')
    if not book:return
    initial=tuple(sha256(read_file(p)).digest() for p in (doc,book))
    names=pw.sheets(book)
    d=QDialog(s);d.setWindowTitle('Korespondencja seryjna');d.resize(740,550);v=QVBoxLayout(d)
    v.addWidget(label(f'Szablon   ·   {doc}\nLista   ·   {book}','mini',True))
    choice=QComboBox()
    choice.setAccessibleName('Arkusz adresatów')
    choice.addItem('Wybierz arkusz adresatów…',None)
    for name,visible in names:
        choice.addItem(name if visible else name+'  ·  ukryty',name)
        if not visible:choice.model().item(choice.count()-1).setEnabled(False)
    if len(names)==1 and names[0][1]:choice.setCurrentIndex(1)
    v.addWidget(choice)
    v.addWidget(label('Dopasuj nazwy pól do nagłówków pierwszego wiersza. Nazwy umieść w podwójnych nawiasach klamrowych. '
                      'Wybierz do 200 odbiorców. Dla każdej osoby powstanie osobne pismo w archiwum. Program niczego nie wysyła.','mini',True))
    plain=QCheckBox('Uproszczony tekst zamiast kopii szablonu')
    pdf=QCheckBox('Dołącz do każdego DOCX również wydruk PDF')
    v.addWidget(plain);v.addWidget(pdf)
    note=label('','mini',True);v.addWidget(note)
    body=QPlainTextEdit();body.setAccessibleName('Treść uproszczonego pisma');v.addWidget(body)
    body.setPlainText('\n'.join(pw.paragraphs(doc)))
    def mode():
        body.setVisible(plain.isChecked())
        text=('Tylko akapity i tekst tabel. Usunięte zostaną style, obrazy, układ, nagłówki i stopki.'
              if plain.isChecked() else 'Zachowamy układ DOCX. Sprawdź, czy szablon nie zawiera prywatnych danych i pól automatycznych.')
        if pdf.isChecked():text+=' Wydruk PDF może mieć inny podział stron i rozmieszczenie obrazów. Sprawdź go przed użyciem.'
        note.setText(text)
    plain.toggled.connect(mode);pdf.toggled.connect(mode);mode()
    project=s.h.w.project
    def preview():
        column=choice.currentData()
        if column is None:raise ValueError('Wybierz widoczny arkusz adresatów.')
        plan=pw.prepare_letters(doc,book,column,simple_text=body.toPlainText() if plain.isChecked() else None)
        if plan.digests!=initial:
            raise ValueError('Zmieniono pliki. Zamknij okno i wczytaj je ponownie.')
        add_pdf=pdf.isChecked()
        p=QDialog(d);p.setWindowTitle('Zatwierdź odbiorców i treść');p.resize(820,525);box=QVBoxLayout(p)
        box.addWidget(label(f'{plan.sheet}   ·   Odbiorcy {len(plan.rows)}   ·   Pliki {len(plan.rows)*(1+add_pdf)}','title',True))
        box.addWidget(label('   ·   '.join('{{'+k+'}} → '+k for k in plan.fields),'mini',True))
        box.addWidget(label(note.text(),'mini',True))
        bar=QHBoxLayout();box.addLayout(bar,1)
        for i in dict.fromkeys((0,len(plan.rows)-1)):
            col=QVBoxLayout();bar.addLayout(col)
            col.addWidget(label('Pierwsze pismo' if not i else 'Ostatnie pismo','accent'))
            t=QPlainTextEdit();t.setReadOnly(True);t.setPlainText(plan.preview(i));col.addWidget(t)
        box.addLayout(row(btn('Wróć',p.reject),None,btn('Zatwierdź i przygotuj ZIP',p.accept,'FileStack','go')))
        accepted=p.exec();p.deleteLater()
        if not accepted:return
        plan.verify()
        if project!=s.h.w.project:raise ValueError('Zmieniono projekt. Ponów polecenie.')
        d.accept()
        def job(cancel,progress):
            return plan.archive(pdf=add_pdf,cancel=cancel.is_set,
                    progress=lambda i,n:progress(f'Pismo {i} z {n} · {plan.sheet}'))
        def done(data):
            if project!=s.h.w.project:raise ValueError('Zmieniono projekt. Ponów polecenie.')
            plan.verify()
            result=save(s,'Pisma','.zip',data)
            if result:s.h.w.notify(f'Zapisano {len(plan.rows)} pism · {result} · {result.stat().st_size} B')
        comparison.run_job(s.h.w,s.h,'Korespondencja seryjna',job,lambda raw:guarded(s,lambda:done(raw))())
    v.addLayout(row(btn('Anuluj',d.reject),None,btn('Sprawdź pisma',preview,'Eye','go')))
    d.exec();d.deleteLater()
