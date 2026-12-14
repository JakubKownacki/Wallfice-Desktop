"""Author tools. All plot records stay outside publication content."""
import base64,io,re,difflib
from PySide6.QtCore import Qt,QBuffer,QIODevice,QByteArray,QRect
from PySide6.QtGui import QImage,QPainter,QColor,QFont,QPixmap
from PySide6.QtWidgets import QDialog,QVBoxLayout,QHBoxLayout,QTabWidget,QTableWidget,QTableWidgetItem,QFileDialog,QLabel,QMenu,QPlainTextEdit,QListWidget,QListWidgetItem,QInputDialog,QHeaderView
from .dom_widgets import row,label,btn,edit,guarded,notice,confirm,save
from wallfice.office import books
from PIL import Image,ImageOps
def menu(w):
    b=btn('Warsztat',lambda:None,'PenLine');m=QMenu(b);b.setMenu(m)
    for title,fn in [('Postacie, chronologia i tropy',records),('Montaż scen',scenes),('Porównaj z poprzednią wersją',revision),('Okładka i dedykacja',cover),('Anonimowa próba czytelnicza',blind)]:
        def run(f=fn):
            if w.busy:raise ValueError('Zaczekaj na zapis rozdziału.')
            w.flush();f(w)
        m.addAction(title,guarded(w,run))
    return b
COLUMNS={'Wiedza':['Postać','Informacja','Poznaje w rozdz.','Używa w rozdz.','Cytat źródłowy','Cytat użycia'],'Chronologia':['Postać','Dzień i godzina','Miejsce','Rozdział','Retrospekcja (tak/nie)'],'Tropy':['Trop','Zasiany w','Rozwiązany w','Wniosek','Wyjaśnienie']}
def audit(data):
    issues=[];times={}
    for who,fact,known,used,a,b in data.get('Wiedza',[]):
        if not (known.isdecimal() and used.isdecimal()):issues.append(who+'  ·  uzupełnij numery rozdziałów')
        elif int(used)<int(known):issues.append(f'{who} używa informacji za wcześnie  ·  {fact}\n{a}\n{b}')
    for who,time,place,n,back in data.get('Chronologia',[]):
        if back.strip().casefold()=='tak':continue
        key=(who.casefold(),time.casefold())
        if key in times and times[key]!=place:issues.append(f'{who}  ·  {time}  ·  {times[key]} czy {place}?')
        times[key]=place
    for clue,start,end,inference,why in data.get('Tropy',[]):
        if not(start.isdecimal() and end.isdecimal() and int(start)<int(end) and inference and why):issues.append('Niedomknięty trop  ·  '+clue)
    return issues
def records(w):
    d=QDialog(w);d.resize(950,540);d.setWindowTitle('Prywatna kartoteka książki')
    v=QVBoxLayout(d);v.addWidget(label('Wypełnij tabelę. Sprawdzenie porównuje wpisane numery rozdziałów, miejsca i czas.','mini',True))
    tabs=QTabWidget();v.addWidget(tabs)
    for k,fields in COLUMNS.items():
        data=w.b.get('cards',{}).get(k,[]);table=QTableWidget(len(data)+1,len(fields));table.setHorizontalHeaderLabels(fields)
        table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch);tabs.addTab(table,k)
        for i,rec in enumerate(data):
            for j,text in enumerate(rec):table.setItem(i,j,QTableWidgetItem(text))
    def data():
        result={}
        for i,k in enumerate(COLUMNS):
            t=tabs.widget(i);result[k]=[]
            for r in range(t.rowCount()):
                record=[t.item(r,c).text().strip() if t.item(r,c) else '' for c in range(t.columnCount())]
                if any(record):result[k].append(record)
        return result
    cur=tabs.currentWidget
    def apply():
        w.b['cards']=data();w.flush();d.accept()
    v.addLayout(row(btn('Dodaj wiersz',lambda:cur().insertRow(cur().rowCount())),btn('Usuń wiersz',lambda:cur().removeRow(cur().currentRow())),None,btn('Sprawdź',lambda:notice(d,'\n\n'.join(audit(data())) or 'Brak sprzeczności w podanych wpisach.')),btn('Zapisz',apply,'Save','go')))
    d.exec();d.deleteLater()
def apply_text(w,value):
    ch=w.b['chapters'][w.i]
    if ch['lock']:raise ValueError('Rozdział jest zablokowany.')
    books.history(ch);w.body.setPlainText(value);w.manual()
def scenes(w):
    ch=w.b['chapters'][w.i]
    if ch['lock']:raise ValueError('Rozdział jest zablokowany.')
    parts=re.split(r'\n\s*\*\s*\*\s*\*\s*\n',ch['body']);d=QDialog(w);d.setWindowTitle('Sceny rozdziału');d.resize(780,500);v=QVBoxLayout(d)
    v.addWidget(label('Sceny dzieli w tekście osobny wiersz z trzema gwiazdkami. Cel i emocje pozostają prywatne.','mini',True))
    tabs=QTabWidget();tabs.setMovable(True);v.addWidget(tabs)
    def add(text='',memo=''):
        from PySide6.QtWidgets import QWidget
        card=QWidget();box=QVBoxLayout(card);card.line=edit('Miejsce, cel, emocja');card.line.setText(memo);card.text=QPlainTextEdit();card.text.setPlainText(text)
        box.addWidget(card.line);box.addWidget(card.text);tabs.addTab(card,'Scena '+str(tabs.count()+1));tabs.setCurrentWidget(card)
    for i,part in enumerate(parts):
        notes=ch.get('scene_notes',[]);add(part,notes[i] if i<len(notes) else '')
    tabs.setCurrentIndex(0)
    def apply():
        cards=[tabs.widget(i) for i in range(tabs.count())]
        ch['scene_notes']=[c.line.text() for c in cards]
        apply_text(w,'\n\n* * *\n\n'.join(c.text.toPlainText().strip() for c in cards));d.accept()
    v.addLayout(row(btn('Dodaj scenę',add),None,btn('Anuluj',d.reject),btn('Połącz i zapisz',apply,'Save','go')))
    d.exec();d.deleteLater()
