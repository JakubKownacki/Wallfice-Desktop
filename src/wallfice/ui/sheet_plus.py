"""Range operations shared by spreadsheet ribbon, context menu and keyboard."""
import csv,re
from io import StringIO
from decimal import Decimal
from openpyxl.formula.translate import Translator,TranslatorError
from openpyxl.utils import get_column_letter
from PySide6.QtCore import Qt,QItemSelection,QItemSelectionModel
from PySide6.QtGui import QKeySequence,QShortcut
from PySide6.QtWidgets import (QDialog,QFormLayout,QComboBox,QCheckBox,QDialogButtonBox,QLineEdit,QLabel,
    QApplication,QMenu,QTableWidget,QTableWidgetItem,QAbstractItemView)
from wallfice.sheets.book import BLANK,user_value,number,valid_addr,entry
from . import sheet_ribbon as ribbon
from .word_icons import glyph

def cell(r,c):
    if not (1<=r<=1048576 and 1<=c<=16384):raise ValueError("Zakres wykracza poza granice arkusza.")
    return get_column_letter(c)+str(r)

def relocated(raw,source,target):
    if raw[0]!='formula' or source==target:return raw
    try:return 'formula',Translator(raw[1],origin=source).translate_formula(target)
    except TranslatorError:return 'formula','=#REF!'

def combine(left,right,operation):
    if left[0]=='blank':left=('number',0)
    if left[0]!='number' or right[0]!='number':
        raise ValueError("Operacja wymaga liczb. Zaznacz Pomijaj puste, jeśli w zakresie są luki.")
    a,b=Decimal(str(left[1])),Decimal(str(right[1]))
    if operation=='div' and not b:raise ValueError("Dzielenie przez zero. Nie zmieniono komórek.")
    return 'number',number({'add':lambda:a+b,'sub':lambda:a-b,'mul':lambda:a*b,'div':lambda:a/b}[operation]())

def paste(e,mode='all',transpose=False,skip=False,operation=None):
    e.commit_bar()
    app=QApplication.instance()
    text=app.clipboard().text()
    source=getattr(app,'wallfice_range',None)
    cached=getattr(app,'wallfice_values',None)
    internal=source is not None and source[0]==text
    if mode=='formats' and (not internal or source[4]!=e.book.style_token):
        raise ValueError("Skopiuj formaty z bieżącego skoroszytu.")
    if internal:
        _,sr,sc,rows,token=source
    else:
        if len(text)>16_000_000:raise ValueError('Podziel zawartość schowka na mniejsze części.')
        rows=[]
        try:
            for row in csv.reader(StringIO(text,newline=''),delimiter='\t',strict=True):
                rows.append(row or [''])
                if len(rows)>50000:raise ValueError('Za dużo wierszy w schowku.')
        except csv.Error as err:raise ValueError('Sprawdź cudzysłowy i separatory w schowku.') from err
    if not rows:raise ValueError("Schowek nie zawiera danych.")
    height,width=len(rows),max(map(len,rows))
    row_width=width
    if transpose:height,width=width,height
    view,name,_=e.current()
    r,c,rr,cc=ribbon.bounds(e)
    dest_h,dest_w=rr-r+1,cc-c+1
    if dest_h%height==0 and dest_w%width==0:height,width=dest_h,dest_w
    if height*width>50000:raise ValueError('Wklej maksymalnie 50 000 komórek.')
    cell(r+height-1,c+width-1)
    edits={};styles={}
    for y in range(height):
        for x in range(width):
            i,j=(x,y) if transpose else (y,x)
            i%=len(rows);j%=row_width
            if j>=len(rows[i]):continue
            addr=cell(r+y,c+x)
            if internal:
                raw,style=rows[i][j]
                if skip and raw==BLANK:continue
                if mode in ('all','formats') and token==e.book.style_token:styles[addr]=style
                if mode=='formats':continue
                if mode=='values' or operation:
                    if not cached or cached[0] is not source:raise ValueError("Skopiuj dane ponownie.")
                    value=cached[1][i][j]
                    if value is None:
                        raise ValueError(f"{cell(sr+i+1,sc+j+1)} nie ma aktualnego wyniku. Sprawdź formułę. Wklejanie anulowano.")
                else:value=relocated(raw,cell(sr+i+1,sc+j+1),addr)
            else:
                item=rows[i][j]
                source_text="'"+item if item.startswith('=') and (mode=='values' or operation) else item
                value=entry(e.book,name,addr,source_text,styles if mode=='all' and not operation else {})
            if skip and value==BLANK:continue
            if operation:value=combine(e.book.raw(name,addr),value,operation)
            edits[name,addr]=value
    if edits or styles:e.edit_styled(name,edits,styles)
    ribbon.select(e.current()[0],(r,c,r+height-1,c+width-1))

