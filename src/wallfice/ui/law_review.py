"""Read-only local report for the document wizard and the live Word editor."""
from .design.theme import bind as bind_theme
from PySide6.QtCore import Qt,QUrl
from PySide6.QtGui import QDesktopServices,QColor
from PySide6.QtWidgets import (QCheckBox,QDialog,QListWidget,QListWidgetItem,
    QPlainTextEdit,QSplitter,QVBoxLayout,QWidget)
from .dom_widgets import row,label,btn,edit,card,combo,STYLE,guarded,save
from ..office import law_pl as pl, briefs

class Review(QDialog):
    def __init__(self,parent,review,docs,jump,mode=0,dpa=False,proceed=False):
        super().__init__(parent)
        self.review=review;self.docs=docs;self.jump=jump;self.rows=[]
        self.setObjectName('dom')
        self.setWindowTitle('Wallfice   /   Kontrola umowy')
        bind_theme(self,STYLE+"""
            QDialog#dom{background:#f1f5f8}
            QPlainTextEdit{border:none;background:white;padding:2px;font-size:15px}
            QListWidget::item{padding:10px 6px}
            QSplitter::handle{background:transparent}
        """)
        self.resize(1020,680)
        v=QVBoxLayout(self);v.setContentsMargins(21,17,21,17);v.setSpacing(10)
        self.head=label('','accent')
        v.addLayout(row(label('Kontrola umowy','heading'),None,self.head))
        self.mode=combo(pl.MODES);self.mode.setCurrentIndex(mode)
        self.dpa=QCheckBox('Sprawdź powierzenie danych');self.dpa.setChecked(dpa)
        v.addLayout(row('Strony',(self.mode,1),self.dpa))
        self.search=edit('Filtruj po pliku, fragmencie lub przepisie');self.search.setClearButtonEnabled(True)
        self.filters=combo(['Wszystkie uwagi',*pl.LEVELS])
        v.addLayout(row((self.search,3),(self.filters,2)))
        body=QSplitter();self.lst=QListWidget();self.lst.setWordWrap(True)
        self.lst.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        body.addWidget(self.lst);frame,right=card();body.addWidget(frame)
        body.setSizes([365,595]);body.setChildrenCollapsible(False);v.addWidget(body,1)
        self.title=label('','title',True);self.detail=QPlainTextEdit();self.detail.setReadOnly(True)
        self.basis=label('','accent',True);right.addWidget(self.title);right.addWidget(self.detail,1)
        right.addWidget(self.basis)
        self.link=btn('Otwórz akt prawny',self.open_act,'BookOpen')
        self.locate=btn('Pokaż w tekście',self.locate_row,'FileSearch')
        right.addLayout(row(self.link,None,self.locate))
        v.addWidget(label(pl.LIMITS,'mini',True))
        self.out=btn('Zapisz raport',self.export,'Save')
        self.close_btn=btn('Wróć' if proceed else 'Zamknij',self.reject)
        menu=row(self.out,btn('Zakres i źródła',self.info),None,self.close_btn)
        self.proceed=btn('Utwórz szkic',self.accept,'FileText','go') if proceed else None
        if self.proceed:menu.addWidget(self.proceed)
        v.addLayout(menu)
        self.mode.currentIndexChanged.connect(guarded(self,self.update_report))
        self.dpa.toggled.connect(guarded(self,self.update_report))
        self.lst.currentRowChanged.connect(self.render)
        self.lst.itemActivated.connect(guarded(self,self.locate_row))
        self.search.textChanged.connect(self.narrow);self.filters.currentIndexChanged.connect(self.narrow)
        self.update_report()
        from PySide6.QtWidgets import QPushButton
        for button in self.findChildren(QPushButton):button.setAutoDefault(False);button.setDefault(False)
    def update_report(self):
        self.rows=[];self.narrow();self.out.setEnabled(False);self.out.setText('Zapisz raport')
        if self.proceed:self.proceed.setEnabled(False)
        self.rows=sorted(self.review(self.mode.currentIndex(),self.dpa.isChecked()),key=lambda f:f.level)
        self.out.setEnabled(True);self.narrow()
        if self.proceed:
            self.proceed.setText('Utwórz szkic mimo uwag' if self.rows else 'Utwórz szkic')
            self.proceed.setEnabled(True)
    def narrow(self,*_):
        self.lst.blockSignals(True);self.lst.clear();self.lst.blockSignals(False);t=briefs.clean(self.search.text());level=self.filters.currentIndex()-1
        for i,f in enumerate(self.rows):
            if (level>=0 and f.level!=level) or (t and t not in briefs.clean(f.text())):continue
            item=QListWidgetItem(f.title+'\n'+pl.LEVELS[f.level]+'  ·  '+briefs.short(f.file or 'Porównanie',36))
            item.setData(Qt.UserRole,i)
            item.setForeground(QColor(('#963c21','#194059','#49687d')[f.level]));self.lst.addItem(item)
        self.head.setText(f'Widoczne  {self.lst.count()} z {len(self.rows)}      /      Pilne  {sum(f.level==0 for f in self.rows)}')
        if self.lst.count():self.lst.setCurrentRow(0)
        else:self.render()
    def current(self):
        it=self.lst.currentItem()
        i=it.data(Qt.UserRole) if it else None
        return self.rows[i] if isinstance(i,int) and 0<=i<len(self.rows) else None
    def render(self,*_):
        f=self.current()
        self.title.setText(f.title if f else ('Brak dopasowań do filtra' if self.rows else 'Brak sygnałów w zakresie reguł'))
        self.detail.setPlainText('\n\n'.join(v for v in (f.file+'   '+f.where,'„'+f.quote+'”' if f.quote else '',f.why) if v.strip()) if f else
            ('Wyczyść filtr, aby zobaczyć pozostałe uwagi.' if self.rows else 'Wynik nie potwierdza zgodności z prawem. Sprawdź nazwiska i umocowanie stron, kwoty, terminy, zakres świadczeń, sankcje, prawa, wypowiedzenie i załączniki.\n\n'+pl.SCOPE))
        self.basis.setText(f.basis if f else pl.EDITION)
        self.link.setEnabled(bool(f and f.url));self.locate.setEnabled(bool(f and (f.row>=0 or f.field)))
        self.locate.setText('Pokaż w formularzu' if f and f.index<0 and f.field else 'Pokaż w tekście')
    def open_act(self):
        f=self.current()
        if f and f.url and not QDesktopServices.openUrl(QUrl(f.url)):raise ValueError('Otwórz adres w przeglądarce\n'+f.url)
    def locate_row(self):
        f=self.current()
        if f and (f.row>=0 or f.field):
            self.reject();self.jump(f)
    def export(self):
        raw=pl.report(self.rows,self.docs,self.mode.currentIndex(),self.dpa.isChecked())
        if save(self,'Kontrola-umowy-wewnetrzna','.html',raw):self.out.setText('Zapisano raport')
    def info(self):
        d=QDialog(self);d.setWindowTitle('Zakres kontroli');d.resize(665,485)
        v=QVBoxLayout(d);area=QPlainTextEdit();area.setReadOnly(True)
        area.setPlainText(pl.EDITION+'\n\n'+pl.SCOPE+'\n\nDla każdej reguły pokazujemy pierwszy przykład w danym pliku. Filtry zmieniają widok. Zapisany raport zawiera wszystkie uwagi oraz cytaty. Chroń go jak umowę.\n\n'+self.docs+'\n\n'+'\n\n'.join(n+'\n'+url for n,url in pl.ACTS.values()))
        v.addWidget(area);v.addWidget(btn('Zamknij',d.accept));d.exec()

