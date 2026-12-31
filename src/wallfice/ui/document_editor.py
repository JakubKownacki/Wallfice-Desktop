"""Embedded document editors. The draft always contains a real DOCX or PDF."""
from io import BytesIO
from pathlib import Path
from docx.shared import Cm
from docx.oxml.ns import qn
from PySide6.QtCore import Qt,QTimer
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (QCheckBox,QComboBox,QDialog,QDialogButtonBox,QDoubleSpinBox,QFileDialog,
    QFormLayout,QHBoxLayout,QInputDialog,QLabel,QLineEdit,QListWidget,QMessageBox,QPlainTextEdit,
    QPushButton,QScrollArea,QSpinBox,QSplitter,QTextBrowser,QTabWidget,QVBoxLayout,QWidget)
from .word_canvas import WordCanvas, STYLE
from . import word_tools,pdf_tools,pdf_studio
from wallfice.editors import pdf,word
from wallfice.editors.files import DocumentDraft,read_file


def ask_text(parent,title,label,initial=""):
    val,ok=QInputDialog.getMultiLineText(parent,title,label,initial)
    return val if ok else None


class Editor(QDialog):
    def __init__(self,parent,store,project,kind,data=None,title=None,*,draft=None,prepared=None):
        super().__init__(parent)
        self.store,self.project,self.kind=store,project,kind
        self.module=word if kind=="docx" else pdf
        self.title_hint="Dokument" if kind=="docx" else "Dokument PDF"
        last=store.db.execute("SELECT id FROM editor_files WHERE project=? AND kind=? ORDER BY id DESC LIMIT 1",(project,kind)).fetchone()
        self._prepared=prepared
        if data is not None and prepared is None:
            self._prepared=(word.load if kind=="docx" else pdf.reader)(data)
        self.draft=draft or (DocumentDraft.open(store,project,kind,last[0]) if last and data is None else
                    DocumentDraft(store,project,kind,title or self.title_hint,data or self.module.blank()))
        self.setWindowFlags(self.windowFlags() | Qt.WindowMaximizeButtonHint)
        self.resize(1150,720)
        self.outer=QVBoxLayout(self)
        bar=QHBoxLayout()
        self.outer.addLayout(bar)
        if kind=="docx":
            from .word_ribbon import quickbar
            quickbar(self,bar)
        self.tools=QVBoxLayout()
        self.outer.addLayout(self.tools)
        split=QSplitter(Qt.Horizontal)
        self.list=QListWidget() if kind=="docx" else pdf_studio.navigator(self)
        self.list.setMaximumWidth(360 if kind=="docx" else 230)
        split.addWidget(self.list)
        self.body=QWidget()
        self.panel=QVBoxLayout(self.body)
        split.addWidget(self.body)
        split.setStretchFactor(1,1)
        self.outer.addWidget(split,1)
        self.status=QLabel()
        self.status.setWordWrap(True)
        self.outer.addWidget(self.status)
        self.current_index=-1
        self.build()
        if kind=="docx":
            from .edit_actions import bind
            bind(self,self.edit_actions,[self.edit])
        self.refresh()
        self.list.currentRowChanged.connect(lambda index:self.safe(lambda:self.navigation_selected(index) if kind=="docx" else self.select(index)))

    def safe(self,fn):
        try:
            fn()
            return True
        except Exception as exc:
            self.status.setText("Nie udało się wykonać zmiany · "+str(exc))
            return False

    def button(self,layout,title,fn):
        button=QPushButton(title)
        button.setAutoDefault(False)
        button.clicked.connect(lambda _:self.safe(fn))
        layout.addWidget(button)
        return button

    def refresh(self,index=0):
        self.list.blockSignals(True)
        self.list.clear()
        try:
            self.populate()
            index=max(0,min(self.list.count()-1,index))
            self.list.setCurrentRow(index)
            self.current_index=index
            self.display(index)
        finally:
            self.list.blockSignals(False)
        self.setWindowTitle(self.draft.title+" · Wallfice "+self.kind.upper())
        self.status.setText("Szkic w projekcie · "+self.draft.title+"    ·    Ctrl+S zapisuje plik na dysku")

    def commit(self):
        pass

    def select(self,index):
        if index<0 or index==self.current_index:
            return
        old=self.current_index
        try:
            self.commit()
        except Exception:
            self.list.blockSignals(True)
            self.list.setCurrentRow(old)
            self.list.blockSignals(False)
            raise
        self.current_index=index
        self.display(index)

    def history(self,redo):
        self.commit()
        if not (self.draft.redo_stack if redo else self.draft.undo_stack):
            self.status.setText("Brak zmian do ponowienia." if redo else "Brak zmian do cofnięcia.")
            return
        self.draft.history(redo)
        self.refresh(self.current_index)

    def recent(self):
        self.commit()
        rows=self.store.db.execute("SELECT id,title FROM editor_files WHERE project=? AND kind=? ORDER BY id DESC",(self.project,self.kind))
        choices={f"{r['title']} · #{r['id']}":r["id"] for r in rows}
        val,ok=QInputDialog.getItem(self,"Moje dokumenty","Dokumenty projektu",list(choices),0,False)
        if ok:
            host=getattr(self,'tabhost',None)
            if host is not None:return host.w.office.simple.open_saved(self.kind,choices[val])
            self.draft=DocumentDraft.open(self.store,self.project,self.kind,choices[val])
            self.refresh()

    def new(self):
        self.commit()
        name="Nowy dokument" if self.kind=="docx" else "Nowy PDF"
        host=getattr(self,'tabhost',None)
        if host is not None:
            return show(host.w.office,self.kind,self.module.blank(),name)
        self.draft=DocumentDraft(self.store,self.project,self.kind,name,self.module.blank())
        self.refresh()

    def open_file(self):
        self.commit()
        path,_=QFileDialog.getOpenFileName(self,"Otwórz PDF","","Dokument (*."+self.kind+")")
        if path:
            host=getattr(self,'tabhost',None)
            if host is not None and getattr(host.w,'dom',None):return host.w.dom.editor(path)
            data=read_file(path)
            (word.load if self.kind=="docx" else pdf.reader)(data)
            self.draft=DocumentDraft(self.store,self.project,self.kind,Path(path).stem,data)
            from .word_save import remember
            remember(self,Path(path).absolute(),data)
            self.refresh()

    def save_file(self):
        from .word_save import save
        return save(self)

    def export(self):
        from .word_save import save
        return save(self, choose=True)

    def done(self,result):
        if getattr(self,"tabhost",None):
            self.tabhost.close_at(self.tabhost.indexOf(self))
            return
        if self.safe(self.commit):
            super().done(result)


