"""Non-destructive formula hints and workbook dependency explorer."""
import csv,io,re
from PySide6.QtCore import Qt,QObject,QEvent
from PySide6.QtWidgets import QMenu,QPushButton,QDialog,QLabel,QVBoxLayout,QListWidget,QTableWidget,QTableWidgetItem,QComboBox,QFileDialog,QApplication,QToolTip
from openpyxl.formula.tokenizer import Tokenizer
from openpyxl.utils import get_column_letter,range_boundaries,coordinate_to_tuple
from wallfice.sheets import locale_pl
from wallfice.sheets.book import user_value
from .dom_widgets import row,label,btn,confirm
from .formula_lab import RECIPES
POSSIBLE=re.compile(r'^\s*\$?[a-zA-Z]{1,3}\$?[1-9]\d{0,6}\s*[-+*/^]\s*\$?[a-zA-Z]{1,3}\$?[1-9]\d{0,6}\s*$')
HELP={'JEŻELI':'JEŻELI(warunek; jeśli_prawda; jeśli_fałsz)   np. =JEŻELI(B2>0;"Tak";"Nie")','SUMA':'SUMA(liczba1; liczba2; …)   np. =SUMA(B2:B20)','ŚREDNIA':'ŚREDNIA(zakres)   np. =ŚREDNIA(B2:B20)'}
def suggest(t):
    if not t.startswith('='):return None
    token=re.search(r'([A-ZĄĘŁŚĆŃÓŹŻ_.]+)$',t.upper())
    if token and not t.count('"')%2:
        names=sorted(n for n in locale_pl.NAMES if n.startswith(token[1]))
        if names:
            n=names[0]
            return t[:token.start()]+n+'(',n,1
    m=re.search(r'([A-ZĄĘŁŚĆŃÓŹŻ_.]+)\(([^()]*)$',t.upper())
    if m and m[1] in locale_pl.NAMES:return None,m[1],1+re.sub('"[^"]*"','',m[2]).count(';')
def refs(book,name,text):
    try:items=Tokenizer(text).items
    except Exception:return
    for t in items:
        if t.subtype!='RANGE':continue
        ref=t.value.replace('$','')
        sheet,sep,addr=ref.rpartition('!')
        dest=book.sheet_named(sheet.strip("'").replace("''","'")) if sep else name
        if not dest:continue
        try:c,r,cc,rr=range_boundaries(addr)
        except ValueError:continue
        if None not in (c,r,cc,rr):yield dest,addr,c,r,cc,rr
def links(book,name,addr):
    row,col=coordinate_to_tuple(addr);raw=book.raw(name,addr)
    if raw[0]=='formula':
        for s,token,*_ in refs(book,name,raw[1]):yield 'Źródło',s,token
    for s,tab in book.sheets.items():
        for target in sorted(set(tab.base)|set(tab.changes)):
            kind,formula=book.raw(s,target)
            if kind=='formula' and any(a==name and x<=col<=xx and y<=row<=yy for a,_,x,y,xx,yy in refs(book,s,formula)):yield 'Korzysta z wyniku',s,target
def trace(e):
    _,name,addr=e.current();items=list(links(e.book,name,addr))
    d=QDialog(e);d.setWindowTitle('Powiązania  ·  '+name+'!'+addr);v=QVBoxLayout(d);ls=QListWidget();v.addWidget(ls);d.resize(610,360)
    for k,s,t in items:ls.addItem(k+'   ·   '+s+'!'+t+'   ·   '+e.book.display(s,t.split(':')[0]))
    ls.setCurrentRow(0);ls.itemActivated.connect(d.accept)
    if not items:v.addWidget(label('Brak bezpośrednich odwołań A1 w tym skoroszycie.'))
    v.addLayout(row(btn('Zamknij',d.reject),None,btn('Przejdź do komórki',d.accept)))
    if d.exec() and ls.currentRow()>=0:
        k,s,t=items[ls.currentRow()];e.focus_cell(s,t.split(':')[0])
    d.deleteLater()
def typed(data,mode):
    if not data:return ('blank',None)
    if mode=='Tekst':return user_value("'"+data)
    value=data.strip().replace('\u00a0',' ').replace('\u202f',' ')
    if mode=='Kwota' or (mode=='Rozpoznaj' and not re.match(r'^[-+]?0\d',value) and re.fullmatch(r'[-+]?\d{1,15}(?: \d{3})*(?:[,.]\d+)?(?: zł| PLN)?',value,re.I)):
        number=re.sub(r'\s*(?:zł|PLN)$','',value,flags=re.I).replace(' ','').replace(',','.')
        if not re.fullmatch(r'[-+]?\d{1,15}(?:\.\d+)?',number):raise ValueError('Nie rozpoznano kwoty „'+value[:30]+'”.')
        return 'number',float(number)
    return user_value("'"+data)
