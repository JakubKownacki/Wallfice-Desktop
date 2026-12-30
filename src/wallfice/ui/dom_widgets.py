from pathlib import Path
from PySide6.QtCore import Qt, QUrl, QSize, QMimeData, QStandardPaths
from PySide6.QtGui import QDesktopServices, QPixmap
from PySide6.QtWidgets import (QApplication,QWidget,QLabel,QFrame,QVBoxLayout,QHBoxLayout,QPushButton,QMessageBox,
    QLineEdit,QComboBox,QSpinBox,QDoubleSpinBox,QListWidget,QFileDialog,QScrollArea,QDialog,QDialogButtonBox)
from .word_icons import glyph
from .design.motion import Heading, HoverButton
from wallfice.office import quick

STYLE="""
QWidget#dom{background:#f1f5f8}
QFrame#rail,QFrame#card{background:white;border:1px solid #dfe7ed;border-radius:13px}
QFrame#rail{border:0;border-right:1px solid #dce5ec;border-radius:0}
QLabel{color:#19374c;background:transparent;font-size:14px}
QLabel[role="heading"]{font-size:26px;font-weight:700;color:#132e42}
QLabel[role="title"]{font-size:17px;font-weight:650}
QLabel[role="mini"]{color:#557083;font-size:13px}
QLabel[role="accent"]{color:#007968;font-size:13px;font-weight:650}
QPushButton{background:white;color:#1b3c53;border:1px solid #cfdee6;border-radius:8px;
font-size:13px;font-weight:550;padding:8px 11px;min-height:17px}
QPushButton:hover{background:#edf9f7;border-color:#76b9ad;color:#005e53}
QPushButton:disabled{background:#ebf0f3;color:#8195a3;border-color:#e1e9ef}
QPushButton[role="go"]{background:#007968;border-color:#007968;color:white;font-weight:650;padding:11px 15px}
QPushButton[role="go"]:hover{background:#006152}
QPushButton[role="go"]:disabled{background:#9fbfb9;border-color:#9fbfb9}
QPushButton[role="nav"]{text-align:left;border:none;background:white;padding:8px 10px;font-size:14px}
QPushButton[role="nav"]:checked,QPushButton[role="nav"]:hover{background:#dff4ef;color:#006857}
QPushButton[role="tag"]{padding:7px 8px;color:#007264;border-color:#cae3dc;background:#f1faf7}
QPushButton[role="tag"]:hover{background:#d9f3ea}
QLineEdit,QListWidget,QPlainTextEdit,QComboBox,QSpinBox,QDoubleSpinBox,QDateEdit,QTextEdit{
background:white;color:#19374c;border:1px solid #d2dfe8;border-radius:7px;padding:7px;font-size:14px;selection-background-color:#157669;selection-color:white}
QListWidget{padding:4px}QListWidget::item{padding:8px 5px;border-bottom:1px solid #e8eef2}
QListWidget::item:selected{background:#dff4ef;color:#005d50;border-radius:6px}
QCheckBox{color:#28465b;font-size:13px;spacing:6px}QCheckBox::indicator{width:16px;height:16px}
QScrollArea#domScroll,QWidget#domPage{background:transparent;border:0}
QFrame#dropDom{background:#f6fbfb;border:1px dashed #7ab9b1;border-radius:11px}
QFrame#resultDom{background:#e2f5ee;border:1px solid #bee6db;border-radius:11px}
"""

def notice(parent,msg):
    dlg=QMessageBox(QMessageBox.Warning,"Wallfice · Dom","",QMessageBox.Ok,parent)
    dlg.setTextFormat(Qt.PlainText);dlg.setText(str(msg)[:1600]);dlg.exec()

def confirm(parent,msg):
    dlg=QMessageBox(QMessageBox.Question,"Wallfice · Dom","",QMessageBox.Yes|QMessageBox.No,parent)
    dlg.setTextFormat(Qt.PlainText);dlg.setText(msg);dlg.setDefaultButton(QMessageBox.No)
    return dlg.exec()==QMessageBox.Yes

def guarded(parent,func):
    def go(*_):
        try:return func()
        except Exception as e:notice(parent,str(e) or type(e).__name__)
    return go