class WordEditor(Editor):
    def build(self):
        self.loading=True
        self.dirty=False
        self.word_sessions={}
        self.autosave=QTimer(self)
        self.autosave.setSingleShot(True)
        self.autosave.timeout.connect(lambda:self.safe(self.commit))
        from . import word_ribbon
        from .word_paper import Preview
        from .word_table import TableGrid
        from PySide6.QtWidgets import QFrame
        self.merge_sources = {}
        self.edit = WordCanvas(self)
        self.edit.setAccessibleName("Treść dokumentu")
        self.views = QTabWidget()
        self.views.setObjectName("wordViews")
        self.views.setTabPosition(QTabWidget.South)
        stage = QWidget()
        stage.setObjectName("wordStage")
        self.stage_layout = QHBoxLayout(stage)
        self.stage_layout.setContentsMargins(15,14,15,4)
        from .word_ruler import Ruler
        self.sheet = QWidget()
        sheet_box = QVBoxLayout(self.sheet)
        sheet_box.setContentsMargins(0,0,0,0)
        sheet_box.setSpacing(4)
        self.ruler = Ruler(self)
        sheet_box.addWidget(self.ruler)
        self.ruler.hide()
        sheet_box.addWidget(self.edit,1)
        self.stage_layout.addWidget(self.sheet,1)
        self.views.addTab(stage,"Edycja")
        self.preview = Preview(self)
        self.views.addTab(self.preview,"Podgląd wydruku")
        self.table_grid=TableGrid(self)
        self.views.addTab(self.table_grid,"Edycja tabeli")
        self.views.currentChanged.connect(lambda i:self.safe(lambda:self.switch_view(i)))
        self.panel.setContentsMargins(0,0,0,0)
        self.panel.addWidget(self.views,1)
        self.info = QLabel()
        self.info.setWordWrap(True)
        self.panel.addWidget(self.info)
        splitter=self.list.parentWidget()
        self.navigation=QFrame()
        self.navigation.setObjectName("wordNav")
        box=QVBoxLayout(self.navigation)
        heading=QLabel("Nawigacja")
        heading.setObjectName("navTitle")
        box.addWidget(heading)
        self.nav_filter=QLineEdit()
        self.nav_filter.setClearButtonEnabled(True)
        self.nav_levels=QComboBox()
        self.nav_levels.addItems(['Główne rozdziały','Dwa poziomy','Trzy poziomy','Wszystkie nagłówki'])
        self.nav_levels.setCurrentIndex(1)
        self.nav_levels.currentIndexChanged.connect(self.filter_navigation)
        box.addWidget(self.nav_levels)
        box.addWidget(self.nav_filter)
        self.nav_filter.setPlaceholderText("Znajdź nagłówek…")
        box.addWidget(self.list,1)
        splitter.insertWidget(0,self.navigation)
        splitter.setStretchFactor(0,0)
        splitter.setStretchFactor(1,1)
        splitter.setSizes([205,900])
        self.navigation.setMaximumWidth(295)
        self.navigation.hide()
        self.nav_filter.textChanged.connect(self.filter_navigation)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.word_count=QLabel()
        self.word_count.setObjectName("wordCount")
        self.outer.removeWidget(self.status)
        bottom=QHBoxLayout()
        bottom.addWidget(self.word_count)
        bottom.addStretch()
        bottom.addWidget(self.status)
        self.status.setWordWrap(False)
        self.outer.addLayout(bottom)
        self.outer.setContentsMargins(10,6,10,5)
        self.outer.setSpacing(4)
        word_ribbon.build(self)
        from .design.studio import compact
        compact(self,self.tools,"docx")
        self.edit.textChanged.connect(self.mark_dirty)
        self.edit.cursorPositionChanged.connect(self.cursor_changed)
        self.edit.verticalScrollBar().valueChanged.connect(lambda _:self.page_status(True))
        self.edit.currentCharFormatChanged.connect(lambda _:self.cursor_changed())
        self.word_sync_timer=QTimer(self)

    def open_file(self):
        from .word_save import remember
        self.commit()
        path,_=QFileDialog.getOpenFileName(self,"Otwórz dokument DOCX","","Dokument DOCX (*.docx)")
        if path:
            host=getattr(self,'tabhost',None)
            if host is not None and getattr(host.w,'dom',None):return host.w.dom.editor(path)
            data=read_file(path)
            word.load(data)
            self.draft=DocumentDraft(self.store,self.project,"docx",Path(path).stem,data)
            remember(self,Path(path).absolute(),data)
            self.refresh()

    def refresh(self,index=0):
        self.loading=True
        self.populate()
        self.current_index=min(max(0,index),max(0,len(self.paras)-1))
        self.rebuild_navigation()
        self.display(self.current_index)
        if self.current_index==0:
            self.edit.verticalScrollBar().setValue(0)
        self.setWindowTitle(self.draft.title+" · Wallfice Dokumenty")
        from .word_save import target
        link=target(self)
        name=Path(link["path"]).name if link else self.draft.title
        self.document_name.setText(name+"  ·  Wallfice")
        self.document_name.setToolTip(link["path"] if link else self.draft.title)
        self.status.setText("Kopia projektu · "+self.draft.title)
        self.update_count()

    def rebuild_navigation(self):
        from wallfice.editors.word_features import heading_level
        self.list.blockSignals(True)
        self.list.clear()
        for i,p in enumerate(self.paras):
            level=heading_level(p)
            if level<=9 and word.text(p).strip():
                self.list.addItem("  "*(level-1)+word.text(p).strip()[:100])
                self.list.item(self.list.count()-1).setData(Qt.UserRole,i)
                self.list.item(self.list.count()-1).setData(Qt.UserRole+1,level)
        self.list.blockSignals(False)
        self.filter_navigation()

    def navigation_selected(self,row):
        if row>=0:
            self.commit()
            item=self.list.item(row)
            if item is not None:
                self.goto_paragraph(item.data(Qt.UserRole))

    def goto_paragraph(self,i):
        from PySide6.QtGui import QTextCursor
        self.views.setCurrentIndex(0)
        self.edit.setTextCursor(QTextCursor(self.edit.block_for(i)))
        self.edit.ensureCursorVisible()
        self.edit.setFocus()

    def filter_navigation(self,*args):
        value=self.nav_filter.text().casefold()
        for i in range(self.list.count()):
            item=self.list.item(i)
            maximum=(1,2,3,9)[self.nav_levels.currentIndex()]
            item.setHidden(value not in item.text().casefold() if value else (item.data(Qt.UserRole+1) or 1)>maximum)

    def update_count(self):
        self.words_total=sum(len(word.text(p).split()) for p in self.paras)
        self.page_status()

    def page_status(self,scrolling=False):
        if not hasattr(self,"words_total") or not self.edit.flow:
            return
        c=self.edit.textCursor()
        doc=self.edit.document()
        y=self.edit.cursorRect(c).top()+self.edit.verticalScrollBar().value()
        if scrolling:
            y=self.edit.verticalScrollBar().value()+self.edit.viewport().height()*.35
        pages=max(1,doc.pageCount())
        page=max(1,min(pages,1+int(y/max(1,self.edit.paper_size.height()))))
        self.word_count.setText(f"Strona {page} z {pages}    ·    Wyrazy: {self.words_total}")

    def picture_state(self,activate=False):
        if not hasattr(self,"picture_tab"):
            return
        pic=self.edit.picture() if self.views.currentIndex()==0 else None
        self.ribbon.setTabVisible(self.picture_tab,bool(pic))
        if pic:
            for box,n in [(self.picture_width,pic[1].width()),(self.picture_height,pic[1].height())]:
                box.blockSignals(True)
                box.setValue(n*2.54/96)
                box.blockSignals(False)
            if activate:
                self.ribbon.setCurrentIndex(self.picture_tab)
        elif self.ribbon.currentIndex()==self.picture_tab:
            self.ribbon.setCurrentIndex(1)

    def use_style(self,name):
        self.styles.setCurrentIndex(self.styles.findData(name))
        self.apply_style()

    def table_action(self,op):
        def apply(doc):
            if self.views.currentIndex()==2:
                from docx.table import Table
                nodes=list(doc.element.body.iter(qn("w:tbl")))
                table=Table(nodes[self.table_grid.table_no],doc._body)
            else:
                table=word.enclosing_table(doc,self.current_index)
            if op=="row":
                table.add_row()
            else:
                table.add_column(Cm(2.5))
        self.mutate(apply)

    def apply_style(self):
        if self.views.currentIndex()!=0 or self.edit.isReadOnly() or self.edit.tracking:
            raise ValueError("Wybierz edytowalny akapit i wyłącz śledzenie zmian tekstu.")
        cur=self.edit.textCursor()
        anchor,pos=cur.anchor(),cur.position()
        self.edit.set_paragraph_style(self.styles.currentData())
        self.commit()
        self.display(self.current_index)
        from PySide6.QtGui import QTextCursor
        cur=self.edit.textCursor()
        cur.setPosition(anchor)
        cur.setPosition(pos,QTextCursor.KeepAnchor)
        self.edit.setTextCursor(cur)
        self.edit.setFocus()

    def mark_dirty(self):
        if not self.loading:
            self.dirty=True
            self.autosave.start(900)

    def cursor_changed(self):
        if self.loading or not hasattr(self.edit,'start'):
            return
        if not self.edit.tracking and not self.edit.isReadOnly():
            cursor=self.edit.textCursor()
            i=self.edit.index_for(cursor.block())
            self.current_index=min(i,max(0,len(self.paras)-1))
            self.picture_state()
            self.ribbon.setTabVisible(self.table_tab,self.views.currentIndex()==2 or (self.views.currentIndex()==0 and cursor.currentTable() is not None))
            self.page_status()
            style=cursor.blockFormat().property(STYLE)
            self.styles.setCurrentIndex(self.styles.findData(style or 'Normal'))
            fmt=self.edit.currentCharFormat()
            from .word_canvas import BOLD, family
            for key,enabled in (("bold",fmt.fontWeight()>=BOLD),("italic",fmt.fontItalic()),("underline",fmt.fontUnderline())):
                self.font_buttons[key].setChecked(enabled)
            for box,value in [(self.font_list,family(fmt) or 'Calibri'),(self.font_size,str(round(fmt.fontPointSize() or 11)))]:
                if box.findText(value)<0:box.addItem(value)
                box.setCurrentText(value)

    def tracking(self,enabled):
        # Commit text typed before the click under its previous tracking mode.
        self.track.setChecked(not enabled)
        self.commit()
        self.track.setChecked(enabled)
        doc=word.load(self.draft.data)
        settings=doc.settings.element
        existing=settings.find(qn("w:trackRevisions"))
        if existing is None:
            existing=word.OxmlElement("w:trackRevisions")
            settings.insert_element_before(existing,"w:defaultTabStop","w:characterSpacingControl","w:compat")
        existing.set(qn("w:val"),"1" if enabled else "0")
        self.draft.change(word.saved(doc))
        self.refresh(self.current_index)

    def switch_view(self,index):
        if hasattr(self,"table_tab"):
            self.ribbon.setTabVisible(self.table_tab,index==2)
            if index==2:
                self.ribbon.setCurrentIndex(self.table_tab)
        if index==1:self.preview_doc()
        elif index==2:
            self.commit()
            self.table_grid.fill()
        self.picture_state()

    def preview_doc(self):
        self.commit()
        self.preview.update_doc(self.doc,(self.draft.id,self.draft.revision))

    def populate(self):
        self.doc=self._prepared if self._prepared is not None else word.load(self.draft.data)
        self._prepared=None
        tracking=self.doc.settings.element.find(qn("w:trackRevisions"))
        self.track.setChecked(tracking is not None and tracking.get(qn("w:val")) not in ("0","false","off"))
        self.paras=word.paragraphs(self.doc)
        self.empty_source=not self.paras
        if self.empty_source:
            self.paras=[self.doc.add_paragraph()]
        self.views.setTabEnabled(2,next(self.doc.element.body.iter(qn('w:tbl')),None) is not None)
        if self.views.currentIndex()==1:
            self.preview.update_doc(self.doc,(self.draft.id,self.draft.revision))

    def caption(self,i,p):
        cell=any(e.tag==qn("w:tc") for e in p._p.iterancestors())
        return f"{i+1}  "+("▦ " if cell else "")+(word.text(p).strip().replace("\n"," ")[:65] or "¶")

    def display(self,i):
        self.loading=True
        self.dirty=False
        self.autosave.stop()
        if not self.paras:
            self.edit.clear()
            self.edit.setReadOnly(True)
            self.info.setText("Wstaw akapit, aby zacząć.")
            self.info.show()
            self.loading=False
            return
        p=self.paras[i]
        self.edit.load_document(self.doc,self.paras,i,word.saved(self.doc) if self.empty_source else self.draft.data,self.track.isChecked())
        from .word_paper import canvas_size
        width,height,left,right,top,bottom = canvas_size(self.doc)
        self.sheet.setMaximumWidth(round(max(160,width))+self.edit.verticalScrollBar().sizeHint().width()+2)
        frame = self.edit.document().rootFrame()
        fmt = frame.frameFormat()
        fmt.setLeftMargin(max(8,left))
        fmt.setRightMargin(max(8,right))
        fmt.setTopMargin(max(8,top))
        fmt.setBottomMargin(max(8,bottom))
        frame.setFrameFormat(fmt)
        self.edit.configure_paper(width,height)
        self.ruler.page_width,self.ruler.left,self.ruler.right=width,left,right
        self.ruler.update()
        self.edit.ensureCursorVisible()
        self.loading=False
        if self.views.currentIndex()==2:self.table_grid.fill()
        self.styles.setCurrentIndex(self.styles.findData(p.style.name if p.style else "Normal"))
        deleted=" | ".join(n.text or "" for n in p._p.iter(qn("w:delText")))
        inserted=" | ".join(t.text or "" for ins in p._p.iter(qn("w:ins")) for t in ins.iter(qn("w:t")))
        pictures=len(list(p._p.iter(qn("w:drawing"))))
        self.info.setText(("Usunięto: "+deleted+"   " if deleted else "")+("Wstawiono: "+inserted if inserted else "")+
                          (f"  Obrazy w akapicie: {pictures}." if pictures else "")+
                          ("  Akapit zawiera chronione elementy struktury." if self.edit.isReadOnly() else ""))
        self.info.setVisible(bool(self.info.text()))
        self.cursor_changed()
        self.page_status()

    def commit(self):
        self.autosave.stop()
        if not self.paras or not self.dirty:
            return
        if self.edit.isReadOnly():
            raise ValueError("Ten fragment zawiera chronione elementy struktury.")
        doc=self.edit.materialize()
        self.draft.change(word.saved(doc))
        self.doc=doc
        self.paras=word.paragraphs(doc)
        self.dirty=False
        self.current_index=min(len(self.paras)-1,self.edit.index_for(self.edit.textCursor().block()))
        self.rebuild_navigation()
        if self.edit.tracking:
            self.display(self.current_index)
        elif len(doc.sections)>1:
            from .word_paper import align_sections
            align_sections(self.edit.flow,doc,joining=True)
        self.update_count()
        self.status.setText("Zapisano w projekcie · "+self.draft.title)

    def mutate(self,fn,last=False):
        self.commit()
        doc=word.load(self.draft.data)
        before=word.paragraphs(doc) or [doc.add_paragraph()]
        blocks=set(doc.element.body) if last else set()
        result=fn(doc)
        if result is False:
            return
        index=self.current_index
        if last and before:
            # The document API creates new blocks at the end of the body.
            # Move the inserted block next to the paragraph where the user was working.
            anchor=before[self.current_index]._p
            inserted=next(v for v in doc.element.body if v not in blocks)
            if inserted is not anchor and not any(el is inserted for el in anchor.iterancestors()):
                anchor.addnext(inserted)
                if inserted.tag==qn("w:tbl") and anchor.getparent().tag==qn("w:tc"):
                    tail=word.OxmlElement("w:p")
                    inserted.addnext(tail)
            ps=word.paragraphs(doc)
            new_p=inserted if inserted.tag==qn("w:p") else next(inserted.iter(qn("w:p")),None)
            index=next((i for i,p in enumerate(ps) if p._p is new_p),index)
        self.draft.change(word.saved(doc))
        self.refresh(index)
        if last and before and inserted.tag==qn("w:tbl"):
            self.goto_paragraph(index)

    def font(self,key):
        def apply(doc):
            p=word.paragraphs(doc)[self.current_index]
            if not word.simple(p):
                raise ValueError("Wybierz zwykły akapit.")
            value=not all(getattr(r,key) for r in p.runs)
            for run in p.runs:
                setattr(run,key,value)
        self.mutate(apply)

    def table(self,doc):
        rows,ok=QInputDialog.getInt(self,"Wstaw tabelę","Liczba wierszy",3,1,100)
        if not ok: return False
        cols,ok=QInputDialog.getInt(self,"Wstaw tabelę","Liczba kolumn",3,1,24)
        if not ok: return False
        doc.add_table(rows,cols).style="Table Grid"

    def picture(self,doc):
        path,_=QFileDialog.getOpenFileName(self,"Wstaw obraz","","Obraz (*.png *.jpg *.jpeg)")
        if not path: return False
        doc.add_picture(BytesIO(read_file(path)),width=Cm(10))

    def section(self,doc):
        if len(doc.sections)==1:
            return 0
        p=word.paragraphs(doc)[self.current_index]._p
        while p.getparent() is not doc.element.body:
            p=p.getparent()
        index=0
        for sibling in doc.element.body:
            if sibling is p:
                break
            if sibling.tag==qn("w:p") and sibling.find("./"+qn("w:pPr")+"/"+qn("w:sectPr")) is not None:
                index+=1
        return min(index,len(doc.sections)-1)

    def marginal(self,doc,kind):
        index=self.section(doc)
        area=getattr(doc.sections[index],kind)
        vals=area.paragraphs
        p=vals[0]
        if not word.simple(p):
            raise ValueError("Nagłówek lub stopka zawiera złożone pola.")
        value=ask_text(self,"Nagłówek lub stopka","Pierwszy akapit",word.text(p))
        if value is None: return False
        area=word.section_margin(doc,index,kind)
        area.paragraphs[0].text=value

    def page_setup(self,doc):
        i=self.section(doc)
        s=doc.sections[i]
        dlg=QDialog(self)
        dlg.setWindowTitle("Układ sekcji")
        form=QFormLayout(dlg)
        orientation=QCheckBox("Pozioma")
        orientation.setChecked(s.orientation==word.WD_ORIENT.LANDSCAPE)
        form.addRow("Orientacja",orientation)
        margins={}
        for prop,title in (("top_margin","Górny"),("bottom_margin","Dolny"),("left_margin","Lewy"),("right_margin","Prawy")):
            box=QDoubleSpinBox()
            box.setRange(0,15)
            box.setSuffix(" cm")
            original=getattr(s,prop)
            box.setValue(original.cm if original is not None else 2.54)
            form.addRow("Margines "+title.lower(),box)
            margins[prop]=(box,box.value())
        cols=QSpinBox()
        cols.setRange(1,6)
        existing=s._sectPr.find(qn("w:cols"))
        cols.setValue(int(existing.get(qn("w:num"),1)) if existing is not None else 1)
        form.addRow("Kolumny",cols)
        buttons=QDialogButtonBox(QDialogButtonBox.Ok|QDialogButtonBox.Cancel)
        form.addRow(buttons)
        buttons.accepted.connect(dlg.accept)
        buttons.rejected.connect(dlg.reject)
        if dlg.exec()!=QDialog.Accepted: return False
        if (s.orientation==word.WD_ORIENT.LANDSCAPE)!=orientation.isChecked():
            s.page_width,s.page_height=s.page_height,s.page_width
            s.orientation=word.WD_ORIENT.LANDSCAPE if orientation.isChecked() else word.WD_ORIENT.PORTRAIT
        for prop,(box,original) in margins.items():
            if original!=box.value():
                setattr(s,prop,Cm(box.value()))
        if int(existing.get(qn("w:num"),1) if existing is not None else 1)!=cols.value():
            if existing is None:
                existing=word.OxmlElement("w:cols")
                s._sectPr.insert_element_before(existing,"w:formProt","w:vAlign","w:docGrid")
            for child in list(existing):
                existing.remove(child)
            existing.set(qn("w:equalWidth"),"1")
            existing.set(qn("w:num"),str(cols.value()))


