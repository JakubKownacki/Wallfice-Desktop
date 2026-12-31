"""Embedded Qt spreadsheet editor. One edit path for the grid, clipboard and commands."""

from decimal import Decimal
import csv
from io import StringIO
import json
import re
from pathlib import Path
import sqlite3
from zipfile import BadZipFile

from lxml.etree import XMLSyntaxError
from openpyxl.formula.translate import Translator, TranslatorError
from openpyxl.utils import get_column_letter
from .design.theme import bind as bind_theme
from PySide6.QtCore import QAbstractTableModel, QModelIndex, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QKeySequence
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QDialog, QFileDialog, QHBoxLayout,
    QFrame, QLabel, QInputDialog, QLineEdit, QComboBox, QFormLayout, QDialogButtonBox, QMessageBox, QPushButton, QTabWidget, QTableView, QVBoxLayout)
from wallfice.office.actions import Entry
from wallfice.sheets.book import BLANK, LIMIT, blank_bytes, user_value, valid_addr, entry, DATE_INPUT
from wallfice.sheets.workspace import Draft, edit_command, estimate_draft
from openpyxl.utils.exceptions import InvalidFileException
from .results import label
from . import sheet_tools, sheet_ribbon, sheet_save, sheet_plus
from .sheet_grid import CellBorders, FillHandle, SectionHeader
from wallfice.domain.language import fold

ERRORS = (ValueError, TypeError, KeyError, IndexError, OSError, sqlite3.Error, BadZipFile, XMLSyntaxError, ArithmeticError, InvalidFileException, RuntimeError)


def address(row, col):
    return f'{get_column_letter(col + 1)}{row + 1}'


def entry_text(book,name,addr):
    from openpyxl.styles.numbers import is_date_format
    raw=book.raw(name,addr)
    if raw[0]=='number':
        fmt=book.formats.get(book.sheets[name].styles.get(addr,0),'')
        if is_date_format(fmt):
            rendered=book.display(name,addr)
            if DATE_INPUT.fullmatch(rendered):return rendered
    return raw_text(raw)


def raw_text(cell):
    kind, value = cell
    if kind == 'blank':
        return ''
    if kind == 'formula':
        from wallfice.sheets.locale_pl import translate
        return translate(value,display=True)
    if kind == 'bool':
        return 'TRUE' if value else 'FALSE'
    if kind=='text' and (DATE_INPUT.fullmatch(value.strip()) or
                         re.fullmatch(r'\s*[+-]?\d[\d\s.,]*(?:%|zł|PLN|EUR|€|USD|\$)?\s*',value,re.I)):
        return "'"+value
    if kind == 'text' and (value.startswith(('=', "'")) or re.fullmatch('[-+]?\\d+(?:[.,]\\d+)?', value.strip()) or value.upper() in ('TRUE', 'FALSE', 'PRAWDA', 'FAŁSZ')):
        return "'" + value
    return str(value)


class Cells(QAbstractTableModel):
    def __init__(self, editor, name):
        super().__init__(editor)
        self.editor, self.name = (editor, name)
        tab = editor.book.sheets[name]
        self.font_cache = {}
        self.rows = min(1048576, max(150, tab.last_row + 30))
        self.cols = min(16384, max(26, tab.last_col + 5))

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else self.rows

    def columnCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else self.cols

    def headerData(self, section, orientation, role=Qt.DisplayRole):
        if role == Qt.DisplayRole:
            return get_column_letter(section + 1) if orientation == Qt.Horizontal else str(section + 1)
        return None

    def flags(self, index):
        flags = super().flags(index)
        if index.isValid() and self.editor.book.editable(self.name, address(index.row(), index.column())):
            flags |= Qt.ItemIsEditable
        return flags

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid():
            return None
        addr = address(index.row(), index.column())
        book = self.editor.book
        raw = book.raw(self.name, addr)
        if role == Qt.DisplayRole:
            return book.display(self.name, addr)
        if role in (Qt.EditRole, Qt.ToolTipRole):
            return entry_text(book,self.name,addr)
        visual = book.appearance(self.name,addr)
        if role == Qt.TextAlignmentRole:
            alignment = {'left':Qt.AlignLeft,'center':Qt.AlignHCenter,'right':Qt.AlignRight}.get(visual.get('align'))
            if alignment is None:
                alignment = Qt.AlignRight if raw[0] in ('number','formula') else Qt.AlignLeft
            vertical={'top':Qt.AlignTop,'center':Qt.AlignVCenter,'bottom':Qt.AlignBottom}.get(visual.get('vertical'),Qt.AlignBottom)
            return int(alignment | vertical)
        table_header=False
        banded=False
        if role in (Qt.ForegroundRole,Qt.BackgroundRole):
            for (l,t,rr,bt),_ in book.sheets[self.name].tables:
                if l<=index.column()+1<=rr and t<=index.row()+1<=bt:
                    table_header=index.row()+1==t
                    banded=(index.row()+1-t)%2==1
                    break
        if role == Qt.BackgroundRole:
            for (r,c,rr,cc),op,n in book.sheets[self.name].more_colors:
                if c<=index.column()+1<=cc and r<=index.row()+1<=rr:
                    from wallfice.sheets.rules import OPS
                    value=book.value(self.name,addr)
                    if isinstance(value,(Decimal,int,float)) and OPS[op](value,n):return QColor('#ffdb82')
            for (c,r,cc,rr),threshold in book.sheets[self.name].thresholds:
                if c<=index.column()+1<=cc and r<=index.row()+1<=rr:
                    try:
                        value=book.value(self.name,addr)
                        if isinstance(value,(Decimal,int,float)) and value>threshold:
                            return QColor("#ffdb82")
                    except ValueError:
                        pass
            if visual.get('fill'):
                return QColor(visual['fill'])
            if table_header:return QColor('#256b4f')
            if banded:return QColor('#e5f1eb')
        if role==Qt.ForegroundRole and table_header and not visual.get('fill'):return QColor('white')
        if role == Qt.ForegroundRole and visual.get('ink'):
            return QColor(visual['ink'])
        if role == Qt.FontRole and visual:
            key = book.sheets[self.name].styles.get(addr,0)
            if key not in self.font_cache:
                font = QFont(visual.get('family') or 'Calibri')
                font.setPointSizeF(max(1,visual['size']*getattr(self,'view_scale',1)))
                font.setBold(visual['bold'])
                font.setItalic(visual['italic'])
                font.setStrikeOut(visual.get('strike',False))
                font.setUnderline(visual['underline'])
                self.font_cache[key] = font
            return self.font_cache[key]
        return None

    def setData(self, index, value, role=Qt.EditRole):
        if role != Qt.EditRole or not index.isValid():
            return False
        return self.editor.perform(lambda: self.editor.enter(self.name,address(index.row(),index.column()),value))

    def ensure(self, row, col):
        if row > self.rows:
            self.beginInsertRows(QModelIndex(), self.rows, row - 1)
            self.rows = row
            self.endInsertRows()
        if col > self.cols:
            self.beginInsertColumns(QModelIndex(), self.cols, col - 1)
            self.cols = col
            self.endInsertColumns()


