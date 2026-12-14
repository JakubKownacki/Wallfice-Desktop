"""Preview a local expression using an isolated cell overlay."""
from copy import copy
import re
from PySide6.QtWidgets import QVBoxLayout,QListWidget,QDialog,QLineEdit,QPlainTextEdit,QListWidgetItem
from PySide6.QtCore import QTimer,Qt
from openpyxl.formula.tokenizer import Tokenizer
from wallfice.sheets.book import entry
from wallfice.sheets.formula import Calculator,CalcError,Unsupported
from wallfice.office.intent import clean
from .dom_widgets import row,label,btn,edit,STYLE,notice
RECIPES=[
 ('Mnożenie','E4*B2','Mnoży liczbę sztuk w E4 przez cenę z B2.'),
 ('Stała cena','E4*$B$2','Znak $ blokuje kolumnę i wiersz przy kopiowaniu.'),
 ('Dodawanie','SUMA(B2:B20)','Dodaje wszystkie liczby w zakresie.'),
 ('Średnia','ŚREDNIA(B2:B20)','Pomija puste komórki, uwzględnia zera.'),
 ('Różnica','B2-C2','Odejmuje wydatek od budżetu.'),
 ('Rabat','B2*(1-C2)','Cena z B2 po rabacie procentowym w C2.'),
 ('Zmiana procentowa','JEŻELI.BŁĄD((C2-B2)/B2;0)','Zmień format wyniku na procentowy. Gdy wartość bazowa to zero, zwróci 0.'),
 ('Jeśli spełnia warunek','JEŻELI(B2>0;"Tak";"Nie")','Porównuje wartość i wybiera jedną z dwóch odpowiedzi.'),
 ('Zaokrąglenie','ZAOKR(B2*C2;2)','Zaokrągla do dwóch miejsc po przecinku.'),
 ('Największa liczba','MAX(B2:B20)','Znajduje największą wartość.'),
 ('Najmniejsza liczba','MIN(B2:B20)','Znajduje najmniejszą wartość.'),
 ('Mediana','MEDIANA(B2:B20)','Środkowa wartość po uporządkowaniu.'),
 ('Licz, gdy…','LICZ.JEŻELI(B2:B20;">0")','Zlicza wartości dodatnie.'),
 ('Suma z warunkiem','SUMA.JEŻELI(B2:B20;"Zakupy";C2:C20)','Sumuje kwoty z kolumny C dla kategorii Zakupy.'),
 ('Widoczne wiersze','SUMY.CZĘŚCIOWE(109;B2:B20)','Suma z pominięciem ukrytych wierszy.'),
 ('Długość tekstu','DŁ(B2)','Liczba znaków w tekście.'),
 ('Połączenie tekstów','B2&" "&C2','Łączy imię i nazwisko spacją.'),
 ('Bieżąca data','DZIŚ()','Zastosuj format daty, jeśli widzisz numer seryjny.'),
 ('Dni do terminu','B2-DZIŚ()','B2 powinno zawierać datę. Wynik ujemny wskazuje termin w przeszłości.'),
 ('Wyszukaj w kolumnie','WYSZUKAJ.PIONOWO(E2;A2:C30;3;FAŁSZ)','Szuka dokładnej wartości z E2 w pierwszej kolumnie i zwraca odpowiadającą pozycję z trzeciej.')]
GUIDE={'#DIV/0!':'Sprawdź, czy dzielnik jest pusty lub równy zero.','#CYCLE!':'Wzór wraca do własnej komórki. Zmień zakres lub adres wyniku.','#VALUE!':'Sprawdź, czy argumenty są liczbami.','#REF!':'Adres może wskazywać usunięte pole.','#N/A':'Nie znaleziono pasującej wartości.'}

