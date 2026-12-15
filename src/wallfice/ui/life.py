"""Tools built on the project, calendar and draft stores of Wallfice."""
import json,uuid
from pathlib import Path
from .design.theme import bind as bind_theme
from PySide6.QtWidgets import (QPlainTextEdit,QListWidgetItem,QAbstractItemView,QInputDialog,
                                QSplitter,QTabWidget,QCheckBox)
from PySide6.QtGui import QIcon
from PySide6.QtCore import QTimer
from .dom_widgets import *
from .comparison import run_job
from ..office import life,hub,versions,planner,quick

NAMES={'casepack':'Teczka na sprawę','devices':'Domowa gwarancja','subs':'Moje abonamenty',
       'outbox':'Co wysyłam?','memories':'Wspomnienia','trace':'Oś czasu zmian'}

def open_tool(s,k,text,paths):
    win=s.open_window(k,lambda:Timeline(s) if k=='trace' else Files(s,k))
    if k=='trace':win.reload()
    elif paths:win.add(paths);s.assign([])
    s.input.clear()
    return win

class Tool(QWidget):
    def __init__(self,start,k):
        super().__init__(start.h.w,Qt.Window);self.s=start;self.k=k;self.w=start.h.w
        self.project=self.w.project;self.store=start.store
        self.setWindowTitle('Wallfice   /   '+NAMES[k]);self.resize(1040,680)
        self.setObjectName('dom');bind_theme(self,STYLE);lay=QVBoxLayout(self)
        self.top=row(label(NAMES[k],'heading'),None);lay.addLayout(self.top)
        body=QSplitter();lay.addWidget(body,1)
        for key in ('left','right'):
            box,v=card();body.addWidget(box);setattr(self,key,v)
        body.setSizes([490,530]);body.setChildrenCollapsible(False)
        self.foot=label('','mini',True);lay.addWidget(self.foot)
        self.guard=QTimer(self);self.guard.timeout.connect(self.verify);self.guard.start(350)
    def verify(self):
        if self.project!=self.w.project:self.close();return False
        return True
    def job(self,title,job,done):
        def finish(result):
            if self.verify():guarded(self,lambda:done(result))()
        run_job(self.w,self,title,job,finish)
    def output(self,ext,job):
        path,_=QFileDialog.getSaveFileName(self,'Nowa kopia',str(quick.free_path(folder(),NAMES[self.k],ext)),'Plik (*'+ext+')')
        if not path:return
        p=Path(path if path.lower().endswith(ext) else path+ext)
        if p.exists():raise ValueError('Wybierz nową nazwę pliku.')
        def write(cancel,progress):
            data=job(cancel,progress)
            if not cancel.is_set():
                quick.write_new(p,data)
                return len(data)
        def done(size):
            self.foot.setText(f'Zapisano {size/1e6:.2f} MB   ·   {p}')
            life.journal(self.store,self.project,'Eksport · '+p.name)
            if confirm(self,'Zapisano nowy plik. Pokazać folder?'):reveal(p)
        self.job('Zapis kopii',write,done)

