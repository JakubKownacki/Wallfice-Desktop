"""One bilingual cue sheet shared by the timeline and independent audio files."""
from pathlib import Path
from .design.theme import bind as bind_theme
from PySide6.QtCore import Qt, QTimer, QSignalBlocker
from PySide6.QtWidgets import (QAbstractItemView, QDialog, QFileDialog, QVBoxLayout, QHeaderView,
    QTableWidget, QTableWidgetItem, QProgressDialog, QPushButton, QMenu)
from PySide6.QtGui import QColor
from .dom_widgets import row,label,btn,save,combo,confirm,guarded,notice,edit
from .comparison import Worker
from ..office import subtitles as sub, speech, quick

STYLE = """
QDialog#captionStudio,QDialog#movie{background:#f3f7fa}
QTableWidget{background:white;alternate-background-color:#f6fafb;color:#183748;
border:1px solid #d6e2ea;border-radius:8px;gridline-color:#e3edf2;font-size:14px;
selection-background-color:#d6f1eb;selection-color:#0a4944}
QTableWidget::item{padding:5px}
QHeaderView::section{background:#163a4e;color:white;font-size:13px;font-weight:bold;
border:none;padding:9px}
QSlider::groove:horizontal{height:6px;background:#d3dfe7;border-radius:3px}
QSlider::sub-page:horizontal{background:#008573;border-radius:3px}
QSlider::handle:horizontal{width:16px;background:#006f62;border-radius:8px;margin:-5px 0}
"""
OUTPUT = ["Polskie", "Angielskie", "PL + EN", "Bez wtapiania"]


def work(parent,title,job):
    """Keep the editor alive even when the user cancels during native inference."""
    dialog = QProgressDialog("Przygotowanie…", "Anuluj", 0, 0, parent)
    dialog.setWindowTitle(title)
    dialog.setMinimumWidth(440)
    dialog.setMinimumDuration(0)
    runner = Worker(dialog,job)
    runner.progress.connect(dialog.setLabelText)
    dialog.canceled.connect(runner.cancel.set)
    runner.finished.connect(dialog.accept)
    QTimer.singleShot(0,runner.start)
    accepted = dialog.exec()
    if not accepted:
        runner.cancel.set()
    # A native inference call can take a while to yield after cancellation.
    # Keep an event loop running and prevent a second job from using its data.
    if runner.isRunning():
        waiting = QProgressDialog("Kończę bieżący etap…", "", 0, 0, parent)
        waiting.setCancelButton(None)
        waiting.setWindowTitle(title)
        waiting.setWindowFlag(Qt.WindowCloseButtonHint, False)
        runner.finished.connect(waiting.accept)
        if runner.isRunning():
            waiting.exec()
        waiting.deleteLater()
    runner.wait()
    dialog.deleteLater()
    if not accepted or runner.cancel.is_set():
        return None
    if runner.error:
        raise ValueError(runner.error)
    return runner.result


def generate(parent,item,language):
    return work(parent, "Napisy AI  •  PL / EN", lambda cancel,p:
        speech.bilingual(item["path"], item["start"], item["end"], language, cancel.is_set, p))


def export_button(parent, read, title):
    button = btn("Zapisz jako",lambda:None,"Save")
    menu = QMenu(button)
    button.setMenu(menu)
    def write(kind,lang=None):
        rows = read()
        if not rows:
            raise ValueError("Dodaj napisy przed zapisem.")
        ext = "."+kind
        if lang:
            raw = sub.track(rows, lang, kind=="vtt").encode("utf-8")
        else:
            raw = sub.document(rows,kind,title)
        result = save(parent, title+" - "+(lang or "PL-EN").upper(), ext, raw)
        if result:
            parent.setWindowTitle("Zapisano   ·   "+str(result))
    for kind in ("srt","vtt"):
        for mode,desc in zip(sub.LANGS[:3],OUTPUT):
            menu.addAction(kind.upper()+"   ·   "+desc,guarded(parent,lambda k=kind,m=mode:write(k,m)))
    menu.addSeparator()
    for k,n in (("docx","Transkrypcja"),("pdf","Do druku"),("xlsx","Lista z czasami"),("pptx","Slajdy z napisami")):
        menu.addAction(k.upper()+"   ·   "+n, guarded(parent, lambda k=k:write(k)))
    return button