def preview(book,name,addr,expr):
    expr=expr.strip()
    if not expr or expr=='=':raise ValueError('Wpisz działanie lub wybierz przykład.')
    if not expr.startswith('='):expr='='+expr
    val=entry(book,name,addr,expr,{})
    if val[0]!='formula':raise ValueError('Komórka ma format tekstowy. Zmień go na Ogólny.')
    tmp=copy(book);tmp.sheets=dict(book.sheets);tab=tmp.sheets[name]=copy(book.sheets[name])
    tab.changes=dict(tab.changes);tab.changes[addr]=val;tmp.calc=Calculator(tmp)
    try:tmp.value(name,addr)
    except Unsupported as exc:raise ValueError('Sprawdź nazwę funkcji lub składnię. Tej formuły nie udało się przeliczyć.') from exc
    except CalcError as exc:raise ValueError(str(exc)+'   '+GUIDE.get(str(exc),'Sprawdź wartości oraz adresy.')) from exc
    notes=[]
    for token in Tokenizer(val[1]).items:
        if token.subtype!='RANGE':continue
        ref=token.value.replace('$','').upper()
        if re.fullmatch('[A-Z]{1,3}[1-9][0-9]*',ref):
            line=ref+'   →   '+(book.display(name,ref) or 'puste')
        else:line=token.value
        if line not in notes:notes.append(line)
    return expr,tmp.display(name,addr),notes

def wizard(editor):
    from .sheet_editor import entry_text
    editor.commit_bar()
    view,name,addr=editor.current()
    if not view:return
    dlg=QDialog(editor);dlg.setWindowTitle('Wallfice   /   Pomocnik formuł');dlg.resize(780,490)
    dlg.setStyleSheet(STYLE);box=QVBoxLayout(dlg)
    box.addWidget(label(f'Formuła dla {name}   ·   {addr}','title'))
    query=edit('Znajdź działanie, np. rabat, średnia, suma')
    box.addWidget(query)
    choices=QListWidget();choices.setMaximumWidth(260);detail=QPlainTextEdit();detail.setReadOnly(True)
    box.addLayout(row((choices,4),(detail,6)),1)
    inp=edit('Np. E4*B2');box.addWidget(inp)
    val=entry_text(editor.book,name,addr)
    result=label('','accent',True);box.addWidget(result)
    info=label('Wpisz wzór z = lub bez. Poza pomocnikiem zacznij formułę od =.','mini',True);box.addWidget(info)
    def refresh():
        choices.clear()
        for title,expr,why in RECIPES:
            if clean(query.text()) in clean(title+' '+expr+' '+why):
                item=QListWidgetItem(title);item.setData(Qt.UserRole,(expr,why));choices.addItem(item)
    def calculate():
        try:
            raw,res,refs=preview(editor.book,name,addr,inp.text())
            result.setText('Wynik   ·   '+res)
            current=choices.currentItem()
            hint=current.data(Qt.UserRole)[1] if current and current.data(Qt.UserRole)[0]==raw[1:] else ''
            detail.setPlainText(hint+'\n\n'+'\n'.join(refs[:30]))
            return raw
        except Exception as exc:
            result.setText(str(exc)[:280]);item=choices.currentItem()
            detail.setPlainText(item.data(Qt.UserRole)[1] if item else '');return ''
    def show(item):
        if item:inp.setText('='+item.data(Qt.UserRole)[0]);calculate();inp.setFocus()
    def apply():
        raw=calculate()
        if raw:
            editor.enter(name,addr,raw);dlg.accept()
    timer=QTimer(dlg);timer.setSingleShot(True);timer.timeout.connect(calculate)
    box.addLayout(row(btn('Anuluj',dlg.reject),None,btn('Wstaw do '+addr,apply,'Check','go')))
    choices.currentItemChanged.connect(lambda current,previous:show(current));query.textChanged.connect(refresh)
    refresh();inp.setText(val if val.startswith('=') or re.search(r'[A-Za-z]\d+\s*[-+*/]',val) else '=E4*B2')
    inp.textChanged.connect(lambda *_:timer.start(230));inp.returnPressed.connect(calculate);calculate()
    dlg.exec();dlg.deleteLater()

