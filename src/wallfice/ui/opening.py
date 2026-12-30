"""Read and validate Office files without blocking the GUI. Only the GUI owns the DB."""
from hashlib import sha256
from pathlib import Path
from queue import SimpleQueue, Empty
from threading import Thread
from PySide6.QtCore import QTimer, Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton
from wallfice.editors.files import DocumentDraft, read_file


def prepare(kind,data,state=None):
    if kind=='pptx':
        from wallfice.office import decks
        return decks.load(data)
    if kind=='xlsx':
        from wallfice.sheets.book import Book
        book=Book(data,pending_state=state is not None)
        if state is not None:book.restore(state)
        return book
    if kind=='docx':
        from wallfice.editors import word
        return word.load(data)
    if kind=='pdf':
        from wallfice.editors import pdf
        return pdf.reader(data)
    raise ValueError('Nieobsługiwany format pliku.')


def read(queue,path,kind,link,row):
    try:
        if path:
            data=read_file(path)
            if link and sha256(data).hexdigest()==link['digest']:
                queue.put(('resume',link['draft']))
                return
        else:data=row.get('original') if kind=='xlsx' else row['data']
        queue.put(('ready',(data,prepare(kind,data,row.get('state') if row else None))))
    except Exception as exc:queue.put(('error',str(exc)))


def existing(w,kind,ident,mode):
    from .workpanes import hosts
    for host in hosts(w):
        for i in range(host.fixed,host.count()):
            e=host.widget(i)
            if (e.project,getattr(e,'kind','xlsx'),e.draft.id)==(w.project,kind,ident):
                w.dom.change(False,False)
                host.setCurrentIndex(i)
                host.window().raise_()
                if mode and kind=='pdf':
                    from .context_actions import set_pdf_mode
                    set_pdf_mode(e,mode)
                return True
    return False


def install(w,kind,data,prepared,path,row,mode):
    from .desktop import present
    if kind=='pptx':
        from .slides import open_deck
        return open_deck(w.office,path,row['id'] if row else None,prepared,data)
    if kind=='xlsx':
        from .sheet_editor import SheetEditor
        from .sheet_save import bind
        from wallfice.sheets.workspace import Draft
        if row:
            draft=Draft(w.store.db,w.project,row['id'],row['title'],prepared,row['revision'])
        else:
            draft=Draft.create(w.store,w.project,path.stem,data,book=prepared)
            bind(draft,path,sha256(data).hexdigest())
        e=SheetEditor(w.office,draft)
    else:
        from .document_editor import WordEditor, PdfEditor
        from .word_save import remember
        cls=WordEditor if kind=='docx' else PdfEditor
        draft=DocumentDraft.open(w.store,w.project,kind,row['id']) if row else None
        e=cls(w,w.store,w.project,kind,data,path.stem if path else row['title'],draft=draft,prepared=prepared)
        if not row:
            remember(e,path,data)
            if kind=='docx':
                e.document_name.setText(path.name+"  ·  Wallfice")
                e.document_name.setToolTip(str(path))
        if mode and kind=='pdf':
            from .context_actions import set_pdf_mode
            set_pdf_mode(e,mode)
    present(w.office,e)
    return e