def btn(title,fn,art='',role=''):
    w=HoverButton(title);w.setCursor(Qt.PointingHandCursor)
    w.setProperty('role',role);w.clicked.connect(guarded(w,fn))
    tips={'Zapisz ZIP':'Zapisz wszystkie pliki strony w jednym archiwum.',
          'Zrób z AI':'Utwórz projekt na podstawie wpisanego opisu.',
          'Zapisz':'Zapisz zmiany   ·   Ctrl+S','Otwórz':'Wybierz istniejący plik',
          'Pełny widok':'Otwórz podgląd strony w przeglądarce   ·   F5',
          'Telefon':'Sprawdź układ strony na wąskim ekranie',
          'Inny układ':'Zmień kompozycję, zachowując tekst i zdjęcia',
          'Edytuj kod':'Otwórz pliki HTML, CSS i JavaScript',
          'Zmień':'Zastosuj polecenie do obecnej strony. Możesz cofnąć zmianę.',
          'Galeria':'Dodaj galerię ze zdjęć dostępnych w projekcie',
          'Na telefon':'Zwiększ przyciski i dopasuj układ do telefonu',
          'Uprość':'Ukryj dodatkowe sekcje i ogranicz ozdobniki'}
    if title in tips:w.setToolTip(tips[title])
    if art:
        from .design.theme import mark
        mark(w,art);w.setIconSize(QSize(18,18))
        if not title:w.setFixedWidth(37)
    return w

def label(text,role='',wrap=False):
    w=Heading() if role == "heading" else QLabel()
    w.setTextFormat(Qt.PlainText);w.setText(text)
    w.setWordWrap(wrap);w.setProperty('role',role)
    return w

def edit(hint=''):
    w=QLineEdit();w.setPlaceholderText(hint);return w

def combo(items):
    w=QComboBox()
    w.addItems(items)
    w.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
    w.setMinimumContentsLength(4)
    return w

def num(low,high,v=0,suffix='',digits=0):
    w=QDoubleSpinBox() if digits else QSpinBox()
    if digits:w.setDecimals(digits)
    w.setRange(low,high);w.setValue(v);w.setSuffix(suffix)
    return w

def row(*items):
    lay=QHBoxLayout();lay.setSpacing(7)
    for it in items:
        if it is None:lay.addStretch()
        elif isinstance(it,tuple):lay.addWidget(*it)
        elif isinstance(it,str):lay.addWidget(label(it))
        else:lay.addWidget(it)
    return lay

def card(name='card',margin=18):
    w=QFrame();w.setObjectName(name)
    box=QVBoxLayout(w);box.setContentsMargins(margin,margin,margin,margin);box.setSpacing(10)
    return w,box

def folder():return Path(QStandardPaths.writableLocation(QStandardPaths.DownloadLocation) or Path.home())

def reveal(p):
    p=Path(p)
    if not p.exists() or not QDesktopServices.openUrl(QUrl.fromLocalFile(str(p if p.is_dir() else p.parent))):raise ValueError("Nie można otworzyć folderu.")

def copyfiles(paths):
    mime=QMimeData();mime.setUrls([QUrl.fromLocalFile(str(p)) for p in paths]);QApplication.clipboard().setMimeData(mime)

def save(parent,title,ext,raw):
    name,_=QFileDialog.getSaveFileName(parent,"Zapisz nową kopię",str(quick.free_path(folder(),title,ext)),f"Plik (*{ext})")
    if name:
        p=Path(name)
        if p.suffix.lower()!=ext:p=Path(str(p)+ext)
        if p.exists():raise ValueError("Wybierz nową nazwę, żeby zachować istniejący plik.")
        quick.write_new(p,raw)
        from .saved_notice import show
        show(parent,p)
        return p

def pixmap(im):
    pix=QPixmap();pix.loadFromData(quick.encode(im));return pix

def preview(parent,rows,start=0):
    dlg=QDialog(parent);dlg.setWindowTitle("Widok pliku");dlg.resize(800,720)
    lay=QVBoxLayout(dlg);heading=label('','title',True);lay.addWidget(heading)
    area=QScrollArea();area.setWidgetResizable(False);area.setAlignment(Qt.AlignCenter)
    img=QLabel();area.setWidget(img);lay.addWidget(area,1)
    n=start;zoom=False
    def draw(delta=0):
        nonlocal n
        n=max(0,min(len(rows)-1,n+delta))
        p=rows[n];heading.setText(f"{n+1} / {len(rows)}    {p.label}")
        before.setEnabled(n>0);after.setEnabled(n+1<len(rows))
        pm=pixmap(quick.page_image(p,2400 if zoom else 1200))
        if not zoom:pm=pm.scaled(max(200,area.width()-15),max(200,area.height()-15),Qt.KeepAspectRatio,Qt.SmoothTransformation)
        img.setPixmap(pm);img.resize(pm.size())
        closer.setText('Dopasuj' if zoom else 'Powiększ')
    def toggle():
        nonlocal zoom
        zoom=not zoom;draw()
    before=btn('Wstecz',lambda:draw(-1),'ChevronLeft')
    after=btn('Dalej',lambda:draw(1),'ChevronRight')
    closer=btn("Powiększ",toggle)
    lay.addLayout(row(before,after,closer,None,btn('Zamknij',dlg.accept)))
    dlg.show();draw();dlg.exec()

