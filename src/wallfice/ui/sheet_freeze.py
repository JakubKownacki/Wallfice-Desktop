"""Pinned worksheet rows and columns share the main grid's data and selection."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QTableView,QFrame,QAbstractItemView,QAbstractItemDelegate
from .sheet_grid import CellBorders
from wallfice.sheets import advanced as x
from wallfice.sheets.book import tag,valid_addr
from wallfice.sheets.grid_actions import coord
from wallfice.sheets.sheet_view import sheet_view,save_sheet

class PinnedView(QTableView):
    def __init__(self,grid):
        super().__init__(grid.viewport())
        self.base=grid
        # The main view is the sole scroll owner. Shared selection otherwise
        # scrolls each small overlay to the new cell, hiding its own headings.
        self.setAutoScroll(False)
        self.setStyleSheet("QTableView#sheetGrid {border: none;}")
        self.setObjectName('sheetGrid')
        self.setFrameShape(QFrame.NoFrame)
        self.setModel(grid.model())
        self.setSelectionModel(grid.selectionModel())
        self.setItemDelegate(CellBorders(self))
        self.setSelectionMode(QAbstractItemView.ContiguousSelection)
        self.setHorizontalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.horizontalHeader().hide();self.verticalHeader().hide()
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setShowGrid(grid.showGrid())
        self.horizontalHeader().setDefaultSectionSize(grid.horizontalHeader().defaultSectionSize())
        self.verticalHeader().setDefaultSectionSize(grid.verticalHeader().defaultSectionSize())
        tab=grid.editor.book.sheets[grid.model().name]
        for c in tab.widths:
            self.setColumnWidth(c-1,grid.columnWidth(c-1))
        for r in tab.heights:
            self.setRowHeight(r-1,grid.rowHeight(r-1))
        for r in tab.hidden_rows:self.hideRow(r-1)
        for lo,hi in tab.hidden_cols:
            for c in range(lo,min(hi,grid.model().cols)+1):self.hideColumn(c-1)
        for row in range(min(grid.model().rowCount(),tab.frozen[0])):
            self.setRowHeight(row,grid.rowHeight(row))
        for c,r,cc,rr in tab.merges[:10000]:
            if grid.rowSpan(r-1,c-1)>1 or grid.columnSpan(r-1,c-1)>1:self.setSpan(r-1,c-1,rr-r+1,cc-c+1)
        grid.horizontalHeader().sectionResized.connect(lambda c,old,new:self.setColumnWidth(c,new))
        grid.verticalHeader().sectionResized.connect(lambda r,old,new:self.setRowHeight(r,new))

    def scrollTo(self,index,hint=QAbstractItemView.EnsureVisible):
        # The shared selection already updates the main view. Only arrange()
        # may change these offsets, including when a delegate opens/closes.
        return

    def closeEditor(self,editor,hint):
        if hint not in (QAbstractItemDelegate.EditNextItem,QAbstractItemDelegate.EditPreviousItem):
            return super().closeEditor(editor,hint)
        # Tab may leave a frozen pane. End the old editor before hiding it,
        # then move the shared cursor once in the main view.
        super().closeEditor(editor,QAbstractItemDelegate.NoHint)
        grid=self.base
        grid.setFocus()
        step=QAbstractItemView.CursorAction.MoveNext if hint==QAbstractItemDelegate.EditNextItem else QAbstractItemView.CursorAction.MovePrevious
        index=grid.moveCursor(step,Qt.NoModifier)
        if index.isValid():
            grid.setCurrentIndex(index)
            grid.scrollTo(index)

    def wheelEvent(self,event):
        self.base.wheelEvent(event)

    def keyPressEvent(self,event):
        if event.text()=='=' and self.state()!=QAbstractItemView.EditingState:
            from .sheet_point import typing
            typing(self);return
        if self.state()!=QAbstractItemView.EditingState and (event.modifiers()&Qt.ControlModifier or event.key() in (Qt.Key_Delete,Qt.Key_Backspace)):
            return self.base.keyPressEvent(event)
        super().keyPressEvent(event)
        # An ignored printable key would bubble to the underlying Grid and
        # open a second, off-screen editor for the same model index.
        if self.state()==QAbstractItemView.EditingState:
            event.accept()

def install(grid):
    rows,cols=grid.editor.book.sheets[grid.model().name].frozen
    grid.pinned=[]
    if not (rows or cols):return
    grid.setHorizontalScrollMode(QAbstractItemView.ScrollPerPixel)
    grid.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
    for pin_row,pin_col in [(True,False),(False,True),(True,True)]:
        if (pin_row and not rows) or (pin_col and not cols):continue
        overlay=PinnedView(grid)
        grid.pinned.append((overlay,pin_row,pin_col))
    grid.horizontalHeader().sectionResized.connect(lambda *_:arrange(grid))
    grid.verticalHeader().sectionResized.connect(lambda *_:arrange(grid))
    grid.horizontalScrollBar().valueChanged.connect(lambda _:arrange(grid))
    grid.verticalScrollBar().valueChanged.connect(lambda _:arrange(grid))
    arrange(grid)

def extents(grid):
    # At high display scaling the frozen title and notes can be taller than
    # the whole viewport. Allow them to scroll away instead of hiding input.
    nr,nc=grid.editor.book.sheets[grid.model().name].frozen
    h,v=grid.horizontalHeader(),grid.verticalHeader()
    width,height=grid.viewport().width(),grid.viewport().height()
    fw=max(0,h.sectionPosition(nc)) if nc else 0
    fh=max(0,v.sectionPosition(nr)) if nr else 0
    if width-fw<max(90,h.sectionSize(nc)):fw=0
    if height-fh<max(60,v.sectionSize(nr)):fh=0
    return fw,fh


def arrange(grid):
    if not getattr(grid,'pinned',None):return
    width,height=grid.viewport().width(),grid.viewport().height()
    fw,fh=extents(grid)
    for view,pr,pc in grid.pinned:
        view.setGeometry(0,0,fw if pc else width,fh if pr else height)
        view.setShowGrid(grid.showGrid())
        # No overlay is needed on an axis until its header actually moves.
        # This also leaves the editor in the first column unobscured.
        show_row = pr and fh>0 and grid.verticalScrollBar().value()>0
        show_col = pc and fw>0 and grid.horizontalScrollBar().value()>0
        visible = show_row and show_col if pr and pc else show_row or show_col
        if not visible and view.hasFocus():
            grid.setFocus()
        view.setVisible(visible)
        view.horizontalScrollBar().setValue(0 if pc else grid.horizontalScrollBar().value())
        view.verticalScrollBar().setValue(0 if pr else grid.verticalScrollBar().value())

def set_freeze(e,kind):
    e.flush()
    view,name,addr=e.current()
    row,col=valid_addr(addr)
    nr,nc={'cell':(row-1,col-1),'row':(1,0),'col':(0,1),'none':(0,0)}[kind]
    if kind=='cell' and nr==nc==0:raise ValueError('Wybierz komórkę poniżej wierszy i na prawo od kolumn do zablokowania.')
    parts,root=x.sheet_parts(e.book,name)
    v=sheet_view(root)
    if v is None:
        save_sheet(root,True,addr,view.showGrid());v=sheet_view(root)
    old=v.find(tag('pane'))
    if old is not None:v.remove(old)
    from lxml import etree as xml
    selected=[s for s in v if s.tag==tag('selection')]
    for s in selected:v.remove(s)
    if nr or nc:
        pane='bottomRight' if nr and nc else 'bottomLeft' if nr else 'topRight'
        node=xml.Element(tag('pane'),topLeftCell=coord(nr+1,nc+1),activePane=pane,state='frozen')
        if nr:node.set('ySplit',str(nr))
        if nc:node.set('xSplit',str(nc))
        v.insert(0,node)
        if nr and nc:
            v.insert(1,xml.Element(tag('selection'),pane='topRight'))
            v.insert(2,xml.Element(tag('selection'),pane='bottomLeft'))
        active=xml.Element(tag('selection'),pane=pane,activeCell=addr,sqref=addr)
    else:
        active=xml.Element(tag('selection'),activeCell=addr,sqref=addr)
    x.insert_ordered(v,active,{'pivotSelection','extLst'})
    e.book.replace_package(x.packed(parts));e.rebuild(e.draft);e.focus_cell(name,addr);e.changed()