class Files(Tool):
    def __init__(self,s,k):
        super().__init__(s,k)
        self.persistent=k in ('casepack','devices','subs');self.mem=k=='memories'
        self.top.addWidget(btn('Dodaj pliki',self.pick,'FolderOpen','go'))
        if self.mem:self.top.addWidget(btn('Dodaj folder',self.directory))
        if self.persistent:
            self.registry='life11_'+k;self.selector=combo(['Nowa karta']);self.selector.setMinimumWidth(146)
            self.cards=json.loads(hub.get(self.store,self.project,self.registry,'[]'))
            self.selector.addItems([c['name'] for c in self.cards]);self.selector.activated.connect(guarded(self,self.load))
            self.top.addWidget(self.selector);self.top.addWidget(btn('Zapisz kartę',self.store_card,'Save'))
            self.top.addWidget(btn('Usuń kartę',self.delete_card))
        self.files=QListWidget();self.files.setSelectionMode(QAbstractItemView.SingleSelection)
        self.files.setDragDropMode(QAbstractItemView.InternalMove);self.files.setDefaultDropAction(Qt.MoveAction)
        self.files.setAccessibleName('Lista plików. Spacja zmienia zaznaczenie do eksportu.')
        self.files.setIconSize(QSize(64,46));self.files.itemChanged.connect(self.count)
        self.files.currentRowChanged.connect(self.show_one)
        self.counter=label('','accent',True);self.left.addWidget(self.counter)
        self.left.addWidget(self.files,1)
        self.left.addLayout(row(btn('W górę',lambda:self.move(-1)),btn('W dół',lambda:self.move(1)),btn('Wskaż ponownie',self.replace),None,btn('Usuń',self.remove,'Trash2')))
        self.left.addWidget(label('Kolejność możesz zmieniać też myszą. Usunięcie z listy pozostawia plik na dysku.','mini',True))
        self.hint=label('','mini',True);self.left.addWidget(self.hint)
        self.photo=label('');self.photo.setAlignment(Qt.AlignCenter)
        self.tab=QTabWidget();self.right.addWidget(self.tab,1)
        self.name=edit('Nazwa sprawy');self.to=edit('Dla kogo?');self.serial=edit('Numer seryjny')
        self.notes=QPlainTextEdit();self.notes.setPlaceholderText('Co jeszcze trzeba załatwić?')
        self.note=label('','accent',True)
        if self.persistent:
            tab=QWidget();v=QVBoxLayout(tab);self.tab.addTab(tab,'Karta')
            v.addWidget(label('Dane tylko dla Ciebie','title'));v.addWidget(self.name)
            if k=='devices':
                self.name.setPlaceholderText('Urządzenie i model');self.to.setPlaceholderText('Kontakt do serwisu');v.addWidget(self.serial)
                self.notes.setPlaceholderText('Opis usterki, daty wizyt i napraw')
                self.note.setText('Dodaj paragon, zdjęcie numeru seryjnego oraz instrukcję. Zaznacz pliki dla serwisu.')
            elif k=='subs':
                self.name.setPlaceholderText('Usługa lub umowa');self.to.setPlaceholderText('Dostawca i kontakt')
                self.note.setText('Zapisz osobno płatność, odnowienie i termin wypowiedzenia. Zmiana daty zastąpi ten sam termin.')
            else:
                self.note.setText('Dodaj dokumenty i zaznacz tylko te przeznaczone dla odbiorcy.')
            v.addWidget(self.to);v.addWidget(self.notes,1)
            self.todo=edit('Potrzebne pliki, np. umowa, paragon');v.addWidget(self.todo);self.todo.textChanged.connect(self.count)
            v.addWidget(self.note)
            v.addWidget(label('Karta zapamięta ścieżki i notatki w bieżącym projekcie. Do ZIP trafią wyłącznie zaznaczone pliki i spis.','mini',True))
            tab=QWidget();v=QVBoxLayout(tab);self.tab.addTab(tab,'Terminy')
            v.addWidget(label('Dodaj do kalendarza domowego','title',True))
            v.addWidget(btn('Znajdź daty w załącznikach',lambda:self.inspect(True),'Search'))
            self.dates=QListWidget();self.dates.currentRowChanged.connect(self.use);v.addWidget(self.dates,1)
            self.field=combo(['Gwarancja','Serwis','Zwrot','Płatność','Odnowienie','Wypowiedzenie','Termin'])
            self.day=edit('RRRR-MM-DD');v.addLayout(row((self.field,1),(self.day,1)))
            self.quote=QPlainTextEdit();self.quote.setMaximumHeight(78);self.quote.setPlaceholderText('Cytat lub podstawa terminu');v.addWidget(self.quote)
            self.lead=num(0,365,3,' dni');self.cycle=combo(['Jeden raz','Co miesiąc','Co kwartał','Co rok'])
            v.addLayout(row('Wcześniej',self.lead,(self.cycle,1)))
            v.addWidget(btn('Zatwierdź termin',self.remind,'Calendar','go'))
            self.origin=label('','mini',True);v.addWidget(self.origin)
        if self.mem:
            tab=QWidget();v=QVBoxLayout(tab);self.tab.addTab(tab,'Album')
            v.addWidget(self.photo,1);v.addWidget(btn('Porównaj podobne ujęcia',self.similar,'Search'))
            self.matches=QListWidget();self.matches.setMaximumHeight(85);v.addWidget(self.matches);self.matches.itemActivated.connect(lambda item:self.files.setCurrentRow(item.data(Qt.UserRole)))
            self.seconds=num(1,12,3,' s');self.audio=edit('Bez dźwięku')
            v.addLayout(row(btn('Muzyka',self.choose_audio), (self.audio,1),self.seconds))
            v.addWidget(label('Film 1280 × 720 px. Krótki podkład zapętli się. Zdjęcia w albumie, pokazie i filmie nie zawierają źródłowych metadanych.','mini',True))
            v.addLayout(row(*[btn(fmt.upper(),lambda f=fmt:self.create('.'+f),'FileOutput','go') for fmt in ('pdf','pptx','mp4')]))
        else:
            tab=QWidget();v=QVBoxLayout(tab);self.tab.addTab(tab,'Dla odbiorcy')
            v.addWidget(self.photo)
            self.report=QPlainTextEdit();self.report.setReadOnly(True);v.addWidget(self.report,1)
            self.report.setPlaceholderText('Tutaj zobaczysz wykryte metadane, ukryte elementy i początek tekstu. Zaznacz pliki i kliknij „Sprawdź”.')
            v.addWidget(label('ZIP zachowuje całą zawartość oryginałów, także ukryte dane. Przejrzyj każdy plik przed przekazaniem.','mini',True))
            self.right.addLayout(row((btn('Sprawdź',lambda:self.inspect(False),'Eye'),1),(btn('Utwórz ZIP',self.share,'FileOutput','go'),1)))
        self.last=[];self.hashes={};self.key=uuid.uuid4().hex;self.origin_path=''
        if self.persistent:self.load()
        self.count()
    def paths(self,selected=False):
        items=[self.files.item(i) for i in range(self.files.count())]
        return [Path(i.data(Qt.UserRole)) for i in items if not selected or i.checkState()==Qt.Checked]
    def count(self,*_):
        paths=self.paths();checked=self.paths(True)
        self.counter.setText(f'Wybór do eksportu    {len(checked)} z {len(paths)}')
        if self.persistent:
            names=' '.join(p.stem.casefold() for p in paths)
            lacks=[s.strip() for s in self.todo.text().split(',') if s.strip().casefold() not in names]
            self.hint.setText('Brak w nazwach plików · '+', '.join(lacks) if lacks else 'Nowe i ponownie otwarte załączniki są prywatne.')
        if not self.mem and checked!=self.last:self.report.clear()
        if self.mem:self.matches.clear()
    def add(self,paths):
        known=set(self.paths());new=0
        self.files.blockSignals(True)
        try:
            for path in paths:
                p=Path(path).absolute()
                if p in known or (self.mem and p.suffix.lower() not in quick.PHOTOS):continue
                if len(known)>=(150 if self.mem else 100):self.foot.setText('Osiągnięto limit plików. Pozostałe pominięto.');break
                it=QListWidgetItem(p.name if p.is_file() else 'Brak pliku · '+p.name)
                it.setData(Qt.UserRole,str(p));it.setToolTip(str(p));it.setCheckState(Qt.Checked if self.mem else Qt.Unchecked)
                self.files.addItem(it);known.add(p);new+=1
        finally:self.files.blockSignals(False)
        if new and self.files.currentRow()<0:self.files.setCurrentRow(0)
        self.count()
    def show_one(self,i):
        self.photo.clear()
        if i<0:return
        p=Path(self.files.item(i).data(Qt.UserRole))
        if p.suffix.lower() in quick.PHOTOS and p.is_file():
            try:
                im=quick.pic(life.check(p));im.thumbnail((355,225 if self.mem else 110));self.photo.setPixmap(pixmap(im))
            except Exception:self.photo.setText('Podgląd niedostępny')
    def pick(self):self.add(QFileDialog.getOpenFileNames(self,'Wybierz pliki')[0])
    def directory(self):
        p=QFileDialog.getExistingDirectory(self,'Wybierz folder ze zdjęciami')
        if p:self.add(sorted(q for q in Path(p).iterdir() if q.is_file() and not q.is_symlink()))
    def choose_audio(self):
        p,_=QFileDialog.getOpenFileName(self,'Wybierz muzykę','','Muzyka (*.mp3 *.m4a *.flac *.ogg *.wav)')
        if p:self.audio.setText(p)
    def move(self,delta):
        n=self.files.currentRow()
        if n>=0 and 0<=n+delta<self.files.count():
            self.files.insertItem(n+delta,self.files.takeItem(n));self.files.setCurrentRow(n+delta);self.count()
    def remove(self):
        if self.files.currentRow()>=0:self.files.takeItem(self.files.currentRow());self.count()
    def replace(self):
        it=self.files.currentItem()
        if not it:return
        name,_=QFileDialog.getOpenFileName(self,'Ponownie wskaż plik')
        if not name:return
        p=life.check(name)
        if p in self.paths() or (self.mem and p.suffix.lower() not in quick.PHOTOS):raise ValueError('Wybierz inny plik odpowiedniego typu.')
        it.setData(Qt.UserRole,str(p));it.setText(p.name);it.setToolTip(str(p));it.setCheckState(Qt.Unchecked)
        self.show_one(self.files.currentRow());self.count()
    def inspect(self,dates):
        paths=self.paths(not dates)
        if not paths:raise ValueError('Dodaj pliki.' if dates else 'Zaznacz załączniki dla odbiorcy.')
        def done(result):
            report,found,digests=result
            if dates:
                self.found=found;self.dates.clear();self.origin_path='';self.origin.clear()
                for d,k,line,at,p in found:
                    it=QListWidgetItem(f'{d}   {Path(p).name}   ·   {line[:85]}');it.setToolTip(line);self.dates.addItem(it)
                if not found:self.origin.setText('Nie znaleziono dat w tekście. W przypadku skanu użyj OCR lub wpisz datę ręcznie.')
                self.tab.setCurrentIndex(1)
            else:
                self.last=paths;self.hashes=digests;self.report.setPlainText(report);self.tab.setCurrentIndex(self.tab.count()-1)
                self.foot.setText('Przejrzyj wyniki. Wallfice niczego sam nie wyśle.')
        self.job('Sprawdzanie plików',lambda c,r:life.read_for_review(paths,c,r),done)
    def share(self):
        paths=self.paths(True)
        if not paths or self.last!=paths or not self.report.toPlainText().strip():
            self.inspect(False);return
        text='Odbiorca · '+(self.to.text() or 'nie podano')+'\n\n'+'\n'.join(p.name for p in paths[:12])
        if len(paths)>12:text+=f'\n… oraz {len(paths)-12} innych plików'
        if confirm(self,text+'\n\nZałączniki wraz z metadanymi trafią do ZIP. Utworzyć lokalną kopię?'):
            approved=dict(self.hashes)
            self.output('.zip',lambda c,r:life.bundle(paths,approved,c.is_set,r))
    def create(self,ext):
        paths=self.paths(True);audio=self.audio.text().strip();sec=self.seconds.value()
        if not paths:raise ValueError('Zaznacz zdjęcia.')
        self.output(ext,lambda c,r:life.album(paths,ext,audio,sec,c,r))
    def similar(self):
        paths=self.paths()
        def done(pairs):
            self.matches.clear()
            for a,b in pairs:
                it=QListWidgetItem(f'{a+1} i {b+1}   ·   {paths[a].name}  /  {paths[b].name}');it.setData(Qt.UserRole,b);self.matches.addItem(it)
            self.foot.setText(f'Podobne pary · {len(pairs)}. Kliknij dwukrotnie i porównaj. Odznacz niepotrzebne ujęcie.')
        self.job('Podobne ujęcia',lambda c,r:life.similar(paths,c,r),done)

    def load(self):
        i=self.selector.currentIndex();c=self.cards[i-1] if i>0 else {}
        self.key=c.get('key',uuid.uuid4().hex)
        self.name.setText(c.get('name',''));self.to.setText(c.get('to',''));self.serial.setText(c.get('serial',''))
        self.notes.setPlainText(c.get('notes',''));self.todo.setText(c.get('todo',''))
        self.files.clear();self.dates.clear();self.quote.clear();self.origin_path='';self.day.clear()
        self.report.clear();self.last=[];self.hashes={}
        self.field.setCurrentIndex({'subs':3,'devices':0}.get(self.k,6))
        self.add(c.get('paths',[]));self.tab.setCurrentIndex(0);self.show_dates()
    def show_dates(self):
        self.origin.clear()
        if self.store.db.execute("SELECT 1 FROM sqlite_master WHERE name='life_reminders'").fetchone():
            self.origin.setText('   •   '.join(x[0].split(' · ')[0]+' '+x[1] for x in self.store.db.execute(
             "SELECT title,day FROM dom_items JOIN life_reminders ON id=item WHERE ref LIKE ?",(self.key+' · %',))))
    def store_card(self):
        name=self.name.text().strip()
        if not name:raise ValueError('Wpisz nazwę na karcie.')
        c=dict(key=self.key,name=name,to=self.to.text(),serial=self.serial.text(),notes=self.notes.toPlainText(),todo=self.todo.text(),paths=list(map(str,self.paths())))
        i=self.selector.currentIndex()
        if i>0:self.cards[i-1]=c;self.selector.setItemText(i,name)
        else:self.cards.append(c);self.selector.addItem(name);self.selector.setCurrentIndex(len(self.cards))
        hub.put(self.store,self.project,self.registry,json.dumps(self.cards,ensure_ascii=False))
        self.foot.setText('Zapisano kartę · '+name)
    def delete_card(self):
        i=self.selector.currentIndex()
        if i<1 or not confirm(self,'Usunąć kartę z projektu? Pliki i osobne wpisy w kalendarzu pozostaną.'):return
        self.cards.pop(i-1);self.selector.removeItem(i);self.selector.setCurrentIndex(0)
        hub.put(self.store,self.project,self.registry,json.dumps(self.cards,ensure_ascii=False));self.load()
    def use(self,i):
        if i<0:return
        d,k,line,at,p=self.found[i]
        self.origin_path=p;self.origin.setText(str(p));self.day.setText(d);self.quote.setPlainText(line)
        for word,field in [('wypow','Wypowiedzenie'),('rezygn','Wypowiedzenie'),('odnow','Odnowienie'),('płat','Płatność'),('gwaranc','Gwarancja'),('zwrot','Zwrot')]:
            if word in line.lower():self.field.setCurrentText(field);break
    def remind(self):
        from datetime import date
        day=date.fromisoformat(self.day.text().strip()).isoformat();field=self.field.currentText()
        if not self.name.text().strip():raise ValueError('Najpierw wpisz nazwę w zakładce Karta.')
        if not confirm(self,f'{self.name.text()} · {field} · {day}\n\nZapisać kartę i ustawić ten termin w kalendarzu domowym? Poprzedni termin tego typu dla karty zostanie zastąpiony.'):return
        self.store_card()
        life.event(self.store,self.cards[self.selector.currentIndex()-1],field,day,self.quote.toPlainText(),self.origin_path,self.lead.value(),[0,1,3,12][self.cycle.currentIndex()])
        self.show_dates();self.foot.setText('Zapisano termin w kalendarzu domowym · '+day)
        if 'agenda' in self.s.windows:self.s.windows['agenda'].refresh()