from .sheet_objects import ObjectSurface


class Grid(ObjectSurface, FillHandle, QTableView):
    def __init__(self, editor, name):
        super().__init__(editor)
        self.editor = editor
        self.setObjectName('sheetGrid')
        self.fill_source = self.fill_target = None
        self.items=[]
        self.setMouseTracking(True)
        self.setItemDelegate(CellBorders(self))
        model = Cells(editor, name)
        self.setModel(model)
        self.setHorizontalHeader(SectionHeader(Qt.Horizontal,self))
        self.setVerticalHeader(SectionHeader(Qt.Vertical,self))
        self.setSelectionMode(QAbstractItemView.ContiguousSelection)
        self.setAlternatingRowColors(False)
        self.verticalHeader().setDefaultSectionSize(24)
        self.horizontalHeader().setDefaultSectionSize(108)
        self.setWordWrap(False)
        tab = editor.book.sheets[name]
        for row,height in tab.heights.items():
            if row<=model.rows:
                self.setRowHeight(row-1,round(height/.75))
        for row in tab.hidden_rows:
            self.setRowHidden(row-1,True)
        for c, width in tab.widths.items():
            if c <= model.cols:
                self.setColumnWidth(c - 1, min(1800, max(10, round(width * 7 + 15))))
        for lo, hi in tab.hidden_cols:
            for c in range(lo, min(hi, model.cols) + 1):
                self.setColumnHidden(c - 1, True)
        for c, r, cc, rr in tab.merges[:10000]:
            if (r, c) != (rr, cc) and rr <= model.rows and (cc <= model.cols):
                self.setSpan(r - 1, c - 1, rr - r + 1, cc - c + 1)
        self.selectionModel().currentChanged.connect(lambda *_: editor.update_bar())
        self.selectionModel().selectionChanged.connect(lambda *_: editor.selection_changed())
        ar,ac=valid_addr(tab.active_cell)
        model.ensure(ar,ac)
        self.setCurrentIndex(model.index(ar-1,ac-1))
        self.setShowGrid(tab.gridlines)
        self.init_objects()
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(lambda p:sheet_plus.menu(self,p))
        wrap_styles={i for i,s in enumerate(editor.book.appearances) if s.get('wrap')}
        if wrap_styles:
            for r in {valid_addr(addr)[0] for addr,s in tab.styles.items() if s in wrap_styles}:
                if r not in tab.heights and r not in tab.hidden_rows:self.resizeRowToContents(r-1)
        from .sheet_freeze import install
        model.ensure(min(1048576,max(ar,tab.frozen[0]+2)),min(16384,max(ac,tab.frozen[1]+2)))
        install(self)
        self.viewport().installEventFilter(editor.picker)
        for frozen,_,_ in self.pinned:frozen.viewport().installEventFilter(editor.picker)
        def grow(scroll, vertical):
            if scroll.maximum()>0 and scroll.value()>=scroll.maximum():
                model.ensure(min(1048576,model.rows+150) if vertical else model.rows,
                             model.cols if vertical else min(16384,model.cols+26))
        for bar,vertical in ((self.verticalScrollBar(),True),(self.horizontalScrollBar(),False)):
            bar.valueChanged.connect(lambda _,s=bar,v=vertical:grow(s,v))

    def scrollTo(self,index,hint=QAbstractItemView.EnsureVisible):
        if not getattr(self,'pinned',None) or not index.isValid():
            return super().scrollTo(index,hint)
        rows,cols=self.editor.book.sheets[self.model().name].frozen
        from .sheet_freeze import extents
        fw,fh=extents(self)
        if not fw:cols=0
        if not fh:rows=0
        # QTableView.scrollTo() temporarily moves a pinned axis to zero.
        # This hides the overlay with keyboard focus during the mouse press,
        # sending a spurious Tab to the main grid and editing the next cell.
        # Calculate the final offsets first and move each free axis only once.
        if hint!=QAbstractItemView.EnsureVisible and index.row()>=rows and index.column()>=cols:
            super().scrollTo(index,hint)
        for header,bar,pos,frozen,size,span in (
            (self.horizontalHeader(),self.horizontalScrollBar(),index.column(),cols,
             self.viewport().width(),self.columnSpan(index.row(),index.column())),
            (self.verticalHeader(),self.verticalScrollBar(),index.row(),rows,
             self.viewport().height(),self.rowSpan(index.row(),index.column()))):
            if pos<frozen or not size:
                continue
            edge=header.sectionPosition(frozen) if frozen else 0
            start=header.sectionPosition(pos)
            end=header.sectionPosition(pos+span) if pos+span<header.count() else header.length()
            if edge<0 or edge>=size or start<0:
                continue
            if start<bar.value()+edge or end-start>=size-edge:
                bar.setValue(start-edge)
            elif end>bar.value()+size:
                bar.setValue(end-size)
        from .sheet_freeze import arrange
        arrange(self)

    def resizeEvent(self,event):
        super().resizeEvent(event)
        from .sheet_freeze import arrange
        arrange(self)

    def keyPressEvent(self, event):
        # A mouse wheel can move the selection out of view without changing it.
        # Bring it back before Qt creates the editor at the old coordinates.
        typing_key=event.key()==Qt.Key_F2 or (event.text() and event.text().isprintable()
                    and not event.modifiers()&Qt.ControlModifier)
        if typing_key and self.pinned and self.state()!=QAbstractItemView.EditingState:
            index=self.currentIndex()
            rows,cols=self.editor.book.sheets[self.model().name].frozen
            if index.column()<cols:self.horizontalScrollBar().setValue(0)
            if index.row()<rows:self.verticalScrollBar().setValue(0)
            self.scrollTo(index)
        if event.text()=='=' and not event.modifiers()&Qt.ControlModifier and self.state()!=QAbstractItemView.EditingState:
            from .sheet_point import typing
            typing(self);return
        if event.modifiers() in (Qt.ControlModifier,Qt.ControlModifier|Qt.ShiftModifier) and event.key() in (Qt.Key_Left,Qt.Key_Right,Qt.Key_Up,Qt.Key_Down):
            self.editor.perform(lambda:sheet_plus.go(self,event))
            return
        if event.key()==Qt.Key_Escape and getattr(QApplication.instance(),'wallfice_cut',None):
            QApplication.instance().wallfice_cut=None;self.editor.status.setText("Anulowano przenoszenie.");return
        handlers=((QKeySequence.Cut,lambda:sheet_plus.cut(self.editor)),(QKeySequence.Copy,self.editor.copy),(QKeySequence.Paste,self.editor.paste),
                  (QKeySequence.Undo,lambda:self.editor.history(False)),(QKeySequence.Redo,lambda:self.editor.history(True)))
        for key, fn in handlers:
            if event.matches(key):
                self.editor.perform(fn)
                return
        if event.key() in (Qt.Key_Delete, Qt.Key_Backspace) and self.state() != QAbstractItemView.EditingState:
            self.editor.perform(self.editor.clear_selection)
            return
        if event.modifiers()==Qt.ControlModifier and event.key() in (Qt.Key_Home,Qt.Key_End):
            model=self.model()
            tab=self.editor.book.sheets[model.name]
            addr='A1' if event.key()==Qt.Key_Home else address(tab.last_row-1,tab.last_col-1)
            self.editor.focus_cell(model.name,addr)
            return
        super().keyPressEvent(event)


