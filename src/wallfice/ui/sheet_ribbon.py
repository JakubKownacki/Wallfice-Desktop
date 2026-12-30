"""Workbook ribbon and selection controls for the embedded spreadsheet."""
from decimal import Decimal
from PySide6.QtCore import QItemSelection, QItemSelectionModel, Qt
from PySide6.QtGui import QColor, QKeySequence, QShortcut
from PySide6.QtWidgets import (QColorDialog, QComboBox,QScrollArea, QFrame, QHBoxLayout, QInputDialog,
                               QLabel, QPushButton, QSizePolicy, QTabWidget, QVBoxLayout, QWidget)
from openpyxl.utils import get_column_letter
from wallfice.sheets import appearance, grid_actions
from wallfice.sheets.book import valid_addr
from . import sheet_tools

STYLE = """
QDialog#sheetOffice {background:#f6f8f6;}
QDialog#sheetOffice QPushButton {padding:4px 9px;border-radius:4px;}
QFrame#sheetTitle {background:#15583e;border-radius:6px;}
QFrame#sheetTitle QLabel {color:white;font-weight:600;font-size:16px;}
QFrame#sheetTitle QPushButton {background:#fff;color:#15583e;border:0;padding:6px 12px;}
QTabWidget#sheetRibbon::pane {background:#fff;border:1px solid #d5ddd8;border-radius:4px;}
QTabWidget#sheetRibbon QTabBar::tab {background:transparent;padding:5px 13px;color:#42524a;font-weight:600;border-bottom:2px solid transparent;}
QTabWidget#sheetRibbon QTabBar::tab:selected {border-bottom:2px solid #167348;color:#134e36;font-weight:600;}
QFrame#sheetGroup {border:0;border-right:1px solid #dce5df;}
QLabel#sheetGroupTitle {color:#586b60;font-size:11px;}
QTabWidget#sheetTabs::pane {border:0;}
QTabWidget#sheetTabs QTabBar::tab {background:#edf1ee;padding:5px 14px;font-weight:600;border:0;}
QTabWidget#sheetTabs QTabBar::tab:selected {background:white;color:#10693d;border-bottom:3px solid #168653;font-weight:600;}
QTableView#sheetGrid {background:#fff;gridline-color:#dbe2dd;border:1px solid #c9d4cd;selection-background-color:#d1ebd9;selection-color:#153e28;}
QTableView#sheetGrid::item {padding:1px 3px;}
QTableView#sheetGrid::item:selected {border:0;}
QTableView#sheetGrid QHeaderView::section {background:#f0f3f1;color:#40584b;padding:2px;font-size:12px;}
QLabel#sheetStats {color:#246448;font-weight:600;font-size:12px;}
QDialog#sheetOffice QComboBox,QDialog#sheetOffice QLineEdit {padding:4px;}
QFrame#sheetTitle QLabel#excelBadge {background:#fff;color:#15583e;font-size:18px;padding:1px 9px;border-radius:3px;}
QFrame#sheetGroup QPushButton {border:1px solid transparent;background:transparent;color:#203b30;padding:2px 3px;}
QFrame#sheetGroup QPushButton:hover {background:#e2eee7;border-color:#96b9a2;}
QFrame#sheetGroup QComboBox {padding:2px 4px;background:white;color:#243a2c;}
QFrame#sheetGroup {background:#f8faf8;}
QDialog#sheetOffice QPushButton:checked {background:#d8f1e0;border-color:#228352;color:#0b5330;}
"""


def bounds(editor):
    area = editor.rect()
    return area.top()+1,area.left()+1,area.bottom()+1,area.right()+1


def select(view, rect):
    r,c,rr,cc = rect
    model = view.model()
    model.ensure(rr,cc)
    first,last = model.index(r-1,c-1),model.index(rr-1,cc-1)
    view.selectionModel().setCurrentIndex(first,QItemSelectionModel.NoUpdate)
    view.selectionModel().select(QItemSelection(first,last),QItemSelectionModel.ClearAndSelect)


