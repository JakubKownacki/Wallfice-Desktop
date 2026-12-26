"""One searchable library. Only the selected preview is rendered."""
from contextlib import closing
from io import BytesIO

from PySide6.QtCore import Qt, QTimer, QSignalBlocker
from PySide6.QtGui import QPixmap, QPainter, QImage, QColor, QFont
from PySide6.QtWidgets import (QDialog, QLabel, QLineEdit, QComboBox, QListWidget,
    QVBoxLayout, QHBoxLayout, QPushButton, QScrollArea, QWidget, QMessageBox)
from wallfice.office import templates
from wallfice.office.intent import clean


def preview(item):
    if item.kind == "cv":
        from .cv_print import Book
        return QPixmap.fromImage(Book(item.data,item.theme).image())
    if item.kind == "pptx":
        from pptx import Presentation
        from .slides import draw
        from wallfice.office.atelier import presentation
        slide = Presentation(BytesIO(presentation(item.data,item.theme))).slides[0]
        pix = QPixmap(960,540)
        painter = QPainter(pix)
        try:
            draw(painter,slide,960,540,strict=True)
        finally:
            painter.end()
        return pix
    if item.kind == "site":
        from .site_panels import Canvas
        widget = Canvas()
        widget.resize(990,1040)
        widget.load(item.data,item.theme,"")
        return widget.grab()
    if item.kind == "docx":
        import pypdfium2 as pdfium
        from .word_paper import pdf_bytes
        from wallfice.editors.word import load
        with pdfium.PdfDocument(pdf_bytes(load(templates.letter(item)))) as doc, closing(doc[0]) as page:
            with closing(page.render(scale=1.6)) as bitmap:
                im=bitmap.to_pil().convert("RGB")
                image=QImage(im.tobytes(),im.width,im.height,im.width*3,QImage.Format_RGB888).copy()
                return QPixmap.fromImage(image)
    from wallfice.sheets.book import Book
    writer = templates.workbook(item)
    sheet = writer.active
    buf = BytesIO()
    writer.save(buf)
    book = Book(buf.getvalue())
    widths = [int(col.width*11) for col in sheet.column_dimensions.values()]
    pix = QPixmap(sum(widths),sheet.max_row*57)
    pix.fill(Qt.white)
    painter = QPainter(pix)
    try:
        for i, cells in enumerate(sheet.rows):
            x=0
            for j,cell in enumerate(cells):
                if cell.value is None:
                    continue
                wide = cell.coordinate in sheet.merged_cells
                width = pix.width() if wide else widths[j]
                painter.fillRect(x,i*57,width-1,56,QColor("#"+cell.fill.fgColor.rgb[-6:]))
                painter.setPen(QColor("#"+cell.font.color.rgb[-6:]))
                font=QFont("Segoe UI")
                font.setBold(cell.font.bold)
                font.setPixelSize(22 if not i else 15)
                painter.setFont(font)
                painter.drawText(x+8,i*57,width-16,56,Qt.AlignVCenter|Qt.TextWordWrap,
                                 book.display(sheet.title,cell.coordinate))
                if wide:
                    break
                x+=widths[j]
    finally:
        painter.end()
    return pix


def studio(start, item, source=""):
    from .atelier import Studio
    win = start.open_window(object(),lambda:Studio(start, item.kind=="cv", source,initial=item))
    return win