def dialog(e,title):
    d=QDialog(e);d.setWindowTitle(title);d.setMinimumWidth(420)
    form=QFormLayout(d);form.setSpacing(12)
    buttons=QDialogButtonBox(QDialogButtonBox.Ok|QDialogButtonBox.Cancel)
    buttons.button(QDialogButtonBox.Cancel).setText("Anuluj")
    buttons.accepted.connect(d.accept);buttons.rejected.connect(d.reject)
    return d,form,buttons

def special(e):
    d,f,b=dialog(e,"Wklej specjalnie")
    mode=QComboBox();mode.addItems(["Wszystko","Wartości","Formuły i stałe","Tylko formaty"])
    op=QComboBox();op.addItems(["Brak","Dodaj","Odejmij","Pomnóż","Podziel"])
    mode.currentIndexChanged.connect(lambda i:op.setEnabled(i!=3))
    skip=QCheckBox("Pomijaj puste komórki");tr=QCheckBox("Transponuj wiersze i kolumny")
    f.addRow("Wklej",mode);f.addRow("Operacja",op);f.addRow(skip);f.addRow(tr)
    info=QLabel("Działania arytmetyczne używają wartości liczbowych i zastępują wynik w komórce docelowej. Formuły w miejscu docelowym są chronione przed takim zastąpieniem.")
    info.setWordWrap(True);f.addRow(info);f.addRow(b)
    if d.exec():
        paste(e,['all','values','formulas','formats'][mode.currentIndex()],tr.isChecked(),skip.isChecked(),
            [None,'add','sub','mul','div'][op.currentIndex()] if op.isEnabled() else None)

def text_columns(lines,sep,strip=True):
    try:
        for line in lines:
            fields=next(csv.reader([line],delimiter=sep,strict=True),[]) or ['']
            yield [v.strip() if strip else v for v in fields]
    except csv.Error as exc:raise ValueError("Sprawdź separator i pary cudzysłowów w tekście.") from exc

def column_lines(e):
    _,name,_=e.current();r,c,rr,cc=ribbon.bounds(e)
    if c!=cc:raise ValueError("Zaznacz dane w jednej kolumnie.")
    for row in range(r,rr+1):
        kind,v=e.book.raw(name,cell(row,c))
        if kind=='formula':raise ValueError("Najpierw wklej wyniki jako wartości, aby zachować formuły.")
        yield '' if kind=='blank' else str(v)

def split(e,sep,strip=True,numeric=False):
    _,name,_=e.current();r,c,rr,_=ribbon.bounds(e)
    edits={};last=c
    for i,parts in enumerate(text_columns(column_lines(e),sep,strip)):
        last=max(last,c+len(parts)-1)
        if (rr-r+1)*(last-c+1)>50000:raise ValueError("Wynik przekracza 50 000 komórek.")
        for j,item in enumerate(parts):
            addr=cell(r+i,c+j)
            if j>0 and e.book.raw(name,addr)!=BLANK:
                raise ValueError(f"{addr} zawiera dane. Wstaw puste kolumny po prawej.")
            edits[name,addr]=user_value(item if not item or (numeric and not item.startswith(("=","'"))) else "'"+item)
    if last==c:raise ValueError("Nie znaleziono separatora w zaznaczeniu.")
    e.edit(edits);ribbon.select(e.current()[0],(r,c,rr,last))