def revision(w):
    ch=w.b['chapters'][w.i]
    if not ch['versions']:raise ValueError('Najpierw zapisz zmienioną wersję rozdziału.')
    old=ch['versions'][-1]['body'].split('\n');new=ch['body'].split('\n')
    d=QDialog(w);d.setWindowTitle('Wybór poprawek');d.resize(780,550);v=QVBoxLayout(d);ls=QListWidget();ls.setWordWrap(True)
    v.addWidget(label('Zaznacz zmiany, które chcesz zachować. Pozostałe wrócą do wcześniejszego brzmienia.','mini',True));v.addWidget(ls);blocks=[]
    for op,i,j,k,l in difflib.SequenceMatcher(None,old,new,autojunk=False).get_opcodes():
        item=None
        if op!='equal':
            item=QListWidgetItem('Było   ·   '+'\n'.join(old[i:j])+'\nTeraz   ·   '+'\n'.join(new[k:l]));item.setCheckState(Qt.Checked);ls.addItem(item)
        blocks.append((item,old[i:j],new[k:l]))
    def apply():
        apply_text(w,'\n'.join(p for item,was,now in blocks for p in (now if item is None or item.checkState()==Qt.Checked else was)));d.accept()
    v.addLayout(row(btn('Anuluj',d.reject),None,btn('Zastosuj',apply,'Check','go')));d.exec();d.deleteLater()
def make_cover(path,title,author,anchor):
    with Image.open(path) as src:
        if src.width*src.height>35000000:raise ValueError('Wybierz mniejsze zdjęcie.')
        pic=ImageOps.fit(ImageOps.exif_transpose(src).convert('RGB'),(1000,1500),centering=anchor)
    im=QImage(pic.tobytes(),1000,1500,3000,QImage.Format_RGB888).copy();p=QPainter(im)
    try:
        p.fillRect(0,840,1000,660,QColor(11,28,44,220));p.setPen(QColor('white'))
        for txt,y,height,size in [(title,895,355,90),(author,1300,145,48)]:
            f=QFont('Georgia');flags=Qt.AlignLeft|Qt.AlignVCenter|Qt.TextWordWrap|Qt.TextWrapAnywhere
            rect=QRect(68,y,864,height)
            while size>=18:
                f.setPixelSize(size);p.setFont(f)
                if p.boundingRect(rect,flags,txt).height()<=height:break
                size-=2
            p.drawText(rect,flags,txt)
    finally:p.end()
    buf=QBuffer();buf.open(QIODevice.WriteOnly);im.save(buf,'JPG',88);return bytes(buf.data())
def cover(w):
    d=QDialog(w);d.setWindowTitle('Wydanie książki');v=QVBoxLayout(d)
    preview=QLabel();preview.setAlignment(Qt.AlignCenter);v.addWidget(preview)
    raw=base64.b64decode(w.b.get('cover',''))
    def show():
        p=QPixmap();p.loadFromData(raw)
        if raw:preview.setPixmap(p.scaledToHeight(360,Qt.SmoothTransformation))
        else:preview.setText('Wybierz zdjęcie do okładki EPUB i DOCX.')
    def choose():
        nonlocal raw
        path=QFileDialog.getOpenFileName(d,'Zdjęcie','','Obrazy (*.jpg *.png *.jpeg *.webp)')[0]
        if not path:return
        names=['Środek','Lewa góra','Prawa góra','Lewy dół','Prawy dół']
        k,ok=QInputDialog.getItem(d,'Kadrowanie','Zachowaj',names,0,False)
        if ok:raw=make_cover(path,w.b['title'],w.b['author'],[(.5,.5),(0,0),(1,0),(0,1),(1,1)][names.index(k)]);show()
    def clear():
        nonlocal raw
        raw=b'';show()
    show();field=edit('Dedykacja do EPUB, PDF i DOCX');field.setText(w.b.get('dedication',''));v.addWidget(field)
    def apply():
        w.b.update(cover=base64.b64encode(raw).decode(),dedication=field.text());w.flush();d.accept()
    v.addLayout(row(btn('Zdjęcie',choose),btn('Usuń okładkę',clear),btn('Zapisz',apply,'Save','go')));d.exec();d.deleteLater()
def blind(w):
    import copy
    b=copy.deepcopy(w.b);b.update(author='',cover='',dedication='')
    raw=books.export(b,'TXT').decode('utf-8-sig')
    raw+='\n\nOceń w skali 1–5. Przy ocenach 1 i 2 podaj konkretną scenę.\n'+'\n'.join(k+'   ____   Scena i uwagi   ____________________' for k in ['Początek','Motywacje','Dialog','Tempo','Finał'])
    save(w,'Próba czytelnicza','.txt',raw.encode('utf-8-sig'))