class Opening(QFrame):
    def __init__(self,w,path=None,mode=None,kind=None,ident=None):
        super().__init__(w)
        self.w,self.project=w,w.project
        self.path=Path(path).absolute() if path else None
        self.mode=mode
        self.kind=kind or self.path.suffix.lower()[1:]
        if self.kind=='xlsm':self.kind='xlsx'
        self.table='sheet_drafts' if self.kind=='xlsx' else 'editor_files'
        self.row=None
        self.queue=SimpleQueue()
        self.timer=QTimer(self)
        self.timer.timeout.connect(self.poll)
        self.setObjectName('fileProgress')
        self.setStyleSheet('#fileProgress{background:#153348;border-radius:4px} #fileProgress QLabel{color:white;background:transparent}')
        layout=QHBoxLayout(self)
        layout.setContentsMargins(12,5,6,5)
        self.label=QLabel()
        self.label.setTextFormat(Qt.PlainText)
        layout.addWidget(self.label)
        self.action=QPushButton("Anuluj")
        self.action.clicked.connect(self.cancel)
        layout.addWidget(self.action)
        if getattr(w,'file_task',None):w.file_task.cancel()
        w.file_task=self
        try:self.start(ident)
        except Exception as exc:self.fail(str(exc))

    def message(self,msg):
        self.label.setText(self.fontMetrics().elidedText(msg,Qt.ElideMiddle,max(180,self.w.width()-210)))
        self.label.setToolTip(msg)
        self.w.notify(msg)
        self.adjustSize()
        self.move(max(6,self.w.width()-self.width()-16),max(6,self.w.height()-self.height()-28))
        self.show()
        self.raise_()

    def start(self,ident):
        w=self.w
        link=None
        if ident:
            if existing(w,self.kind,ident,self.mode):return self.done()
            record=w.store.db.execute('SELECT * FROM '+self.table+' WHERE project=? AND id=?',
                                      (self.project,ident)).fetchone()
            if not record:raise ValueError("Brak dokumentu w projekcie.")
            self.row=dict(record)
            if self.row.get('kind',self.kind)!=self.kind:raise ValueError("Niepoprawny typ pliku.")
        else:
            table='sheet_disk_targets' if self.kind=='xlsx' else 'word_disk_targets'
            if w.store.db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",(table,)).fetchone():
                hit=w.store.db.execute("SELECT l.draft,l.digest FROM "+table+" l JOIN "+self.table+
                        " d ON d.id=l.draft AND d.project=l.project WHERE l.project=? AND l.path=?"
                        " ORDER BY l.draft DESC LIMIT 1",(self.project,str(self.path))).fetchone()
                if hit:link=dict(hit)
        self.message('Otwieram plik  ·  '+(self.path.name if self.path else self.row['title']))
        Thread(target=read,args=(self.queue,None if ident else self.path,self.kind,link,self.row),daemon=True).start()
        self.timer.start(16)

    def poll(self):
        if self.w.project!=self.project:return self.cancel()
        try:op,result=self.queue.get_nowait()
        except Empty:return
        self.timer.stop()
        try:
            if op=='error':return self.fail(result)
            if op=='resume':return self.start(result)
            if self.row:
                ident=self.row['id']
                if existing(self.w,self.kind,ident,self.mode):return self.done()
                current=self.w.store.db.execute("SELECT revision FROM "+self.table+" WHERE project=? AND id=?",
                                               (self.project,ident)).fetchone()
                if not current or current[0]!=self.row['revision']:return self.start(ident)
            self.w.dom.change(False,False)
            install(self.w,self.kind,*result,None if self.row else self.path,self.row,self.mode)
            self.done()
        except Exception as exc:self.fail(str(exc))

    def done(self):
        if self.path:
            from .design.library import remember
            s=self.w.dom.start
            remember(self.w.store,self.project,self.path)
            s.side.remember(self.path)
            if getattr(self,'then_sign',False):
                from .transfer import active
                from .paper_tools import sign
                from .dom_widgets import guarded
                e=active(s)
                if e and getattr(e,'kind','')==self.kind:
                    QTimer.singleShot(0,e,guarded(e,lambda:sign(e)))
            if self.mode:s.input.clear()
            if s.paths==[self.path]:s.assign([])
        self.w.notify("Otwarto w Wallfice · zmiany zapisują się w projekcie")
        self.dispose()

    def fail(self,msg):
        self.timer.stop()
        self.action.setText('Zamknij')
        self.message("Nie udało się otworzyć pliku · "+msg)
        self.w.file_task=None
        QTimer.singleShot(8000,self,self.dispose)

    def cancel(self):
        if self.w.file_task is self:self.w.notify("Anulowano otwieranie")
        self.dispose()

    def dispose(self):
        self.timer.stop()
        if self.w.file_task is self:self.w.file_task=None
        self.hide()
        self.deleteLater()