def split_dialog(e):
    from itertools import islice
    sample=list(islice(column_lines(e),8))
    d,f,b=dialog(e,'Tekst jako kolumny');d.resize(600,415)
    opts=QComboBox();opts.addItems(['Średnik','Przecinek','Tabulator','Spacja','Pionowa kreska','Dwukropek'])
    chars=[';',',','\t',' ','|',':']
    opts.setCurrentIndex(max(range(len(chars)),key=lambda i:sum(x.count(chars[i]) for x in sample)))
    trim=QCheckBox("Usuń spacje na brzegach pól");trim.setChecked(True)
    numeric=QCheckBox("Rozpoznawaj liczby i wartości logiczne")
    f.addRow("Separator",opts);f.addRow(trim);f.addRow(numeric)
    hint=QLabel('Pierwsze pole zastąpi źródło. Pozostałe wymagają pustych kolumn po prawej.');hint.setWordWrap(True);f.addRow(hint)
    grid=QTableWidget();grid.setEditTriggers(QAbstractItemView.NoEditTriggers);f.addRow(grid);f.addRow(b)
    def preview(*_):
        try:rows=list(text_columns(sample,chars[opts.currentIndex()],trim.isChecked()))
        except ValueError as ex:rows=[[str(ex)]]
        grid.clear();grid.setRowCount(len(rows));grid.setColumnCount(min(20,max(map(len,rows))))
        for i,row in enumerate(rows):
            for j,text in enumerate(row[:20]):grid.setItem(i,j,QTableWidgetItem(text))
    opts.currentIndexChanged.connect(preview);trim.toggled.connect(preview);preview()
    if d.exec():split(e,chars[opts.currentIndex()],trim.isChecked(),numeric.isChecked())

def distinct(e,exclude_header=True):
    """Produce a compact copy without deleting rows or changing formula references."""
    _,name,_=e.current();r,c,rr,cc=ribbon.bounds(e);start=cc+2
    seen=set();edits={};dest=r
    for i in range(r,rr+1):
        row=[e.book.raw(name,cell(i,j)) for j in range(c,cc+1)]
        if any(v[0]=='formula' for v in row):raise ValueError("Dla formuł użyj najpierw Wklej wartości.")
        key=tuple((k,v.casefold() if k=='text' else v) for k,v in row)
        if i!=r or not exclude_header:
            if key in seen:continue
            seen.add(key)
        for j,value in enumerate(row):
            addr=cell(dest,start+j)
            if e.book.raw(name,addr)!=BLANK:raise ValueError(f"Zwolnij miejsce na kopię. Komórka {addr} jest zajęta.")
            edits[name,addr]=value
        dest+=1
    e.edit(edits);ribbon.select(e.current()[0],(r,start,dest-1,start+cc-c))
    e.status.setText(f"Kopia w {cell(r,start)} · pominięte powtórzenia wierszy · {rr-dest+1}")

def cycle(text,pos):
    """Toggle the reference under the insertion point, ignoring string literals."""
    tokens=r'''"(?:[^"]|"")*"|'(?:[^']|'')*'|(?<![\w.$])(\$?)([a-zA-Z]{1,3})(\$?)([1-9]\d*)(?![\w.(\!])'''
    for m in re.finditer(tokens,text):
        if not m[2] or not m.start()<=pos<=m.end():continue
        try:valid_addr(m[2].upper()+m[4])
        except ValueError:continue
        x,y={('',''):('$','$'),('$','$'):('','$'),('','$'):('$',''),('$',''):('','')}[m[1],m[3]]
        new=x+m[2]+y+m[4]
        return text[:m.start()]+new+text[m.end():],m.start()+len(new)
    return text,pos

def fill(e):
    view,name,src=e.current();r,c,rr,cc=ribbon.bounds(e)
    raw=user_value(e.formula.text())
    changes={(name,cell(i,j)):relocated(raw,src,cell(i,j)) for i in range(r,rr+1) for j in range(c,cc+1)}
    e.edit(changes);e.pending_bar=None;e.update_bar();view.setFocus()
    ribbon.select(view,(r,c,rr,cc))

def formula_help(line,in_cell=False):
    from PySide6.QtWidgets import QCompleter
    from wallfice.sheets.locale_pl import NAMES
    names=sorted(set(NAMES)|set(NAMES.values())|{'MIN','MAX','MOD','PI','SIN','COS','TAN','LN','LOG10','EXP'})
    comp=QCompleter(names,line);comp.setCaseSensitivity(Qt.CaseInsensitive)
    comp.setWidget(line);comp.setMaxVisibleItems(8)
    def prefix():
        left=line.text()[:line.cursorPosition()]
        if not left.startswith('=') or left.count('"')%2:return ''
        m=re.search(r'(?<![\w.])([^\W\d_][\w.]*)$',left)
        return m[1] if m else ''
    def show(*_):
        query=prefix()
        if len(query)<2:return comp.popup().hide()
        comp.setCompletionPrefix(query);rect=line.cursorRect();rect.setWidth(238)
        if comp.completionCount():comp.complete(rect)
        else:comp.popup().hide()
    def insert(value):
        query=prefix()
        if not query:return
        at=line.cursorPosition();line.setSelection(at-len(query),len(query))
        line.insert(value+('' if line.text()[at:].startswith('(') else '('));comp.popup().hide()
    comp.activated.connect(insert);line.textEdited.connect(show)
    if in_cell:
        def change():
            if line.text().startswith('='):
                text,pos=cycle(line.text(),line.cursorPosition())
                line.setText(text);line.setCursorPosition(pos)
        key=QShortcut(QKeySequence('F4'),line);key.setContext(Qt.WidgetShortcut);key.activated.connect(change)