class PdfEditor(Editor):
    def build(self):
        pdf_studio.build(self)
        self.preview=pdf_tools.PageImage(self)
        scroll=pdf_studio.PageScroll(self)
        scroll.setWidget(self.preview)
        scroll.setWidgetResizable(False)
        scroll.setAlignment(Qt.AlignCenter)
        self.scroll=scroll
        self.panel.addWidget(scroll,1)
        self.objects=QComboBox()
        self.objects.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.panel.addWidget(self.objects)
        self.objects.activated.connect(lambda _:self.safe(lambda:pdf_tools.selected(self)))
        actions=QHBoxLayout()
        self.panel.addLayout(actions)
        self.button(actions,"Edytuj zaznaczony tekst PDF",self.replace)
        self.button(actions,"Wstaw tekst…",self.insert_text)
        from .pdf_extra import build
        build(self,actions)
        self.comment_bar=QWidget()
        row=QHBoxLayout(self.comment_bar)
        row.setContentsMargins(0,0,0,0)
        self.notes=QComboBox()
        self.notes.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        row.addWidget(self.notes,1)
        self.button(row,"Edytuj notatkę",self.edit_note)
        self.button(row,"Usuń notatkę",self.remove_note)
        self.panel.addWidget(self.comment_bar)

    def populate(self):
        self.doc=self._prepared if self._prepared is not None else pdf.reader(self.draft.data)
        self._prepared=None
        pdf_studio.populate(self)

    def display(self,i):
        self.page_num.setValue(i+1)
        pdf_tools.render(self,i)
        self.notes.clear()
        for pos,ref in enumerate(self.doc.pages[i].get("/Annots",[])):
            obj=ref.get_object()
            if obj.get("/Subtype")=="/Text":
                text=str(obj.get("/Contents",""))
                self.notes.addItem(f"{self.notes.count()+1}  ·  "+"  ".join(text.splitlines())[:160],pos)
        self.comment_bar.setVisible(self.notes.count()>0)

    def edit_note(self):
        from wallfice.editors.pdf_review import update_note
        i,j=self.current_index,self.notes.currentData()
        if j is None:return
        old=str(self.doc.pages[i]["/Annots"][j].get_object().get("/Contents",""))
        value=ask_text(self,"Edytuj notatkę","Treść",old)
        if value is not None and value!=old:
            self.apply(update_note(self.draft.data,i,j,value))
            self.notes.setCurrentIndex(self.notes.findData(j))

    def remove_note(self):
        from wallfice.editors.pdf_review import update_note
        if self.notes.currentData() is not None:
            self.apply(update_note(self.draft.data,self.current_index,self.notes.currentData(),None))

    def apply(self,data,idx=None):
        pdf.reader(data)
        self.draft.change(data)
        self.refresh(self.current_index if idx is None else idx)

    def pages(self,op):
        other=None
        if op=="append":
            path,_=QFileDialog.getOpenFileName(self,"Dołącz PDF","","PDF (*.pdf)")
            if not path: return
            other=read_file(path)
        i=self.current_index
        self.apply(pdf.change_pages(self.draft.data,i,op,other),i+{"up":-1,"down":1,"blank":1,"duplicate":1}.get(op,0))

    def insert_text(self,at=None):
        dlg=QDialog(self)
        dlg.setWindowTitle("Wstaw tekst na stronie")
        form=QFormLayout(dlg)
        value=QLineEdit()
        form.addRow("Treść",value)
        page=self.doc.pages[self.current_index]
        inputs=[]
        w,h=float(page.cropbox.width),float(page.cropbox.height)
        if page.rotation%180:w,h=h,w
        for label,initial,low,high in (("Od lewej (pt)",at[0] if at else 36,0,w),("Od góry (pt)",at[1] if at else 36,0,h),("Rozmiar (pt)",12,3,200)):
            box=QDoubleSpinBox()
            box.setRange(low,high)
            box.setValue(initial)
            form.addRow(label,box)
            inputs.append(box)
        buttons=QDialogButtonBox(QDialogButtonBox.Ok|QDialogButtonBox.Cancel)
        form.addRow(buttons)
        buttons.accepted.connect(dlg.accept)
        buttons.rejected.connect(dlg.reject)
        if dlg.exec()==QDialog.Accepted:
            self.apply(pdf.insert_text(self.draft.data,self.current_index,value.text(),*[b.value() for b in inputs]))

    def comment(self,at=None):
        if not at and self.selected_boxes:
            x,y,r,t=self.selected_boxes[0]
            at=(r+3,t)
        note=ask_text(self,"Komentarz PDF","Treść komentarza")
        if note:
            self.apply(pdf.annotate(self.draft.data,self.current_index,note,at))
            self.notes.setCurrentIndex(self.notes.count()-1)

    def form(self):
        fields=pdf.fields(self.draft.data);choices=pdf.form_choices(self.draft.data)
        if not fields and not choices:raise ValueError('Nie znaleziono obsługiwanych pól do edycji. Dla skanu użyj funkcji dodawania tekstu.')
        field,ok=QInputDialog.getItem(self,"Formularz PDF","Pole",[*fields,*choices],0,False)
        if ok and field in choices:
            options=choices[field];titles=[v[0] for v in options]
            old=str(pdf.reader(self.draft.data).get_fields()[field].get('/V',''))
            idx=next((i for i,v in enumerate(options) if v[1]==old),0)
            value,ok=QInputDialog.getItem(self,'Formularz PDF',field,titles,idx,False)
            if ok:self.apply(pdf.change_option(self.draft.data,field,options[titles.index(value)][1]))
        elif ok:
            value=ask_text(self,"Formularz PDF",field,fields[field])
            if value is not None:self.apply(pdf.set_field(self.draft.data,field,value))

    def replace(self):
        idx=self.objects.currentData()
        if idx is None: raise ValueError("Kliknij element tekstowy na stronie. Dla skanu wybierz OCR strony.")
        value,ok=QInputDialog.getText(self,"Zmień tekst PDF","Tekst obiektu",text=self.objects.currentText())
        if ok:
            self.apply(pdf.replace_text(self.draft.data,self.current_index,idx,value))

    def ocr(self):
        if self.objects.count(): raise ValueError("Ta strona ma warstwę tekstową.")
        lines=pdf.scan_lines(self.draft.data,self.current_index)
        value=ask_text(self,"Sprawdź OCR","Popraw wiersze. Każdy zachowa położenie na skanie.","\n".join(s for s,_ in lines))
        if value is None: return
        values=value.split("\n")
        if len(values)!=len(lines): raise ValueError("Zachowaj liczbę wierszy rozpoznanych na stronie.")
        self.apply(pdf.add_ocr(self.draft.data,self.current_index,[(s,bbox) for s,(_,bbox) in zip(values,lines)]))