class Timeline(Tool):
    def __init__(self,s):
        super().__init__(s,'trace')
        self.term=edit('Filtruj po tytule, dacie lub godzinie');self.top.addWidget(self.term);self.term.textChanged.connect(self.filter)
        self.top.addWidget(btn('Odśwież',self.reload,'RefreshCw'))
        self.log=QListWidget();self.left.addWidget(label('Zapisane wersje i operacje','title'))
        self.left.addWidget(self.log);self.log.currentRowChanged.connect(guarded(self,self.show_row))
        self.left.addWidget(label('Wybierz zapis do porównania. Na liście są tylko zdarzenia zachowane w tym projekcie.','mini',True))
        self.right.addWidget(label('Treść lub różnice','title'))
        self.view=QPlainTextEdit();self.view.setReadOnly(True);self.right.addWidget(self.view)
        self.base=None
        self.right.addLayout(row(btn('Zapamiętaj wersję',self.pin),btn('Porównaj',self.compare),btn('Odzyskaj kopię',self.recover,'Copy','go')))
        self.right.addWidget(btn('Zapisz zaznaczony tekst',self.fragment))
    def reload(self):
        self.rows=life.timeline(self.store,self.project);self.log.clear()
        for x in self.rows:
            self.log.addItem(x['stamp']+'    '+x['title']+('   ·   v'+str(x['revision']) if 'id' in x else '   ·   oryginał' if 'backup' in x else ''))
        self.filter()
        if not self.rows:self.view.setPlainText('Brak zachowanych wersji. Zapisz zmiany w szkicu, aby utworzyć historię.')
    def filter(self):
        for i in range(self.log.count()):self.log.item(i).setHidden(self.term.text().casefold() not in self.log.item(i).text().casefold())
    def row(self):
        if self.log.currentRow()<0:raise ValueError('Wybierz zapis.')
        return self.rows[self.log.currentRow()]
    def data(self,x):
        if 'id' not in x:raise ValueError('Zdarzenie bez zachowanej kopii.')
        return tuple(versions.snapshot(self.store,self.project,x['kind'],x['draft'],x['id']))
    def show_row(self):
        if self.log.currentRow()<0:return self.view.clear()
        x=self.row()
        if 'backup' in x:return self.view.setPlainText(x['title']+'\nKopia sprzed zapisu na dysku. Wybierz „Odzyskaj kopię”, aby zapisać ten plik pod nową nazwą. W projekcie pozostają maksymalnie 24 ostatnie kopie do 192 MB.')
        if 'id' not in x:return self.view.setPlainText(x['title']+'\nBrak zachowanej treści dla tego zdarzenia.')
        from itertools import islice
        self.view.setPlainText('\n'.join(islice(versions.text_lines(x['kind'],*self.data(x)),3000))[:120000] or 'Brak tekstu do porównania.')
        self.foot.setText('Podgląd obejmuje do 3000 wierszy tekstu. Porównanie pomija grafikę i formatowanie.')
    def pin(self):
        x=self.row();self.data(x);self.base=x;self.foot.setText('Do porównania · '+x['title']+'  '+x['stamp'])
    def compare(self):
        x=self.row()
        if not self.base or self.base.get('kind')!=x.get('kind'):raise ValueError('Zapamiętaj wersję tego samego typu, a następnie wybierz drugą.')
        self.view.setPlainText(versions.compare(x['kind'],self.data(self.base),self.data(x)))
    def recover(self):
        x=self.row()
        if 'backup' in x:
            row=self.store.db.execute('SELECT data FROM life_originals WHERE project=? AND id=?',(self.project,x['backup'])).fetchone()
            if not row:raise ValueError('Kopia już wygasła.')
            return save(self,Path(x['title']).stem+' - odzyskana',Path(x['title']).suffix.lower(),row[0])
        self.data(x)
        draft=versions.copy_version(self.store,self.project,x['kind'],x['draft'],x['id'],x['title'])
        self.w.office.simple.open_saved(x['kind'],draft.id);self.foot.setText('Utworzono kopię w projekcie.')
    def fragment(self):
        text=self.view.textCursor().selectedText().replace('\u2029','\n')
        if not text:raise ValueError('Zaznacz fragment w podglądzie.')
        save(self,'Odzyskany fragment','.txt',text.encode('utf-8-sig'))

