"""Template chooser, live preview and opt-in local drafting."""
import base64
import json
from io import BytesIO
from pathlib import Path
from PySide6.QtCore import Qt, QTimer, QSize
from PySide6.QtGui import QPixmap, QColor, QIcon, QPainter, QImage, QFont
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QComboBox, QLineEdit,
    QPlainTextEdit, QCheckBox, QScrollArea, QFileDialog, QSpinBox, QLabel, QStackedWidget,
    QDialog, QDialogButtonBox)
from pptx import Presentation
from wallfice.office import quick, atelier as art
from .cv_print import Book
from .design.theme import bind,fit
from .dom_widgets import label,btn,row,save,STYLE,confirm,guarded

class Studio(QWidget):
    def __init__(self,start,cv,source='',initial=None):
        super().__init__(start,Qt.Window)
        self.s,self.cv=start,cv
        self.project=start.h.w.project
        self.project_store=start.store
        self.fields=art.CV if cv else art.DECK
        from .edit_actions import Timeline
        self.timeline=Timeline()
        self.replaying=False
        self.render_key=None
        self.project_link=None
        self.inputs={}
        self.photo=b''
        self.output=self.current=None
        self.index=0
        self.dirty=False
        self.setObjectName('dom')
        bind(self,STYLE)
        self.setWindowTitle('Wallfice   /   '+('Projekt CV' if cv else 'Projekt prezentacji'))
        fit(self,1190,810,min_height=275)
        root=QVBoxLayout(self)
        root.setSpacing(6)
        root.setContentsMargins(9,8,9,8)
        self.theme=QComboBox()
        self.theme.setIconSize(QSize(57,18))
        for title,(dark,light,accent,_,layout) in art.THEMES.items():
            swatch=QPixmap(57,18)
            p=QPainter(swatch)
            for i,t in enumerate((dark,light,accent)):p.fillRect(i*19,0,19,18,QColor('#'+t))
            p.end()
            self.theme.addItem(QIcon(swatch),title)
        self.theme.setCurrentIndex(1 if cv else 0)
        self.theme.setAccessibleName('Styl projektu')
        self.timer=QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.render)
        self.theme.currentIndexChanged.connect(self.change)
        from .easy_start import BarTitle
        save_project=btn("Zapisz projekt",self.store,"Save")
        save_as=btn("",lambda:self.store(True),"SaveAs")
        save_as.setAccessibleName("Zapisz jako…")
        save_as.setToolTip("Zapisz projekt pod inną nazwą")
        export=btn("Zapisz PDF" if cv else "Zapisz PPTX",self.export,role="go")
        root.addLayout(row((BarTitle('CV' if cv else 'Prezentacja'),1),self.theme,
            btn('Wczytaj',self.load,'FolderOpen'),save_project,save_as,export))
        privacy = ("Projekt zawiera dane CV, opis i ewentualne zdjęcie. Do udostępnienia wybierz PDF."
                   if cv else "Projekt zawiera też notatki i opis dla AI. Do udostępnienia wybierz PPTX.")
        root.addWidget(label(privacy+" Szkic znajdziesz w menu pulpitu pod „Odzyskaj CV lub prezentację”.", "mini", True))
        main=QHBoxLayout()
        root.addLayout(main,1)
        self.work=QStackedWidget()
        self.work.setMinimumWidth(318)
        self.work.setMaximumWidth(410)
        main.addWidget(self.work,2)
        from .easy_start import Brief, ai_hint, edit_entries, section, QTabWidget
        self.editing=False
        self.dirty=bool(source.strip())
        intro=QScrollArea()
        intro.setWidgetResizable(True)
        intro.setFrameShape(QScrollArea.NoFrame)
        start_page=QWidget()
        start_page.setObjectName("proof")
        intro.setWidget(start_page)
        stack=QVBoxLayout(start_page)
        stack.setContentsMargins(8,10,8,10)
        stack.setSpacing(8)
        self.work.addWidget(intro)
        stack.addWidget(label('Opisz doświadczenie' if cv else 'Podaj temat', 'title', True))
        self.source=Brief('cv' if cv else 'slides',source)
        self.source.textChanged.connect(self.brief_changed)
        stack.addWidget(self.source)
        self.count=QSpinBox()
        self.count.setRange(2,10)
        self.count.setValue(5)
        self.count.valueChanged.connect(self.brief_changed)
        self.count.setAccessibleName('Liczba slajdów z okładką')
        self.count.setToolTip('Liczba slajdów z AI, w tym okładka')
        if not cv:stack.addLayout(row('Slajdy',self.count,None))
        self.hint=label(ai_hint(start),'mini',True)
        stack.addWidget(btn('Zrób z AI', self.generate,'MessagesSquare','go'))
        stack.addWidget(self.hint)
        self.manual=btn('Wypełnij samodzielnie' if cv else 'Edytuj plan slajdów',lambda:self.begin(False))
        stack.addWidget(self.manual)
        if not cv:
            self.notes=btn('Ułóż slajdy z notatek',self.from_notes)
            self.notes.setToolTip('Pierwszy wiersz to tytuł, każdy następny to osobny slajd. Działa bez modelu.')
            stack.addWidget(self.notes)
        stack.addSpacing(10)
        stack.addStretch()
        if cv:stack.addWidget(btn('Prosty dokument DOCX',self.classic))
        self.edit=QWidget()
        self.work.addWidget(self.edit)
        editor=QVBoxLayout(self.edit)
        editor.setContentsMargins(0,0,0,0)
        undo=btn("",lambda:self.history(False),"Undo2")
        redo=btn("",lambda:self.history(True),"Redo2")
        undo.setAccessibleName("Cofnij")
        redo.setAccessibleName("Ponów")
        editor.addLayout(row(btn('‹  Pomysł i AI',self.show_brief),None,undo,redo))
        self.sections=QTabWidget()
        editor.addWidget(self.sections)
        groups=(('Dane','Profil','Kariera','Inne') if cv else ('Okładka','Slajdy','Cytat'))
        panels=[section(self.sections,title) for title in groups]
        self.order=QCheckBox('Najpierw wykształcenie')
        if cv:
            panels[0].addLayout(row(btn('Zdjęcie',self.picture),btn('Inicjały',lambda:self.set_photo(b''))))
            panels[2].addWidget(self.order)
            self.order.toggled.connect(self.change)
        for key,title in self.fields.items():
            idx=({'bio':1,'skills':1,'languages':1,'jobs':2,'school':2,'projects':3,'consent':3}
                 if cv else {'quote':2,'author':2,'pages':1}).get(key,0)
            col=panels[idx]
            col.addWidget(label(title,'accent'))
            if key in ('name','role','tag','period','author'):
                edit=QLineEdit()
                edit.setMaxLength(220)
            else:
                edit=QPlainTextEdit()
                edit.setTabChangesFocus(True)
                edit.setMinimumHeight(260 if key=='pages' else 148 if key=='jobs' else 87)
                edit.setMaximumHeight(edit.minimumHeight()+21)
            if key in ('pages','jobs','school'):
                title_btn='Dodaj lub edytuj slajdy' if key=='pages' else 'Dodaj lub edytuj wpisy'
                col.addWidget(btn(title_btn,lambda k=key:edit_entries(self,k),role='go'))
                edit.hide()
                toggle=btn('Pokaż tekst źródłowy',lambda:None)
                toggle.setCheckable(True)
                toggle.toggled.connect(edit.setVisible)
                toggle.toggled.connect(lambda on,b=toggle:b.setText('Ukryj tekst źródłowy' if on else 'Pokaż tekst źródłowy'))
                summary=label('','mini',True)
                def update_count(w=edit,k=key,target=summary):
                    from .easy_start import records
                    n=len(records(w.toPlainText(),k))
                    target.setText(('Slajdy po okładce' if k=='pages' else 'Liczba wpisów')+f'  ·  {n}')
                edit.textChanged.connect(update_count)
                update_count()
                col.addWidget(summary)
                col.addWidget(toggle)
            edit.setAccessibleName(title)
            edit.textChanged.connect(self.change)
            col.addWidget(edit)
            self.inputs[key]=edit
        for panel in panels:panel.addStretch()
        self.preview_panel=QWidget()
        stage=QVBoxLayout(self.preview_panel)
        stage.setContentsMargins(0,0,0,0)
        main.addWidget(self.preview_panel,4)
        self.view=QLabel()
        self.view.setCursor(Qt.PointingHandCursor)
        self.view.setToolTip('Kliknij podgląd, aby przejść do edycji widocznej treści')
        self.view.mousePressEvent=lambda ev:guarded(self,lambda:self.select_preview(ev))()
        self.view.setMinimumSize(210,115)
        from PySide6.QtWidgets import QSizePolicy
        self.view.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Ignored)
        self.view.setAlignment(Qt.AlignCenter)
        self.view.setStyleSheet('background:#dce4e9;border-radius:12px;padding:8px')
        stage.addWidget(self.view,1)
        self.status=label('','mini',True)
        self.status.setTextFormat(Qt.PlainText)
        prev=btn('‹',lambda:self.turn(-1))
        nxt=btn('›',lambda:self.turn(1))
        prev.setAccessibleName('Poprzednia strona')
        nxt.setAccessibleName('Następna strona')
        stage.addLayout(row(prev,(self.status,1),nxt))
        if not cv:stage.addWidget(btn('Edytuj na slajdzie',self.open_editor,role='go'))
        from .edit_actions import bind as bind_edits
        bind_edits(self,dict(save=save_project,save_as=save_as,undo=undo,redo=redo),self.inputs.values())
        self.after_creation=(self.theme,save_project,save_as,export,self.preview_panel)
        if initial is None:
            for control in self.after_creation:control.hide()
            self.work.setMaximumWidth(16777215)
            fit(self,520,535,min_height=275)
            self.source.setFocus()
            self.render()
        else:
            self.theme.setCurrentText(initial.theme)
            self.begin(False,values=initial.data)
        from .studio_recovery import attach
        attach(self)

    def classic(self):
        if self.cv:
            self.s.h.select(2)
            self.s.h.choose_form('CV')
        else:self.s.h.new_doc('pptx')
        self.close()

    def brief_changed(self):
        from .easy_start import ai_hint
        self.dirty=True
        self.hint.setText(ai_hint(self.s))

    def from_notes(self):
        from .easy_start import slide_notes
        try:
            values=slide_notes(self.source.text())
            art.presentation(values,self.theme.currentText())
        except ValueError as exc:
            self.hint.setText(str(exc))
            self.source.setFocus()
            return
        if self.editing and not confirm(self,'Zastąpić tytuł i slajdy treścią notatek?'):return
        self.begin(False)
        self.fill(values)
        self.index=1
        self.turn(0)
        self.sections.setCurrentIndex(1)

    def show_brief(self):
        from .easy_start import ai_hint
        self.hint.setText(ai_hint(self.s))
        self.work.setCurrentIndex(0)
        self.source.setFocus()

    def workspace(self):
        for control in self.after_creation:control.show()
        self.work.setMaximumWidth(410)
        fit(self,1190,810,min_height=275)
        if self.isVisible():
            screen=self.screen().availableGeometry()
            self.move(screen.center()-self.rect().center())

    def begin(self,ai,*,values=None):
        if ai:
            return self.show_brief()
        self.work.setCurrentIndex(1)
        if not self.editing:
            self.editing=True
            self.workspace()
            self.manual.setText('Wróć do edycji')
            self.fill(values if values is not None else {})
            self.dirty=bool(self.source.text() or values)
        self.inputs['name'].setFocus()

    def set_photo(self,raw):
        self.photo=raw
        self.change()

    def picture(self):
        file=QFileDialog.getOpenFileName(self,'Zdjęcie do CV','','Zdjęcia (*.png *.jpg *.jpeg *.webp *.heic *.avif)')[0]
        if file:
            im=quick.pic(file)
            im.thumbnail((1200,1200))
            self.set_photo(quick.encode(im,'PNG') if im.mode=='RGBA' and im.getchannel('A').getextrema()[0]<255 else quick.encode(quick.white(im),'JPEG',quality=94))

    def fill(self,values):
        if self.timeline.entries and self.timer.isActive():self.remember_state()
        for k,v in values.items():
            w=self.inputs[k]
            if isinstance(w,QLineEdit):w.setText(v)
            else:w.setPlainText(v)
        self.index=0
        self.render()

    def values(self):
        if not self.editing:return {k:"" for k in self.inputs}
        return {k:(w.text() if isinstance(w,QLineEdit) else w.toPlainText()).strip() for k,w in self.inputs.items()}

    def change(self,*a):
        self.dirty=self.dirty or self.editing or bool(self.source.text())
        self.timer.start(320)

    def remember_state(self):
        if not self.editing or self.replaying:
            return
        text=tuple(w.text() if isinstance(w,QLineEdit) else w.toPlainText() for w in self.inputs.values())
        state=(text,self.theme.currentText(),self.photo,self.order.isChecked())
        self.timeline.record(state,len(self.photo)+4*sum(map(len,text))+64)

    def history(self,redo):
        if not self.editing or self.work.currentIndex()!=1:
            return
        self.remember_state()
        def restore(state):
            fields,theme,photo,order=state
            self.replaying=True
            try:
                self.theme.setCurrentText(theme)
                self.photo=photo
                self.order.setChecked(order)
                self.fill(dict(zip(self.inputs,fields)))
                self.dirty=True
            finally:
                self.replaying=False
        if not self.timeline.move(redo,restore):
            self.status.setText("Brak zmian do ponowienia." if redo else "Brak zmian do cofnięcia.")

    def render(self):
        self.timer.stop()
        if not self.editing:
            self.output=self.current=None
            self.view.clear()
            self.status.setText("Utwórz CV przed zapisem." if self.cv else "Utwórz prezentację przed zapisem.")
            return
        self.remember_state()
        try:
            values=self.values()
            if sum(map(len,values.values()))>28000:raise ValueError('Skróć tekst do 28 000 znaków.')
            theme=self.theme.currentText()
            key=(values,theme,self.photo,self.order.isChecked(),self.editing)
            if self.output is not None and key==self.render_key:
                if self.index!=self.render_index:self.turn(0)
                return
            if self.cv:
                self.output=Book(values,theme,QImage.fromData(self.photo) if self.photo else None,self.order.isChecked())
                self.total=len(self.output.pages)
            else:
                self.output=art.presentation(values,theme)
                self.deck=Presentation(BytesIO(self.output))
                self.total=len(self.deck.slides)
            self.turn(0)
            self.render_key=key
        except Exception as exc:
            self.current=self.output=None
            self.view.clear()
            self.status.setText(str(exc))

    def turn(self,delta):
        if self.output is None:return
        self.index=min(self.total-1,max(0,self.index+delta))
        self.render_index=self.index
        if self.cv:self.current=QPixmap.fromImage(self.output.image(self.index))
        else:
            from .slides import draw
            self.current=QPixmap(1440,810)
            p=QPainter(self.current)
            try:
                p.scale(1.5,1.5)
                draw(p,self.deck.slides[self.index],960,540,strict=True)
            finally:p.end()
        self.status.setText(f'{self.index+1} / {self.total}   ·   '+self.theme.currentText())
        self.scale()

    def resizeEvent(self,ev):
        super().resizeEvent(ev)
        self.scale()

    def select_preview(self,ev):
        from .easy_start import edit_entries,records
        if not self.current or ev.button()!=Qt.LeftButton:return
        pm=self.view.pixmap()
        if not pm or pm.isNull():return
        x=(ev.position().x()-(self.view.width()-pm.width())/2)/pm.width()
        y=(ev.position().y()-(self.view.height()-pm.height())/2)/pm.height()
        if not (0<=x<=1 and 0<=y<=1):return
        if not self.editing:return
        self.work.setCurrentIndex(1)
        if self.cv:
            x*=1000;y*=1414
            if self.index==0 and self.output.avatar.contains(x,y):return self.picture()
            field=next((k for page,rect,k in self.output.hits if page==self.index and rect.contains(x,y)),None)
            if not field:
                if self.index or y>self.output.top:return
                field='role' if y>=self.output.role_y else 'name'
            group={'bio':1,'skills':1,'languages':1,'jobs':2,'school':2,'projects':3,'consent':3}.get(field,0)
        elif self.index:
            if self.index<=len(records(self.inputs['pages'].toPlainText(),'pages')):
                self.sections.setCurrentIndex(1)
                return edit_entries(self,'pages',self.index-1)
            field='quote';group=2
        else:field='name';group=0
        self.sections.setCurrentIndex(group)
        if field in ('jobs','school'):return edit_entries(self,field)
        w=self.inputs[field]
        scroll=self.sections.currentWidget()
        if hasattr(scroll,'ensureWidgetVisible'):scroll.ensureWidgetVisible(w)
        w.setFocus();w.selectAll()

    def scale(self):
        if self.current and hasattr(self,'view'):
            self.view.setPixmap(self.current.scaled(self.view.size()-QSize(22,22),Qt.KeepAspectRatio,Qt.SmoothTransformation))

    def ready(self):
        self.render()
        if self.output is None:raise ValueError(self.status.text())
        if not self.values().get('name'):
            self.begin(False)
            self.sections.setCurrentIndex(0)
            self.inputs['name'].setFocus()
            raise ValueError('Wpisz imię i nazwisko.' if self.cv else 'Wpisz tytuł prezentacji.')
        if not self.values().get('quote') and self.values().get('author'):
            raise ValueError('Dodaj cytat lub usuń jego podpis.')

    def export(self):
        self.ready()
        if self.cv and len(self.output.pages)>1 and not confirm(self,'CV ma '+str(len(self.output.pages))+' str. Sprawdź, czy ostatnia nie zawiera tylko kilku wierszy. Zapisać w tej postaci?'):return
        save(self,'CV' if self.cv else 'Prezentacja','.pdf' if self.cv else '.pptx',self.output.pdf() if self.cv else self.output)

    def open_editor(self):
        self.ready()
        from wallfice.editors.files import DocumentDraft
        from . import slides,desktop
        h=self.s.h
        if self.project!=h.w.project:raise ValueError('Wróć do projektu, w którym otwarto kreator.')
        if not h.ready_to_open():return
        h.change(False,False)
        desktop.present(h.w.office,slides.Editor(h.w.office,DocumentDraft(self.s.store,self.project,'pptx',self.values()['name'],self.output)))
        self.showMinimized()

    def serialize(self):
        fields=self.values() if self.editing or not self.source.text() else {k:'' for k in self.inputs}
        doc=dict(format='Wallfice Studio 1',theme=self.theme.currentText(),fields=fields,
                 count=self.count.value(),
                 photo=base64.b64encode(self.photo).decode(),order=self.order.isChecked(),source=self.source.toPlainText())
        raw=json.dumps(doc,ensure_ascii=False).encode()
        if len(raw)>6000000:raise ValueError('Zbyt duży projekt.')
        return raw

    def store(self,choose=False):
        from .edit_actions import project_file
        from .studio_recovery import clear
        self.remember_state()
        result=project_file(self,self.project_link,"Projekt CV" if self.cv else "Projekt slajdów",
                            ".wcv" if self.cv else ".wslides",self.serialize(),choose)
        if result is None:
            self.status.setText("Anulowano zapis projektu.")
            return False
        self.project_link=result
        self.dirty=False
        clear(self)
        self.status.setText("Zapisano plik · "+result[0].name)
        self.status.setToolTip(str(result[0]))
        return True

    def load(self):
        name=QFileDialog.getOpenFileName(self,'Otwórz projekt','','CV (*.wcv)' if self.cv else 'Prezentacja (*.wslides)')[0]
        if not name or self.dirty and not confirm(self,'Zastąpić bieżący projekt?'):return
        with Path(name).open('rb') as f:raw=f.read(6000001)
        self.load_data(raw)
        from hashlib import sha256
        if Path(name).suffix.lower()==(".wcv" if self.cv else ".wslides"):
            self.project_link=Path(name).absolute(),sha256(raw).digest()
        from .studio_recovery import clear
        clear(self)

    def load_data(self,raw):
        if len(raw)>6000000:raise ValueError('Zbyt duży projekt.')
        doc=json.loads(raw)
        fields=doc['fields']
        if (doc['format']!='Wallfice Studio 1' or doc['theme'] not in art.THEMES or 'name' not in fields
                or not fields.keys()<=self.fields.keys() or not isinstance(doc['source'],str)
                or any(not isinstance(v,str) or len(v)>(220 if isinstance(self.inputs[k],QLineEdit) else 28000) for k,v in fields.items())):
            raise ValueError('Nieprawidłowy projekt.')
        photo=base64.b64decode(doc['photo'],validate=True)
        if photo:
            from PIL import Image
            with Image.open(BytesIO(photo),formats=['JPEG','PNG']) as im:
                if max(im.size)>1200:raise ValueError('Zdjęcie jest za duże.')
                im.load()
                if im.format=='PNG':
                    photo=quick.encode(im.convert('RGBA'),'PNG')
                else:
                    photo=quick.encode(im.convert('RGB'),'JPEG',quality=94)
        self.project_link=None
        self.timeline.clear()
        self.work.setCurrentIndex(1)
        self.editing=True
        self.workspace()
        self.manual.setText('Wróć do edycji')
        self.sections.setCurrentIndex(0)
        self.source.setPlainText(doc['source'])
        count=doc.get('count',5)
        self.count.setValue(count if type(count)==int and 2<=count<=10 else 5)
        self.theme.setCurrentText(doc['theme'])
        self.order.setChecked(bool(doc.get('order')))
        self.photo=photo
        self.fill({k:fields.get(k,'') for k in self.inputs})
        self.dirty=False

    def generate(self):
        from .dom_tools import ai
        source=self.source.toPlainText().strip()
        if not source or len(source)>4500:
            self.hint.setText('Wpisz własny opis.' if not source else 'Skróć opis do 4500 znaków.')
            self.source.setFocus()
            return
        cv,count=self.cv,self.count.value()-1
        if self.project!=self.s.h.w.project:raise ValueError('Wróć do projektu, w którym otwarto kreator.')
        from .comparison import model_path
        if not cv and not model_path(self.s.store.home).is_file() and len(source.splitlines())>1:
            return self.from_notes()
        def job(engine,c,p):return art.suggest(engine,source,cv,count,c,p)
        def done(data):
            from shiboken6 import isValid
            if not isValid(self) or self.s.h.w.project!=self.project:return
            if self.source.text()!=source:
                self.hint.setText('Opis zmienił się w trakcie pracy. Uruchom AI ponownie z nową treścią.')
                return
            if not self.editing:
                self.begin(False,values=data)
                self.sections.setCurrentIndex(0 if cv else 1)
                self.dirty=True
                self.render()
                return
            dlg=QDialog(self)
            dlg.setWindowTitle('Sprawdź treści AI przed wstawieniem')
            dlg.resize(624,540)
            lay=QVBoxLayout(dlg)
            lay.addWidget(label('Zaznacz pola, które chcesz zastąpić. Sprawdź fakty i nazwy.','title',True))
            checks={}
            old=self.values() if self.editing else {}
            for k,v in data.items():
                checks[k]=QCheckBox(self.fields[k])
                checks[k].setChecked(not old.get(k))
                lay.addWidget(checks[k])
            text=QPlainTextEdit()
            text.setReadOnly(True)
            text.setPlainText('\n\n'.join(self.fields[k].upper()+'\n'+v for k,v in data.items()))
            lay.addWidget(text)
            buttons=QDialogButtonBox(QDialogButtonBox.Ok|QDialogButtonBox.Cancel)
            buttons.button(QDialogButtonBox.Ok).setText('Wstaw wybrane')
            buttons.button(QDialogButtonBox.Cancel).setText('Anuluj')
            buttons.accepted.connect(dlg.accept)
            buttons.rejected.connect(dlg.reject)
            lay.addWidget(buttons)
            accepted=dlg.exec()
            chosen={k:v for k,v in data.items() if checks[k].isChecked()}
            if accepted and chosen and self.project==self.s.h.w.project:
                self.begin(False)
                self.fill(chosen)
                self.sections.setCurrentIndex(0 if cv else 1)
                if not cv and 'pages' in chosen:
                    self.index=1
                    self.turn(0)
            dlg.deleteLater()
        ai(self.s.h,'Projekt CV' if cv else 'Plan prezentacji',job,done)

    def closeEvent(self,event):
        from .studio_recovery import checkpoint,clear
        if self.dirty:
            checkpoint(self)
            try:
                if self.saved_checkpoint!=self.serialize():raise ValueError("Nie udało się zapisać szkicu w Wallfice.")
            except Exception as exc:
                self.status.setText(str(exc))
                event.ignore()
                return
        else:clear(self)
        self.check_timer.stop()
        super().closeEvent(event)


def launch(s,cv,text=''):
    return s.open_window('atelier-'+('cv' if cv else 'slides'),lambda:Studio(s,cv,text))
