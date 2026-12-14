"""Helpers working on the current draft. All imports have an editable preview."""
from pathlib import Path
from io import BytesIO
from decimal import Decimal
import re
from PySide6.QtWidgets import QDialog,QVBoxLayout,QHBoxLayout,QListWidget,QPlainTextEdit,QInputDialog,QFileDialog,QProgressDialog,QMessageBox
from PySide6.QtCore import Qt
from .dom_widgets import row,label,btn,save,notice,guarded,confirm
from ..office import handy

def pdf_summary(data,stop=lambda i,n:False):
    from ..editors import pdf
    from pypdf import PdfReader
    reader=PdfReader(BytesIO(data),strict=False)
    if reader.is_encrypted:return ['Szyfrowanie · użyj odblokowanej kopii.']
    fields=reader.get_fields() or {}
    result=[]
    if any(v.get('/FT')=='/Sig' and v.get('/V') for v in fields.values()):result.append('Aktywny podpis · nie zmieniaj oryginału.')
    if fields:result.append(f'Formularz  ·  pól {len(fields)}')
    text=scan=blank=0
    for i,p in enumerate(reader.pages):
        if stop(i,len(reader.pages)):raise InterruptedError('Zatrzymano analizę.')
        res=p.get('/Resources',{})
        if hasattr(res,'get_object'):res=res.get_object()
        obj=res.get('/XObject',{}) if res else {}
        if hasattr(obj,'get_object'):obj=obj.get_object()
        image=any(v.get_object().get('/Subtype')=='/Image' for v in obj.values())
        val=p.extract_text() or ''
        if val.strip():
            text+=1
            if image and len(val.strip())<70:result.append(f'Strona {i+1}  ·  obraz z krótką warstwą tekstową. Sprawdź odczyt.')
        elif image:scan+=1;result.append(f'Strona {i+1}  ·  obraz bez tekstu. Wypróbuj OCR.')
        else:blank+=1;result.append(f'Strona {i+1}  ·  bez odczytanego tekstu. Sprawdź zawartość.')
    return [f'Strony z tekstem {text}   ·   prawdopodobne skany {scan}   ·   pozostałe {blank}']+result