def selection_addresses(book,name,area):
    """Bound analysis by populated cells for a sparse selection of any size."""
    tab=book.sheets[name]
    top,bottom=area.top()+1,area.bottom()+1
    left,right=area.left()+1,area.right()+1
    count=area.width()*area.height()
    if len(tab.base)+len(tab.changes)<=min(count,10000):
        def stored():
            for addr in tab.base.keys() | tab.changes.keys():
                row,col=valid_addr(addr)
                if top<=row<=bottom and left<=col<=right:
                    yield addr
        return stored()
    if count<=10000:
        return (grid_actions.coord(i,j) for i in range(top,bottom+1) for j in range(left,right+1))
    return None


def summary(editor):
    editor.stats.setToolTip('')
    view,name,_ = editor.current()
    if not view:
        return
    selected = view.selectionModel().selection()
    if len(selected)!=1:
        editor.stats.clear()
        return
    area = selected[0]
    count = area.width()*area.height()
    if count<2:
        editor.stats.clear()
        return
    addresses=selection_addresses(editor.book,name,area)
    if addresses is None:
        editor.stats.setText(f'Zaznaczono {count:,} komórek'.replace(',',' '))
        editor.stats.setToolTip('Zaznacz krótszy zakres, aby policzyć statystyki.')
        return
    numbers = []
    filled = 0
    for addr in addresses:
        if editor.book.raw(name,addr)[0]=='blank':
            continue
        filled += 1
        try:
            value = editor.book.value(name,addr)
        except ValueError:
            continue
        if isinstance(value,(Decimal,int,float)) and not isinstance(value,bool):
            numbers.append(Decimal(str(value)))
    def show(value):
        return format(value,'.6f').rstrip('0').rstrip('.').replace('.',',') or '0'
    caption = f'Licznik: {filled}'
    if numbers:
        total = sum(numbers)
        editor.stats.setToolTip(f'Liczb: {len(numbers)}     Minimum: {show(min(numbers))}     Maksimum: {show(max(numbers))}')
        caption += '     Suma: '+show(total)+'     Średnia: '+show(total/len(numbers))
    editor.stats.setText(caption)


