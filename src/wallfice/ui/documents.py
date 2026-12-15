"""A shared, project-scoped document chooser for both desktops."""
import json
from .design.theme import bind as bind_theme
from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence,QShortcut
from PySide6.QtWidgets import (QDialog,QLabel,QLineEdit,QComboBox,QTreeWidget,QTreeWidgetItem,
    QVBoxLayout,QHBoxLayout,QHeaderView,QPushButton)
from wallfice.office import hub
from wallfice.domain.language import fold
from .word_icons import glyph

KINDS={'docx':('FileText','#266194'),'xlsx':('Table2','#067057'),
       'pptx':('PanelsTopLeft','#b64720'),'pdf':('FileOutput','#b63030')}


class Documents(QDialog):
    def __init__(self,parent,w):
        super().__init__(parent)
        self.store=w.store;self.project=w.project
        self.setWindowTitle("Moje dokumenty");self.resize(750,520)
        bind_theme(self,"""
        QDialog{background:#f4f7f9} QLabel{color:#19374c;background:transparent}
        QLineEdit,QComboBox,QPushButton,QTreeWidget{background:white;color:#1b3c53;border:1px solid #cddbe3;border-radius:7px;padding:8px}
        QPushButton:disabled{color:#8096a2;background:#e6edf2}
        QPushButton:hover{border-color:#268e81} QPushButton#open:enabled{color:white;background:#007968;padding:9px 24px}
        QTreeWidget::item{padding:7px;border-radius:3px} QTreeWidget::item:selected{background:#dbf2ed;color:#064339}
        QHeaderView::section{background:white;color:#496779;padding:7px;border:0;border-bottom:1px solid #dfe7ec}
        """)
        box=QVBoxLayout(self);box.setContentsMargins(22,18,22,18);box.setSpacing(12)
        name=next((x['name'] for x in self.store.projects() if x['id']==w.project),'')
        heading=QLabel("Moje dokumenty");heading.setStyleSheet("font-size:23px;font-weight:bold")
        box.addWidget(heading)
        self.sub=QLabel("Wersje robocze  ·  "+name);self.sub.setTextFormat(Qt.PlainText);box.addWidget(self.sub)
        row=QHBoxLayout();box.addLayout(row)
        self.q=QLineEdit();self.q.setPlaceholderText("Szukaj po nazwie lub formacie");self.q.setClearButtonEnabled(True)
        self.kind=QComboBox();self.kind.addItems(['Wszystkie formaty']+[k.upper() for k in KINDS])
        row.addWidget(self.q,1);row.addWidget(self.kind)
        self.list=QTreeWidget();self.list.setHeaderLabels(['Nazwa','Format','Wersja','Numer'])
        self.list.setRootIsDecorated(False);self.list.setUniformRowHeights(True)
        self.list.header().setSectionResizeMode(0,QHeaderView.Stretch)
        for i in [1,2,3]:self.list.setColumnWidth(i,83)
        box.addWidget(self.list,1)
        self.empty=QLabel();self.empty.setAlignment(Qt.AlignCenter);self.empty.setWordWrap(True);box.addWidget(self.empty,1)
        bar=QHBoxLayout();box.addLayout(bar)
        self.pin=QPushButton("Przypnij");self.pin.setAutoDefault(False);bar.addWidget(self.pin)
        self.counter=QLabel();bar.addWidget(self.counter);bar.addStretch()
        close=QPushButton("Anuluj");close.setAutoDefault(False);close.clicked.connect(self.reject);bar.addWidget(close)
        self.open_btn=QPushButton("Otwórz");self.open_btn.setObjectName("open");self.open_btn.setDefault(True)
        self.open_btn.clicked.connect(self.accept);bar.addWidget(self.open_btn)
        self.rows=self.store.db.execute("""SELECT id,title,kind,revision FROM editor_files WHERE project=?
            UNION ALL SELECT id,title,'xlsx',revision FROM sheet_drafts WHERE project=?""",(self.project,self.project)).fetchall()
        self.pins=set(json.loads(hub.get(self.store,self.project,"pinned_documents","[]")))
        self.q.textChanged.connect(self.refresh);self.kind.currentIndexChanged.connect(self.refresh)
        self.list.itemActivated.connect(self.accept);self.list.currentItemChanged.connect(self.state)
        self.pin.clicked.connect(self.toggle)
        QShortcut(QKeySequence("Ctrl+F"),self,activated=self.q.setFocus)
        QShortcut(QKeySequence("Down"),self.q,activated=self.list.setFocus)
        self.refresh();self.q.setFocus()

    def selected(self):
        item=self.list.currentItem()
        return item.data(0,Qt.UserRole) if item else None

    def state(self):
        selection=self.selected()
        self.pin.setEnabled(bool(selection));self.open_btn.setEnabled(bool(selection))
        self.pin.setText("Odepnij" if selection in self.pins else "Przypnij")

    def toggle(self):
        key=self.selected()
        if not key:return
        self.pins.symmetric_difference_update({key})
        hub.put(self.store,self.project,"pinned_documents",json.dumps(sorted(self.pins)))
        self.refresh()

    def refresh(self,*_):
        prev=self.selected();self.list.clear()
        q=fold(self.q.text()).split()
        def key(r):return r['kind']+'-'+str(r['id'])
        for r in sorted(self.rows,key=lambda r:(key(r) not in self.pins,fold(r['title']),-r['id'])):
            kind=r['kind']
            if kind not in KINDS or self.kind.currentIndex() and kind!=self.kind.currentText().lower():continue
            if not all(t in fold(r['title']+' '+kind) for t in q):continue
            ident=key(r);icon,color=KINDS[kind]
            prefix="★   " if ident in self.pins else ""
            item=QTreeWidgetItem([prefix+r['title'],kind.upper(),str(r['revision']+1),str(r['id'])])
            item.setData(0,Qt.UserRole,ident);item.setIcon(0,glyph(icon,color))
            self.list.addTopLevelItem(item)
            if prev==ident:self.list.setCurrentItem(item)
        n=self.list.topLevelItemCount()
        self.list.setVisible(bool(n));self.empty.setVisible(not n)
        self.empty.setText("Brak wyników. Zmień filtr lub wyszukiwaną nazwę." if self.rows else
                           "W tym projekcie nie ma jeszcze dokumentów. Utwórz nowy plik albo otwórz dokument z dysku.")
        if n and not self.list.currentItem():self.list.setCurrentItem(self.list.topLevelItem(0))
        self.counter.setText(f"{n} z {len(self.rows)}");self.state()


def choose(parent,w,before=None):
    dialog=Documents(parent,w)
    try:
        if dialog.exec() and dialog.selected() and w.project==dialog.project:
            kind,ident=dialog.selected().split('-')
            if before:before()
            w.office.simple.open_saved(kind,int(ident))
    finally:dialog.deleteLater()