def from_word(e):
    from ..editors import word
    e.commit()
    lines=[briefs.parse(word.text(p),'Akapit '+str(i+1)) for i,p in enumerate(e.paras)]
    if sum(len(r.text) for r in lines)>600000:raise ValueError('Przejrzyj umowę w częściach do 600 tys. znaków.')
    d=Review(e,lambda mode,dpa:pl.scan(lines,'Bieżąca treść',0,mode,dpa),
             'Tekst otwarty w edytorze • '+str(len(lines))+' akapitów. Pominięto usunięcia i obiekty rysunkowe.',
             lambda f:e.goto_paragraph(f.row))
    d.exec();d.deleteLater()

def materials(w):
    return '\n'.join(f'{i+1:02} · {s.name}  /  SHA-256 {s.digest}' for i,s in enumerate(w.items))

def results(w,mode,dpa):
    k=w.kind.currentIndex()
    if getattr(w,'law_cache',None) is None:w.law_cache={}
    key=mode,dpa
    if key not in w.law_cache:
        w.law_cache[key]=pl.source_review(w.items,w.errors,mode,dpa)
    return w.law_cache[key]+(pl.project(k,w.values(),w.items,mode,dpa) if k in (1,2) else [])

def check(w,proceed=False,export=False):
    if not w.guard():return False
    briefs.fresh(w.items)
    def jump(f):
        if f.index>=0:
            w.search.clear();w.sources.setCurrentIndex(f.index);w.lines.setCurrentRow(f.row)
            w.lines.scrollToItem(w.lines.item(f.row));w.lines.setFocus()
        elif f.field in w.fields:
            field=w.fields[f.field];w.area.ensureWidgetVisible(field);field.setFocus();field.selectAll()
    docs=materials(w)
    if w.kind.currentIndex() in (1,2):
        docs='Formularz • '+w.kind.currentText()+'\n'+docs
    d=Review(w,lambda m,a:results(w,m,a),docs,jump,w.law_mode,w.law_data,proceed)
    if export:
        d.export();d.deleteLater();return False
    ok=d.exec()
    w.law_mode=d.mode.currentIndex();w.law_data=d.dpa.isChecked()
    d.deleteLater();w.recount()
    return bool(ok and w.guard())
