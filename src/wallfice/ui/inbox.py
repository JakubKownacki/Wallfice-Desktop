"""Project email reader with local attachment editing."""
from pathlib import Path
from PySide6.QtCore import Qt,QTimer
from PySide6.QtWidgets import (QComboBox,QDialog,QFileDialog,QHBoxLayout,QLineEdit,QListWidget,
                               QPlainTextEdit,QSplitter,QVBoxLayout,QWidget)
from wallfice.office import inbox
from wallfice.editors.files import write_file
from .results import label,btn
from .dom_widgets import label as hint,btn as action
from .workflows import item_in,payload


class Inbox(QDialog):
    def __init__(self,office,sid=None):
        super().__init__(office.w)
        self.office=office
        self.store,self.project=office.w.store,office.w.project
        self.limit=100
        self.files=[]
        self.setWindowTitle('Poczta projektu · Wallfice')
        self.resize(1000,655)
        outer=QVBoxLayout(self)
        top=QHBoxLayout()
        outer.addLayout(top)
        top.addWidget(label('Poczta projektu','title'),1)
        top.addWidget(btn('Importuj EML…',lambda:self.safe(self.import_eml)))
        top.addWidget(btn('Foldery i Gmail',lambda:self.safe(self.connections)))
        top.addWidget(btn('Odśwież',lambda:self.safe(self.reload)))
        self.first_mail=QWidget()
        intro=QVBoxLayout(self.first_mail)
        intro.setContentsMargins(36,12,36,12)
        intro.addStretch()
        intro.addWidget(hint('Zacznij od jednej wiadomości','title'))
        intro.addWidget(action('Otwórz wiadomość z pliku EML',lambda:self.safe(self.import_eml),'FolderOpen'))
        intro.addWidget(action('Połącz folder lub konto Gmail…',lambda:self.safe(self.connections)))
        intro.addWidget(hint('Synchronizacja Gmail wymaga internetu i własnej konfiguracji. Przed importem sprawdź nazwę projektu.','mini',True))
        intro.addStretch();outer.addWidget(self.first_mail,1)
        self.query=QLineEdit()
        self.query.setPlaceholderText('Szukaj po temacie lub nadawcy…')
        self.filter_panel=QWidget();filters=QHBoxLayout(self.filter_panel);filters.setContentsMargins(0,0,0,0)
        filters.addWidget(self.query,1)
        self.client=QComboBox()
        self.client.setMaximumWidth(320)
        self.client.addItem("Wszyscy nadawcy","")
        self.client.currentIndexChanged.connect(lambda _:self.safe(self.reload))
        filters.addWidget(self.client)
        filters.addWidget(btn("Przypomnij o wiadomości…",lambda:self.safe(self.follow_up)))
        outer.addWidget(self.filter_panel)
        split=self.split=QSplitter(Qt.Horizontal)
        split.setChildrenCollapsible(False)
        outer.addWidget(split,1)
        left=QWidget()
        stack=QVBoxLayout(left)
        self.list=QListWidget()
        self.list.setAccessibleName("Wiadomości w projekcie")
        self.list.setWordWrap(True)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.list.setTextElideMode(Qt.ElideNone)
        stack.addWidget(self.list)
        self.more=btn('Wczytaj więcej',self.load_more)
        stack.addWidget(self.more)
        split.addWidget(left)
        right=QWidget()
        pane=QVBoxLayout(right)
        self.subject=label('','paneTitle')
        self.meta=label('')
        for caption in (self.subject,self.meta):
            caption.setWordWrap(True)
            caption.setTextFormat(Qt.PlainText)
            caption.setTextInteractionFlags(Qt.TextSelectableByMouse|Qt.TextSelectableByKeyboard)
        pane.addWidget(self.subject)
        pane.addWidget(self.meta)
        self.body=QPlainTextEdit()
        self.body.setReadOnly(True)
        pane.addWidget(self.body,1)
        self.attach=QComboBox()
        pane.addWidget(self.attach)
        bar=QHBoxLayout()
        pane.addLayout(bar)
        self.open_btn=btn('Edytuj załącznik',lambda:self.safe(self.open_attachment))
        self.save_btn=btn('Zapisz oryginał…',lambda:self.safe(self.save_original))
        bar.addWidget(self.open_btn)
        bar.addWidget(self.save_btn)
        self.reply_btn=btn("Przygotuj odpowiedź…",lambda:self.safe(self.reply))
        bar.addWidget(self.reply_btn)
        split.addWidget(right)
        split.setSizes([325,635])
        self.status=label('');self.status.setWordWrap(True)
        tools=QHBoxLayout()
        tools.addWidget(btn('Asystent poczty',lambda:self.safe(self.assistant)))
        tools.addStretch()
        tools.addWidget(btn('Zamknij',self.accept))
        outer.addWidget(self.status)
        outer.addLayout(tools)
        self.list.currentRowChanged.connect(lambda _:self.safe(self.pick))
        self.attach.currentIndexChanged.connect(lambda _:self.buttons())
        self.filter_timer=QTimer(self)
        self.filter_timer.setSingleShot(True)
        self.filter_timer.timeout.connect(lambda:self.safe(self.reload))
        self.query.textChanged.connect(lambda _:self.filter_timer.start(180))
        self.reload(sid)

    def resizeEvent(self,event):
        super().resizeEvent(event)
        if hasattr(self,"split"):
            self.split.setOrientation(Qt.Vertical if self.width()<860 else Qt.Horizontal)
            self.list.scheduleDelayedItemsLayout()

    def safe(self,fn):
        try:return fn()
        except Exception as exc:self.status.setText(str(exc))

    def assistant(self):
        from .maildesk import Desk
        selected=payload(self.list)
        dialog=Desk(self.office)
        if selected is not None:
            rows=dialog.incoming
            candidates=[idx for idx in range(rows.count())
                        if (rows.item(idx).data(Qt.UserRole) or {}).get('sid')==selected]
            if len(candidates)==1:
                rows.setCurrentRow(candidates[0])
            else:
                rows.setCurrentRow(-1)
                dialog.status.setText("Brak jednoznacznego szkicu dla wybranej wiadomości. Wybierz właściwe konto i wątek.")
        dialog.exec()
        dialog.deleteLater()

    def connections(self):
        self.office.connections()
        self.reload()

    def reload(self,sid=None):
        selected=payload(self.list)
        offset=self.list.verticalScrollBar().value()
        if sid is None:sid=selected
        current=self.client.currentData()
        if not current:
            senders=inbox.senders(self.store,self.project)
            self.client.blockSignals(True)
            self.client.clear()
            self.client.addItem("Wszyscy nadawcy","")
            for sender in senders:
                self.client.addItem(sender,sender)
            self.client.blockSignals(False)
        rows=inbox.messages(self.store,self.project,self.query.text(),self.limit+1,sender=current)
        # Explicit opening from a draft or an import also works for older messages.
        if not current and sid is not None and not self.query.text() and all(v[0]!=sid for v in rows[:self.limit]):
            src=self.store.source(sid)
            if src and src['project']==self.project and src['ext']=='.eml':
                m=src['meta']
                rows.insert(0,(sid,m.get('subject') or src['name'],m.get('from',''),m.get('date','')))
        self.more.setVisible(len(rows)>self.limit)
        self.list.blockSignals(True)
        self.list.clear()
        index=0
        for j,(key,title,sender,stamp) in enumerate(rows[:self.limit]):
            item_in(self.list,title+'\n'+sender,key)
            if key==sid:index=j
        self.list.setCurrentRow(index)
        if selected is not None and payload(self.list)==selected:
            self.list.verticalScrollBar().setValue(offset)
            self.list.scrollToItem(self.list.currentItem())
        self.list.blockSignals(False)
        self.safe(self.pick)

    def load_more(self):
        self.limit+=100
        self.safe(self.reload)

    def buttons(self):
        i=self.attach.currentIndex()
        ok=0<=i<len(self.files)
        self.save_btn.setEnabled(ok)
        self.open_btn.setEnabled(ok and self.files[i].kind in ('docx','pdf','xlsx','xlsm'))

    def pick(self):
        self.files=[]
        self.reply_btn.setEnabled(payload(self.list) is not None)
        self.attach.clear()
        self.subject.clear()
        self.meta.clear()
        self.body.clear()
        self.buttons()
        sid=payload(self.list)
        empty=sid is None and self.list.count()==0 and not self.query.text() and not self.client.currentData()
        self.first_mail.setVisible(empty);self.split.setVisible(not empty)
        self.filter_panel.setVisible(not empty)
        if sid is None:
            self.status.setText('Brak wiadomości. Wybierz folder, podłącz Gmail lub zaimportuj plik EML.')
            return
        meta,body,self.files=inbox.read(self.store,self.project,sid)
        self.subject.setText(meta.get('subject') or '(bez tematu)')
        date=meta.get('date','')
        if date:
            from datetime import datetime
            try:date=datetime.fromisoformat(date).astimezone().strftime('%d.%m.%Y %H:%M %Z')
            except ValueError:pass
        from email.utils import parseaddr
        reply,_,_=inbox.reply_headers(self.store,self.project,sid)
        sender=meta.get('from','')
        extra=('\nInny adres odpowiedzi • '+reply) if reply and parseaddr(sender)[1].casefold()!=reply.casefold() else ''
        self.meta.setText('Od: '+sender+'\nDo: '+meta.get('to','')+'   '+date+extra)
        self.body.setPlainText(body or 'W tej kopii wiadomości dostępne są tylko nagłówki lub pusta treść.')
        for item in self.files:
            self.attach.addItem(f'{item.name}  ·  {len(item.data)/1024:.1f} kB',item.number)
        self.buttons()
        self.status.setText('Załączniki: '+str(len(self.files)))

    def follow_up(self):
        from datetime import date,timedelta
        from PySide6.QtWidgets import QDateEdit
        sid=payload(self.list)
        if not sid:raise ValueError("Wybierz wiadomość.")
        dlg=QDialog(self)
        dlg.setWindowTitle("Przypomnienie o odpowiedzi")
        box=QVBoxLayout(dlg)
        box.addWidget(label(self.subject.text(),"paneTitle"))
        day=QDateEdit(date.today()+timedelta(days=2))
        day.setMinimumDate(date.today())
        day.setCalendarPopup(True)
        box.addWidget(day)
        box.addWidget(btn("Dodaj do kalendarza projektu",dlg.accept))
        if dlg.exec():
            selected=day.date().toPython()
            inbox.follow_up(self.store,self.project,sid,selected)
            self.status.setText("Przypomnienie w kalendarzu · "+selected.isoformat())
            self.office.refresh()

    def reply(self):
        dlg=Reply(self,payload(self.list))
        dlg.exec()
        dlg.deleteLater()

    def open_attachment(self):
        kind,draft=inbox.attachment_draft(self.store,self.project,payload(self.list),self.attach.currentData())
        if kind in ('docx','pdf'):
            from .document_editor import WordEditor,PdfEditor
            cls=WordEditor if kind=='docx' else PdfEditor
            dialog=cls(self,self.store,self.project,kind,draft=draft)
        else:
            from .sheet_editor import SheetEditor
            dialog=SheetEditor(self.office,draft)
        dialog.exec()
        dialog.deleteLater()
        self.status.setText('Kopia robocza jest zapisana w projekcie.')

    def save_original(self):
        i=self.attach.currentIndex()
        if i<0:return
        item=self.files[i]
        path,_=QFileDialog.getSaveFileName(self,'Zapisz oryginalny załącznik',item.name)
        if path:write_file(path,item.data)

    def example(self):
        path=Path(__file__).resolve().parents[3]/'examples/Biuro-0.18/Oferta-i-protokol.eml'
        self.import_message(path)

    def import_eml(self):
        path,_=QFileDialog.getOpenFileName(self,'Otwórz wiadomość','','Wiadomość (*.eml)')
        if path:self.import_message(Path(path))

    def import_message(self,p):
        if p.suffix.lower()!='.eml':raise ValueError('Wybierz plik EML.')
        self.store.import_path(self.project,p)
        from hashlib import sha256
        from wallfice.editors.files import read_file
        row=self.store.db.execute('SELECT id FROM sources WHERE project=? AND hash=?',(self.project,sha256(read_file(p)).hexdigest())).fetchone()
        self.query.clear()
        self.filter_timer.stop()
        self.reload(row[0] if row else None)


