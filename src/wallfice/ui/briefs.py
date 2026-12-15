"""Guided local work with a selection of source files. No persistent folder grant."""
from pathlib import Path
from .design.theme import bind as bind_theme
from PySide6.QtCore import Qt,QTimer
from PySide6.QtWidgets import (QWidget,QVBoxLayout,QHBoxLayout,QStackedWidget,QListWidget,QListWidgetItem,
    QCheckBox,QFileDialog,QScrollArea,QFormLayout,QPlainTextEdit,QFrame,QSplitter,QInputDialog,QAbstractItemView)
from .dom_widgets import row,label,btn,edit,card,combo,STYLE,notice,guarded,confirm,save
from . import comparison
from ..office import briefs as core,quick
from ..editors.files import DocumentDraft

def launch(start,paths,text,kind):
    old=start.windows.get('brief')
    if old:
        old.showNormal();old.raise_();old.activateWindow()
        if paths:old.add(paths)
        if text:old.request.setText(text)
        if old.kind.currentIndex()!=kind and not old.pending:old.kind.setCurrentIndex(kind)
        win=old
    else:
        win=start.open_window('brief',lambda:Workshop(start,kind,text))
        if paths:win.add(paths)
    start.assign([]);start.input.clear()
    return win

class Workshop(QWidget):
    def __init__(self,start,kind=0,text=''):
        super().__init__(start.h.w,Qt.Window);self.w=start.h.w;self.start=start;self.project=self.w.project
        self.setWindowTitle('Wallfice   /   Praca z dokumentami');self.setObjectName('dom')
        bind_theme(self,STYLE+"""QListWidget::item{padding:7px} QScrollArea{border:0;background:transparent}
          QPlainTextEdit{padding:7px;border-radius:6px;border:1px solid #d5e0e8;background:white;color:#163450}""")
        self.setAcceptDrops(True);self.resize(1040,710)
        self.files=[];self.items=[];self.picks=[];self.refs={};self.fields={};self.errors=[];self.pending=False;self.dirty=False
        lay=QVBoxLayout(self);lay.setContentsMargins(23,18,23,17);lay.setSpacing(12)
        self.kind=combo(core.KINDS);self.kind.setMinimumWidth(316);self.kind.setCurrentIndex(kind)
        self.step=label('','accent')
        lay.addLayout(row(label('Praca z dokumentami','heading'),None,self.step,self.kind))
        self.request=edit('Opisz cel, np. porównaj terminy płatności i zakres prac');self.request.setText(text)
        self.request.setMaxLength(800);lay.addWidget(self.request)
        self.stack=QStackedWidget();lay.addWidget(self.stack,1)
        self.pick_page();self.review_page()
        self.status=label('','mini',True);self.status.setMinimumHeight(36)
        self.prev=btn('Wróć do plików',self.back,'ChevronLeft')
        self.export=btn('Zapisz kopię',lambda:self.generate(False),'Save')
        self.next=btn('Dalej',self.advance,'ChevronRight','go')
        lay.addLayout(row((self.status,1),self.prev,self.export,self.next))
        self.law_mode=0;self.law_data=False;self.law_cache={};self.total_law=0
        self.refresh_law=QTimer(self);self.refresh_law.setSingleShot(True);self.refresh_law.timeout.connect(guarded(self,self.recount))
        self.last_kind=kind;self.kind.currentIndexChanged.connect(self.mode)
        self.tick=QTimer(self);self.tick.timeout.connect(self.guard);self.tick.start(460)
        self.mode()
    def pick_page(self):
        page=QWidget();h=QHBoxLayout(page);h.setContentsMargins(0,0,0,0);h.setSpacing(14)
        frame,v=card();h.addWidget(frame,3);panel,t=card();h.addWidget(panel,2)
        self.stack.addWidget(page)
        self.counter=label('','accent')
        v.addLayout(row(label('Materiały','title'),None,self.counter))
        self.deep=QCheckBox('Uwzględnij podfoldery przy dodawaniu');self.ocr=QCheckBox('Rozpoznaj tekst ze skanów (OCR)')
        v.addLayout(row(btn('Dodaj folder',self.folder,'FolderOpen','go'),btn('Dodaj pliki',self.pick_files,'Files'),None,btn('Wyczyść',self.clear)))
        v.addWidget(self.deep)
        self.list=QListWidget();self.list.setAccessibleName('Zaznacz pliki, które chcesz odczytać');self.list.itemChanged.connect(self.count)
        v.addWidget(self.list,1);v.addWidget(self.ocr)
        self.skipped=label('','mini',True);v.addWidget(self.skipped)
        t.addWidget(label('Jak to działa','title'))
        self.how=label('','',True);t.addWidget(self.how)
        t.addWidget(label('Wybór źródeł','accent'))
        t.addWidget(label('Możesz przeciągnąć pliki i foldery. Zaznacz do 50 plików, razem do 150 MB. Odczyt zaczyna się po kliknięciu przycisku na dole.','mini',True))
        t.addWidget(label('Odczyt lokalny','accent'))
        t.addWidget(label('Lista nie udziela stałego dostępu do folderu. Po otwarciu wyniku w edytorze jego treść trafi do szkiców projektu.','mini',True))
        t.addStretch();self.example=btn('Dodaj dwie wersje przykładowe',self.add_example,'Files');t.addWidget(self.example)
        self.blank=btn('Zacznij bez wzoru',self.empty);t.addWidget(self.blank)
    def review_page(self):
        split=QSplitter();self.stack.addWidget(split)
        frame,left=card();split.addWidget(frame);self.right,right=card();split.addWidget(self.right)
        split.setSizes([435,565]);split.setChildrenCollapsible(False)
        self.sources=combo([]);self.sources.setAccessibleName('Dokument źródłowy')
        left.addWidget(label('Sprawdź źródło','title'));left.addWidget(self.sources)
        self.search=edit('Znajdź w treści');self.search.setClearButtonEnabled(True);left.addWidget(self.search)
        self.lines=QListWidget();self.lines.setWordWrap(True);self.lines.setAccessibleName('Fragmenty dokumentu')
        self.lines.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff);left.addWidget(self.lines,1)
        self.where=label('','mini',True);left.addWidget(self.where)
        self.use=btn('Użyj fragmentu w polu…',self.use_line,'Copy');left.addWidget(self.use)
        self.summary=label('','accent',True);right.addWidget(self.summary)
        self.detail=btn('Zobacz rozbieżności i pominięcia',self.details,'FileSearch');right.addWidget(self.detail)
        self.view=QStackedWidget();right.addWidget(self.view,1)
        slide=QWidget();self.view.addWidget(slide);v=QVBoxLayout(slide);v.setContentsMargins(0,4,0,0)
        self.title=edit('Tytuł pokazu');self.title.setText('Przegląd dokumentów');self.title.setMaxLength(78)
        self.style=combo(['Bałtyk  •  zieleń i granat','Atrament  •  fiolet','Karmel  •  ciepłe barwy'])
        v.addWidget(self.title);v.addWidget(self.style)
        self.preview=QPlainTextEdit();self.preview.setReadOnly(True);v.addWidget(self.preview,1)
        v.addLayout(row(btn('Dobierz cytaty lokalnym AI',self.rank,'ListChecks'),btn('Przywróć wybór',self.auto)))
        v.addWidget(label('Jeden slajd na plik i od 1 do 3 fragmentów. Długie cytaty są skracane na slajdzie. Pełne zaznaczone fragmenty znajdziesz w notatkach.','mini',True))
        self.legal=QWidget();self.view.addWidget(self.legal);form=QVBoxLayout(self.legal);form.setContentsMargins(0,2,0,0)
        self.area=QScrollArea();self.area.setWidgetResizable(True);form.addWidget(self.area,1)
        self.digest=QPlainTextEdit();self.digest.setReadOnly(True);form.addWidget(self.digest,1)
        self.with_refs=QCheckBox('Dołącz wewnętrzną kartę kontroli z cytatami');form.addWidget(self.with_refs)
        self.law=btn('Co sprawdzić przed podpisaniem?',self.checks,'ListChecks');form.addWidget(self.law)
        self.sources.currentIndexChanged.connect(self.populate);self.search.textChanged.connect(self.filter)
        self.lines.itemChanged.connect(self.checked);self.lines.currentItemChanged.connect(self.show_location)
    def guard(self):
        if self.project!=self.w.project and not self.pending:self.dirty=False;self.close();return False
        return self.project==self.w.project
    def mode(self,*_):
        k=self.kind.currentIndex()
        if self.last_kind!=k and self.dirty and not confirm(self,'Zmiana rodzaju usunie poprawki w formularzu. Kontynuować?'):
            self.kind.blockSignals(True);self.kind.setCurrentIndex(self.last_kind);self.kind.blockSignals(False);return
        self.last_kind=k;self.blank.setVisible(k in (1,2));self.example.setVisible(k==3)
        self.how.setText(('Po odczycie wybierz cytaty do slajdów. Zobaczysz nazwy źródeł i różne wartości tych samych pól.' if not k else
            'Projekt do weryfikacji między przedsiębiorcami. Wybierasz źródła i potwierdzasz ustalenia. Wartości z jasno opisanych pól są propozycją. Inne rodzaje umów mogą wymagać odrębnych postanowień.'))
        if k==3:self.how.setText('Wczytaj umowę lub kilka wersji. Program automatycznie wskaże wybrane ryzyka, rozbieżności i pominięcia. Przy dwóch plikach porówna też kwoty, daty, procenty i okresy. Możesz zmienić rodzaj stron i zapisać osobny raport. To wstępna kontrola, bez wysyłania treści i bez gwarancji zgodności.')
        if self.stack.currentIndex():self.display()
        else:self.back()
    def back(self):
        self.stack.setCurrentIndex(0);self.step.setText('1 / 2   •   WYBÓR');self.prev.hide();self.export.hide();self.refresh_law.stop()
        self.next.setText('Odczytaj zaznaczone');self.count()
    def dragEnterEvent(self,e):
        if e.mimeData().hasUrls() and not self.pending:e.acceptProposedAction()
    def dropEvent(self,e):
        guarded(self,lambda:self.add([Path(x.toLocalFile()) for x in e.mimeData().urls() if x.isLocalFile()]))()
    def add(self,paths):
        if self.pending:return
        if self.stack.currentIndex():
            if self.dirty and not confirm(self,'Powrót do wyboru źródeł może zastąpić poprawki. Kontynuować?'):return
            self.back()
        arr,ignore=core.candidates(paths,self.deep.isChecked())
        for p in arr:
            if p in self.files:continue
            it=QListWidgetItem(p.name);it.setToolTip(str(p));it.setCheckState(Qt.Checked if len(self.files)<50 else Qt.Unchecked)
            self.files.append(p);self.list.addItem(it)
        self.skipped.setText(('Pominięto '+str(len(ignore))+' pozycji. '+', '.join(a for a,b in ignore[:3])) if ignore else '')
        self.skipped.setToolTip('\n'.join(f'{a} · {b}' for a,b in ignore[:100]));self.count()
    def folder(self):
        name=QFileDialog.getExistingDirectory(self,'Wskaż folder tylko do odczytu')
        if name:self.add([Path(name)])
    def add_example(self):
        base=Path(__file__).parents[1]/'resources'
        self.add([base/'Album-oferta.txt',base/'Album-projekt.txt'])
    def pick_files(self):
        names,_=QFileDialog.getOpenFileNames(self,'Wybierz materiały')
        if names:self.add(list(map(Path,names)))
    def clear(self):
        self.files=[];self.list.clear();self.skipped.clear();self.count()
    def selected(self):
        return [p for i,p in enumerate(self.files) if self.list.item(i).checkState()==Qt.Checked]
    def count(self,*_):
        n=len(self.selected());self.counter.setText(f'Wybrano {n} z {len(self.files)}')
        self.status.setText('DOCX, PDF, TXT, MD, XLSX, CSV, PPTX, JPG i PNG. Do 25 MB na plik.' if n<=50 else 'Ogranicz wybór do 50 plików.')
        self.next.setEnabled(0<n<=50 and not self.pending)
    def advance(self):
        if not self.stack.currentIndex():self.read()
        else:self.generate(True)
    def run(self,title,job,done):
        if self.pending:return
        if getattr(self.w,'ai_worker',None):raise ValueError('Poczekaj na zakończenie trwającej operacji.')
        self.stack.setEnabled(False);self.prev.setEnabled(False);self.request.setEnabled(False)
        self.pending=True;self.kind.setEnabled(False);self.next.setEnabled(False);self.export.setEnabled(False)
        def unlock():
            self.stack.setEnabled(True);self.prev.setEnabled(True);self.request.setEnabled(True)
            self.pending=False
            if not self.guard():return
            self.kind.setEnabled(True);self.export.setEnabled(True);self.next.setEnabled(True)
            if not self.stack.currentIndex():self.count()
        def finish(result):
            unlock()
            if self.guard():guarded(self,lambda:done(result))()
        try:
            comparison.run_job(self.w,self,title,job,finish)
            worker=getattr(self.w,'ai_worker',None)
            if worker:worker.finished.connect(lambda:QTimer.singleShot(0,lambda:unlock() if self.pending else None))
            else:unlock()
        except BaseException:unlock();raise
    def read(self):
        paths=self.selected();ocr=self.ocr.isChecked()
        if self.dirty and not confirm(self,'Odczytać ponownie i zastąpić poprawki w formularzu?'):return
        def done(data):
            sources,errors=data
            if not sources:raise ValueError('Nie odczytano dokumentów.\n'+'\n'.join(a+' · '+b for a,b in errors[:6]))
            self.items=sources;self.errors=errors;self.display()
        self.run('Odczyt materiałów',lambda c,r:core.read(paths,c.is_set,r,ocr),done)
    def empty(self):
        if self.dirty and not confirm(self,'Zacząć od pustego formularza?'):return
        self.items=[];self.errors=[];self.display()
    def display(self):
        k=self.kind.currentIndex();self.dirty=False
        self.law_cache={};self.law_mode=0;self.law_data=False
        if k in (0,3) and not self.items:self.back();return
        self.stack.setCurrentIndex(1);self.view.setCurrentIndex(int(bool(k)))
        self.step.setText('2 / 2   •   PRZEGLĄD');self.prev.show();self.export.show()
        self.next.setText('Przejrzyj uwagi' if k==3 else 'Otwórz w edytorze');self.export.setText('Zapisz raport' if k==3 else 'Zapisz kopię');self.next.setEnabled(True)
        self.picks=[core.choose(s,self.request.text()) for s in self.items]
        self.refs={};self.fields={}
        self.diff=core.differences(self.items)
        warnings=sum(len(s.warnings) for s in self.items)+len(self.errors)
        self.summary.setText(f'Źródła  {len(self.items)}     /     Różne wartości  {len(self.diff)}     /     Pominięcia  {warnings}')
        self.detail.setVisible(bool(warnings or self.diff));self.use.setVisible(bool(k in (1,2) and self.items))
        self.with_refs.setChecked(False)
        self.sources.blockSignals(True);self.sources.clear()
        for i,s in enumerate(self.items,1):self.sources.addItem(f'{i:02}   ·   {s.name}')
        self.sources.blockSignals(False);self.search.clear()
        self.stack.widget(1).widget(0).setVisible(bool(self.items))
        self.digest.setVisible(k==3);self.area.setVisible(k!=3);self.with_refs.setVisible(k!=3)
        if k in (1,2):
            self.with_refs.setChecked(False)
            widget=QWidget();form=QFormLayout(widget);form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
            form.setRowWrapPolicy(QFormLayout.WrapAllRows)
            for key in (core.LICENSE if k==2 else core.SERVICE):
                title=core.party(k,key);candidates=core.options(self.items,key)
                field=edit(core.HINT[key]);field.setAccessibleName(title);field.setMaxLength(1800)
                if candidates and key not in self.diff:
                    s,i,r=candidates[0]
                    if len(r.value)<=1800:field.setText(r.value);self.refs[key]=(s,i);field.setToolTip(s.name+'  /  '+r.label+'\n'+r.text)
                if key in self.diff:field.setPlaceholderText('Różne wartości · wybierz źródło lub wpisz ustalenie')
                b=btn('Źródła…' if candidates else 'Wpisz…',lambda key=key:self.fill(key))
                field.textChanged.connect(lambda *_:self.changed());self.fields[key]=field
                form.addRow(label(title,'accent'),row((field,1),b))
            self.area.setWidget(widget)
        else:
            if len(self.items)>1:self.title.setText('Przegląd umów' if 'umow' in core.clean(self.request.text()) else 'Przegląd dokumentów')
            elif self.items:self.title.setText(self.items[0].path.stem[:78])
        self.populate()
        self.status.setText('Projekt wymaga weryfikacji. Puste pola pozostaną oznaczone.' if k else 'Przejrzyj wybór w każdym pliku. Zaznaczenie wiersza zmienia treść pokazu.')
        if k:self.recount()
    def changed(self):
        self.dirty=True;self.refresh_law.start(380)
    def populate(self,*_):
        i=self.sources.currentIndex();self.lines.blockSignals(True);self.lines.clear();self.where.clear()
        if i>=0:
            s=self.items[i]
            for j,r in enumerate(s.lines):
                it=QListWidgetItem(core.short(r.text,115));it.setToolTip(r.label+'\n'+r.text[:1500]);it.setData(Qt.UserRole,j)
                if not self.kind.currentIndex():it.setCheckState(Qt.Checked if j in self.picks[i] else Qt.Unchecked)
                self.lines.addItem(it)
        self.lines.blockSignals(False);self.filter();self.show_slide()
    def filter(self,*_):
        i=self.sources.currentIndex()
        if i<0:return
        term=core.clean(self.search.text())
        for j,r in enumerate(self.items[i].lines):self.lines.item(j).setHidden(bool(term and term not in core.clean(r.text)))
    def show_location(self,it,*_):
        if it:
            q=self.items[self.sources.currentIndex()].lines[it.data(Qt.UserRole)]
            self.where.setText(q.label+'   ·   '+core.short(q.text,130))
    def show_slide(self):
        i=self.sources.currentIndex()
        if i<0 or self.kind.currentIndex():return
        s=self.items[i];self.preview.setPlainText(f'SLAJD  {i+2}   /   {len(self.items)+2}\n\n'+s.name+'\n\n'+'\n\n'.join(s.lines[j].text for j in self.picks[i])[:4000])
    def checked(self,it):
        i=self.sources.currentIndex();j=it.data(Qt.UserRole);ids=self.picks[i]
        if it.checkState()==Qt.Checked and j not in ids:
            if len(ids)>=3:
                self.lines.blockSignals(True);it.setCheckState(Qt.Unchecked);self.lines.blockSignals(False)
                self.status.setText('Limit trzech cytatów. Najpierw odznacz jeden z nich.');return
            ids.append(j)
        elif it.checkState()!=Qt.Checked and j in ids:ids.remove(j)
        self.dirty=True;self.show_slide()
    def auto(self):
        i=self.sources.currentIndex();self.picks[i]=core.choose(self.items[i],self.request.text());self.populate()
    def rank(self):
        i=self.sources.currentIndex();s=self.items[i];query=self.request.text()
        home=self.w.store.home
        if not comparison.model_path(home).is_file():
            comparison.settings(self.w)
            if not comparison.model_path(home).is_file():return
        def job(c,r):
            core.fresh([s])
            with comparison.server(home,c,r) as engine:return core.ranked(engine,s,query)
        def done(ids):
            self.picks[i]=ids;self.populate();self.dirty=True
            self.status.setText('Model wskazał fragmenty z bieżącego pliku. Sprawdź propozycję.')
        self.run('Dobór cytatów',job,done)
    def set_field(self,key,s,i):
        r=s.lines[i];value=r.value or r.text
        if len(value)>1800:raise ValueError('Fragment ma ponad 1800 znaków. Wpisz krótszą treść.')
        self.fields[key].setText(value);self.fields[key].setToolTip(s.name+'  /  '+r.label+'\n'+r.text[:1800])
        self.refs[key]=(s,i);self.dirty=True;self.fields[key].setFocus();self.area.ensureWidgetVisible(self.fields[key])
    def use_line(self):
        i=self.sources.currentIndex();it=self.lines.currentItem()
        if i<0 or not it:raise ValueError('Wskaż fragment na liście.')
        s=self.items[i];j=it.data(Qt.UserRole)
        names=[core.party(self.kind.currentIndex(),k) for k in self.fields];keys=list(self.fields);key=s.lines[j].field
        name,ok=QInputDialog.getItem(self,'Fragment dokumentu','Wybierz pole',names,keys.index(key) if key in keys else 0,False)
        if ok:self.set_field(keys[names.index(name)],s,j)
    def fill(self,key):
        choices=core.options(self.items,key);name=core.party(self.kind.currentIndex(),key)
        opts=[f'{j+1}. {core.short(r.value,68)}  /  {s.name}  ·  {r.label}' for j,(s,i,r) in enumerate(choices)]+['Wpisz samodzielnie…']
        if choices:
            option,ok=QInputDialog.getItem(self,name,'Wybierz wartość',opts,0,False)
            if not ok:return
            if option!=opts[-1]:
                s,i,_=choices[opts.index(option)];self.set_field(key,s,i);return
        text,ok=QInputDialog.getMultiLineText(self,name,core.HINT[key],self.fields[key].text())
        if ok:
            if len(text)>1800:raise ValueError('Limit pola to 1800 znaków.')
            self.fields[key].setText(' '.join(text.splitlines()));self.fields[key].setToolTip('Wpis własny');self.refs.pop(key,None);self.dirty=True
    def details(self):
        rows=[a+' • '+b for a,b in self.errors]
        rows.extend(s.name+' • '+note for s in self.items for note in s.warnings)
        for k in self.diff:
            rows.append('\n'+core.NAMES[k])
            rows.extend(s.name+' • '+r.label+' • '+core.short(r.value,100) for s,i,r in core.options(self.items,k))
        from PySide6.QtWidgets import QDialog
        d=QDialog(self);d.setWindowTitle('Rozbieżności i pominięcia');v=QVBoxLayout(d);d.resize(700,460)
        out=QPlainTextEdit();out.setReadOnly(True);out.setPlainText('\n'.join(rows));v.addWidget(out);v.addWidget(btn('Zamknij',d.accept));d.exec()
    def values(self):return {k:f.text().strip() for k,f in self.fields.items()}
    def recount(self):
        if not self.stack.currentIndex() or not self.kind.currentIndex() or self.pending:return
        from .law_review import results
        found=results(self,self.law_mode,self.law_data)
        self.total_law=len(found)
        urgent=sum(f.level==0 for f in found)
        self.law.setText(f'Kontrola PL   •   Uwagi  {len(found)}   /   Pilne  {urgent}')
        self.status.setText('Wstępny przegląd tekstu. Kliknij Kontrola PL, by zobaczyć cytaty i przepisy. Brak uwag nie potwierdza zgodności.')
        if self.kind.currentIndex()==3:
            self.digest.setPlainText('\n\n'.join('  ·  '.join(x for x in (f.title,f.file,f.where) if x) for f in sorted(found,key=lambda f:f.level)) or 'Brak dopasowań. Sprawdź kompletność dokumentu i wybór rodzaju stron.')
    def checks(self,proceed=False,export=False):
        from .law_review import check
        return check(self,proceed,export)
    def generate(self,open_editor):
        k=self.kind.currentIndex()
        if k==3:return self.checks(export=not open_editor)
        if k and not self.checks(proceed=True):return
        if (self.errors or any(s.warnings for s in self.items)) and not confirm(self,'Części materiałów nie odczytano. Sprawdź listę pominięć. Kontynuować z dostępnymi fragmentami?'):return
        if not self.guard():return
        title=core.KINDS[k]+' – projekt' if k else self.title.text().strip() or 'Przegląd dokumentów'
        args=(k,list(self.items),[list(p) for p in self.picks],title,self.style.currentIndex(),self.values(),dict(self.refs),self.with_refs.isChecked())
        def done(data):
            if open_editor:
                kind='docx' if k else 'pptx'
                draft=DocumentDraft(self.w.store,self.project,kind,title,data)
                self.dirty=False;self.hide();self.w.dom.change(False,False)
                self.w.office.simple.open_saved(kind,draft.id)
                self.w.raise_();self.w.activateWindow();self.close()
            else:
                p=save(self,quick.clean(title),'.docx' if k else '.pptx',data)
                if p:self.status.setText(('Sprawdzono pola DOCX i zapisano • ' if k else 'Zapisano kopię • ')+str(p));self.dirty=False
        self.run('Tworzenie i ponowny odczyt',lambda c,r:core.produce(*args),done)
    def closeEvent(self,e):
        if self.pending:e.ignore();return
        if self.dirty and not confirm(self,'Zamknąć bez zapisania zmian w kreatorze?'):e.ignore();return
        self.tick.stop();super().closeEvent(e)

