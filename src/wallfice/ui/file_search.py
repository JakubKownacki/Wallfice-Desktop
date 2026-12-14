"""Find an excerpt, jump to its source, or export the filtered occurrences."""
from dataclasses import dataclass
from io import BytesIO
import re
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QKeySequence,QShortcut
from PySide6.QtWidgets import (QApplication,QCheckBox,QDialog,QVBoxLayout,QListWidget,
                              QListWidgetItem,QPlainTextEdit,QAbstractItemView)
from .dom_widgets import label,row,btn,edit,save,guarded,STYLE
from wallfice.office.intent import clean


@dataclass(frozen=True)
class Entry:
    where: str
    value: str
    target: tuple


def slide_text(shape):
    if shape.has_text_frame:
        return shape.text
    if shape.has_table:
        return "\n".join("  ".join(c.text for c in r.cells) for r in shape.table.rows)
    if hasattr(shape,"shapes"):
        return "\n".join(slide_text(s) for s in shape.shapes)
    return ""


def index(e,kind):
    if kind=="docx":
        from ..editors import word
        e.commit()
        for i,p in enumerate(e.paras):
            text=word.text(p)
            if text.strip():
                yield Entry(f"Akapit {i+1}",text,(i,))
    elif kind=="xlsx":
        from .sheet_editor import entry_text
        from ..sheets.book import valid_addr
        for name,sheet in e.book.sheets.items():
            if not sheet.visible:continue
            for addr in sorted(sheet.base.keys()|sheet.changes.keys(),key=valid_addr):
                text=entry_text(e.book,name,addr)
                if text:
                    value=e.book.display(name,addr)
                    if value and value!=text:text+="   •   "+str(value)
                    yield Entry(f"{name}   /   {addr}",text,(name,addr))
    elif kind=="pdf":
        for i,page in enumerate(e.doc.pages):
            value=page.extract_text() or ""
            if value.strip():
                yield Entry(f"Strona {i+1}",value,(i,))
    elif kind=="pptx":
        for i,slide in enumerate(e.prs.slides):
            for j,shape in enumerate(slide.shapes):
                value=slide_text(shape)
                if value.strip():
                    yield Entry(f"Slajd {i+1}   /   Obiekt {j+1}",value,(i,j))


def jump(e,kind,target):
    if kind=="docx":
        e.goto_paragraph(*target)
    elif kind=="pdf":
        from .pdf_studio import jump as page
        page(e,*target)
    elif kind=="pptx":
        e.pages.setCurrentRow(target[0])
        e.select(target[1])
    else:
        e.focus_cell(*target)


def find(rows,query,whole=False,exact=False):
    key=(lambda s:s) if exact else clean
    q=key(query.strip())
    pattern=re.compile(r"(?<!\w)"+re.escape(q)+r"(?!\w)" if whole and q else re.escape(q))
    for entry in rows:
        text=" ".join(entry.value.split())
        hit=pattern.search(key(text))
        if hit or q in key(entry.where) and not whole:
            pos=max(0,hit.start()-45) if hit else 0
            yield entry,("…" if pos else "")+text[pos:pos+115]+("…" if len(text)>pos+115 else "")


def report(matches):
    import xlsxwriter
    buf=BytesIO()
    book=xlsxwriter.Workbook(buf,{"in_memory":True,"strings_to_formulas":False,"strings_to_urls":False})
    sheet=book.add_worksheet("Wyniki")
    title=book.add_format({"bold":True,"bg_color":"#10475B","font_color":"white"})
    body=book.add_format({"valign":"vcenter","text_wrap":True})
    sheet.write_row(0,0,["Położenie","Fragment"],title)
    sheet.freeze_panes(1,1)
    sheet.set_column("A:A",33)
    sheet.set_column("B:B",90)
    for i,(entry,snippet) in enumerate(matches,1):
        sheet.set_row(i,36)
        sheet.write_row(i,0,[entry.where,snippet],body)
    sheet.autofilter(0,0,len(matches),1)
    book.close()
    return buf.getvalue()


def extract_pdf(e,matches):
    from ..editors import pdf
    from pypdf import PdfWriter
    if e.doc.get_fields():
        raise ValueError("Dokument ma pola formularza. Zapisz wyniki w arkuszu.")
    writer=PdfWriter()
    for entry,_ in matches:
        writer.add_page(e.doc.pages[entry.target[0]])
    data=pdf.saved(writer)
    pdf.reader(data)
    return data