def show(office,kind,data=None,title=None,*,source_path=None,pdf_mode=None):
    try:
        cls=WordEditor if kind=="docx" else PdfEditor
        dlg=cls(office.w,office.w.store,office.w.project,kind,data,title)
        if source_path:
            from .word_save import remember
            path=Path(source_path).absolute()
            remember(dlg,path,data)
            if kind == "docx":
                dlg.document_name.setText(path.name+"  ·  Wallfice")
                dlg.document_name.setToolTip(str(path))
        if pdf_mode and kind == 'pdf':
            from .context_actions import set_pdf_mode
            set_pdf_mode(dlg, pdf_mode)
        from .desktop import present
        present(office,dlg)
        return True
    except Exception as exc:
        QMessageBox.warning(office.w,"Edytor dokumentów",str(exc))


def from_estimate(office,book=None,parent=None):
    from wallfice.sheets.workspace import Draft
    draft=None
    if book is None:
        rows=office.w.store.db.execute("""SELECT id,title FROM sheet_drafts t WHERE project=? AND
              (title LIKE 'Kosztorys%' OR EXISTS(SELECT 1 FROM cost_links l WHERE l.project=t.project AND l.draft=t.id))
              AND NOT EXISTS(SELECT 1 FROM quote_exports q WHERE q.project=t.project AND q.sheet=t.id)
              ORDER BY id DESC""",(office.w.project,)).fetchall()
        row=rows[0] if rows else None
        if len(rows)>1:
            options={f"{r['title']}  ·  #{r['id']}":r for r in rows}
            choice,ok=QInputDialog.getItem(office.w,"Wybierz kosztorys","Źródło oferty",list(options),0,False)
            if not ok:
                return
            row=options[choice]
        if not row:
            QMessageBox.information(office.w,"Oferta","Najpierw utwórz kosztorys projektu.")
            return
        draft=Draft.open(office.w.store,office.w.project,row[0])
        book=draft.book
    if "Wycena" in book.sheets and book.raw("Wycena","A5")[1]=="Cena sprzedaży netto":
        QMessageBox.information(parent or office.w,"Oferta","To wewnętrzna kalkulacja z marżą. Utwórz nowy pakiet na pulpicie, aby przeliczyć cenę sprzedaży.")
        return
    from .quote import review_prices
    try:
        if not review_prices(parent or office.w,office.w.store,office.w.project,book,for_offer=True):
            return
        if draft:
            draft.save()
    except Exception as exc:
        QMessageBox.warning(parent or office.w,"Sprawdź kosztorys",str(exc))
        return
    name,ok=QInputDialog.getText(parent or office.w,"Oferta z kosztorysu","Odbiorca (opcjonalnie)")
    if ok:
        try:
            data=word.offer(book,name)
            dlg=WordEditor(parent or office.w,office.w.store,office.w.project,"docx",data,"Oferta dla "+(name or "klienta"))
            dlg.exec()
            dlg.deleteLater()
        except Exception as exc:
            QMessageBox.warning(parent or office.w,"Oferta",str(exc))
