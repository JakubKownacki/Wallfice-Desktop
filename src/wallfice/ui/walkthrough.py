"""Review extracted frames, then explicitly choose the steps to share."""
from pathlib import Path
from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (QDialog,QFileDialog,QVBoxLayout,QCheckBox,QTableWidget,
                                QHeaderView,QTableWidgetItem,QLabel)
from .dom_widgets import row,label,btn,edit,num,notice,reveal,STYLE
from .design.theme import bind
from .caption_studio import work
from ..office.walkthrough import detect,publish


def from_film(parent,paths):
    if len(paths)>1:raise ValueError('Wybierz jeden film instruktażowy.')
    name=paths[0] if paths else QFileDialog.getOpenFileName(parent,'Wybierz nagranie','','Film (*.mp4 *.mkv *.avi *.mov *.webm *.m4v)')[0]
    if not name:return
    path=Path(name)
    d=QDialog(parent)
    d.setWindowTitle('Wallfice   /   Instrukcja z filmu')
    bind(d,STYLE)
    layout=QVBoxLayout(d)
    layout.setContentsMargins(22,20,22,20)
    layout.addWidget(label('Instrukcja krok po kroku','heading'))
    layout.addWidget(label(path.name,'accent',True))
    layout.addWidget(label('Wybiorę kadry ze zmianami obrazu. Przed zapisem wybierzesz kroki i poprawisz ich opisy.','',True))
    limit=num(2,30,10)
    layout.addLayout(row('Maksymalna liczba kroków',limit,None))
    ocr=QCheckBox('Odczytaj widoczny tekst z kadrów')
    speech=QCheckBox('Dodaj wypowiedzi z nagrania z dźwiękiem')
    for w in (ocr,speech):layout.addWidget(w)
    layout.addLayout(row(None,btn('Anuluj',d.reject),btn('Znajdź kroki',d.accept,'Search','go')))
    d.resize(544,270)
    if not d.exec():d.deleteLater();return
    settings=limit.value(),ocr.isChecked(),speech.isChecked()
    d.deleteLater()
    steps=work(parent,'Wybieranie kadrów',lambda c,p:detect(path,c.is_set,p,*settings))
    if not steps:return
    w=QDialog(parent)
    w.setWindowTitle('Wallfice   /   Sprawdź instrukcję')
    bind(w,STYLE)
    v=QVBoxLayout(w)
    v.addWidget(label('Zostaw tylko potrzebne kroki','heading'))
    v.addWidget(label('Popraw odczytane słowa i wpisz polecenia. Sprawdź, czy w kadrze nie widać danych prywatnych.','',True))
    table=QTableWidget(len(steps),3)
    table.setHorizontalHeaderLabels(['Czas','Kadr','Opis czynności'])
    table.setColumnWidth(0,132)
    table.setColumnWidth(1,182)
    table.horizontalHeader().setSectionResizeMode(2,QHeaderView.Stretch)
    table.verticalHeader().setDefaultSectionSize(104)
    v.addWidget(table)
    for i,step in enumerate(steps):
        item=QTableWidgetItem(step.time)
        item.setFlags(item.flags()&~Qt.ItemIsEditable)
        item.setCheckState(Qt.Checked)
        table.setItem(i,0,item)
        pix=QPixmap();pix.loadFromData(step.picture)
        picture=QLabel()
        picture.setAlignment(Qt.AlignCenter)
        picture.setPixmap(pix.scaled(176,100,Qt.KeepAspectRatio,Qt.SmoothTransformation))
        table.setCellWidget(i,1,picture)
        field=edit('Co należy zrobić w tym kroku?')
        field.setMaxLength(150)
        field.setText(step.text)
        table.setCellWidget(i,2,field)
    def save():
        chosen=[]
        for i,s in enumerate(steps):
            if table.item(i,0).checkState()==Qt.Checked:
                field=table.cellWidget(i,2)
                s.text=field.text().strip()
                if not s.text:
                    field.setFocus()
                    return notice(w,'Dodaj opis kroku lub odznacz go na liście.')
                chosen.append(s)
        if not chosen:raise ValueError('Wybierz co najmniej jeden krok.')
        target=QFileDialog.getExistingDirectory(w,'Gdzie zapisać osobny folder z instrukcją?')
        if not target:return
        out=publish(chosen,target)
        w.accept()
        reveal(out)
    v.addLayout(row(btn('Anuluj',w.reject),None,btn('Zapisz PDF, slajdy i kadry',save,'Save','go')))
    w.resize(942,602)
    w.exec()
    w.deleteLater()