class Search(QDialog):
    def __init__(self,e,kind):
        super().__init__(e)
        self.e=e
        self.kind=kind
        self.rows=[]
        self.matches=[]
        self.setWindowTitle("Wallfice   /   Szukaj w pliku")
        self.setStyleSheet(STYLE+"QDialog{background:#f4f8fa}")
        self.resize(820,590)
        v=QVBoxLayout(self)
        v.setContentsMargins(20,18,20,18)
        v.setSpacing(10)
        v.addLayout(row(label("Szukaj w pliku","heading"),None,label(kind.upper(),"accent")))
        self.query=edit({"docx":"Szukaj w treści i tabelach","pdf":"Szukaj w warstwie tekstowej PDF",
                         "xlsx":"Wartość, adres lub formuła we wszystkich widocznych arkuszach",
                         "pptx":"Szukaj w polach i tabelach na slajdach"}[kind])
        self.query.setClearButtonEnabled(True)
        v.addWidget(self.query)
        self.whole=QCheckBox("Całe słowo")
        self.exact=QCheckBox("Rozróżniaj wielkość liter i znaki polskie")
        self.count=label("Odczyt…","accent")
        v.addLayout(row(self.whole,self.exact,None,self.count))
        self.list=QListWidget()
        self.list.setSelectionMode(QAbstractItemView.SingleSelection)
        self.list.setUniformItemSizes(True)
        v.addWidget(self.list,2)
        self.preview=QPlainTextEdit()
        self.preview.setReadOnly(True)
        v.addWidget(self.preview,1)
        self.more=label("","mini",True)
        v.addWidget(self.more)
        actions=row(btn("Wyniki do XLSX",self.export,"Save"))
        if kind=="pdf":
            actions.addWidget(btn("Zapisz znalezione strony",self.pages))
        actions.addStretch()
        actions.addWidget(btn("Zamknij",self.reject))
        actions.addWidget(btn("Przejdź do wyniku",self.navigate,"ChevronRight","go"))
        v.addLayout(actions)
        self.wait=QTimer(self)
        self.wait.setSingleShot(True)
        self.wait.timeout.connect(self.refresh)
        self.query.textChanged.connect(lambda *_:self.wait.start(130))
        self.whole.toggled.connect(self.refresh)
        self.exact.toggled.connect(self.refresh)
        self.list.currentRowChanged.connect(self.details)
        self.list.itemActivated.connect(guarded(self,self.navigate))
        self.query.returnPressed.connect(guarded(self,self.navigate))
        from PySide6.QtWidgets import QPushButton
        for b in self.findChildren(QPushButton):b.setAutoDefault(False)
        self.query.setFocus()
        self.iterator=index(e,kind)
        self.pump=QTimer(self)
        self.pump.timeout.connect(guarded(self,self.step))
        self.finished.connect(self.pump.stop)
        self.pump.start(1)
        self.loaded=False

    def step(self):
        try:
            for _ in range(1 if self.kind=="pdf" else 350):
                self.rows.append(next(self.iterator))
        except StopIteration:
            self.pump.stop()
            self.loaded=True
            self.refresh()
        except Exception:
            self.pump.stop()
            self.count.setText("Odczyt przerwany")
            raise
        else:self.count.setText(f"Odczytano {len(self.rows)}")

    def refresh(self,*_):
        if not self.loaded:return
        self.wait.stop()
        self.list.clear()
        self.preview.clear()
        self.matches=list(find(self.rows,self.query.text(),self.whole.isChecked(),self.exact.isChecked()))
        for entry,snippet in self.matches[:500]:
            self.list.addItem(QListWidgetItem(entry.where+"     "+snippet))
        self.list.setCurrentRow(0)
        self.count.setText(f"Miejsca · {len(self.matches)}")
        notes=[]
        if len(self.matches)>500:notes.append("Pokazano 500 pierwszych miejsc. Eksport obejmuje wszystkie wyniki.")
        if self.kind=="pdf":notes.append("Tekst widoczny wyłącznie na skanie wymaga wcześniejszego OCR.")
        self.more.setText(" ".join(notes))

    def details(self,i):
        if i>=0:
            entry=self.matches[i][0]
            value=re.sub(r"[ \t]+"," ",entry.value)
            self.preview.setPlainText(value)
            q=self.query.text().strip()
            if q:
                from PySide6.QtGui import QTextCursor
                key=(lambda s:s) if self.exact.isChecked() else clean
                found=key(value).find(key(q))
                if found>=0:
                    cursor=self.preview.textCursor()
                    cursor.setPosition(len(value[:found].encode("utf-16-le"))//2)
                    cursor.setPosition(len(value[:found+len(q)].encode("utf-16-le"))//2,QTextCursor.KeepAnchor)
                    self.preview.setTextCursor(cursor)
                    self.preview.ensureCursorVisible()

    def ready(self):
        if self.wait.isActive():self.refresh()
        if not self.loaded:raise ValueError("Trwa odczyt. Poczekaj na wyniki.")
        if not self.matches:raise ValueError("Brak pasujących miejsc.")

    def navigate(self):
        self.ready()
        i=self.list.currentRow()
        if i<0:return
        jump(self.e,self.kind,self.matches[i][0].target)
        self.accept()

    def export(self):
        self.ready()
        save(self,"Wyniki wyszukiwania",".xlsx",report(self.matches))

    def pages(self):
        self.ready()
        save(self,"Wybrane strony",".pdf",extract_pdf(self.e,self.matches))


def open_search(e,kind):
    dialog=Search(e,kind)
    dialog.exec()
    dialog.deleteLater()


def shortcut(e,kind,button):
    hot=QShortcut(QKeySequence("Ctrl+Shift+F"),e)
    hot.setContext(Qt.WidgetWithChildrenShortcut)
    hot.activated.connect(guarded(e,lambda:open_search(e,kind)))
    button.setToolTip("Szukaj w pliku   ·   Ctrl+Shift+F")
    e.file_search_shortcut=hot
