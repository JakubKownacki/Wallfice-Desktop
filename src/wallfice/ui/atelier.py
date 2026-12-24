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
    def __init__(self,start,cv,source=''):
        super().__init__(start,Qt.Window)
        self.s,self.cv=start,cv
        self.project=start.h.w.project
        self.fields=art.CV if cv else art.DECK
        from wallfice.office.studio_samples import RESUMES,SLIDES
        self.examples=RESUMES if cv else SLIDES
        self.example=next(iter(self.examples.values()))[1]
        self.inputs={}
        self.photo=b''
        self.output=self.current=None
        self.index=0
        self.dirty=False
        self.setObjectName('dom')
        bind(self,STYLE)
        self.setWindowTitle('Wallfice   /   '+('Projekt CV' if cv else 'Projekt prezentacji'))
        fit(self,1190,810)
        root=QVBoxLayout(self)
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
        root.addLayout(row(label('CV' if cv else 'Prezentacja','heading'),self.theme,None,
            btn('Wczytaj',self.load),btn('Zapisz projekt',self.store),btn('PDF' if cv else 'PPTX',self.export,role='go')))
        main=QHBoxLayout()
        root.addLayout(main,1)
        self.work=QStackedWidget()
        self.work.setMinimumWidth(310)
        self.work.setMaximumWidth(410)
        main.addWidget(self.work,2)
        intro=QWidget()
        stack=QVBoxLayout(intro)
        self.work.addWidget(intro)
        stack.addStretch()
        stack.addWidget(label('Od czego zaczynamy?','heading',True))
        stack.addWidget(label('Po prawej widzisz przykład. Zmień styl na górze lub zacznij od własnych danych.','mini',True))
        self.sample=QComboBox()
        self.sample.setAccessibleName('Gotowy projekt')
        self.sample.addItems(self.examples.keys())
        self.sample.currentTextChanged.connect(self.pick)
        stack.addWidget(label('Gotowy projekt','accent'))
        stack.addWidget(self.sample)
        stack.addSpacing(10)
        stack.addWidget(btn('Zrób sam',lambda:self.begin(False),role='go'))
        stack.addWidget(btn('Zrób z AI',lambda:self.begin(True)))
        stack.addWidget(btn('Edytuj przykład',lambda:self.begin(False,True)))
        stack.addWidget(btn('Prosty dokument DOCX' if cv else 'Klasyczny edytor',self.classic))
        stack.addWidget(label('AI pracuje lokalnie i wymaga modelu GGUF. Szablony, podgląd i eksport działają bez niego.','mini',True))
        stack.addStretch()
        scroll=QScrollArea()
        scroll.setWidgetResizable(True)
        self.work.addWidget(scroll)
        form=QWidget()
        scroll.setWidget(form)
        col=QVBoxLayout(form)
        self.use_ai=QCheckBox('Pomoc lokalnego AI')
        col.addWidget(self.use_ai)
        self.brief=QWidget()
        opts=QVBoxLayout(self.brief)
        opts.setContentsMargins(0,0,0,8)
        self.source=QPlainTextEdit()
        self.source.setMinimumHeight(124)
        self.source.setPlaceholderText('Podaj rolę, prawdziwe doświadczenie i umiejętności. Pomiń dane kontaktowe.' if cv else 'Opisz temat i odbiorców. Wklej fakty do wykorzystania.')
        self.source.setPlainText(source)
        self.source.textChanged.connect(self.change)
        opts.addWidget(self.source)
        self.count=QSpinBox()
        self.count.setRange(1,9)
        self.count.setValue(4)
        if not cv:opts.addLayout(row(label('Slajdy poza okładką'),self.count))
        opts.addWidget(btn('Zaproponuj treść',self.generate,role='go'))
        col.addWidget(self.brief)
        self.use_ai.toggled.connect(self.brief.setVisible)
        self.brief.hide()
        self.order=QCheckBox('Wykształcenie przed doświadczeniem')
        if cv:
            col.addLayout(row(btn('Wybierz zdjęcie',self.picture),btn('Użyj inicjałów',lambda:self.set_photo(b''))))
            col.addWidget(self.order)
            self.order.toggled.connect(self.change)
        for key,title in self.fields.items():
            col.addWidget(label(title,'accent'))
            if key in ('name','role','tag','period','author'):
                edit=QLineEdit()
                edit.setMaxLength(220)
            else:
                edit=QPlainTextEdit()
                edit.setMinimumHeight(260 if key=='pages' else 148 if key=='jobs' else 87)
                edit.setMaximumHeight(edit.minimumHeight()+21)
            if key in ('jobs','school'):
                col.addWidget(label('Okres | Rola lub kierunek | Organizacja\nOpis poniżej. Pusty wiersz oddziela wpisy.','mini',True))
            if key=='pages':
                col.addWidget(label('Jeden slajd w wierszu. Oddziel nagłówek od treści znakiem |.','mini',True))
            edit.setAccessibleName(title)
            edit.setPlaceholderText(self.example.get(key,'')[:96])
            edit.textChanged.connect(self.change)
            col.addWidget(edit)
            self.inputs[key]=edit
        col.addStretch()
        stage=QVBoxLayout()
        main.addLayout(stage,4)
        self.view=QLabel()
        self.view.setMinimumSize(260,240)
        from PySide6.QtWidgets import QSizePolicy
        self.view.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Ignored)
        self.view.setAlignment(Qt.AlignCenter)
        self.view.setStyleSheet('background:#dce4e9;border-radius:12px;padding:8px')
        stage.addWidget(self.view,1)
        self.status=label('','mini',True)
        self.status.setTextFormat(Qt.PlainText)
        stage.addLayout(row(btn('‹',lambda:self.turn(-1)),(self.status,1),btn('›',lambda:self.turn(1))))
        if not cv:stage.addWidget(btn('Otwórz w edytorze slajdów',self.open_editor))
        self.render()

    def classic(self):
        if self.cv:
            self.s.h.select(2)
            self.s.h.choose_form('CV')
        else:self.s.h.new_doc('pptx')
        self.close()

    def pick(self,name):
        theme,self.example=self.examples[name]
        self.theme.setCurrentText(theme)
        self.index=0
        self.render()

    def begin(self,ai,example=False):
        self.work.setCurrentIndex(1)
        self.use_ai.setChecked(ai)
        for k,w in self.inputs.items():w.setPlaceholderText(self.example.get(k,'')[:96])
        self.fill(self.example if example else {})
        self.dirty=False
        (self.source if ai else self.inputs['name']).setFocus()

    def set_photo(self,raw):
        self.photo=raw
        self.change()

    def picture(self):
        file=QFileDialog.getOpenFileName(self,'Zdjęcie do CV','','Zdjęcia (*.png *.jpg *.jpeg *.webp *.heic *.avif)')[0]
        if file:
            im=quick.pic(file)
            im.thumbnail((1200,1200))
            self.set_photo(quick.encode(quick.white(im),'JPEG',quality=94))

    def fill(self,values):
        for k,v in values.items():
            w=self.inputs[k]
            if isinstance(w,QLineEdit):w.setText(v)
            else:w.setPlainText(v)
        self.index=0
        self.render()

    def values(self):
        if not self.work.currentIndex():return dict(self.example)
        return {k:(w.text() if isinstance(w,QLineEdit) else w.toPlainText()).strip() for k,w in self.inputs.items()}

    def change(self,*a):
        self.dirty=bool(self.work.currentIndex())
        self.timer.start(320)

    def render(self):
        self.timer.stop()
        try:
            values=self.values()
            if sum(map(len,values.values()))>28000:raise ValueError('Skróć tekst do 28 000 znaków.')
            theme=self.theme.currentText()
            if self.cv:
                self.output=Book(values,theme,QImage.fromData(self.photo) if self.photo else None,self.order.isChecked())
                self.total=len(self.output.pages)
            else:
                self.output=art.presentation(values,theme)
                self.deck=Presentation(BytesIO(self.output))
                self.total=len(self.deck.slides)
            self.turn(0)
        except Exception as exc:
            self.current=self.output=None
            self.view.clear()
            self.status.setText(str(exc))

    def turn(self,delta):
        if self.output is None:return
        self.index=min(self.total-1,max(0,self.index+delta))
        if self.cv:self.current=QPixmap.fromImage(self.output.image(self.index))
        else:
            from .slides import draw
            self.current=QPixmap(1440,810)
            p=QPainter(self.current)
            try:
                p.scale(1.5,1.5)
                draw(p,self.deck.slides[self.index],960,540,strict=True)
            finally:p.end()
        self.status.setText(('Przykład   ·   ' if self.work.currentIndex()==0 else '')+f'{self.index+1} / {self.total}   ·   '+self.theme.currentText())
        self.scale()

    def resizeEvent(self,ev):
        super().resizeEvent(ev)
        self.scale()

    def scale(self):
        if self.current and hasattr(self,'view'):
            self.view.setPixmap(self.current.scaled(self.view.size()-QSize(22,22),Qt.KeepAspectRatio,Qt.SmoothTransformation))

    def ready(self):
        self.render()
        if self.output is None:raise ValueError(self.status.text())
        if not self.values().get('name'):raise ValueError('Wypełnij pierwsze pole.')
        if not self.values().get('quote') and self.values().get('author'):
            raise ValueError('Dodaj cytat lub usuń jego podpis.')

    def export(self):
        self.ready()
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

    def store(self):
        doc=dict(format='Wallfice Studio 1',theme=self.theme.currentText(),fields=self.values(),
                 photo=base64.b64encode(self.photo).decode(),order=self.order.isChecked(),source=self.source.toPlainText())
        raw=json.dumps(doc,ensure_ascii=False).encode()
        if len(raw)>6000000:raise ValueError('Zbyt duży projekt.')
        if save(self,'Projekt CV' if self.cv else 'Projekt slajdów','.wcv' if self.cv else '.wslides',raw):
            self.dirty=False

    def load(self):
        name=QFileDialog.getOpenFileName(self,'Otwórz projekt','','CV (*.wcv)' if self.cv else 'Prezentacja (*.wslides)')[0]
        if not name or self.dirty and not confirm(self,'Zastąpić bieżący projekt?'):return
        with Path(name).open('rb') as f:raw=f.read(6000001)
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
            with Image.open(BytesIO(photo),formats=['JPEG']) as im:
                if max(im.size)>1200:raise ValueError('Zdjęcie jest za duże.')
                im.load()
                photo=quick.encode(im.convert('RGB'),'JPEG',quality=94)
        self.work.setCurrentIndex(1)
        self.use_ai.setChecked(bool(doc['source']))
        self.source.setPlainText(doc['source'])
        self.theme.setCurrentText(doc['theme'])
        self.order.setChecked(bool(doc.get('order')))
        self.photo=photo
        self.fill({k:fields.get(k,'') for k in self.inputs})
        self.dirty=False

    def generate(self):
        from .dom_tools import ai
        source=self.source.toPlainText().strip()
        if not source or len(source)>4500:raise ValueError('Podaj od 1 do 4500 znaków.')
        cv,count=self.cv,self.count.value()
        def job(engine,c,p):return art.suggest(engine,source,cv,count,c,p)
        def done(data):
            from shiboken6 import isValid
            if not isValid(self) or self.s.h.w.project!=self.project:return
            dlg=QDialog(self)
            dlg.setWindowTitle('Sprawdź treści AI przed wstawieniem')
            dlg.resize(624,540)
            lay=QVBoxLayout(dlg)
            lay.addWidget(label('Zaznacz pola, które chcesz zastąpić. Sprawdź fakty i nazwy.','title',True))
            checks={}
            old=self.values()
            for k,v in data.items():
                checks[k]=QCheckBox(self.fields[k])
                checks[k].setChecked(not old[k])
                lay.addWidget(checks[k])
            text=QPlainTextEdit()
            text.setReadOnly(True)
            text.setPlainText('\n\n'.join(self.fields[k].upper()+'\n'+v for k,v in data.items()))
            lay.addWidget(text)
            buttons=QDialogButtonBox(QDialogButtonBox.Ok|QDialogButtonBox.Cancel)
            buttons.accepted.connect(dlg.accept)
            buttons.rejected.connect(dlg.reject)
            lay.addWidget(buttons)
            if dlg.exec():self.fill({k:v for k,v in data.items() if checks[k].isChecked()})
            dlg.deleteLater()
        ai(self.s.h,'Projekt CV' if cv else 'Plan prezentacji',job,done)

    def closeEvent(self,event):
        if self.dirty and not confirm(self,'Zamknąć bez zapisania zmian w projekcie?'):event.ignore()
        else:super().closeEvent(event)

def launch(s,cv,text=''):
    return s.open_window('atelier-'+('cv' if cv else 'slides'),lambda:Studio(s,cv,text))