def inspect_pdf(e):
    box=QProgressDialog('Sprawdzam typ stron…','Zatrzymaj',0,100,e);box.setWindowModality(Qt.WindowModal)
    def stop(i,n):
        box.setValue(100*i//max(1,n));return box.wasCanceled()
    try:report=pdf_summary(e.draft.data,stop)
    finally:box.close()
    d=QDialog(e);d.setWindowTitle('PDF   /   Co zawiera dokument?');d.resize(750,430)
    v=QVBoxLayout(d);v.addWidget(label(report[0],'title',True))
    ls=QListWidget();ls.addItems(report[1:]);v.addWidget(ls)
    def choose(item):
        m=re.match('Strona ([0-9]+)',item.text())
        if m:d.accept();e.list.setCurrentRow(int(m[1])-1)
    ls.itemDoubleClicked.connect(choose)
    v.addWidget(label('Kliknij dwukrotnie wiersz ze stroną, aby ją otworzyć.','mini'))
    v.addWidget(btn('Zamknij',d.accept));d.exec()

def scan_table(e):
    from ..editors import pdf
    from contextlib import closing
    import pypdfium2 as pdfium
    with pdfium.PdfDocument(e.draft.data) as doc,closing(doc[e.current_index]) as page,closing(page.get_textpage()) as t:
        text=t.get_text_bounded()
    if not text.strip():text='\n'.join(x for x,box in pdf.scan_lines(e.draft.data,e.current_index))
    d=QDialog(e);d.setWindowTitle(f'Strona {e.current_index+1}  ·  tabela do arkusza');d.resize(870,580)
    v=QVBoxLayout(d);v.addWidget(label('Sprawdź odczyt i popraw kolumny. Użyj tabulatora lub średnika. Przed zapisem sprawdź kwoty i zera wiodące.','',True))
    from PySide6.QtWidgets import QTableWidget,QTableWidgetItem,QAbstractItemView
    source=QPlainTextEdit();source.setPlainText(text);v.addWidget(source)
    grid=QTableWidget();grid.setEditTriggers(QAbstractItemView.NoEditTriggers);v.addWidget(grid)
    def preview():
        rows=handy.grid(source.toPlainText());grid.clear()
        grid.setColumnCount(max(map(len,rows)));grid.setRowCount(min(100,len(rows)))
        for i,record in enumerate(rows[:100]):
            for j,item in enumerate(record):grid.setItem(i,j,QTableWidgetItem(item))
        grid.resizeColumnsToContents()
    def commit():
        preview()
        if save(d,'Strona-'+str(e.current_index+1),'.xlsx',handy.spreadsheet(source.toPlainText())):d.accept()
    source.textChanged.connect(grid.clearContents)
    v.addLayout(row(btn('Podgląd 100 wierszy',preview),None,btn('Zapisz XLSX',commit,'Save','go')));preview();d.exec()

def chart_source(raw,name,ref):
    from ..sheets.book import Book
    from openpyxl.utils import get_column_letter,range_boundaries
    book=Book(raw);a,b,c,d=range_boundaries(ref.strip().upper())
    if not all((a,b,c,d)) or not 1<=c-a<=8 or not 1<=d-b<=200:raise ValueError('Zaznacz nagłówek, 1–8 serii i 1–200 wierszy.')
    rows=[]
    for i in range(b,d+1):
        values=[]
        for j in range(a,c+1):
            addr=get_column_letter(j)+str(i);value=book.value(name,addr)
            if j>a and i>b:
                if isinstance(value,bool) or not isinstance(value,(Decimal,float,int)):raise ValueError('Wymagana liczba w '+addr)
                values.append(str(value))
            else:
                s=book.display(name,addr)
                if not s.strip() or any(ch in s for ch in '|\t\n\r'):raise ValueError('Sprawdź nazwę w '+addr)
                values.append(s)
        rows.append(' | '.join(values))
    return '\n'.join(rows)

def import_chart(e):
    from ..sheets.book import Book
    from ..editors.files import read_file
    from .slide_studio import chart
    x=QFileDialog.getOpenFileName(e,'Wstaw lub odśwież wykres z pliku','','Skoroszyt (*.xlsx)')[0]
    if not x:return
    raw=read_file(Path(x));book=Book(raw)
    name,ok=QInputDialog.getItem(e,'Źródło danych','Arkusz',[n for n,s in book.sheets.items() if s.visible],0,False)
    if not ok:return
    ref,ok=QInputDialog.getText(e,'Dane wykresu','Zakres z nagłówkami i kategoriami, np. A1:C5')
    if ok:chart(e,imported=chart_source(raw,name,ref))

def word_review(e):
    from ..editors import word
    from ..editors.word_features import heading_level
    e.commit()
    entries=[];prev=0;last=0
    for i,p in enumerate(e.paras):
        body=word.text(p).strip();level=heading_level(p)
        if not body:continue
        if level<=9:
            if level>last+1:entries.append((i,'Pominięty poziom nagłówka'))
            last=level
        if re.search(r'(?i)\b(\w{3,})\s+\1\b',body):entries.append((i,'Powtórzone słowo'))
        if re.search(r' {2,}| +[,.:!?]',body):entries.append((i,'Zbędny odstęp'))
        if re.search(r'(?i)\b[aiouwz] (?=\w)',body):entries.append((i,'Krótki wyraz · sprawdź twardą spację'))
        if re.search(r'\{\{[^}]+\}\}|\[(?:adres|imię|data|temat|nazwisko)[^]]*\]',body,re.I):entries.append((i,'Pole do uzupełnienia'))
    if not entries:return notice(e,'W sprawdzonych akapitach nie znaleziono typowych usterek składu.')
    d=QDialog(e);d.resize(810,490);d.setWindowTitle('Kontrola pisma')
    v=QVBoxLayout(d);v.addWidget(label('Wybierz uwagę, aby przejść do akapitu. Wskazówki wymagają oceny autora.','',True))
    lst=QListWidget();v.addWidget(lst)
    for i,tag in entries:lst.addItem(f'{i+1}  ·  {tag}   —   '+word.text(e.paras[i])[:66])
    lst.setCurrentRow(0)
    def go():
        if lst.currentRow()>=0:d.accept();e.goto_paragraph(entries[lst.currentRow()][0])
    lst.itemActivated.connect(lambda *_:go());v.addWidget(btn('Przejdź do akapitu',go));d.exec()