def bind(e):
    formula_help(e.formula)
    def lock():
        line=e.formula;value=line.text()
        if not value.startswith('='):return
        changed,pos=cycle(value,line.cursorPosition())
        if changed!=value:
            line.setText(changed);line.setCursorPosition(pos);e.bar_edited(changed)
    for key,fn in [('F4',lock),('Ctrl+Return',lambda:fill(e)),('Ctrl+Enter',lambda:fill(e))]:
        shortcut=QShortcut(QKeySequence(key),e.formula)
        shortcut.setContext(Qt.WidgetShortcut);shortcut.activated.connect(lambda fn=fn:e.perform(fn))
    e.formula.setToolTip("F4 zmienia rodzaj odwołania. Ctrl+Enter wypełnia zaznaczony zakres.")


def go(view,event):
    delta={Qt.Key_Up:(-1,0),Qt.Key_Down:(1,0),Qt.Key_Left:(0,-1),Qt.Key_Right:(0,1)}
    e=view.editor;name=view.model().name
    dr,dc=delta[event.key()];idx=view.currentIndex()
    r,c=idx.row()+1,idx.column()+1
    step=dr or dc;pos=r if dr else c;limit=1048576 if dr else 16384
    tab=e.book.sheets[name];points=set()
    for addr in tab.base.keys()|tab.changes.keys():
        i,j=valid_addr(addr)
        if (dr and j==c or dc and i==r) and e.book.raw(name,addr)!=BLANK:points.add(i if dr else j)
    if pos in points and pos+step in points:
        while pos+step in points:pos+=step
    elif step==1:pos=min((k for k in points if k>pos),default=limit)
    else:pos=max((k for k in points if k<pos),default=1)
    row,col=(pos,c) if dr else (r,pos)
    model=view.model();model.ensure(row,col);target=model.index(row-1,col-1)
    if event.modifiers()&Qt.ShiftModifier:
        sm=view.selectionModel();ranges=sm.selection()
        if len(ranges)==1:
            area=ranges[0]
            idx=model.index(area.bottom() if area.top()==idx.row() else area.top(),area.right() if area.left()==idx.column() else area.left())
        lo=model.index(min(idx.row(),target.row()),min(idx.column(),target.column()))
        hi=model.index(max(idx.row(),target.row()),max(idx.column(),target.column()))
        sm.select(QItemSelection(lo,hi),QItemSelectionModel.ClearAndSelect)
        sm.setCurrentIndex(target,QItemSelectionModel.NoUpdate)
    else:view.setCurrentIndex(target)
    view.scrollTo(target)

def formats(e):
    _,name,addr=e.current()
    d,f,b=dialog(e,"Formatowanie komórek")
    options=['General','0','0.00','#,##0.00','#,##0.00 "zł"','0%','0.00%','yyyy-mm-dd','dd.mm.yyyy','hh:mm','@']
    format_box=QComboBox();format_box.setEditable(True);format_box.addItems(options)
    fmt=e.book.formats.get(e.book.sheets[name].styles.get(addr,0),'General')
    format_box.setCurrentText(fmt)
    f.addRow('Format liczby',format_box)
    tip=QLabel("Możesz wpisać własny kod formatu XLSX. Pełny wygląd niestandardowego formatu sprawdź po eksporcie.")
    tip.setWordWrap(True);f.addRow(tip);f.addRow(b)
    if d.exec():
        value=format_box.currentText()
        if not value.strip() or len(value)>255:raise ValueError("Sprawdź kod formatu liczby.")
        e.ribbon.format('number',value)