class Ribbon(QTabWidget):
    def __init__(self, editor):
        super().__init__(editor)
        self.e = editor
        self.setObjectName('sheetRibbon')
        self.controls = {}
        self.shortcuts = []
        self.setSizePolicy(self.sizePolicy().horizontalPolicy(),QSizePolicy.Fixed)
        from . import sheet_commands as cmd,sheet_objects,sheet_print,sheet_plus as extra
        from wallfice.sheets import native_table
        from PySide6.QtGui import QFontDatabase
        self.setFixedHeight(132)
        self.page('Plik')
        self.group('Skoroszyt')
        self.button('Nowy',editor.new,icon='FilePlus2')
        self.button('Otwórz plik…',editor.open_file,icon='FolderOpen')
        self.second()
        editor.recent=self.button('Moje arkusze',editor.choose_draft,icon='History')
        from .daily import history
        self.button('Wersje',lambda:history(editor,'xlsx'),icon='History')
        self.group('Zapisywanie')
        self.button('Zapisz',editor.save_file,'Ctrl+S',icon='Save')
        self.second()
        self.button('Zapisz jako…',editor.download,'Ctrl+Shift+S / F12',icon='SaveAs')
        self.group('Drukowanie')
        self.button('Drukuj…',lambda:sheet_print.print_dialog(editor),icon='Printer')
        self.button('Podgląd wydruku',lambda:sheet_print.print_dialog(editor,True),icon='FileSearch')
        self.second()
        self.choice('Eksportuj PDF',[('Bieżący arkusz',lambda:sheet_print.pdf(editor)),('Zaznaczony zakres',lambda:sheet_print.pdf(editor,True))],'FileOutput')
        self.page('Narzędzia główne')
        self.group('Schowek')
        self.button('Wklej',editor.paste,'Wklej (Ctrl+V)',icon='ClipboardPaste',compact=True)
        self.button('Kopiuj',editor.copy,'Kopiuj (Ctrl+C)',icon='Copy',compact=True)
        self.choice('Opcje',[('Wklej specjalnie…',lambda:extra.special(editor)),('Tylko formaty',lambda:extra.paste(editor,'formats')),
            ('Formuły i stałe',lambda:extra.paste(editor,'formulas')),('Transponuj',lambda:extra.paste(editor,transpose=True)),
            ('Pomiń puste komórki',lambda:extra.paste(editor,skip=True))],'ClipboardPaste')
        self.second()
        self.button('Wklej wartości',lambda:cmd.paste_values(editor),icon='CopyCheck')
        self.group('Czcionka')
        families=sorted(set(QFontDatabase.families())|{'Aptos','Arial','Calibri','Cambria','Consolas','Segoe UI','Times New Roman'})
        self.family=self.combo(families,lambda t:self.format('family',t))
        self.family.setFixedWidth(110)
        self.font_size=self.combo(['8','9','10','11','12','14','16','18','20','24','28','36','48','72'],lambda t:self.format('size',int(t)))
        self.font_size.setFixedWidth(50)
        self.second()
        for prop,cap,icon,key in [('bold','Pogrubienie','Bold','Ctrl+B'),('italic','Kursywa','Italic','Ctrl+I'),('underline','Podkreślenie','Underline','Ctrl+U'),('strike','Przekreślenie','Strikethrough','Ctrl+5')]:
            action=lambda k=prop:self.toggle(k)
            b=self.button(cap,action,cap+' ('+key+')',icon,True)
            b.setCheckable(True);self.controls[prop]=b;self.shortcut(key,action)
        self.button('Kolor czcionki',lambda:self.color('ink'),icon='Baseline',compact=True)
        self.button('Kolor wypełnienia',lambda:self.color('fill'),icon='PaintBucket',compact=True)
        self.group('Obramowania')
        self.border_style,self.border_ink='thin','#45564d'
        modes=[('Wszystkie','all'),('Zewnętrzne','outside'),('Wewnętrzne','inside'),('Dolne','bottom'),('Górne','top'),('Lewe','left'),('Prawe','right'),('Brak obramowania','none')]
        self.choice('Obramowania',[(t,lambda k=k:self.format('border',(k,self.border_style,self.border_ink))) for t,k in modes],'Grid2X2')
        self.second()
        self.choice('Linia',[(t,lambda k=k:setattr(self,'border_style',k)) for t,k in [('Cienka','thin'),('Gruba','thick'),('Kreskowana','dashed'),('Kropkowana','dotted'),('Podwójna','double')]]+[('Kolor linii…',lambda:cmd.border_color(self))],'PenLine')
        self.group('Wyrównanie')
        for cap,k,icon in [('Do lewej','left','AlignLeft'),('Wyśrodkuj','center','AlignCenter'),('Do prawej','right','AlignRight')]:
            self.button(cap,lambda k=k:self.format('align',k),icon=icon,compact=True)
        self.choice('W pionie',[(t,lambda k=k:self.format('vertical',k)) for t,k in [('U góry','top'),('Pośrodku','center'),('U dołu','bottom')]],'ListChevronsUpDown')
        self.second()
        self.button('Zawijaj tekst',lambda:self.toggle('wrap'),icon='Rows3')
        self.choice('Scal', [('Scal i wyśrodkuj',lambda:cmd.merge(editor)),('Rozdziel komórki',lambda:cmd.merge(editor,True))],'TableCellsMerge')
        self.group('Liczba')
        self.formats={'Ogólne':'General','Liczba':'0.00','Waluta PLN':'#,##0.00 "PLN"','Waluta EUR':'#,##0.00 "EUR"','Procent':'0%','Data':'yyyy-mm-dd','Godzina':'hh:mm','Tekst':'@'}
        self.num=self.combo(list(self.formats)+['Niestandardowy'],self.number_format)
        self.second()
        self.button('%',lambda:self.format('number','0%'),'Styl procentowy')
        self.button('+0',lambda:cmd.decimals(self,1),'Dodaj miejsce dziesiętne')
        self.button('−0',lambda:cmd.decimals(self,-1),'Usuń miejsce dziesiętne')
        self.group('Style i komórki')
        self.choice('Warunkowe…',[(t,lambda k=k:self.condition(k)) for t,k in [('Większe niż…','greaterThan'),('Mniejsze niż…','lessThan'),('Równe…','equal'),('Różne od…','notEqual'),('Co najmniej…','greaterThanOrEqual'),('Co najwyżej…','lessThanOrEqual')]],'Palette')
        self.second()
        self.button('Formatuj jako tabelę',lambda:self.apply_package(native_table.insert),icon='Table2')
        self.group('Edytowanie')
        self.choice('Autosuma',[(t,lambda k=k:cmd.aggregate(self,k)) for t,k in [('Suma','SUM'),('Średnia','AVERAGE'),('Ile liczb','COUNT'),('Maksimum','MAX'),('Minimum','MIN')]],'Sigma')
        self.second()
        self.choice('Wyczyść',[('Zawartość',editor.clear_selection),('Formaty',lambda:self.format('clear_format',None)),('Wypełnienie',lambda:self.format('fill',None))],'RemoveFormatting')

        self.page('Wstawianie');self.group('Skoroszyt')
        self.button('Nowy arkusz',editor.add_tab,icon='FilePlus2')
        self.second()
        self.button('Wiersz powyżej',lambda:self.insert('row'),icon='Rows3')
        self.button('Kolumna z lewej',lambda:self.insert('col'),icon='Columns3')
        self.group('Karty arkuszy')
        self.button('Zmień nazwę',lambda:cmd.sheet_tab(editor,'rename'),icon='PenLine')
        self.second()
        self.choice('Widoczność',[('Ukryj arkusz',lambda:cmd.sheet_tab(editor,'hide')),('Odkryj arkusz…',lambda:cmd.sheet_tab(editor,'show'))],'Eye')
        self.group('Ilustracje')
        self.button('Obrazy…',lambda:sheet_objects.insert(editor,'image'),icon='Image')
        self.second()
        self.button('Rozmiar obiektu…',lambda:sheet_objects.dimensions(editor),icon='Scaling')
        self.group('Wykresy')
        for label,key,icon in [('Kolumnowy','column','ChartNoAxesColumn'),('Liniowy','line','PenLine'),('Kołowy','pie','CircleDot')]:
            self.button(label,lambda k=key:sheet_objects.insert(editor,k),icon=icon)
        self.second()
        self.button('Wykres raportu',lambda:sheet_tools.range_action(editor,'chart'),icon='FileOutput')
        self.group('Tabele')
        self.button('Tabela',lambda:self.apply_package(native_table.insert),icon='Table2')
        self.second()
        self.button('Tabela przestawna',lambda:sheet_tools.range_action(editor,'pivot'),icon='TableProperties')
        self.page('Układ strony');self.group('Ustawienia strony')
        self.choice('Orientacja',[(t,lambda k=k:sheet_print.set_paper(editor,'orientation',k)) for t,k in [('Pionowa','portrait'),('Pozioma','landscape')]],'RotateCw')
        self.choice('Rozmiar',[(t,lambda k=k:sheet_print.set_paper(editor,'paperSize',k)) for t,k in [('A4','9'),('A3','8'),('Letter','1'),('Legal','5')]],'Ruler')
        self.second()
        self.choice('Marginesy',[(t,lambda k=k:sheet_print.set_paper(editor,'margins',k)) for t,k in [('Wąskie',.25),('Normalne',.7),('Szerokie',1.)]],'Frame')
        self.button('Podgląd wydruku',lambda:sheet_print.print_dialog(editor,True),icon='FileSearch')
        self.page('Formuły');self.group('Funkcje')
        for label,k in [('Autosuma','SUM'),('Średnia','AVERAGE'),('Ile liczb','COUNT')]:
            self.button(label,lambda k=k:cmd.aggregate(self,k),icon='Sigma')
        self.second()
        for label,k in [('Minimum','MIN'),('Maksimum','MAX')]:
            self.button(label,lambda k=k:cmd.aggregate(self,k),icon='Hash')
        self.group('Wypełnianie')
        self.button('W dół',lambda:self.fill(True),icon='PanelBottom')
        self.second();self.button('W prawo',lambda:self.fill(False),icon='PanelRight')
        self.group("Kontrola")
        self.button("Błędy w skoroszycie",lambda:sheet_tools.audit(editor),icon="FileSearch")
        self.second()
        from .editor_ai import ask
        self.button("Asystent lokalny…",lambda:ask(editor,"xlsx"),icon="MessagesSquare")
        self.page('Dane');self.group('Sortowanie i filtrowanie')
        for action,title,icon in [('asc','Sortuj A–Z','ListOrdered'),('desc','Sortuj Z–A','ListTree'),('filter','Filtruj','ListChecks'),('clear','Usuń filtr','X')]:
            if action=='filter':self.second()
            self.button(title,lambda a=action:sheet_tools.range_action(editor,a),icon=icon)
        self.group('Poprawność')
        self.choice('Ogranicz wpisy',[(t,lambda k=k:self.validation(k)) for t,k in [('Lista rozwijana…','list'),('Zakres liczb…','decimal'),('Liczby całkowite…','whole'),('Usuń regułę z zakresu','')]],'ListChecks')
        self.second()
        self.button('Wybierz z listy',self.select_valid,icon='ListTree')
        self.shortcut('Alt+Down',self.select_valid)
        self.group('Przygotowanie danych')
        self.button('Tekst jako kolumny…',lambda:extra.split_dialog(editor),icon='Table2')
        self.second()
        self.choice('Kopia bez duplikatów',[('Z nagłówkiem',lambda:extra.distinct(editor)),('Bez nagłówka',lambda:extra.distinct(editor,False))],'CopyCheck')
        self.group("Kosztorys")
        self.button("Sprawdź ceny",lambda:sheet_tools.review(editor),icon="FileSearch")
        self.group('Narzędzia');sheet_tools.menu(editor,self.row)
        self.page('Widok');self.group('Nawigacja')
        self.button('Znajdź…',self.find,icon='Search')
        self.button('Znajdź następne',lambda:self.find(True),icon='ChevronRight')
        self.second();self.button('Zamień…',lambda:cmd.replace_text(editor),icon='Replace')
        self.button('Przejdź do',self.go_to,icon='TextCursorInput')
        self.group('Arkusz');self.button('Linie siatki',self.gridlines,icon='Grid2X2')
        from . import sheet_freeze
        self.second()
        self.choice('Zablokuj okienka',[(t,lambda k=k:sheet_freeze.set_freeze(editor,k)) for t,k in [('Według zaznaczenia','cell'),('Zablokuj górny wiersz','row'),('Zablokuj pierwszą kolumnę','col'),('Odblokuj okienka','none')]],'PanelsTopLeft')
        self.shortcut('Ctrl+Alt+V',lambda:extra.special(editor))
        self.shortcut('Ctrl+1',lambda:extra.formats(editor))
        self.shortcut('Ctrl+Shift+V',lambda:extra.paste(editor,'values'))
        self.last_query='' 
        for key,act in [('Ctrl+P',lambda:sheet_print.print_dialog(editor)),('Ctrl+O',editor.open_file),('Ctrl+N',editor.new),('Ctrl+G',self.go_to),('Ctrl+F',self.find),('Ctrl+H',lambda:cmd.replace_text(editor)),('F3',lambda:self.find(True)),('Alt+=',self.sum),('Ctrl+D',lambda:self.fill(True)),('Ctrl+R',lambda:self.fill(False))]:
            self.shortcut(key,act)
        self.setCurrentIndex(1)

    def number_format(self,text):
        if text in self.formats:
            return self.format('number',self.formats[text])
        code,ok=QInputDialog.getText(self.e,'Format niestandardowy','Kod formatu XLSX')
        if ok and 0<len(code)<=255:self.format('number',code)

    def condition(self,k):
        from wallfice.sheets.advanced import conditional
        val,ok=QInputDialog.getText(self.e,'Kolor komórek','Wartość porównania')
        if ok:self.apply_package(lambda book,n,rect:conditional(book,n,rect,val,k))

    def validation(self,kind):
        from wallfice.sheets.rules import set_validation
        from PySide6.QtWidgets import QMessageBox
        label='Możliwe wartości rozdziel średnikiem' if kind=='list' else 'Minimum i maksimum oddziel średnikiem'
        val=''
        if kind:
            val,ok=QInputDialog.getText(self.e,'Poprawność danych',label)
            if not ok:return
        elif QMessageBox.question(self.e,'Usuń regułę','Usunąć ograniczenie z całego zaznaczonego zakresu?')!=QMessageBox.Yes:return
        self.apply_package(lambda book,n,rect:set_validation(book,n,rect,kind,val))

    def select_valid(self):
        from wallfice.sheets.rules import rule
        e=self.e;e.flush()
        _,name,addr=e.current();item=rule(e.book.sheets[name],addr)
        if not item or item[0]!='list':raise ValueError('W tej komórce nie ma listy stałych wartości. Utwórz ją w Dane → Ogranicz wpisy.')
        v,ok=QInputDialog.getItem(e,'Wybierz wartość',addr,item[1],0,False)
        if ok:e.edit({(name,addr):('text',v)})

    def apply_package(self,fn):
        e=self.e;e.flush()
        _,name,addr=e.current()
        data=fn(e.book,name,bounds(e))
        e.book.replace_package(data)
        e.rebuild(e.draft);e.focus_cell(name,addr);e.changed()

    def page(self,title):
        from .design.toolbox import page
        self.groups=page(self,title)

    def group(self,title):
        from .design.toolbox import group
        frame=QFrame()
        frame.setObjectName('sheetGroup')
        self.rows=group(frame,title)
        self.row=self.rows[0]
        self.groups.addWidget(frame)

    def second(self):
        self.row=self.rows[1]

    def execute(self,action):
        self.e.finish_cell()
        return action()

    def button(self,title,action,tip=None,icon=None,compact=False):
        from .design.theme import mark
        from PySide6.QtCore import QSize
        b=self.e.button(self.row,'' if compact else title,lambda:self.execute(action))
        b.setToolTip(tip or title);b.setAccessibleName(title);b.setFocusPolicy(Qt.NoFocus)
        if icon:mark(b,icon,True);b.setIconSize(QSize(17,17))
        return b

    def choice(self,title,items,icon):
        from .design.theme import mark
        from PySide6.QtWidgets import QMenu
        button=QPushButton(title);menu=QMenu(button)
        for text,action in items:
            menu.addAction(text,lambda checked=False,fn=action:self.e.perform(lambda:self.execute(fn)))
        mark(button,icon,True)
        button.setAccessibleName(title);button.setFocusPolicy(Qt.NoFocus)
        button.setMenu(menu);button.setAutoDefault(False);self.row.addWidget(button)
        return button

    def combo(self,items,action):
        box=QComboBox()
        box.addItems(items)
        box.activated.connect(lambda i:self.e.perform(lambda:action(box.itemText(i))))
        self.row.addWidget(box)
        return box

    def shortcut(self,key,action):
        s = QShortcut(QKeySequence(key),self.e)
        s.setContext(Qt.WidgetWithChildrenShortcut)
        s.activated.connect(lambda:self.e.perform(lambda:self.execute(action)))
        self.shortcuts.append(s)

    def refresh(self):
        _,name,addr = self.e.current()
        style = self.e.book.appearance(name,addr)
        for key,b in self.controls.items():
            b.setChecked(bool(style.get(key)))
        font = style.get('family') or 'Calibri'
        size = f"{style.get('size',11):g}"
        for box,value in ((self.family,font),(self.font_size,size)):
            if box.findText(value)<0:
                box.addItem(value)
            box.setCurrentText(value)
        code = self.e.book.formats.get(self.e.book.sheets[name].styles.get(addr,0),'General')
        self.num.setCurrentIndex(next((i for i,v in enumerate(self.formats.values()) if v==code),self.num.count()-1))

    def format(self,prop,value):
        e = self.e
        e.commit_bar()
        view,name,addr = e.current()
        rect = bounds(e)
        first = view.verticalScrollBar().value(),view.horizontalScrollBar().value()
        data = appearance.format_range(e.book,name,rect,prop,value)
        e.book.replace_package(data)
        e.rebuild(e.draft)
        e.focus_cell(name,addr)
        view = e.current()[0]
        select(view,rect)
        view.verticalScrollBar().setValue(first[0])
        view.horizontalScrollBar().setValue(first[1])
        e.changed()
        view.setFocus()

    def toggle(self,key):
        _,name,addr = self.e.current()
        self.format(key,not self.e.book.appearance(name,addr).get(key,False))

    def color(self,key):
        _,name,addr = self.e.current()
        current = self.e.book.appearance(name,addr).get(key)
        color = QColorDialog.getColor(QColor(current or ('white' if key=='fill' else 'black')),self.e,
                                      'Kolor wypełnienia' if key=='fill' else 'Kolor tekstu')
        if color.isValid():
            self.format(key,color.name())

    def insert(self,axis):
        from wallfice.sheets.insert import insert
        e = self.e
        e.commit_bar()
        if e.is_estimate:
            raise ValueError('W kosztorysie użyj przycisku „Dodaj pozycję”, aby zachować powiązania ze źródłami.')
        _,name,addr = e.current()
        row,col = valid_addr(addr)
        e.book.replace_package(insert(e.book,name,axis,row if axis=='row' else col))
        e.rebuild(e.draft)
        e.focus_cell(name,addr)
        e.changed()

    def sum(self):
        e = self.e
        e.commit_bar()
        name = e.current()[1]
        dest,edits = grid_actions.autosum(e.book,name,bounds(e))
        e.edit(edits)
        e.focus_cell(name,dest)

    def fill(self,down):
        e = self.e
        e.commit_bar()
        name = e.current()[1]
        r,c,rr,cc = bounds(e)
        if (down and r==rr) or (not down and c==cc):
            raise ValueError('Zaznacz komórkę wzorcową i komórki do wypełnienia.')
        source = (r,c,r,cc) if down else (r,c,rr,c)
        styles = {}
        changes = grid_actions.fill(e.book,name,source,(r,c,rr,cc),styles=styles)
        e.edit_styled(name,changes,styles)
        select(e.current()[0],(r,c,rr,cc))

    def find(self,repeat=False):
        if not repeat or not self.last_query:
            query,ok = QInputDialog.getText(self.e,'Znajdź w arkuszu','Tekst, liczba lub formuła',text=self.last_query)
            if not ok:
                return
            self.last_query = query
        _,name,addr = self.e.current()
        self.e.focus_cell(name,grid_actions.next_match(self.e.book,name,addr,self.last_query))

    def go_to(self):
        self.e.addr.setFocus()
        self.e.addr.selectAll()

    def gridlines(self):
        v = self.e.current()[0]
        v.setShowGrid(not v.showGrid())
        from .sheet_freeze import arrange
        arrange(v)
