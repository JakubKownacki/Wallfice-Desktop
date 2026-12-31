"""Read-only previews. Only an explicit import can see pre-project drafts."""
import json
from PySide6.QtGui import QIcon
from PySide6.QtCore import QRect,Qt,QSize,QTimer
from PySide6.QtWidgets import QDialog,QVBoxLayout,QListWidget,QScrollArea,QStackedWidget,QPlainTextEdit
from ..office import web_projects as wp,hub
from .dom_widgets import row,label,btn
from .site_panels import Canvas

def choose(st,legacy=False):
    store=st.s.store
    project=0 if legacy else st.workspace_id
    rows=wp.versions(store,project)
    draft=hub.get(store,0,'site_scratch') if legacy else ''
    if draft:rows.insert(0,(None,'Poprzedni szkic','bez przypisanego projektu'))
    if not rows:raise ValueError('Brak starszych zapisów.' if legacy else 'Zapisz wersję pod nazwą lub zmień projekt, aby zobaczyć jego historię.')
    box=QDialog(st);box.setWindowTitle('Import szkicu' if legacy else 'Historia stron')
    box.resize(min(910,st.screen().availableGeometry().width()-40),min(620,st.screen().availableGeometry().height()-65))
    layout=QVBoxLayout(box)
    layout.addWidget(label('Wybierz zapis do skopiowania. Bieżący szkic zostanie w historii.','mini',True))
    ls=QListWidget();ls.setMaximumWidth(289)
    stack=QStackedWidget()
    scroll=QScrollArea();scroll.setWidgetResizable(True)
    canvas=Canvas();scroll.setWidget(canvas);stack.addWidget(scroll)
    code=QPlainTextEdit();code.setReadOnly(True);stack.addWidget(code)
    layout.addLayout(row(ls,(stack,1)),1)
    ok=btn('Importuj kopię' if legacy else 'Przywróć wersję',box.accept,'History','go')
    layout.addLayout(row(None,btn('Anuluj',box.reject),ok))
    current=[]
    def select(i):
        current.clear();ok.setEnabled(False)
        if i<0:return
        key,name,_=rows[i]
        try:
            d=wp.read_version(store,project,key) if key else json.loads(draft)
            if d['manual']:
                stack.setCurrentIndex(1);code.setPlainText(d['files']['index.html'][:5000])
            else:
                stack.setCurrentIndex(0);canvas.load(d['copy'],d['palette'],d['mail'])
                scroll.verticalScrollBar().setValue(0)
                def thumbnail():
                    if ls.currentRow()==i and ls.item(i):
                        pm=canvas.grab(QRect(0,0,canvas.width(),min(canvas.height(),int(canvas.width()*.6))))
                        ls.setIconSize(QSize(64,40))
                        ls.item(i).setIcon(QIcon(pm.scaled(64,40,Qt.KeepAspectRatio,Qt.SmoothTransformation)))
                QTimer.singleShot(60,canvas,thumbnail)
            current.append((name,d));ok.setEnabled(True)
        except (ValueError,TypeError,KeyError,IndexError):
            stack.setCurrentIndex(1);code.setPlainText('Nie można odczytać tego zapisu. Wybierz inny.')
    ls.addItems([n+'\n'+t for k,n,t in rows]);ls.currentRowChanged.connect(select);ls.setCurrentRow(0)
    selected=box.exec()
    box.deleteLater()
    if selected and current:return current[0]