def use(start, item):
    h = start.h
    if item.kind in ("cv","pptx"):
        return studio(start,item)
    if item.kind=="site":
        from .site_studio import Studio
        win = start.open_window("code", lambda:Studio(start))
        # Confirm and snapshot any prior project before touching palette, code or contact.
        if not win.ensure():
            return
        if win.dirty and not win.reset_project():
            return
        with QSignalBlocker(win.palette), QSignalBlocker(win.designer.initial):
            win.palette.setCurrentText(item.theme)
            win.designer.initial.setCurrentIndex(0)
        win.kind.setCurrentText(item.title)
        win.apply(item.data.copy(),mail="")
        return win
    if not h.ready_to_open():
        return
    title = item.title+" · "+item.group
    if item.kind=="docx":
        from wallfice.editors.files import DocumentDraft
        draft = DocumentDraft(start.store,h.w.project,"docx",title,templates.letter(item))
    else:
        from wallfice.sheets.workspace import Draft
        draft = Draft.create(start.store,h.w.project,title,templates.sheet_bytes(item))
    h.change(False,False)
    h.w.office.simple.open_saved(item.kind,draft.id)
    return draft


class Library(QDialog):
    def __init__(self,start):
        super().__init__(start)
        self.start=start
        self.setWindowTitle("Wallfice   /   Biblioteka szablonów")
        self.resize(990,680)
        layout=QHBoxLayout(self)
        side=QWidget()
        side.setMaximumWidth(322)
        left=QVBoxLayout(side)
        layout.addWidget(side)
        right=QVBoxLayout()
        layout.addLayout(right,1)
        from collections import OrderedDict
        self.cache=OrderedDict()
        self.cache_bytes=0
        self.entries=list(templates.items())
        self.search_index=[(x,clean(x.group+" "+x.title+" "+str(x.data))) for x in self.entries]
        self.filter=QComboBox()
        self.filter.setAccessibleName("Rodzaj szablonu")
        self.filter.addItems(["Wszystkie kategorie",*dict.fromkeys(x.group for x in self.entries)])
        self.query=QLineEdit()
        self.query.setPlaceholderText("Szukaj, np. remont, sklep, CV…")
        self.query.setAccessibleName("Szukaj szablonów")
        self.list=QListWidget()
        self.list.setAccessibleName("Szablony")
        self.list.setSpacing(3)
        self.list.setWordWrap(True)
        self.total=QLabel()
        for w in [self.query,self.filter,self.total,self.list]:
            left.addWidget(w)
        self.name=QLabel()
        self.name.setStyleSheet("font-size:18px;font-weight:600")
        right.addWidget(self.name)
        self.scroll=QScrollArea()
        self.scroll.setAlignment(Qt.AlignCenter)
        self.image=QLabel()
        self.image.setAlignment(Qt.AlignCenter)
        self.scroll.setWidget(self.image)
        right.addWidget(self.scroll,1)
        self.hint=QLabel()
        self.hint.setWordWrap(True)
        right.addWidget(self.hint)
        buttons=QHBoxLayout()
        right.addLayout(buttons)
        self.zoom=QPushButton("Powiększ")
        self.zoom.setCheckable(True)
        self.zoom.toggled.connect(self.fit)
        buttons.addWidget(self.zoom)
        buttons.addStretch()
        close=QPushButton("Wróć")
        close.clicked.connect(self.reject)
        buttons.addWidget(close)
        self.apply=QPushButton("Użyj szablonu")
        self.apply.setProperty("role","go")
        self.apply.clicked.connect(self.accept)
        self.apply.setDefault(True)
        buttons.addWidget(self.apply)
        self.timer=QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.render)
        self.filter.currentIndexChanged.connect(self.search)
        self.query.textChanged.connect(self.search)
        self.list.currentRowChanged.connect(self.select)
        self.list.itemDoubleClicked.connect(lambda *_: self.apply.click())
        self.search()

    def search(self):
        words=clean(self.query.text()).split()
        group=self.filter.currentText() if self.filter.currentIndex() else None
        self.matches=[x for x,tokens in self.search_index
                      if (not group or group==x.group) and all(part in tokens for part in words)]
        self.total.setText(f"Wyniki    {len(self.matches)} / {len(self.entries)}")
        with QSignalBlocker(self.list):
            self.list.clear()
            self.list.addItems([x.title+"   ·   "+x.group for x in self.matches])
            self.list.setCurrentRow(0 if self.matches else -1)
        self.select()

    def select(self):
        self.timer.stop()
        self.pix=None
        self.image.clear()
        self.apply.setEnabled(False)
        index=self.list.currentRow()
        self.chosen=self.matches[index] if index>=0 else None
        self.name.setText(self.chosen.title if self.chosen else "Brak wyników")
        self.hint.setText("Przygotowuję podgląd…" if self.chosen else "Zmień kategorię lub skróć wyszukiwanie.")
        if self.chosen:
            if (self.chosen.group,self.chosen.title) in self.cache:
                self.render()
            else:
                self.timer.start(85)

    def render(self):
        try:
            if self.chosen is None:
                return
            key=self.chosen.group,self.chosen.title
            if key not in self.cache:
                self.pix=preview(self.chosen)
                size=self.pix.width()*self.pix.height()*self.pix.depth()//8
                if size<=24*1024**2:
                    while self.cache and self.cache_bytes+size>24*1024**2:
                        self.cache_bytes-=self.cache.popitem(last=False)[1][1]
                    self.cache[key]=(self.pix,size)
                    self.cache_bytes+=size
            else:
                self.pix=self.cache[key][0]
                self.cache.move_to_end(key)
            self.fit()
            self.apply.setEnabled(True)
            self.hint.setText(self.chosen.group+"   ·   "+{
                "Umowy":"Szkic do uzgodnienia z drugą stroną. Uzupełnij warunki przed podpisaniem.",
                "Faktury":"Przykładowe dane i stawki. Sprawdź wymagane pola przed wystawieniem.",
                "Strony internetowe":"Otwórz projekt w kreatorze i sprawdź widok telefonu.",
            }.get(self.chosen.group,"Edytuj własną kopię. Zastąp przykładowe treści swoimi danymi."))
        except Exception as exc:
            self.hint.setText("Błąd podglądu · "+str(exc))

    def fit(self):
        if getattr(self,"pix",None):
            pix=self.pix if self.zoom.isChecked() else self.pix.scaled(
                self.scroll.viewport().size(),Qt.KeepAspectRatio,Qt.SmoothTransformation)
            self.image.setPixmap(pix)
            self.image.resize(pix.size())
            self.zoom.setText("Dopasuj" if self.zoom.isChecked() else "Powiększ")

    def resizeEvent(self,event):
        super().resizeEvent(event)
        self.fit()