def menu(view,pos):
    e=view.editor
    index=view.indexAt(pos)
    if not index.isValid():return
    if not view.selectionModel().isSelected(index):view.setCurrentIndex(index)
    popup=QMenu(view)
    from . import sheet_tools
    for name,icon,fn in [('Wytnij\tCtrl+X','Scissors',lambda:cut(e)),('Kopiuj\tCtrl+C','Copy',e.copy),('Wklej\tCtrl+V','ClipboardPaste',e.paste),
        ('Wklej specjalnie…\tCtrl+Alt+V','CopyCheck',lambda:special(e)),
        ('Wklej wartości','FileText',lambda:paste(e,'values')),('Transponuj','RotateCw',lambda:paste(e,transpose=True)),
        ('Format liczby…\tCtrl+1','Hash',lambda:formats(e)),('Tekst jako kolumny…','Table2',lambda:split_dialog(e)),
        ('Sortuj rosnąco','ListOrdered',lambda:sheet_tools.range_action(e,'asc')),
        ('Sortuj malejąco','ListTree',lambda:sheet_tools.range_action(e,'desc')),
        ('Wyczyść zawartość\tDel','Trash2',e.clear_selection)]:
        popup.addAction(glyph(icon,'#196c4c'),name,lambda _=False,fn=fn:e.perform(fn))
    popup.exec(view.viewport().mapToGlobal(pos))


def cut(e):
    import weakref
    e.commit_bar()
    view,name,_=e.current();rect=ribbon.bounds(e)
    e.copy()
    app=QApplication.instance()
    app.wallfice_cut=(weakref.ref(e),e.draft.id,name,rect,app.wallfice_range)
    e.status.setText("Wycięto zakres. Wskaż miejsce i naciśnij Ctrl+V. Esc anuluje przenoszenie.")

def move_cut(e):
    from openpyxl.formula.tokenizer import Tokenizer,TokenizerError
    app=QApplication.instance();clip=getattr(app,'wallfice_cut',None)
    if not clip or clip[0]() is not e or clip[1]!=e.draft.id or clip[4] is not getattr(app,'wallfice_range',None):return False
    _,_,sheet,(r,c,rr,cc),(_,_,_,rows,style_token)=clip
    _,to,addr=e.current();top,left=valid_addr(addr);dr=top-r;dc=left-c
    if to!=sheet:raise ValueError("Przenoszenie działa w tej samej karcie. Do innej skopiuj przez Ctrl+C.")
    if dr==dc==0:app.wallfice_cut=None;return True
    cell(rr+dr,cc+dc)
    edits={};styles={};tab=e.book.sheets[sheet]
    for i,items in enumerate(rows,r):
        for j,(raw,style) in enumerate(items,c):
            a=cell(i,j)
            if (e.book.raw(sheet,a),tab.styles.get(a,0))!=(raw,style) or e.book.style_token!=style_token:
                raise ValueError("Dane zmieniły się po wycięciu. Zaznacz zakres ponownie.")
            edits[sheet,a]=BLANK;styles[a]=0
    for i,items in enumerate(rows,r):
        for j,(raw,style) in enumerate(items,c):
            a=cell(i+dr,j+dc)
            edits[sheet,a]=raw;styles[a]=style
    # Update direct A1 dependencies, including absolute references. Partial moves
    # through a multi-cell range keep the original range intact.
    def update(name,formula):
        try:tokens=Tokenizer(formula)
        except TokenizerError:raise ValueError("Sprawdź odwołania w formułach przed przeniesieniem.")
        for t in tokens.items:
            if t.type!='OPERAND' or t.subtype!='RANGE':continue
            prefix,sep,refs=t.value.rpartition('!')
            target=prefix.strip("'").replace("''","'") if sep else name
            if target.casefold()!=sheet.casefold():continue
            repl=[]
            for piece in refs.split(':'):
                m=re.fullmatch(r'(\$?)([A-Za-z]{1,3})(\$?)([1-9]\d*)',piece)
                if not m:break
                row,col=valid_addr(m[2].upper()+m[4])
                if not (r<=row<=rr and c<=col<=cc):break
                repl.append(m[1]+get_column_letter(col+dc)+m[3]+str(row+dr))
            else:t.value=prefix+sep+':'.join(repl)
        return tokens.render()
    for name,obj in e.book.sheets.items():
        for a in obj.base.keys()|obj.changes.keys()|{ad for key,ad in edits if key==name}:
            kind,v=edits.get((name,a),e.book.raw(name,a))
            if kind=='formula':
                changed=update(name,v)
                if changed!=v:edits[name,a]=('formula',changed)
    if any(not e.book.editable(n,a) for n,a in edits):raise ValueError("Nie można przenieść zakresu z chronionymi komórkami.")
    e.edit_styled(sheet,edits,styles)
    app.wallfice_cut=None;app.clipboard().clear()
    ribbon.select(e.current()[0],(top,left,rr+dr,cc+dc))
    return True

