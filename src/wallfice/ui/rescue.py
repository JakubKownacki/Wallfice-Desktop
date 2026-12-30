import os,sys,subprocess,base64,json,threading,ctypes
from pathlib import Path
from .design.theme import bind as bind_theme, fit, polish_dialogs, current
from .word_icons import glyph
from .design import icons, theme, motion
from PySide6.QtCore import Qt,Signal,QThread
from PySide6.QtWidgets import (QWidget,QDialog,QLabel,QLineEdit,QComboBox,QTableWidget,QTableWidgetItem,
    QHeaderView,QScrollArea,QMessageBox,QVBoxLayout,QHBoxLayout,QFrame,QAbstractItemView,QFileDialog,QApplication,QPlainTextEdit)
from PySide6.QtGui import QPixmap,QIcon,QFont
from .dom_widgets import row,label,btn,edit,STYLE,confirm,guarded,combo,notice
from wallfice.office import rescue as core, salvage

class Task(QThread):
    message=Signal(str)
    def __init__(self,parent,job):
        super().__init__(parent);self.stop=threading.Event();self.job=job;self.error=None
    def run(self):
        try:
            last=['']
            def report(msg):
                if msg!=last[0]:self.message.emit(msg);last[0]=msg
            self.result=self.job(self.stop.is_set,report)
        except InterruptedError:self.error='Zatrzymano pracę. Sprawdź zapisane kopie.'
        except PermissionError:self.error='Brak dostępu do plików. Sprawdź uprawnienia lub wybierz kopię.'
        except OSError:self.error='Nie udało się odczytać lub zapisać danych. Sprawdź dostęp i miejsce na dysku.'
        except Exception as e:self.error=str(e) or type(e).__name__