class SheetEditor(QDialog):
    def __init__(self, office, draft, note=''):
        super().__init__(office.w)
        self.office, self.store, self.project = (office, office.w.store, office.w.project)
        self.draft = draft
        self.excel_files = {}
        self.rebuilding = True
        self.setObjectName('sheetOffice')
        bind_theme(self,sheet_ribbon.STYLE,True)
        self.setWindowFlags(self.windowFlags() | Qt.WindowMaximizeButtonHint)
        self.resize(1160, 740)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(8,8,8,8)
        outer.setSpacing(5)
        header = QFrame()
        header.setObjectName('sheetTitle')
        bar = QHBoxLayout(header)
        bar.setContentsMargins(10,4,10,4)
        bar.setSpacing(6)
        outer.addWidget(header)
        self.title = QLabel()
        badge=QLabel("XLSX")
        from .design import studio
        studio.badge(badge,"xlsx")
        bar.addWidget(badge)
        from PySide6.QtWidgets import QSizePolicy
        self.title.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        bar.addWidget(self.title,1)
        self.save_button=self.button(bar,'Zapisz',self.save_file)
        self.save_button.setObjectName('saveLocal')
        self.download_button = self.button(bar,'Zapisz jako…',self.download)
        self.back = self.button(bar, 'Cofnij', lambda: self.history(False))
        self.forward = self.button(bar, 'Ponów', lambda: self.history(True))
        from .edit_actions import bind
        bind(self,dict(save=self.save_button,save_as=self.download_button,undo=self.back,redo=self.forward))
        from .word_icons import glyph
        for button,icon in [(self.save_button,'Save'),(self.back,'Undo2'),(self.forward,'Redo2'),(self.download_button,'SaveAs')]:
            from .design.theme import mark
            mark(button,icon,True)
        from . import commands_local
        search=self.button(bar,'Polecenia',lambda:commands_local.search(self))
        search.setIcon(glyph("Search","#18593f"))
        commands_local.setup(self,search)
        search.hide()
        from . import file_search
        find=self.button(bar,'Szukaj w pliku',lambda:file_search.open_search(self,"xlsx"))
        file_search.shortcut(self,"xlsx",find)
        self.ribbon = sheet_ribbon.Ribbon(self)
        outer.addWidget(self.ribbon)
        line = QHBoxLayout()
        outer.addLayout(line)
        self.addr = QLineEdit()
        self.addr.setMaximumWidth(95)
        self.addr.setPlaceholderText('A1 lub A1:C5')
        self.addr.setToolTip('Adres lub zakres (Ctrl+G)')
        self.addr.returnPressed.connect(lambda: self.perform(self.jump))
        line.addWidget(self.addr)
        from .formula_lab import wizard
        fx=QPushButton('ƒx');fx.setToolTip('Pomocnik formuł · odwołania i wynik przed wpisaniem')
        fx.setAccessibleName('Pomocnik formuł');fx.setMaximumWidth(45);fx.setAutoDefault(False)
        fx.clicked.connect(lambda _:self.perform(lambda:wizard(self)));line.addWidget(fx)
        self.formula = QLineEdit()
        sheet_plus.bind(self)
        from .sheet_point import Picker
        self.picker=Picker(self)
        self.formula.setPlaceholderText('Wartość lub formuła')
        self.pending_bar = None
        self.formula.textEdited.connect(self.bar_edited)
        self.formula.editingFinished.connect(lambda: self.perform(self.commit_bar))
        self.formula.returnPressed.connect(lambda: self.perform(self.apply_bar))
        line.addWidget(self.formula, 1)
        self.button(line, 'Wpisz', self.apply_bar)
        from .formula_tools import Assist
        self.assist=Assist(self,line)
        self.tabs = QTabWidget()
        self.tabs.setObjectName('sheetTabs')
        self.tabs.setTabPosition(QTabWidget.South)
        from . import sheet_commands
        plus=QPushButton('+')
        plus.setAccessibleName('Dodaj arkusz');plus.setToolTip('Dodaj arkusz');plus.setAutoDefault(False)
        plus.clicked.connect(lambda _:self.perform(self.add_tab))
        self.tabs.setCornerWidget(plus,Qt.BottomRightCorner)
        self.tabs.tabBarDoubleClicked.connect(lambda i:self.perform(lambda:sheet_commands.sheet_tab(self,'rename')) if i>=0 else None)
        tabs=self.tabs.tabBar()
        tabs.setContextMenuPolicy(Qt.CustomContextMenu)
        def tab_menu(point):
            from PySide6.QtWidgets import QMenu
            i=tabs.tabAt(point)
            if i>=0:self.tabs.setCurrentIndex(i)
            menu=QMenu(self)
            for title,fn in [('Dodaj arkusz',self.add_tab),('Zmień nazwę',lambda:sheet_commands.sheet_tab(self,'rename')),
                             ('Ukryj arkusz',lambda:sheet_commands.sheet_tab(self,'hide')),('Odkryj arkusz…',lambda:sheet_commands.sheet_tab(self,'show'))]:
                menu.addAction(title,lambda checked=False,fn=fn:self.perform(fn))
            menu.exec(tabs.mapToGlobal(point))
        tabs.customContextMenuRequested.connect(tab_menu)
        outer.addWidget(self.tabs, 1)
        self.tabs.currentChanged.connect(lambda *_: self.update_bar())
        self.command_panel = QFrame()
        command = QHBoxLayout(self.command_panel)
        outer.addWidget(self.command_panel)
        self.prompt = QLineEdit()
        self.prompt.setPlaceholderText('Polecenie do arkusza')
        self.prompt.returnPressed.connect(lambda: self.perform(self.command))
        command.addWidget(self.prompt, 1)
        self.button(command, 'Wykonaj', self.command)
        positions=QHBoxLayout()
        outer.addLayout(positions)
        self.insert_line = self.button(positions, 'Dodaj pozycję', self.add_position)
        self.share_project = self.button(positions, 'Prezentacja, strona i dokumenty…', self.project_files)
        self.proof = self.button(positions, 'Pokaż źródło pozycji', self.source)
        self.status = label('')
        foot = QHBoxLayout()
        outer.addLayout(foot)
        foot.addWidget(self.status,1)
        self.stats = QLabel()
        self.stats.setObjectName('sheetStats')
        foot.addWidget(self.stats)
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(lambda: self.perform(self.flush))
        studio.compact(self,outer,'xlsx')
        self.rebuild(draft, note)
        self.desktop_timer=QTimer(self)

    def resizeEvent(self,event):
        super().resizeEvent(event)
        layout=self.layout()
        if layout is not None:
            tight=event.size().height()<490
            if tight!=getattr(self,'_tight_sheet',False):
                self._tight_sheet=tight
                margin=1 if tight else 8
                layout.setContentsMargins(8,margin,8,margin)
                layout.setSpacing(2 if tight else 5)

    def perform(self, fn):
        try:
            result = fn()
            return result is not False
        except ERRORS as exc:
            self.status.setText('Arkusz · ' + str(exc))
            return False

    def button(self, layout, text, action):
        b = QPushButton(text)
        b.setAutoDefault(False)
        b.clicked.connect(lambda _: self.perform(action))
        layout.addWidget(b)
        return b

    def rebuild(self, draft, note=''):
        self.timer.stop()
        self.rebuilding = True
        previous={}
        if self.draft.id==draft.id:
            for i in range(self.tabs.count()):
                widget=self.tabs.widget(i)
                idx=widget.currentIndex()
                if idx.isValid():previous[self.tabs.tabText(i)]=address(idx.row(),idx.column())
        self.tabs.blockSignals(True)
        while self.tabs.count():
            w = self.tabs.widget(0)
            self.tabs.removeTab(0)
            w.deleteLater()
        if draft.id!=self.draft.id: self.recording=None
        self.draft, self.book = (draft, draft.book)
        self.download_button.setText("Zapisz jako…")
        from wallfice.sheets.estimate import CATEGORIES
        self.is_estimate=("Podsumowanie" in self.book.sheets and all(
            category in self.book.sheets and self.book.raw(category,"A4")[1]=="Pozycja"
            and self.book.raw(category,"H4")[1]=="Wlicz" for category in CATEGORIES))
        self.insert_line.setVisible(self.is_estimate)
        self.proof.setVisible(self.is_estimate)
        self.share_project.setVisible(self.is_estimate)
        for name, tab in self.book.sheets.items():
            if tab.visible:
                view=Grid(self,name)
                self.tabs.addTab(view,name)
                if name in previous:
                    r,c=valid_addr(previous[name]);view.model().ensure(r,c)
                    view.setCurrentIndex(view.model().index(r-1,c-1))
        for i in range(self.tabs.count()):
            if self.tabs.tabText(i)==self.book.active_sheet:
                self.tabs.setCurrentIndex(i)
                break
        self.tabs.blockSignals(False)
        self.rebuilding = False
        self.title.setText(draft.title)
        self.setWindowTitle('Arkusz · ' + draft.title)
        if self.book.macro:
            note = 'XLSM · Makra nie są uruchamiane. Zachowaj oryginał. ' + (note or '')
        self.status.setText(note or ('Skoroszyt z obiektami osadzonymi.' if self.book.extended else 'Kopia robocza zapisana w projekcie.'))
        self.update_bar()

    def current(self):
        view = self.tabs.currentWidget()
        if not view:
            return (None, None, None)
        idx = view.currentIndex()
        addr = address(idx.row(), idx.column()) if idx.isValid() else 'A1'
        return (view, view.model().name, addr)

    def update_bar(self):
        view, name, addr = self.current()
        if self.rebuilding or not view or not hasattr(self, 'book'):
            return
        self.addr.setText(addr)
        if not self.pending_bar:
            self.formula.setText(entry_text(self.book,name,addr))
            from .formula_tools import POSSIBLE
            self.assist.conv.setVisible(bool(POSSIBLE.fullmatch(self.formula.text())))
            self.formula.setAccessibleName('Wartość komórki '+str(name)+' '+str(addr))
        self.back.setEnabled(bool(self.book.undo_stack))
        self.forward.setEnabled(bool(self.book.redo_stack))
        self.ribbon.refresh()
        self.selection_changed()
        if hasattr(self, 'proof'):
            self.proof.setEnabled(self.is_estimate and bool(self.book.raw(name, 'M' + str(valid_addr(addr)[0]))[1]) and (valid_addr(addr)[0] >= 5))

    def finish_cell(self):
        node=QApplication.focusWidget()
        while node and node is not self:
            if isinstance(node,QTableView) and node.state()==QAbstractItemView.EditingState:
                node.setFocus()
                break
            node=node.parentWidget()

    def selection_changed(self):
        if not self.rebuilding and hasattr(self,'stats'):
            sheet_ribbon.summary(self)

    def focus_cell(self, name, addr):
        r, c = valid_addr(addr)
        for i in range(self.tabs.count()):
            view = self.tabs.widget(i)
            if view.model().name == name:
                self.tabs.setCurrentIndex(i)
                view.model().ensure(r, c)
                idx = view.model().index(r - 1, c - 1)
                view.setCurrentIndex(idx)
                view.scrollTo(idx)
                self.update_bar()
                return

    def jump(self):
        from openpyxl.utils.cell import range_boundaries
        name = self.current()[1]
        text = self.addr.text().strip().upper().replace('$','')
        ends = text.split(':')
        if len(ends)>2:
            raise ValueError('Podaj adres lub zakres, np. B2:D8.')
        for addr in ends:
            valid_addr(addr)
        self.focus_cell(name,ends[0])
        if len(ends)==2:
            c,r,cc,rr = range_boundaries(text)
            sheet_ribbon.select(self.current()[0],(min(r,rr),min(c,cc),max(r,rr),max(c,cc)))
        self.current()[0].setFocus()

    def changed(self):
        for i in range(self.tabs.count()):
            grid=self.tabs.widget(i)
            grid.images={k:v for k,v in grid.images.items() if k[1:]==(0,0)}
            model=grid.model()
            tab = self.book.sheets[model.name]
            model.ensure(tab.last_row, tab.last_col)
            model.dataChanged.emit(model.index(0, 0), model.index(model.rows - 1, model.cols - 1))
        self.update_bar()
        self.status.setText('Zmieniono arkusz…')
        self.timer.start(350)

    def enter(self,name,addr,text):
        styles={}
        raw=entry(self.book,name,addr,text,styles)
        return self.edit_styled(name,{(name,addr):raw},styles)

    def edit(self, values):
        if self.book.set_cells(values):
            if self.recording is not None:
                for (sheet,addr),v in values.items():
                    self.recording[sheet,addr]=(sheet,addr,v)
            self.changed()
        return True

    def history(self, redo):
        self.finish_cell()
        self.commit_bar()
        active = self.current()[1]
        previous = set(self.book.sheets)
        stack=self.book.redo_stack if redo else self.book.undo_stack
        package=bool(stack and isinstance(stack[-1],tuple) and stack[-1][0]=="package")
        if self.book.history(redo):
            if package or previous != set(self.book.sheets):
                self.rebuild(self.draft)
                if active in self.book.sheets:
                    self.focus_cell(active, 'A1')
            self.changed()

    def bar_edited(self, text):
        _, name, addr = self.current()
        self.pending_bar = (name, addr, text)
        self.picker.repaint()

    def commit_bar(self):
        self.picker.finish()
        if self.pending_bar:
            name, addr, text = self.pending_bar
            self.enter(name,addr,text)
            self.pending_bar = None
            self.update_bar()

    def apply_bar(self):
        if self.pending_bar:
            self.commit_bar()
        else:
            _, name, addr = self.current()
            self.enter(name,addr,self.formula.text())
        self.tabs.currentWidget().setFocus()

    def flush(self):
        self.commit_bar()
        self.timer.stop()
        self.draft.save()
        self.title.setText(self.draft.title)
        self.status.setText('Zapisano w projekcie · ' + self.draft.title)

    def switch(self, draft):
        self.flush()
        self.rebuild(draft)

    def new(self):
        if getattr(self,"tabhost",None) is not None:
            self.finish_cell()
            self.flush()
            return show(self.office,fresh=True)
        self.switch(Draft.create(self.store,self.project,'Nowy arkusz',blank_bytes()))

    def choose_draft(self):
        rows = self.store.db.execute('SELECT id,title FROM sheet_drafts WHERE project=? ORDER BY id DESC', (self.project,)).fetchall()
        choices={f"{r['title']}  ·  #{r['id']}":r["id"] for r in rows}
        name, ok = QInputDialog.getItem(self, 'Moje arkusze', 'Arkusze w projekcie', list(choices), 0, False)
        if ok:
            self.flush()
            if getattr(self,'tabhost',None) is not None:
                return self.office.simple.open_saved("xlsx",choices[name])
            self.rebuild(Draft.open(self.store, self.project, choices[name]))

    def open_file(self):
        path, _ = QFileDialog.getOpenFileName(self, 'Otwórz skoroszyt', '', 'Arkusz (*.xlsx *.xlsm)')
        if path:
            if getattr(self,'tabhost',None) is not None and getattr(self.office.w,'dom',None):
                self.finish_cell()
                self.flush()
                return self.office.w.dom.editor(path)
            p = Path(path)
            if p.stat().st_size > LIMIT:
                raise ValueError('Limit wynosi 64 MB.')
            data=p.read_bytes()
            draft=Draft.create(self.store,self.project,p.stem,data)
            from hashlib import sha256
            sheet_save.bind(draft,p,sha256(data).hexdigest())
            self.switch(draft)

    def add_tab(self):
        name, ok = QInputDialog.getText(self, 'Nowa zakładka', 'Nazwa zakładki')
        if ok:
            name = self.book.add_sheet(name)
            n = self.tabs.addTab(Grid(self, name), name)
            self.tabs.setCurrentIndex(n)
            self.changed()

    def save_file(self):
        return sheet_save.save(self)

    def download(self):
        return sheet_save.save(self,choose=True)

    def rect(self):
        view, _, _ = self.current()
        ranges = view.selectionModel().selection()
        if len(ranges) != 1:
            raise ValueError('Zaznacz jeden prostokątny zakres.')
        area = ranges[0]
        if area.height() * area.width() > 50000:
            raise ValueError('Jednorazowo można skopiować lub zmienić 50 000 komórek.')
        return area

    def copy(self):
        area = self.rect()
        _, name, _ = self.current()
        buffer = StringIO(newline='')
        write = csv.writer(buffer, delimiter='\t', lineterminator='\n')
        rows = []
        for r in range(area.top(), area.bottom() + 1):
            values = []
            displayed = []
            for c in range(area.left(), area.right() + 1):
                addr = address(r, c)
                values.append((self.book.raw(name, addr),self.book.sheets[name].styles.get(addr,0)))
                displayed.append(self.book.display(name, addr))
            rows.append(values)
            write.writerow(displayed)
        app = QApplication.instance()
        if not hasattr(app, 'wallfice_range'):
            app.wallfice_range = None
            def forget():
                app.wallfice_range=None
                app.wallfice_values=None
                app.wallfice_cut=None
            app.clipboard().dataChanged.connect(forget)
        text = buffer.getvalue()
        app.clipboard().setText(text)
        app.wallfice_range = (text, area.top(), area.left(), rows, self.book.style_token)

        cached=[]
        for i,row in enumerate(rows):
            line=[]
            for j,(raw,_) in enumerate(row):
                if raw[0]=='formula':
                    addr=address(area.top()+i,area.left()+j)
                    try:
                        val=self.book.value(name,addr)
                        raw=('bool',val) if isinstance(val,bool) else ('number',float(val)) if isinstance(val,(Decimal,int,float)) else BLANK if val is None else ('text',str(val))
                    except ValueError:
                        raw=None  # Unsupported and erroneous results must never become constants.
                line.append(raw)
            cached.append(line)
        app.wallfice_values=(app.wallfice_range,cached)

    def paste(self):
        if sheet_plus.move_cut(self):return
        view, name, addr = self.current()
        top, left = valid_addr(addr)
        app = QApplication.instance()
        text = app.clipboard().text()
        copied = getattr(app, 'wallfice_range', None)
        internal = copied is not None and copied[0] == text
        if internal:
            _, sr, sc, rows, token = copied
        else:
            rows = list(csv.reader(StringIO(text, newline=''), delimiter='\t'))
        if sum(map(len, rows)) > 50000:
            raise ValueError('Limit wklejania wynosi 50 000 komórek.')
        values = {}
        styles = {}
        for i, row in enumerate(rows):
            for j, item in enumerate(row):
                target = address(top + i - 1, left + j - 1)
                if internal:
                    (kind, v),style = item
                    if token==self.book.style_token:
                        styles[target] = style
                    if kind == 'formula':
                        try:
                            v = Translator(v, origin=address(sr + i, sc + j)).translate_formula(target)
                        except TranslatorError:
                            v="=#REF!"
                    value = (kind, v)
                else:
                    value = entry(self.book,name,target,item,styles)
                values[name, target] = value
        self.edit_styled(name,values,styles)

    def replace_drawing(self,data,index,location=None):
        view,name,addr=self.current()
        scroll=view.verticalScrollBar().value(),view.horizontalScrollBar().value()
        self.book.replace_package(data)
        self.rebuild(self.draft)
        self.focus_cell(name,location or addr)
        grid=self.current()[0]
        if location is None:
            grid.verticalScrollBar().setValue(scroll[0])
            grid.horizontalScrollBar().setValue(scroll[1])
        grid.object_id=index
        self.changed()
        grid.viewport().update()

    def edit_styled(self,name,values,styles):
        from wallfice.sheets.rules import enforce
        for (page,addr),v in values.items():enforce(self.book.sheets[page],addr,v)
        styles = {a:v for a,v in styles.items() if self.book.sheets[name].styles.get(a,0)!=v}
        if not styles:
            return self.edit(values)
        from wallfice.sheets.appearance import paste_with_styles
        active = self.current()[2]
        data = paste_with_styles(self.book,name,values,styles)
        self.book.replace_package(data)
        if self.recording is not None:
            for (sheet,addr),v in values.items():
                self.recording[sheet,addr] = (sheet,addr,v)
        if any(isinstance(v,int) for v in styles.values()):
            self.rebuild(self.draft)
            self.focus_cell(name,active)
        self.changed()
        return True

    def clear_selection(self):
        area = self.rect()
        name = self.current()[1]
        self.edit({(name, address(r, c)): BLANK for r in range(area.top(), area.bottom() + 1) for c in range(area.left(), area.right() + 1)})

    def project_files(self):
        from .design.project import open_project
        w = self.office.w
        if w.project != self.draft.project or w.store is not self.store:
            raise ValueError("Wróć do projektu, do którego należy ten arkusz.")
        self.finish_cell()
        self.flush()
        open_project(self, w, sheet=self)

    def add_position(self):
        from wallfice.sheets.estimate import CATEGORIES, add_position
        dlg = QDialog(self)
        dlg.setWindowTitle('Dodaj pozycję kosztorysu')
        form = QFormLayout(dlg)
        category = QComboBox()
        category.addItems(CATEGORIES)
        current = self.current()[1]
        if current in CATEGORIES:
            category.setCurrentText(current)
        form.addRow('Zakładka', category)
        fields = []
        for title, default in (('Nazwa', ''), ('Ilość', ''), ('Jednostka', ''), ('Cena jednostkowa', ''), ('Waluta', 'PLN')):
            field = QLineEdit(default)
            form.addRow(title, field)
            fields.append(field)
        basis = QComboBox()
        basis.addItems(['nieokreślona', 'netto', 'brutto'])
        form.addRow('Rodzaj ceny', basis)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        form.addRow(buttons)
        buttons.accepted.connect(dlg.accept)
        buttons.rejected.connect(dlg.reject)
        if dlg.exec() == QDialog.Accepted:
            values = [f.text().strip() for f in fields]
            values[-1] = values[-1].upper()
            name = category.currentText()
            edits, row = add_position(self.book, name, *values, basis.currentText())
            self.edit(edits)
            self.focus_cell(name, 'A' + str(row))

    def command(self):
        text = self.prompt.text().strip()
        if not text:
            return
        from wallfice.office import desk_commands as desk,quotes
        normalized=fold(text)
        task=desk.plan(text)
        if "wykres" in normalized and "najdrozsz" not in normalized:
            sheet_tools.range_action(self,"chart")
        elif "przestawn" in normalized:
            sheet_tools.range_action(self,"pivot")
        elif "bled" in normalized or "audyt" in normalized:
            sheet_tools.audit(self)
        elif "sprawdz cen" in normalized:
            sheet_tools.review(self)
        elif task and task.kind=="ambiguous":
            raise ValueError("Wpisz jedną dodatnią ilość, np. 1 200 palet.")
        elif task and task.kind=="estimate" and not normalized.startswith(("ustaw","zmien","wpisz")):
            self.flush()
            if quotes.bundle_requested(text):
                from .quote import prepare_quote
                prepare_quote(self.office,text,task)
            else:
                _,ident=desk.create(self.store,self.project,task)
                self.rebuild(Draft.open(self.store,self.project,ident),"Nowy kosztorys z projektu")
        elif 'najdrozsz' in fold(text):
            sheet_tools.top5(self)
        elif 'ofert' in fold(text) and ('klient' in fold(text) or 'kosztorys' in fold(text)):
            sheet_tools.offer(self)
        elif 'kosztorys' in text.casefold() and (not text.casefold().startswith(('ustaw', 'zmień', 'zmien', 'wpisz'))):
            self.flush()
            draft, note = estimate_draft(self.store, self.project, text)
            self.rebuild(draft, note)
        else:
            edits = edit_command(self.book, self.current()[1], text)
            self.edit(edits)
            self.focus_cell(*next(iter(edits)))
        self.prompt.clear()

    def source(self):
        from .today import source
        _, name, addr = self.current()
        row = str(valid_addr(addr)[0])
        digest = self.book.raw(name, 'M' + row)[1]
        idx = self.book.raw(name, 'N' + row)[1]
        r = self.store.db.execute('SELECT id,name FROM sources WHERE hash=? AND project=?', (digest, self.project)).fetchone()
        if not r or not isinstance(idx, int) or idx < 0:
            raise ValueError('Źródło jest niedostępne w tym projekcie.')
        doc = self.store.source(r['id'])
        if idx >= len(doc['parts']):
            raise ValueError('Fragment źródła jest niedostępny.')
        part = doc['parts'][idx]
        source(self.office, Entry(r['id'], idx, r['name'], part['label'], str(self.book.raw(name, 'L' + row)[1] or ''), []))

    def done(self, result):
        if getattr(self,"tabhost",None):
            self.tabhost.close_at(self.tabhost.indexOf(self))
            return
        self.finish_cell()
        if self.formula.isModified() and self.formula.hasFocus() and (not self.perform(self.apply_bar)):
            return
        if self.perform(self.flush):
            super().done(result)


