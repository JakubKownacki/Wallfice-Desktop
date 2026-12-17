import os,sys,subprocess,base64,json,threading,ctypes
from pathlib import Path
from .design.theme import bind as bind_theme
from PySide6.QtCore import Qt,Signal,QThread
from PySide6.QtWidgets import (QWidget,QDialog,QLabel,QLineEdit,QComboBox,QTableWidget,QTableWidgetItem,
    QHeaderView,QMessageBox,QVBoxLayout,QAbstractItemView,QFileDialog,QApplication,QPlainTextEdit)
from PySide6.QtGui import QPixmap,QIcon,QFont
from .dom_widgets import row,label,btn,edit,STYLE,confirm,guarded,combo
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
        self.setWindowTitle('Wallfice   /   Ratunek');self.resize(1130,712);self.hits=[];self.job=None;self.in_bin=False
        v=QVBoxLayout(self);v.setContentsMargins(23,21,23,20);v.setSpacing(12)
        top=label('Ratunek  ·  Odzyskiwanie plików','heading');v.addLayout(row(top,None,label('Odczyt lokalny','accent')))
        v.addWidget(label('Jeśli pliki zniknęły, przestań używać nośnika. Nie instaluj na nim programu. Przy stukaniu, błędach lub rozłączaniu dysku przerwij próbę i skontaktuj się ze specjalistą.','',True))
        self.why=combo(['Usunięcie plików lub szybkie formatowanie','Zła wersja lub dokument, który nie chce się otworzyć','Dysk wyzerowany, SSD lub szyfrowanie','Nośnik znika, stuka lub zgłasza błędy'])
        self.hint=label('','mini',True);v.addWidget(self.why);v.addWidget(self.hint)
        self.repair_btn=btn('Odbuduj kopię DOCX, XLSX, PPTX lub ZIP…',self.repair,'Files','go')
        v.addWidget(self.repair_btn)
        self.controls=QWidget();area=QVBoxLayout(self.controls);area.setContentsMargins(0,0,0,0)
        self.open=btn('Skanuj obraz dysku',self.choose,'Search','go')
        self.trash=btn('Sprawdź Kosz…',self.bin_dialog,'FolderOpen','go')
        area.addLayout(row(self.trash,self.open,btn('Utwórz obraz woluminu…',self.make,'Files'),None,label('IMG   DD   BIN   RAW','mini')))
        self.location=label('Wybierz nośnik z Koszem lub gotowy obraz dysku.','mini',True)
        area.addWidget(self.location)
        self.query=edit('Szukaj nazwy, folderu, daty…');self.query.textChanged.connect(self.filter)
        self.origin=combo(['Wszystkie','Usunięte','Sygnatury']);self.origin.setMinimumWidth(128);self.origin.currentIndexChanged.connect(self.filter)
        self.condition=combo(['Każdy stan','Z granicami formatu','Niepewne fragmenty'])
        self.condition.setMinimumWidth(202);self.condition.setAccessibleName('Stan odzyskanych danych')
        self.condition.currentIndexChanged.connect(self.filter)
        area.addLayout(row((self.query,1),self.origin,self.condition,btn('Zaznacz widoczne',self.select),btn('Wyczyść wybór',self.unselect)))
        self.table=QTableWidget(0,5);self.table.setHorizontalHeaderLabels(['Nazwa lub pozycja','Bajty','Źródło','Stan','Dawny folder'])
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows);self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.verticalHeader().hide();self.table.setShowGrid(False);self.table.setAlternatingRowColors(True)
        self.table.horizontalHeader().setSectionResizeMode(0,QHeaderView.Stretch)
        self.table.setColumnWidth(1,105);self.table.setColumnWidth(2,155);self.table.setColumnWidth(3,184);self.table.setColumnWidth(4,236)
        self.table.itemChanged.connect(self.count);self.table.cellDoubleClicked.connect(guarded(self,self.preview))
        area.addWidget(self.table,1);self.total=label('Brak zaznaczonych plików.','mini')
        area.addLayout(row(self.total,None,btn('Podgląd',self.preview,'Eye'),btn('Zapisz na innym dysku',self.restore,'Save','go')))
        v.addWidget(self.controls,1)
        self.state=label('Wyszukiwanie po zawartości może też znaleźć istniejące pliki. Kontrola formatu nie potwierdza pełnej zgodności z oryginałem.','mini',True)
        self.stop=btn('Zatrzymaj',lambda:self.job.stop.set());self.stop.hide()
        self.results=btn('Otwórz folder wyników',self.open_results,'FolderOpen')
        self.results.hide()
        v.addLayout(row((self.state,1),self.results,self.stop))
        self.why.currentIndexChanged.connect(self.explain);self.explain(0)
    def explain(self,i):
        self.hint.setText(['Sprawdź Kosz i kopie zapasowe. Na innym komputerze wykonaj obraz stabilnego woluminu i przeskanuj kopię. Nie formatuj źródła.',
        'Gdy brakuje końcowego katalogu ZIP, można odtworzyć go w nowej kopii. Inne uszkodzenia · sprawdź wersje lub wybierz „Odzyskaj tekst z dokumentu”.',
        'Po wyzerowaniu dostępne mogą być jedynie kopie zapasowe. Na SSD po TRIM część danych może zniknąć. Zablokowany nośnik wymaga własnego klucza.',
        'Przerwij pracę z urządzeniem. Nie wykonuj kolejnych skanów ani napraw. Skorzystaj z pomocy specjalisty od odzyskiwania danych.'][i])
        self.controls.setEnabled(i==0)
        self.repair_btn.setVisible(i==1)
    def task(self,fn,done):
        if self.job:return
        t=self.job=Task(self,fn);t.message.connect(self.state.setText)
        self.controls.setEnabled(False);self.why.setEnabled(False);self.repair_btn.setEnabled(False);self.stop.show()
        def finish():
            self.job=None;self.controls.setEnabled(self.why.currentIndex()==0);self.repair_btn.setEnabled(True);self.why.setEnabled(True);self.stop.hide()
            if t.error:self.state.setText(t.error)
            else:guarded(self,lambda:done(t.result))()
            t.deleteLater()
        t.finished.connect(finish);t.start()
    def closeEvent(self,event):
        if self.job:self.job.stop.set();event.ignore()
        else:super().closeEvent(event)
    def choose(self):
        p=QFileDialog.getOpenFileName(self,'Obraz sektorowy','','Obraz (*.img *.dd *.bin *.raw *.ima)')[0]
        if p:self.scan(Path(p))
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
        self.in_bin=trash
        self.hits=[]
        self.table.setRowCount(0)
        self.query.clear()
        for box in (self.condition,self.origin):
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
            cells=('Kosz',h.date,str(h.original.parent)) if self.in_bin else (h.source,h.status,h.folder or 'Brak danych')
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

    def scan(self,p):
        if self.job:return
        stamp=core.fingerprint(p)
        self.reset_scan(False)
        self.location.setText("Obraz  ·  "+str(p))
        def ready(hits):
            if stamp!=core.fingerprint(p):raise ValueError('Obraz uległ zmianie.')
            self.path=p;self.stamp=stamp
            self.populate(hits)
        self.task(lambda stop,msg:core.scan(p,stop,msg),ready)
    def make(self):
        if os.name!='nt':raise ValueError('Kopiowanie woluminu wymaga Windows. Możesz przeskanować istniejący obraz.')
        from PySide6.QtWidgets import QInputDialog
        if not ctypes.windll.shell32.IsUserAnAdmin():raise ValueError('Obrazowanie wymaga odczytu woluminu. Uruchom samodzielny Ratunek z USB jako administrator na innym komputerze.')
        drives=[chr(65+i)+':' for i in range(26) if ctypes.windll.kernel32.GetLogicalDrives()&(1<<i)]
        letter,ok=QInputDialog.getItem(self,'Źródło','Stabilny, dodatkowy wolumin do odczytu',drives,0,False)
        if not ok:return
        path=QFileDialog.getSaveFileName(self,'Nowy obraz na osobnym dysku lub nazwa przerwanego obrazu','Kopia.img','Surowy obraz (*.img)')[0]
        if not path:return
        if not path.lower().endswith('.img'):path+='.img'
        if not confirm(self,f'Kopiować {letter} do {path}? Zamknij wszystkie programy używające woluminu. Windows może nadal zapisywać na podłączonym urządzeniu.'):return
        self.task(lambda stop,msg:core.image_volume(letter,Path(path),stop,msg),lambda p:self.state.setText('Kopia potwierdzona. Wybierz „Skanuj obraz dysku” i otwórz '+str(p)))
    def filter(self,*_):
        for i,h in enumerate(self.hits):
            hide=self.query.text().casefold() not in (h.title()+' '+h.details()).casefold()
            if self.in_bin:
                self.table.setRowHidden(i,hide)
                continue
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
        folder=QFileDialog.getExistingDirectory(self,'Na innym dysku niż obraz i pierwotny nośnik')
        warning='Skopiować wybrane pliki? Źródło pozostanie w Koszu. Sprawdź kopie przed otwarciem.' if self.in_bin else 'Czy odłączono oryginalny nośnik? Kopie zapisuj wyłącznie na innym dysku. Pliki z obcego źródła sprawdź przed otwarciem.'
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
            if salvage.pair(h.meta)!=h:raise ValueError("Wpis zmienił się. Sprawdź Kosz ponownie.")
            self.state.setText("Przed usunięciem  ·  "+h.details())
            return
        if core.fingerprint(self.path)!=self.stamp:raise ValueError('Ponownie przeskanuj obraz.')
        if h.length>32<<20:raise ValueError('Podgląd dostępny dla plików do 32 MB. Większe pliki można zapisać.')
        def job(stop,msg):
            msg('Przygotowuję podgląd…')
            worker=Path(core.__file__).with_name('safe_view.py')
            try:
                raw=subprocess.run([sys.executable,'-B','-P',str(worker),str(self.path),str(h.at),str(h.length),h.ext],capture_output=True,timeout=8,check=True,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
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
    win=Rescue();win.show();return a.exec()