class CaptionStudio(QDialog):
    def __init__(self,parent,item,mode="both",audio=False):
        super().__init__(parent)
        self.item = item
        self.setObjectName("captionStudio")
        bind_theme(self,STYLE)
        self.setWindowTitle("Wallfice   /   Napisy")
        self.resize(1060,620)
        self.setWindowFlag(Qt.WindowMaximizeButtonHint)
        box = QVBoxLayout(self)
        box.setContentsMargins(22,18,22,18)
        box.setSpacing(12)
        self.lang = combo(["Wykryj PL / EN","Polski","Angielski"])
        self.lang.setMinimumWidth(151)
        self.lang.setCurrentIndex(("auto","pl","en").index(item.get("language","auto")))
        box.addLayout(row(label("Napisy","heading"),None,"Język nagrania",self.lang,
                          btn("Rozpoznaj i przetłumacz",self.run,"Mic","go")))
        self.info = label("", "accent", True)
        box.addWidget(self.info)
        self.search = edit("Szukaj w obu językach")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self.filter)
        box.addLayout(row((self.search,1),btn("Dodaj wiersz",self.add),btn("Usuń",self.remove),
                          btn("PL → EN",lambda:self.retranslate("pl")),btn("EN → PL",lambda:self.retranslate("en"))))
        self.table = QTableWidget(0,4)
        self.table.setHorizontalHeaderLabels(["Od","Do","Polski","English"])
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setDefaultSectionSize(66)
        self.table.verticalHeader().setMinimumWidth(34)
        for i in (0,1):
            self.table.setColumnWidth(i,125)
        for i in (2,3):
            self.table.horizontalHeader().setSectionResizeMode(i,QHeaderView.Stretch)
        box.addWidget(self.table,1)
        self.hint = label("Dwuklik edytuje czas lub tekst. Strzałki PL / EN tłumaczą zaznaczony wiersz. Sprawdź nazwy, liczby i podział zdań.", "mini", True)
        box.addWidget(self.hint)
        self.output = combo(OUTPUT)
        self.output.setMinimumWidth(145)
        self.output.setCurrentIndex(sub.LANGS.index(mode))
        foot = row(export_button(self,self.read,Path(item["path"]).stem),None)
        if not audio:
            foot.addWidget(label("W filmie"))
            foot.addWidget(self.output)
            foot.addWidget(btn("Anuluj",self.reject))
            foot.addWidget(btn("Zastosuj",self.apply,"Check","go"))
        else:
            foot.addWidget(btn("Zamknij",self.reject))
        box.addLayout(foot)
        self.result_item = None
        self.detected = item.get("language","auto")
        self.dirty = False
        self.fill(item.get("cues",[]))
        self.table.itemChanged.connect(self.changed)
        self.table.currentCellChanged.connect(self.preview_timing)
        self.output.currentIndexChanged.connect(self.preview_timing)
        self.preview_timing()
        for button in self.findChildren(QPushButton):
            button.setAutoDefault(False)

    def changed(self,cell):
        self.dirty = True
        with QSignalBlocker(self.table):
            cell.setToolTip(cell.text())
        self.preview_timing()

    def preview_timing(self,*_):
        i=self.table.currentRow()
        if i<0:
            self.hint.setText("Kliknij „Rozpoznaj i przetłumacz” lub dodaj własny wiersz.")
            return
        cells=[self.table.item(i,k) for k in range(4)]
        if any(cell is None for cell in cells):
            return
        try:
            a,b=(sub.millis(cell.text()) for cell in cells[:2])
            if not 0<=a<b<=round(self.item["length"]*1000):
                raise ValueError
            if i and a<sub.millis(self.table.item(i-1,1).text()):
                self.hint.setText("Ten napis zaczyna się przed końcem poprzedniego. Popraw czas w kolumnie „Od”.")
                return
        except (ValueError,OverflowError):
            self.hint.setText("Sprawdź czas początku i końca. Możesz wpisać sekundy, np. 3,5.")
            return
        pl,en=(cell.text().strip() for cell in cells[2:])
        mode=sub.LANGS[self.output.currentIndex()]
        size=len(pl) if mode=='pl' else len(en) if mode=='en' else max(len(pl),len(en))
        duration=(b-a)/1000
        advice=("Skróć tekst albo wydłuż czas wyświetlania." if size>20*duration
                else "Dwuklik edytuje czas lub tekst. Strzałki PL / EN tłumaczą wybrany wiersz.")
        self.hint.setText(f"Wiersz {i+1}   ·   {duration:.2f} s   ·   {advice}".replace(".",",",1))

    def status(self):
        language = {"auto":"Język automatyczny","en":"Mowa angielska","pl":"Mowa polska"}[self.detected]
        self.info.setText(f"{Path(self.item['path']).name[:65]}    /    {language}    /    Liczba napisów {self.table.rowCount()}    /    Czasy w pliku źródłowym")
        self.preview_timing()

    def reject(self):
        if self.dirty and not confirm(self,"Zamknąć edycję? Niezastosowane poprawki pozostaną tylko w zapisanych plikach."):
            return
        super().reject()

    def fill(self,rows):
        self.search.clear()
        with QSignalBlocker(self.table):
            self.table.setRowCount(0)
            self.table.setRowCount(len(rows))
            for i,r in enumerate(rows):
                self.put(i,r)
            if rows:
                self.table.setCurrentCell(0,2)
        self.status()

    def put(self,i,r):
        for j,value in enumerate((sub.clock(r["a"]),sub.clock(r["b"]),r["pl"],r["en"])):
            cell = QTableWidgetItem(value)
            if j<2:
                cell.setForeground(QColor("#007665"))
            cell.setToolTip(value)
            self.table.setItem(i,j,cell)

    def read(self):
        rows = []
        for i in range(self.table.rowCount()):
            a,b,pl,en = (self.table.item(i,j).text().strip() for j in range(4))
            rows.append(dict(a=sub.millis(a),b=sub.millis(b),pl=pl,en=en))
        sub.validate(rows,round(self.item["length"]*1000))
        return rows

    def apply(self):
        rows = self.read()
        mode = sub.LANGS[self.output.currentIndex()]
        self.result_item = dict(self.item,cues=rows,mode=mode,sub=sub.track(rows,mode),language=self.detected)
        self.accept()

    def run(self):
        if self.table.rowCount() and not confirm(self,"Rozpoznać mowę ponownie i zastąpić obie kolumny po udanym odczycie?"):
            return
        result = generate(self,self.item,("auto","pl","en")[self.lang.currentIndex()])
        if result:
            self.detected, rows = result
            self.fill(rows)
            self.dirty = True

    def selected(self):
        i = self.table.currentRow()
        if i<0 or self.table.isRowHidden(i):
            raise ValueError("Zaznacz widoczny wiersz.")
        return i

    def retranslate(self,lang):
        i = self.selected()
        j = 2 if lang=="pl" else 3
        text = self.table.item(i,j).text().strip()
        if not text:
            raise ValueError("Wpisz tekst do przetłumaczenia.")
        answer = work(self,"Tłumaczenie",lambda c,p:speech.translate([text],lang,c.is_set,p))
        if answer:
            cell = self.table.item(i,5-j)
            if not cell.text() or confirm(self,"Zastąpić tekst w drugim języku?\n\n"+answer[0]):
                cell.setText(answer[0])
                cell.setToolTip(answer[0])

    def add(self):
        self.search.clear()
        i = self.table.currentRow()+1
        a = sub.millis(self.table.item(i-1,1).text()) if i else round(self.item["start"]*1000)
        end = sub.millis(self.table.item(i,0).text()) if i<self.table.rowCount() else round(self.item["length"]*1000)
        if end<=a:
            raise ValueError("Najpierw skróć poprzedni napis, aby zrobić miejsce.")
        self.table.insertRow(i)
        self.put(i,dict(a=a,b=min(a+2000,end),pl="",en=""))
        self.table.setCurrentCell(i,2)
        self.status()

    def remove(self):
        self.table.removeRow(self.selected())
        self.status()
        self.dirty = True

    def filter(self,text):
        for i in range(self.table.rowCount()):
            self.table.setRowHidden(i,not any(text.casefold() in self.table.item(i,j).text().casefold() for j in (2,3)))


def open_audio(parent,path):
    import av
    with path.open("rb") as f,av.open(f,options={"protocol_whitelist":"none"}) as src:
        length = (src.duration or 0) / av.time_base
        if not src.streams.audio or not 0<length<=14400:
            raise ValueError("Wybierz nagranie audio do czterech godzin.")
    dlg = CaptionStudio(parent,dict(path=str(path),start=0.,end=length,length=length),audio=True)
    QTimer.singleShot(60,guarded(dlg,dlg.run))
    dlg.exec()
    dlg.deleteLater()
