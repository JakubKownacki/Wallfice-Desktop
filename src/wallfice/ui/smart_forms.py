"""One form editor used from the desktop and PDF editor."""
from pathlib import Path
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QFormLayout,QScrollArea,
    QWidget,QLineEdit,QPlainTextEdit,QFileDialog,QInputDialog,QSplitter,QComboBox)
from ..office import smart_forms as forms
from .design.theme import bind
from .dom_widgets import btn,label,row,save,confirm,guarded


class Editor(QDialog):
    def __init__(self,parent,raw=None,title="Wniosek"):
        super().__init__(parent)
        self.setWindowTitle("Wallfice · Formularze")
        self.setObjectName("projectCreator")
        bind(self, 'QLabel[role="heading"]{font-size:23px;font-weight:650} QLabel[role="title"]{font-size:15px} QScrollArea{border:0} QPlainTextEdit{padding:5px}')
        screen=self.screen().availableGeometry()
        self.resize(min(880,screen.width()-24),min(620,screen.height()-40))
        self.raw=raw
        self.dirty=False
        self.title=QLineEdit(title)
        self.title.setMaxLength(150)
        self.title.setPlaceholderText("Nazwa formularza")
        self.title.setAccessibleName("Nazwa formularza")
        self.title.textEdited.connect(self.changed)
        wrapper=QVBoxLayout(self)
        wrapper.setContentsMargins(0,0,0,0)
        scroll=QScrollArea()
        scroll.setWidgetResizable(True)
        wrapper.addWidget(scroll)
        body=QWidget()
        body.setObjectName("dom")
        scroll.setWidget(body)
        root=QVBoxLayout(body)
        root.setContentsMargins(20,18,20,16)
        root.setSpacing(12)
        root.addWidget(label("Formularz","heading"))
        root.addWidget(self.title)
        self.templates=QComboBox()
        self.templates.addItems([*forms.TEMPLATES,"Własny formularz"])
        self.templates.setAccessibleName("Rodzaj formularza")
        self.add=btn("Dodaj pole",self.append)
        self.new=btn("Użyj wzoru",self.template)
        root.addLayout(row(btn('Otwórz PDF',self.open_pdf),btn("Wczytaj szkic",self.open_draft),
                           None,self.templates,self.new,self.add))
        split=QSplitter(Qt.Horizontal)
        split.setMinimumHeight(285)
        root.addWidget(split,1)
        self.area=QScrollArea()
        self.area.setWidgetResizable(True)
        split.addWidget(self.area)
        panel=QWidget()
        panel.setObjectName("proof")
        right=QVBoxLayout(panel)
        right.setContentsMargins(15,14,15,14)
        right.setSpacing(10)
        right.addWidget(label("Podpowiedzi z dokumentu","title",True))
        right.addWidget(label("Wczytaj dokument lub wklej dane. Każde pole umieść w osobnym wierszu. Sprawdź propozycje przed zapisem.",wrap=True))
        right.addWidget(btn("Wczytaj TXT, PDF lub DOCX",self.source))
        self.text=QPlainTextEdit()
        self.text.setAccessibleName('Dane źródłowe')
        self.text.setPlaceholderText("Imię = Jakub\nNazwisko = Kowalski")
        right.addWidget(self.text,1)
        right.addWidget(btn("Zaproponuj brakujące wpisy",self.propose,role="go"))
        split.addWidget(panel)
        split.setSizes([485,335])
        self.status=label("",wrap=True)
        root.addWidget(self.status)
        self.pdf_save=btn("Zapisz kopię PDF",self.pdf_export,role="go")
        root.addLayout(row(btn("Zamknij",self.reject),None,btn("Zachowaj szkic",self.save_draft),
                           btn("Zapisz HTML",self.html_export),self.pdf_save))
        self.load(forms.fields(raw) if raw is not None else dict.fromkeys(forms.TEMPLATES["Wniosek"],""))

    def changed(self,*_):
        self.dirty=True

    def ok(self):
        return not self.dirty or confirm(self,"Porzucić niezapisane zmiany formularza?")

    def reject(self):
        if self.ok():
            super().reject()

    def load(self,values):
        box=QWidget()
        box.setObjectName("dom")
        self.grid=QFormLayout(box)
        self.grid.setRowWrapPolicy(QFormLayout.WrapAllRows)
        self.grid.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        self.edits={}
        self.area.setWidget(box)
        for k,v in values.items():
            caption=label(k,wrap=True)
            edit=QPlainTextEdit()
            edit.setPlainText(v)
            edit.setFixedHeight(64)
            edit.setTabChangesFocus(True)
            edit.setAccessibleName(k)
            edit.textChanged.connect(lambda key=k:self.manual(key))
            self.grid.addRow(caption,edit)
            self.edits[k]=(caption,edit)
        for widget in self.templates,self.new,self.add:
            widget.setVisible(self.raw is None)
        self.pdf_save.setVisible(self.raw is not None)
        self.dirty=False
        self.status.setText("Pola tekstowe PDF. Sprawdź wygląd i polskie litery w kopii." if self.raw is not None
                            else "Pola można uzupełnić ręcznie. Szkic zawiera wpisane dane w postaci jawnej.")

    def manual(self,k):
        self.edits[k][0].setText(k+"  ·  wpis ręczny")
        self.changed()

    def values(self):
        return forms.validate({k:v.toPlainText() for k,(_,v) in self.edits.items()})

    def template(self):
        if self.ok():
            title=self.templates.currentText()
            if title=="Własny formularz":
                name,accepted=QInputDialog.getText(self,"Własny formularz","Nazwa pierwszego pola")
                if not accepted:return
                values=forms.validate({name.strip():""})
                self.load(values)
                self.changed()
            else:
                self.load(dict.fromkeys(forms.TEMPLATES[title],""))
            self.text.clear()
            self.title.setText(title)

    def append(self):
        name,ok=QInputDialog.getText(self,"Nowe pole","Nazwa pola")
        if ok:
            name=name.strip()
            fields=self.values()
            if name in fields:
                raise ValueError('To pole już istnieje.')
            fields[name]=''
            self.load(forms.validate(fields))
            self.dirty=True
            self.edits[name][1].setFocus()

    def source(self):
        path,_=QFileDialog.getOpenFileName(self,"Dokument z danymi","","Dokumenty (*.txt *.docx *.pdf)")
        if path:
            self.text.setPlainText(forms.extract(path))
            self.status.setText("Źródło danych — "+Path(path).name)

    def propose(self):
        text=self.text.toPlainText()
        if not text.strip() or len(text)>100000:
            raise ValueError("Wprowadź dane zawierające maksymalnie 100 000 znaków.")
        count=blank=0
        for k,(v,note) in forms.proposals(self.values(),text).items():
            caption,edit=self.edits[k]
            if note.startswith("Sprawdź"):
                edit.setPlainText(v)
                count+=1
            if not v.strip():
                blank+=1
            caption.setText(k+"  ·  "+note)
        self.status.setText(f"Propozycje do sprawdzenia — {count}. Puste pola — {blank}. Własne wpisy pozostały na miejscu.")

    def open_pdf(self):
        path,_=QFileDialog.getOpenFileName(self,"Wybierz formularz","","Formularz PDF (*.pdf)")
        if path and self.ok():
            raw=forms.read(path)
            fields=forms.fields(raw)
            self.raw=raw
            self.title.setText(Path(path).stem)
            self.load(fields)
            self.text.clear()

    def open_draft(self):
        path,_=QFileDialog.getOpenFileName(self,"Wczytaj szkic","","Szkic formularza (*.json)")
        if path:
            title,values=forms.reopen(forms.read(path,3*1024**2))
            if self.raw is not None and set(values)!=set(self.edits):
                raise ValueError("Otwórz właściwy formularz PDF. Nazwy pól są inne.")
            if not self.ok():return
            self.title.setText(title)
            self.load(values)
            self.text.clear()
            self.dirty=self.raw is not None

    def write(self,kind,data):
        if save(self,"Formularz",kind,data):
            self.status.setText("Zapisano osobny plik. Sprawdź treść przed przekazaniem.")
            if kind!=".html":self.dirty=False

    def save_draft(self):
        self.write(".json",forms.draft(self.title.text(),self.values()))

    def html_export(self):
        self.write(".html",forms.html(self.title.text(),self.values()))

    def pdf_export(self):
        self.write(".pdf",forms.fill(self.raw,self.values()))


def open_form(parent,paths=(),data=None):
    raw=data
    pdfs=[Path(p) for p in paths if Path(p).suffix.lower()=='.pdf']
    if raw is None and len(pdfs)>1:
        raise ValueError("Wybierz jeden PDF z polami. Pozostałe dokumenty wczytasz jako źródło danych.")
    if raw is None and pdfs:
        raw=forms.read(pdfs[0])
    editor=Editor(parent,raw,pdfs[0].stem if pdfs else ("Formularz PDF" if raw else "Wniosek"))
    sources=[Path(p) for p in paths if Path(p).suffix.lower() in ('.txt','.docx')]
    if len(sources)==1:
        guarded(editor,lambda:editor.text.setPlainText(forms.extract(sources[0])))()
    try:
        return editor.exec()
    finally:
        editor.deleteLater()