class Rescue(QWidget):
    def __init__(self,parent=None):
        super().__init__(parent,Qt.Window);self.setObjectName('dom')
        bind_theme(self,STYLE+'QTableWidget{background:white;border:1px solid #dfe7ed;border-radius:8px}QHeaderView::section{padding:9px;background:#e6edf2;border:none;color:#213e55;font-weight:bold}')
        self.setWindowTitle('Wallfice   /   Ratunek');fit(self,1080,575);self.hits=[];self.job=None;self.in_bin=False
        wrap=QVBoxLayout(self)
        wrap.setContentsMargins(0,0,0,0)
        scroll=QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        body=QWidget()
        body.setObjectName("dom")
        scroll.setWidget(body)
        wrap.addWidget(scroll)
        v=QVBoxLayout(body);v.setContentsMargins(23,21,23,20);v.setSpacing(12)
        top=label('Odzyskaj pliki','heading');v.addLayout(row(top,None,label('Odczyt lokalny','accent')))
        v.addWidget(label('Jeśli pliki zniknęły, przestań używać nośnika. Nie instaluj na nim programu. Przy stukaniu, błędach lub rozłączaniu dysku przerwij próbę i skontaktuj się ze specjalistą.','',True))
        self.why=combo(['Usunięcie plików lub szybkie formatowanie','Zła wersja lub dokument, który nie chce się otworzyć','Dysk wyzerowany, SSD lub szyfrowanie','Nośnik znika, stuka lub zgłasza błędy'])
        self.home=parent if hasattr(parent,'office') and hasattr(parent,'store') else None
        if self.home:
            self.why.addItem('Awaria edytora lub niezapisane zmiany w projekcie')
        self.hint=label('','mini',True);v.addWidget(self.why);v.addWidget(self.hint)
        self.repair_btn=btn('Odbuduj kopię DOCX, XLSX, PPTX lub ZIP…',self.repair,'Files','go')
        v.addWidget(self.repair_btn)
        self.recent=btn('Szkice i wcześniejsze wersje…',self.open_drafts,'History','go')
        self.session=btn('Karty ostatniej sesji…',self.open_tabs,'Files')
        v.addLayout(row(self.recent,self.session,None))
        self.controls=QWidget();area=QVBoxLayout(self.controls);area.setContentsMargins(0,0,0,0)
        self.search_here=btn('Wskaż folder…',self.pick_folder,'FolderOpen','go')
        self.open=btn('Otwórz obraz…',self.choose,'FolderOpen')
        self.trash=btn('Kosz Windows…',self.bin_dialog,'History')
        self.usb=btn('Odzyskaj z pendrive’a…', self.make,'Search','go')
        self.deep=btn('Szukaj też po zawartości',self.deep_scan,'Search')
        self.deep.hide()
        area.addLayout(row(self.search_here,self.usb,self.trash,self.open,None,self.deep))
        self.location=label('1  Wybierz źródło      2  Sprawdź pliki      3  Zapisz odzyskane kopie','mini',True)
        area.addWidget(self.location)
        self.intro=QFrame()
        self.intro.setObjectName('rescueIntro')
        intro=QVBoxLayout(self.intro);intro.setContentsMargins(21,17,21,17);intro.setSpacing(12)
        intro.addWidget(label('Gdzie chcesz szukać?', 'title'))
        self.quick=btn('Wybierz folder i szukaj',self.pick_folder,'Search','go')
        intro.addLayout(row(self.quick,(label('Wskaż dawny folder lub jego folder nadrzędny. Sprawdzę Kosz, usunięte katalogi i zapisy awaryjne. Możesz też przeciągnąć tutaj folder lub obraz dysku.','mini',True),1)))
        self.setAcceptDrops(True)
        steps=QHBoxLayout();steps.setSpacing(12)
        for i,(title,help_text,action) in enumerate((
                ('Pendrive lub karta','Utwórz kopię całego nośnika na komputerze. Wyszukam usunięte wpisy i ślady po zawartości.',self.make),
                ('Kosz Windows','Sprawdź poprzedni folder i datę usunięcia. Zapisz kopię bez opróżniania Kosza.',self.bin_dialog),
                ('Obraz dysku','Masz już plik IMG, DD, RAW lub BIN? Poszukaj w nim zdjęć, dokumentów i nagrań.',self.choose)),1):
            tile=QFrame();tile.setObjectName('rescueStep');col=QVBoxLayout(tile)
            col.setContentsMargins(14,14,14,14);col.setSpacing(10)
            no=label('');no.setObjectName('stepNum');no.setFixedSize(38,38);no.setAlignment(Qt.AlignCenter)
            art = ('FileSearch','Trash2','FolderOpen')[i-1]
            colours = (icons.SEA, icons.LILAC, icons.SUN)
            no.setPixmap(motion.badge(glyph(art, icons.INK), colours[i-1]).pixmap(38, 38)
                         if current() != theme.HIGH else glyph(art,current().accent).pixmap(21,21))
            col.addLayout(row(no,(label(title,'accent',True),1)))
            detail=label(help_text,'mini',True)
            detail.setAlignment(Qt.AlignLeft|Qt.AlignTop)
            col.addWidget(detail,1)
            col.addWidget(label(('Odczyt bez zapisu','Bez opróżniania Kosza','Praca na kopii')[i-1],'accent',True))
            btn_text=['Wybierz nośnik…','Sprawdź Kosz…','Wybierz obraz…'][i-1]
            action_btn=btn(btn_text,action,('Search','History','FolderOpen')[i-1],'')
            if i==1:self.select_media=action_btn
            action_btn.setFixedHeight(42)
            col.addWidget(action_btn)
            steps.addWidget(tile,1)
        intro.addLayout(steps,1)
        area.addWidget(self.intro,1)
        self.browser=QWidget()
        self.browser.setMinimumHeight(310)
        results=QVBoxLayout(self.browser);results.setContentsMargins(0,0,0,0)
        area.addWidget(self.browser,1)
        self.query=edit('Nazwa, rozszerzenie lub dawny folder…');self.query.textChanged.connect(self.filter)
        self.origin=combo(['Wszystkie','Usunięte','Sygnatury']);self.origin.setMinimumWidth(128);self.origin.currentIndexChanged.connect(self.filter)
        self.condition=combo(['Każdy stan','Z granicami formatu','Niepewne fragmenty'])
        self.condition.setMinimumWidth(202);self.condition.setAccessibleName('Stan odzyskanych danych')
        self.condition.currentIndexChanged.connect(self.filter)
        results.addLayout(row((self.query,1),self.origin,self.condition,btn('Zaznacz widoczne',self.select),btn('Wyczyść wybór',self.unselect)))
        self.category=combo(['Rodzaj pliku',*core.GROUPS])
        self.weight=combo(['Dowolny rozmiar','Poniżej 1 MB','1–100 MB','Od 100 MB'])
        self.category.currentIndexChanged.connect(self.filter)
        self.weight.currentIndexChanged.connect(self.filter)
        self.unique=btn('Wybierz bez duplikatów',self.unique_files)
        self.find_lost=btn('Szukaj utraconych partycji',self.lost_scan)
        results.addLayout(row(self.category,self.weight,None,self.unique,self.find_lost))
        self.table=QTableWidget(0,5);self.table.setHorizontalHeaderLabels(['Nazwa lub pozycja','Bajty','Źródło','Stan','Dawny folder'])
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows);self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.verticalHeader().hide();self.table.setShowGrid(False);self.table.setAlternatingRowColors(True)
        self.table.horizontalHeader().setSectionResizeMode(0,QHeaderView.Stretch)
        self.table.horizontalHeader().setMinimumSectionSize(86)
        for column in (2,3,4):self.table.horizontalHeader().setSectionResizeMode(column,QHeaderView.Stretch)
        self.table.setColumnWidth(1,95)
        self.table.itemChanged.connect(self.count);self.table.cellDoubleClicked.connect(guarded(self,self.preview))
        results.addWidget(self.table,1);self.total=label('Brak zaznaczonych plików.','mini')
        results.addLayout(row(self.total,None,btn('Podgląd',self.preview,'Eye'),btn('Odzyskaj zaznaczone…',self.restore,'Save','go')))
        self.result_mode(False)
        v.addWidget(self.controls,1)
        self.state=label('Wyszukiwanie po zawartości może też znaleźć istniejące pliki. Kontrola formatu nie potwierdza pełnej zgodności z oryginałem.','mini',True)
        self.stop=btn('Zatrzymaj',lambda:self.job.stop.set());self.stop.hide()
        self.results=btn('Otwórz folder wyników',self.open_results,'FolderOpen')
        self.results.hide()
        v.addLayout(row((self.state,1),self.results,self.stop))
        self.why.currentIndexChanged.connect(self.explain);self.explain(0)
    def result_mode(self,show):
        self.intro.setVisible(not show)
        self.browser.setVisible(show)
        self.location.setVisible(show)
        for b in (self.search_here,self.usb,self.trash,self.open):b.setVisible(show)
    def explain(self,i):
        self.hint.setText(['Do kopii pendrive’a przygotuj na komputerze tyle wolnego miejsca, ile wynosi jego cała pojemność. Oryginał odczytujemy bez zapisu.',
        'Gdy brakuje końcowego katalogu ZIP, można odtworzyć go w nowej kopii. Inne uszkodzenia · sprawdź wersje lub wybierz „Odzyskaj tekst z dokumentu”.',
        'Po wyzerowaniu dostępne mogą być jedynie kopie zapasowe. Na SSD po TRIM część danych może zniknąć. Zablokowany nośnik wymaga własnego klucza.',
        'Przerwij pracę z urządzeniem. Nie wykonuj kolejnych skanów ani napraw. Skorzystaj z pomocy specjalisty od odzyskiwania danych.',
        'Otwórz ostatni zapis albo przywróć starszą wersję jako osobną kopię. Zmiany po ostatnim zapisie mogą być niedostępne.'][i])
        self.controls.setEnabled(i==0)
        self.controls.setVisible(i==0)
        self.repair_btn.setVisible(i==1)
        self.recent.setVisible(bool(self.home) and i in (1,4))
        self.session.setVisible(bool(self.home) and i==4)
        self.results.hide()
        if not self.job:self.state.clear()
    def open_tabs(self):
        from .resume import desk
        desk(self.home)
    def open_drafts(self):
        from PySide6.QtWidgets import QInputDialog
        from wallfice.office import versions
        w=self.home
        project=w.project
        rows=versions.recent(w.store,project,limit=500)
        if not rows:return notice(self,'Brak zapisanych szkiców w bieżącym projekcie. Sprawdź pozostałe projekty i kopie zapasowe.')
        docs={f'{r["kind"].upper()}   ·   {r["title"]}   ·   nr {r["id"]}':r for r in rows}
        name,ok=QInputDialog.getItem(self,'Szkice projektu','Wybierz plik z ostatnich 500 szkiców',list(docs),0,False)
        if not ok:return
        r=docs[name]
        kind,ident=r['kind'],r['id']
        options={'Otwórz ostatni zapis':None}
        for item in versions.history(w.store,project,kind,ident):
            options[f'Odtwórz kopię   ·   wersja {item["revision"]+1}   ·   {item["stamp"]}']=item['id']
        how,ok=QInputDialog.getItem(self,'Wersje dokumentu','Wybierz zapis. Odtworzenie kopii zachowa aktualny szkic.',list(options),0,False)
        if not ok:return
        if w.project!=project:raise ValueError('Projekt zmienił się. Wybierz szkic ponownie.')
        if options[how] is not None:
            ident=versions.copy_version(w.store,project,kind,ident,options[how],r['title']).id
        w.office.simple.open_saved(kind,ident)
        self.hide()
    def task(self,fn,done):
        if self.job:return
        t=self.job=Task(self,fn);t.message.connect(self.state.setText)
        self.controls.setEnabled(False);self.why.setEnabled(False);self.repair_btn.setEnabled(False);self.recent.setEnabled(False);self.stop.show()
        def finish():
            self.job=None;self.controls.setEnabled(self.why.currentIndex()==0);self.repair_btn.setEnabled(True);self.recent.setEnabled(True);self.why.setEnabled(True);self.stop.hide()
            if t.error:self.state.setText(t.error)
            else:guarded(self,lambda:done(t.result))()
            t.deleteLater()
        t.finished.connect(finish);t.start()
    def closeEvent(self,event):
        if self.job:self.job.stop.set();event.ignore()
        else:super().closeEvent(event)
    def dragEnterEvent(self,event):
        urls=event.mimeData().urls()
        if not self.job and self.why.currentIndex()==0 and len(urls)==1 and urls[0].isLocalFile():
            event.acceptProposedAction()

    def dropEvent(self,event):
        urls=event.mimeData().urls()
        if self.job or self.why.currentIndex()!=0 or len(urls)!=1 or not urls[0].isLocalFile():return
        path=Path(urls[0].toLocalFile())
        if str(path).startswith((chr(92)*2,'//')) or path.is_symlink() or path.is_junction():
            notice(self,'Wskaż lokalny folder lub obraz bez dowiązań.')
            return
        guarded(self,lambda:self.search_folder(path) if path.is_dir() else self.scan(path,lost=True))()
        event.acceptProposedAction()

    def pick_folder(self):
        path=QFileDialog.getExistingDirectory(self,'Gdzie były pliki? Wskaż folder lub jego folder nadrzędny.')
        if path:self.search_folder(Path(path))

    def search_folder(self,path):
        if self.job:return
        self.reset_scan(True)
        self.location.setText(str(path))
        self.table.horizontalHeaderItem(3).setText('Usunięcie lub zmiana')
        def ready(result):
            hits,skipped=result
            self.populate(hits)
            self.state.setText(f'Znaleziono {len(hits)}. Pominięto {skipped} niedostępnych pozycji. '
                'Folder obejmuje Kosz i kopie zapasowe. Po opróżnieniu Kosza wybierz nośnik lub obraz do skanu sektorowego.')
        self.task(lambda stop,msg:salvage.scan_folder(path,stop,msg),ready)

    def choose(self):
        p=QFileDialog.getOpenFileName(self,'Obraz sektorowy','','Obraz (*.img *.dd *.bin *.raw *.ima)')[0]
        if p:self.scan(Path(p),lost=True)
    def bin_dialog(self):
        from PySide6.QtWidgets import QInputDialog
        drives=salvage.local_bins()
        labels=[x[0] for x in drives]+["Folder z kopią plików Kosza ($I i $R)"]
        choice,ok=QInputDialog.getItem(self,"Kosz Windows","Wybierz nośnik lub skopiowane pary plików",labels,0,False)
        if not ok:return
        if choice==labels[-1]:
            folder=QFileDialog.getExistingDirectory(self,"Kopia Kosza · folder z plikami $I oraz $R")
            if not folder:return
            path=Path(folder)
        else:
            path=drives[labels.index(choice)][1]
        self.reset_scan(True)
        self.location.setText("Kosz  ·  "+(str(path) if choice==labels[-1] else choice))
        self.task(lambda stop,msg:salvage.scan_bin(path,stop,msg),self.populate)

    def repair(self):
        name=QFileDialog.getOpenFileName(self,"Dokument z uszkodzonym katalogiem ZIP","","Dokumenty i archiwa (*.docx *.xlsx *.pptx *.zip)")[0]
        if not name:return
        folder=QFileDialog.getExistingDirectory(self,"Miejsce na nową kopię · najlepiej na osobnym dysku")
        if not folder:return
        self.results.hide()
        def ready(out):
            self.result_dir=out
            self.results.show()
            self.state.setText("Odbudowano katalog i sprawdzono sumy CRC zachowanych części. Sprawdź treść kopii. Nie da się potwierdzić, czy zachowały się wszystkie elementy.")
        self.task(lambda stop,msg:salvage.repair(name,folder,stop,msg),ready)

    def reset_scan(self,trash):
        self.result_mode(True)
        self.in_bin=trash
        self.deep.hide()
        self.hits=[]
        self.table.setRowCount(0)
        self.query.clear()
        for action in (self.unique,self.find_lost):action.setVisible(not trash)
        for box in (self.condition,self.origin,self.category,self.weight):
            box.setCurrentIndex(0)
            box.setVisible(not trash)
        self.table.horizontalHeaderItem(3).setText('Data usunięcia' if trash else 'Stan')
        self.results.hide()
        self.count()

    def populate(self,hits):
        self.hits=hits
        self.table.blockSignals(True)
        self.table.setRowCount(len(hits))
        for i,h in enumerate(hits):
            cells=(salvage.origin(h),h.date,str(h.original.parent)) if self.in_bin else (h.source,h.status,h.folder or 'Brak danych')
            for j,txt in enumerate((h.title(),str(h.length),*cells)):
                it=QTableWidgetItem(txt)
                it.setToolTip(h.details())
                if not j:it.setCheckState(Qt.Unchecked)
                self.table.setItem(i,j,it)
        self.table.blockSignals(False)
        self.filter()
        if self.in_bin:
            self.state.setText(f'Kosz · {len(hits)} dostępnych plików. Tylko pary ze zgodnym rozmiarem. Zapis kopii nie opróżnia Kosza.')
        else:
            self.state.setText(f'Obraz · {len(hits)} wyników. Otwórz podgląd przed zapisem. Niepewne kopie otrzymają końcówkę .fragment.')

    def deep_scan(self):
        if confirm(self,'Przeszukać całą kopię? Może to potrwać. Wyniki bez nazwy mogą obejmować także pliki, które nadal istnieją.'):
            self.scan(self.path)
    def lost_scan(self):
        if self.path and confirm(self,'Poszukać dodatkowych sektorów startowych FAT, exFAT oraz NTFS i ponowić skan? Tablica partycji pozostanie bez zmian.'):
            self.scan(self.path,lost=True)

    def unique_files(self):
        rows=[i for i in range(len(self.hits)) if not self.table.isRowHidden(i)]
        if not rows:return
        visible=[self.hits[i] for i in rows]
        def ready(dup):
            self.table.blockSignals(True)
            for i,r in enumerate(rows):
                self.table.item(r,0).setCheckState(Qt.Unchecked if i in dup else Qt.Checked)
            self.table.blockSignals(False)
            self.count()
            self.state.setText(f'Pominięte duplikaty SHA-256 · {len(dup)}. Zaznaczono pierwszą kopię każdego widocznego pliku.')
        self.task(lambda stop,msg:core.duplicates(self.path,self.stamp,visible,stop,msg),ready)

    def scan(self,p,deleted=False,volume='',lost=False):
        if self.job:return
        stamp=core.fingerprint(p)
        self.reset_scan(False)
        self.path=None
        self.location.setText((volume+"    →    " if volume else "Obraz  ·  ")+str(p))
        def ready(hits):
            if stamp!=core.fingerprint(p):raise ValueError('Obraz uległ zmianie.')
            self.path=p;self.stamp=stamp
            self.populate(hits)
            self.deep.setVisible(deleted)
            self.find_lost.setVisible(not lost)
            if lost:
                named=sum(bool(h.name) for h in hits)
                self.state.setText(f'Usunięte wpisy · {named}    Zawartość · {len(hits)-named}. Ślady po zawartości mogą obejmować istniejące pliki. Sprawdź podgląd przed zapisem.')
            if deleted:
                self.origin.setCurrentIndex(1)
                self.state.setText(f'Usunięte wpisy · {len(hits)}. Sprawdź podgląd. Brakuje pliku? Wybierz „Szukaj też po zawartości”.')
        def job(stop,msg):
            return core.scan(p,stop,msg,lost=True) if lost else core.scan(p,stop,msg,only_deleted=deleted)
        self.task(job,ready)
    def make(self):
        if os.name!='nt':raise ValueError('Kopiowanie woluminu wymaga Windows. Możesz przeskanować istniejący obraz.')
        from PySide6.QtWidgets import QInputDialog
        from PySide6.QtCore import QStorageInfo
        if not ctypes.windll.shell32.IsUserAnAdmin():
            notice(self,'Do odczytu sektorów otwórz menu Start Windows. Kliknij prawym przyciskiem „Wallfice - Ratunek” i wybierz „Uruchom jako administrator”. Gotowy obraz możesz otworzyć tutaj.')
            return
        choices={}
        for volume in QStorageInfo.mountedVolumes():
            root=volume.rootPath()
            if not volume.isReady() or len(root)!=3 or root[1:]!=':/':continue
            if ctypes.windll.kernel32.GetDriveTypeW(root.replace('/','\\')) not in (2,3):continue
            try:
                for other in (sys.executable,os.environ['SystemRoot'],Path.home()):
                    core.separate(root,other)
            except (OSError,ValueError):continue
            fs=bytes(volume.fileSystemType()).decode('ascii','replace')
            description=f'{root[:2]}    {volume.name() or "Bez etykiety"}    ·    {fs}    ·    {volume.bytesTotal()/2**30:.1f} GiB'
            choices[description]=(root[:2].upper(),volume.bytesTotal(),int(volume.blockSize()))
        if not choices:raise ValueError('Nie znaleziono dodatkowego woluminu z literą. System i dysk aplikacji są wykluczone.')
        selected,ok=QInputDialog.getItem(self,'Odzyskaj z pendrive’a','1   Wybierz stabilny nośnik do odczytu',list(choices),0,False)
        if not ok:return
        letter,size,_=choices[selected]
        source=core.drives(letter+'\\')
        path=QFileDialog.getSaveFileName(self,'2   Gdzie na komputerze zapisać kopię całego nośnika?',str(Path.home()/('Pendrive-'+letter[0]+'.img')),'Obraz nośnika (*.img)')[0]
        if not path:return
        if not path.lower().endswith('.img'):path+='.img'
        path=Path(path)
        core.separate(letter+'\\',path.parent)
        resumed=Path(str(path)+'.part').is_file()
        if path.exists():raise ValueError('Ten obraz już istnieje. Użyj „Otwórz obraz” lub wybierz nową nazwę.')
        if not confirm(self,('Wznowić kopiowanie' if resumed else 'Utworzyć pełną kopię')+' i wyszukać usunięte pliki?\n\n'+selected+'\n'+str(path)+'\n\nZamknij inne programy korzystające z nośnika. Windows może nadal zapisywać na urządzeniu. Kopia zawiera też prywatne dane.'):return
        self.reset_scan(False)
        self.path=None
        self.location.setText(selected+'    →    '+str(path))
        def copy(stop,msg):
            if source!=core.drives(letter+'\\') or QStorageInfo(letter+'/').bytesTotal()!=size:
                raise ValueError('Nośnik zmienił się. Wybierz ponownie.')
            return core.image_volume(letter,path,stop,msg)
        self.task(copy,lambda result:self.scan(result,False,selected,lost=True))
    def filter(self,*_):
        for i,h in enumerate(self.hits):
            hide=self.query.text().casefold() not in (h.title()+' '+h.details()).casefold()
            if self.in_bin:
                self.table.setRowHidden(i,hide)
                continue
            if self.category.currentIndex():
                hide=hide or h.ext not in core.GROUPS[self.category.currentText()].split()
            weight=1 if h.length<core.B else 2 if h.length<100*core.B else 3
            hide=hide or self.weight.currentIndex() not in (0,weight)
            hide=hide or self.condition.currentIndex()==(1 if core.fragment(h) else 2)
            self.table.setRowHidden(i,hide or self.origin.currentIndex()==(2 if h.name else 1))
        self.count()
    def selected(self):
        return [h for i,h in enumerate(self.hits) if not self.table.isRowHidden(i) and self.table.item(i,0).checkState()==Qt.Checked]
    def count(self,*_):
        hits=self.selected();self.total.setText(f'Wybrano {len(hits)}  ·  {sum(h.length for h in hits):,} B')
    def select(self,on=True):
        self.table.blockSignals(True)
        for i in range(len(self.hits)):
            if not self.table.isRowHidden(i) or not on:self.table.item(i,0).setCheckState(Qt.Checked if on else Qt.Unchecked)
        self.table.blockSignals(False);self.count()
    def unselect(self):self.select(False)
    def restore(self):
        hits=self.selected()
        if not hits:raise ValueError('Zaznacz pliki do zapisania.')
        folder=QFileDialog.getExistingDirectory(self,'Miejsce na odzyskane kopie poza źródłowym dyskiem',str(Path.home()))
        warning='Skopiować wybrane pliki? Pliki źródłowe pozostaną na miejscu. Sprawdź kopie przed otwarciem.' if self.in_bin else 'Czy odłączono oryginalny nośnik? Kopie zapisuj wyłącznie na innym dysku. Pliki z obcego źródła sprawdź przed otwarciem.'
        if not folder or not confirm(self,warning):return
        def ready(p):
            self.result_dir=p
            self.results.show()
            self.state.setText('Kopie sprawdzone przez SHA-256. Raport znajdziesz w pliku Wyniki.jsonl. Sprawdź zawartość przed użyciem.')
        if self.in_bin:return self.task(lambda stop,msg:salvage.restore_bin(hits,folder,stop,msg),ready)
        self.task(lambda stop,msg:core.export(self.path,self.stamp,hits,folder,stop,msg),ready)
    def open_results(self):
        from PySide6.QtGui import QDesktopServices
        from PySide6.QtCore import QUrl
        if not self.result_dir.is_dir() or not QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.result_dir))):
            raise ValueError('Nie znaleziono folderu. Sprawdź, czy podłączono dysk wynikowy.')
    def preview(self):
        row=self.table.currentRow()
        if row<0 or self.table.isRowHidden(row):raise ValueError('Kliknij plik na liście.')
        h=self.hits[row]
        if self.in_bin:
            if not salvage.current_copy(h):raise ValueError("Wpis zmienił się. Wyszukaj pliki ponownie.")
            path,at,ext=h.file,0,salvage.backup_suffix(h) or h.original.suffix.lower().lstrip('.')
            if ext not in core.FORMATS:
                self.state.setText(h.details())
                return
        else:
            path,at,ext=self.path,h.at,h.ext
        if not self.in_bin and core.fingerprint(self.path)!=self.stamp:raise ValueError('Ponownie przeskanuj obraz.')
        if h.length>32<<20:raise ValueError('Podgląd dostępny dla plików do 32 MB. Większe pliki można zapisać.')
        def job(stop,msg):
            msg('Przygotowuję podgląd…')
            worker=Path(core.__file__).with_name('safe_view.py')
            try:
                raw=subprocess.run([sys.executable,'-B','-P',str(worker),str(path),str(at),str(h.length),ext],capture_output=True,timeout=8,check=True,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
                return json.loads(raw.stdout)
            except Exception:raise ValueError('Nie można przygotować podglądu. Możliwe uszkodzenie lub nieobsługiwany format.')
        def done(data):
            self.state.setText(h.details());d=QDialog(self);d.setWindowTitle(h.title());v=QVBoxLayout(d)
            if 'img' in data:
                l=QLabel();pm=QPixmap();pm.loadFromData(base64.b64decode(data['img']));l.setPixmap(pm);v.addWidget(l)
            else:
                l=QPlainTextEdit();l.setReadOnly(True);l.setPlainText(data['text']);v.addWidget(l);d.resize(620,450)
            v.addWidget(label(h.details(),'mini'));d.exec();d.deleteLater()
        self.task(job,done)

def main():
    a=QApplication([sys.argv[0]]);a.setStyle('Fusion');a.setFont(QFont('Segoe UI',10))
    a.setWindowIcon(QIcon(str(Path(__file__).resolve().parents[1]/'resources'/'wallfice.ico')))
    polish_dialogs();win=Rescue();win.show();return a.exec()