def browse(start):
    dialog=Library(start)
    try:
        if dialog.exec() and dialog.chosen and dialog.apply.isEnabled():
            use(start,dialog.chosen)
    except Exception as exc:
        QMessageBox.warning(start,"Biblioteka szablonów",str(exc))
    finally:
        dialog.deleteLater()


def from_brief(start,text):
    from shiboken6 import isValid
    from wallfice.office import cv_request, atelier
    from . import comparison, dom_tools
    win=studio(start, cv_request.draft(text),text)
    start.input.clear()
    win.inputs["name"].setPlaceholderText("Wpisz imię i nazwisko")
    win.inputs["contact"].setPlaceholderText("Telefon lub adres e-mail")
    win.status.setText("Szkic z opisu   ·   Uzupełnij dane i sprawdź treść przed eksportem.")
    if not comparison.model_path(start.store.home).is_file():
        return win
    before=win.values()
    def job(engine,cancel,progress):
        return atelier.suggest(engine,text,True,1,cancel,progress)
    def ready(data):
        if not isValid(win) or win.project!=start.h.w.project or win.source.text()!=text:
            return
        current=win.values()
        changes={k:v for k,v in data.items() if k in ("bio","skills","school","jobs","projects")
                 and v.strip() and current[k]==before[k]}
        if changes:
            win.fill(changes)
            win.dirty=True
            win.status.setText("Szkic AI   ·   Sprawdź fakty i uzupełnij dane kontaktowe.")
    dom_tools.ai(start.h,"Dopracowuję CV",job,ready)
    return win