def show(office, query='', path=None, *, require_rows=False, fresh=False):
    store, p = (office.w.store, office.w.project)
    note = ''
    try:
        if path is not None:
            path = Path(path)
            if path.stat().st_size > LIMIT:
                raise ValueError('Limit wynosi 64 MB.')
            data=path.read_bytes()
            draft=Draft.create(store,p,path.stem,data)
            from hashlib import sha256
            sheet_save.bind(draft,path,sha256(data).hexdigest())
        elif fresh:
            draft = Draft.create(store, p, 'Nowy arkusz', blank_bytes())
        elif query:
            draft, note = estimate_draft(store, p, query, require_rows=require_rows)
        else:
            last = store.db.execute('SELECT id FROM sheet_drafts WHERE project=? ORDER BY id DESC LIMIT 1', (p,)).fetchone()
            draft = Draft.open(store, p, last[0]) if last else Draft.create(store, p, 'Nowy arkusz', blank_bytes())
        dialog = SheetEditor(office, draft, note)
        from .desktop import present
        present(office,dialog)
        return True
    except ERRORS as exc:
        QMessageBox.warning(office.w, 'Arkusz Wallfice', str(exc))
        return False

def show_ranking(office):
    store,p=office.w.store,office.w.project
    rows=store.db.execute("SELECT id FROM sheet_drafts WHERE project=? ORDER BY id DESC",(p,))
    for row in rows:
        try:
            draft=Draft.open(store,p,row[0])
            if "Podsumowanie" not in draft.book.sheets or "Robocizna" not in draft.book.sheets:
                continue
            dlg=SheetEditor(office,draft)
            QTimer.singleShot(0,lambda:dlg.perform(lambda:sheet_tools.top5(dlg)))
            dlg.exec()
            dlg.deleteLater()
            return
        except ERRORS as exc:
            QMessageBox.warning(office.w,"Ranking",str(exc))
            return
    QMessageBox.information(office.w,"Ranking","Najpierw utwórz kosztorys projektu.")
