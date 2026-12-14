"""Navigate across chapters without changing manuscript text."""
from PySide6.QtCore import QTimer
from PySide6.QtGui import QTextCursor
from PySide6.QtWidgets import QDialog,QVBoxLayout,QListWidget
from .dom_widgets import row,label,edit,btn,guarded
from ..office import book_tools

def browse(w):
    if w.busy:return
    w.flush()
    d=QDialog(w);d.setWindowTitle('Mapa książki');d.resize(770,540)
    v=QVBoxLayout(d)
    words,minutes=book_tools.reading(w.b)
    v.addWidget(label(f'{len(w.b["chapters"])} rozdz.    /    {words} słów    /    ok. {minutes} min przy 200 słowach na minutę','title',True))
    q=edit('Znajdź w treści wszystkich rozdziałów…');q.setClearButtonEnabled(True);v.addWidget(q)
    ls=QListWidget();ls.setWordWrap(True);v.addWidget(ls,1)
    info=label('','mini',True);v.addWidget(info)
    rows=[]
    def fill():
        rows.clear();ls.clear()
        for i,k,n,what,text in book_tools.overview(w.b,q.text()):
            if len(rows)>=500:break
            rows.append((i,k,n))
            ls.addItem(f'{i+1:02}   {w.b["chapters"][i]["name"]}   /   {what}\n{text[:175]}')
        info.setText(('Do 500 pierwszych pozycji. ' if len(rows)==500 else str(len(rows))+' pozycji. ')+
           ('Wybierz wynik, żeby zaznaczyć fragment.' if q.text().strip() else 'Wskazówki redakcyjne nie zmieniają tekstu. Kliknij dwukrotnie, aby przejść do rozdziału.'))
        if rows:ls.setCurrentRow(0)
    timer=QTimer(d);timer.setSingleShot(True);timer.timeout.connect(guarded(w,fill))
    q.textChanged.connect(lambda *_:timer.start(220))
    def go():
        if timer.isActive():timer.stop();fill()
        if ls.currentRow()<0:return
        i,k,n=rows[ls.currentRow()]
        w.list.setCurrentRow(i)
        if w.i!=i:return
        d.accept()
        text=w.body.toPlainText()
        qt_pos=lambda x:len(text[:x].encode('utf-16-le'))//2
        cursor=w.body.textCursor();cursor.setPosition(qt_pos(k));cursor.setPosition(qt_pos(k+n),QTextCursor.KeepAnchor)
        w.body.setTextCursor(cursor);w.body.centerCursor();w.body.setFocus()
    ls.itemActivated.connect(guarded(w,go));q.returnPressed.connect(guarded(w,go))
    close=btn('Wróć',d.reject);open_btn=btn('Przejdź do tekstu',go,'BookOpen','go')
    for button in (close,open_btn):button.setAutoDefault(False)
    v.addLayout(row(None,close,open_btn));fill();q.setFocus();d.exec();d.deleteLater()