class Reply(QDialog):
    def __init__(self,parent,sid):
        from PySide6.QtWidgets import QCheckBox,QFormLayout
        super().__init__(parent)
        self.reader,self.sid=parent,sid
        self.setWindowTitle('Odpowiedź z załącznikami')
        self.resize(620,490)
        outer=QVBoxLayout(self)
        form=QFormLayout()
        outer.addLayout(form)
        to,subject,_=inbox.reply_headers(parent.store,parent.project,sid)
        self.signature,saved=inbox.reply_state(parent.store,parent.project,sid)
        self.to=QLineEdit(saved.get('to',to))
        self.subject=QLineEdit(saved.get('subject',subject))
        form.addRow('Do',self.to)
        form.addRow('Temat',self.subject)
        self.body=QPlainTextEdit()
        self.body.setPlaceholderText('Treść odpowiedzi…')
        from wallfice.office.guidance import reply_suggestion
        try:
            proposal, self.refs, hint = reply_suggestion(parent.store, parent.project, sid)
        except (ValueError, OSError, RuntimeError) as exc:
            proposal, self.refs, hint = "", [], str(exc)
        self.body.setPlainText(saved.get('body',proposal))
        if saved:
            hint = "Otworzono Twój zapisany szkic."
        from wallfice.office import preferences
        from email.utils import parseaddr
        contact=preferences.find(parent.store,parent.project,mail=parseaddr(to)[1])
        pref=preferences.get(parent.store,parent.project,contact["code"]) if contact else {}
        if pref.get("signoff"):
            def insert_signature():
                if parseaddr(self.to.text())[1].casefold()!=contact["mail"].casefold():
                    self.status.setText("Adres odbiorcy zmienił się. Sprawdź podpis.")
                    return
                if not self.body.toPlainText().strip().endswith(pref["signoff"]):
                    self.body.appendPlainText("\n"+pref["signoff"])
            outer.addWidget(btn("Wstaw zatwierdzony podpis dla tego kontaktu",insert_signature))
        self.suggestion_note = label(hint)
        outer.addWidget(self.suggestion_note)
        self.proof = QComboBox()
        self.proof.setAccessibleName("Dokumenty do sprawdzenia")
        for ref in self.refs:
            self.proof.addItem(f"{ref['name']} · {ref['label']} — {ref['quote']}")
        if self.refs:
            from .simple_home import source_view
            row = QHBoxLayout()
            row.addWidget(self.proof, 1)
            def show_source():
                ref = self.refs[self.proof.currentIndex()]
                source_view(self, parent.store, parent.project, ref["sid"], ref["idx"])
            row.addWidget(btn("Sprawdź źródło", show_source))
            outer.addLayout(row)
        if saved and proposal and proposal != self.body.toPlainText():
            def compare():
                dlg = QDialog(self)
                dlg.setWindowTitle("Propozycja na podstawie aktualnych dokumentów")
                box = QVBoxLayout(dlg)
                candidate = QPlainTextEdit(proposal)
                candidate.setReadOnly(True)
                box.addWidget(candidate)
                box.addWidget(btn("Użyj zamiast obecnej treści", dlg.accept))
                box.addWidget(btn("Zachowaj mój szkic", dlg.reject))
                if dlg.exec():
                    self.body.setPlainText(proposal)
            outer.addWidget(btn("Porównaj z propozycją programu", compare))
        outer.addWidget(self.body,1)
        outer.addWidget(btn("Znajdź fragment w moich dokumentach…",self.add_evidence))
        self.boxes=[]
        if parent.files:outer.addWidget(label('Załącz do odpowiedzi','paneTitle'))
        from PySide6.QtWidgets import QScrollArea
        area=QScrollArea()
        area.setWidgetResizable(True)
        items=QWidget()
        rows=QVBoxLayout(items)
        for file in parent.files:
            version='kopia projektu' if inbox.working_id(parent.store,parent.project,sid,file) else 'oryginał'
            box=QCheckBox(file.name+' · '+version)
            box.setChecked(file.number in saved.get('parts',[]))
            rows.addWidget(box)
            self.boxes.append((file.number,box))
        if self.boxes:
            def select_working():
                for (number,control),file in zip(self.boxes,parent.files):
                    if inbox.working_id(parent.store,parent.project,sid,file):
                        control.setChecked(True)
            outer.addWidget(btn("Zaznacz poprawione załączniki",select_working))
        area.setWidget(items)
        area.setMaximumHeight(125)
        area.setVisible(bool(self.boxes))
        outer.addWidget(area)
        self.status=label('');self.status.setWordWrap(True)
        outer.addWidget(self.status)
        outer.addWidget(btn('Zapisz szkic EML…',self.save))
        self.dirty=False
        self.exported=False
        self.timer=QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.persist)
        self.body.textChanged.connect(self.queue)
        self.to.textChanged.connect(self.queue)
        self.subject.textChanged.connect(self.queue)
        for _,box in self.boxes:box.toggled.connect(self.queue)

    def add_evidence(self):
        from .simple_home import HelpDialog
        parent = self.reader
        meta = parent.store.source(self.sid)["meta"]
        dialog = HelpDialog(parent.office.simple, parent=self, choose_source=True,
                            exclude=self.sid, query=meta.get("subject", ""))
        if dialog.exec() and dialog.selected_entry:
            entry = dialog.selected_entry
            cursor = self.body.textCursor()
            cursor.insertText(entry.quote)
            self.suggestion_note.setText("Wstawiono fragment: "+entry.name+" · "+entry.label)
        dialog.deleteLater()

    def queue(self,*_):
        self.dirty=True
        self.exported=False
        self.timer.start(450)

    def persist(self):
        self.timer.stop()
        if not self.dirty:return True
        values={'to':self.to.text(),'subject':self.subject.text(),'body':self.body.toPlainText(),
                'parts':[n for n,b in self.boxes if b.isChecked()]}
        r=self.reader
        try:
            self.signature=inbox.save_reply_state(r.store,r.project,self.sid,self.signature,values)
            self.dirty=False
            self.status.setText('Szkic zapisany w projekcie.')
            return True
        except Exception as exc:
            self.status.setText(str(exc))
            return False

    def closeEvent(self,event):
        if self.persist() or self.exported:
            super().closeEvent(event)
        else:
            event.ignore()

    def done(self,result):
        if self.persist() or self.exported:super().done(result)

    def save(self):
        r=self.reader
        try:
            data=inbox.make_reply(r.store,r.project,self.sid,self.to.text(),self.subject.text(),self.body.toPlainText(),
                                  [number for number,box in self.boxes if box.isChecked()])
            path,_=QFileDialog.getSaveFileName(self,'Zapisz szkic odpowiedzi','Odpowiedź.eml','Wiadomość (*.eml)')
            if not path:return
            if not path.lower().endswith('.eml'):path+='.eml'
            write_file(path,data)
            self.exported=True
            r.status.setText('Zapisano szkic odpowiedzi · '+path)
            self.accept()
        except Exception as exc:self.status.setText(str(exc))