def import_csv(e,path=None):
    if not path:path=QFileDialog.getOpenFileName(e,'Wczytaj CSV','','CSV (*.csv *.tsv *.txt)')[0]
    if not path:return
    from pathlib import Path
    if Path(path).stat().st_size>10000000:raise ValueError('Wybierz plik do 10 MB.')
    raw=Path(path).read_bytes();_,name,addr=e.current();r,c=coordinate_to_tuple(addr)
    d=QDialog(e);d.setWindowTitle('Podgląd CSV  ·  od '+addr);d.resize(840,490);v=QVBoxLayout(d)
    enc=QComboBox();enc.addItems(['utf-8-sig','cp1250','iso-8859-2','utf-16'])
    sep=QComboBox();sep.addItems(['Średnik','Przecinek','Tabulator','Kreska |'])
    try:sep.setCurrentIndex(';,\t|'.index(csv.Sniffer().sniff(raw[:3500].decode('utf-8-sig'),delimiters=';,\t|').delimiter))
    except Exception:pass
    v.addLayout(row('Kodowanie',enc,'Separator',sep,None));table=QTableWidget();v.addWidget(table);info=label('','mini',True);v.addWidget(info)
    data=[];modes=[]
    def preview():
        data.clear();modes.clear();table.clear()
        try:
            rows=list(csv.reader(io.StringIO(raw.decode(enc.currentText())),delimiter=';,\t|'[sep.currentIndex()],strict=True))
            cols=max(map(len,rows),default=0)
            if not cols or cols>500 or cols*len(rows)>100000:raise ValueError('Limit 500 kolumn i 100 000 pól.')
            table.setColumnCount(cols);table.setRowCount(min(60,len(rows))+1)
            for j in range(cols):
                mode=QComboBox();mode.addItems(['Rozpoznaj','Tekst','Kwota']);table.setCellWidget(0,j,mode);modes.append(mode)
            for i,rec in enumerate(rows[:60]):
                for j,cell in enumerate(rec):table.setItem(i+1,j,QTableWidgetItem(cell))
            table.setEditTriggers(QTableWidget.NoEditTriggers);data.extend(rows);info.setText(f'{len(rows)} wierszy   ·   podgląd pierwszych 60. Pierwszy wiersz kwot może zawierać nagłówek. Formuły są tekstem.')
        except Exception as exc:info.setText('Sprawdź separator i kodowanie. '+str(exc)[:150])
    def insert():
        if not data:return
        changes={}
        for i,rec in enumerate(data):
            for j,cell in enumerate(rec):
                mode=modes[j].currentText()
                try:value=typed(cell,mode)
                except ValueError:
                    if i or mode!='Kwota':raise
                    value=typed(cell,'Tekst')
                changes[name,get_column_letter(c+j)+str(i+r)]=value
        if any(e.book.raw(*k)[0]!='blank' for k in changes) and not confirm(d,'Zakres nie jest pusty. Zastąpić jego zawartość?'):return
        e.edit(changes);d.accept()
    enc.currentIndexChanged.connect(preview);sep.currentIndexChanged.connect(preview);preview()
    v.addLayout(row(btn('Anuluj',d.reject),None,btn('Wstaw do arkusza',insert,'Table2','go')))
    d.exec();d.deleteLater()
class Assist(QObject):
    def __init__(self,e,line):
        super().__init__(e);self.e=e;self.bar=e.formula;self.bar.installEventFilter(self)
        self.bar.textEdited.connect(self.hint)
        self.conv=btn('Zamień na formułę',self.promote);self.conv.hide();self.conv.setAutoDefault(False);line.addWidget(self.conv)
        b=QPushButton('Dane ▾');b.setAutoDefault(False);m=QMenu(b);b.setMenu(m);line.addWidget(b)
        for t,f in [('Pokaż powiązania',trace),('Importuj CSV w tym miejscu',import_csv)]:
            m.addAction(t,lambda checked=False,fn=f:e.perform(lambda:fn(e)))
    def hint(self,t):
        self.conv.setVisible(bool(POSSIBLE.fullmatch(t)))
        prop=suggest(t[:self.bar.cursorPosition()])
        if not prop:QToolTip.hideText();return
        text,n,i=prop
        syntax=HELP.get(n,next((f for _,f,*rest in RECIPES if f.startswith(n+'(')),n+'(…)'))
        QToolTip.showText(self.bar.mapToGlobal(self.bar.rect().bottomLeft()),syntax+'   ·   argument '+str(i)+('   ·   Tab uzupełnia' if text else ''),self.bar)
    def eventFilter(self,obj,ev):
        if ev.type()==QEvent.KeyPress:
            if ev.key()==Qt.Key_Escape and QToolTip.isVisible():QToolTip.hideText();return True
            if ev.key()==Qt.Key_Tab and self.bar.cursorPosition()==len(obj.text()):
                result=suggest(obj.text())
                if result and result[0]:
                    obj.setText(result[0]);self.e.bar_edited(result[0]);self.hint(result[0]);return True
        return False
    def promote(self):
        _,s,a=self.e.current();t=self.bar.text()
        if POSSIBLE.fullmatch(t):self.e.enter(s,a,'='+t)

