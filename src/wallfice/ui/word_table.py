"""Edit Word table cells in a grid, including merged cells."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QTableWidget,QTableWidgetItem,QAbstractItemView
from docx.table import Table
from docx.oxml.ns import qn
from wallfice.editors import word
from .word_canvas import joinable


class TableGrid(QTableWidget):
    def __init__(self,editor):
        super().__init__(editor)
        self.editor=editor
        self.table_no=0
        self.setAlternatingRowColors(True)
        self.setSelectionMode(QAbstractItemView.ContiguousSelection)
        self.itemChanged.connect(lambda item:editor.safe(lambda:self.apply(item)))

    def fill(self):
        e=self.editor
        nodes=list(e.doc.element.body.iter(qn('w:tbl')))
        self.blockSignals(True)
        try:
            self.clear()
            self.clearSpans()
            if not nodes:
                self.setRowCount(0)
                self.setColumnCount(0)
                return
            para=e.paras[e.current_index] if 0<=e.current_index<len(e.paras) else None
            active=next((v for v in para._p.iterancestors() if v.tag==qn('w:tbl')),None) if para else None
            self.table_no=nodes.index(active) if active in nodes else min(self.table_no,len(nodes)-1)
            tab=Table(nodes[self.table_no],e.doc._body)
            if len(tab.rows)*len(tab.columns)>20000:
                raise ValueError('Tabela ma ponad 20 000 pól. Możesz edytować tekst bezpośrednio w dokumencie.')
            self.setRowCount(len(tab.rows))
            self.setColumnCount(len(tab.columns))
            positions={}
            for r,row in enumerate(tab.rows):
                for c in [*range(row.grid_cols_before), *range(self.columnCount()-row.grid_cols_after,self.columnCount())]:
                    blank=QTableWidgetItem()
                    blank.setFlags(Qt.NoItemFlags)
                    self.setItem(r,c,blank)
                for c,cell in enumerate(row.cells,start=row.grid_cols_before):
                    positions.setdefault(cell._tc,[]).append((r,c))
            paras={p._p:i for i,p in enumerate(e.paras)}
            for tc,cells in positions.items():
                r,c=cells[0]
                indexes=[paras[v] for v in tc if v.tag==qn('w:p') and v in paras]
                item=QTableWidgetItem('\n'.join(word.text(e.paras[i]) for i in indexes))
                if len(indexes)==1 and joinable(e.paras[indexes[0]]) and tc.find(qn('w:tbl')) is None:
                    item.setData(Qt.UserRole,indexes[0])
                else:item.setFlags(item.flags() & ~Qt.ItemIsEditable)
                shade=tc.find("./"+qn("w:tcPr")+"/"+qn("w:shd"))
                if shade is not None:
                    from PySide6.QtGui import QColor
                    col=QColor("#"+shade.get(qn("w:fill"),""))
                    if col.isValid():
                        item.setBackground(col)
                self.setItem(r,c,item)
                rr,cc=cells[-1]
                if (r,c)!=(rr,cc):self.setSpan(r,c,rr-r+1,cc-c+1)
            self.resizeColumnsToContents()
            for c in range(self.columnCount()):
                self.setColumnWidth(c,min(350,max(105,self.columnWidth(c))))
            self.resizeRowsToContents()
        finally:self.blockSignals(False)

    def apply(self,item):
        index=item.data(Qt.UserRole)
        if index is None:return
        e=self.editor
        doc=word.load(e.draft.data)
        if word.text(word.paragraphs(doc)[index])==item.text():return
        word.edit(doc,index,item.text(),e.track.isChecked())
        try:
            e.draft.change(word.saved(doc))
        finally:
            e.refresh(index)


def selected_operation(e,operation,value=None):
    """Apply a contextual table command to the rectangular grid selection."""
    from PySide6.QtWidgets import QColorDialog
    from wallfice.editors.word_features import node
    grid=e.table_grid
    if e.views.currentIndex()==2:
        selections=grid.selectedRanges()
        if not selections or not grid.rowCount():
            raise ValueError("Zaznacz komórki tabeli.")
        rect=selections[0]
        top,bottom,left,right=rect.topRow(),rect.bottomRow(),rect.leftColumn(),rect.rightColumn()
        tid=grid.table_no
    else:
        from .word_flow import TABLE_ID
        cur=e.edit.textCursor()
        table=cur.currentTable()
        if not table:
            raise ValueError("Kliknij w tabelę lub zaznacz jej komórki.")
        tid=table.format().property(TABLE_ID)
        top,nrows,left,ncols=cur.selectedTableCells()
        if top<0:
            cell=table.cellAt(cur)
            top,nrows,left,ncols=cell.row(),cell.rowSpan(),cell.column(),cell.columnSpan()
        bottom,right=top+nrows-1,left+ncols-1
    if operation=="fill":
        color=QColorDialog.getColor(parent=e,title="Cieniowanie komórek")
        if not color.isValid():
            return
        value=color.name()[1:].upper()
    def apply(doc):
        table=Table(list(doc.element.body.iter(qn("w:tbl")))[tid],doc._body)
        if any(row.grid_cols_before or row.grid_cols_after for row in table.rows):
            raise ValueError("Tabela zawiera pominięte pola siatki. Możesz edytować treść poszczególnych komórek.")
        if operation=="merge":
            if top==bottom and left==right:
                raise ValueError("Zaznacz co najmniej dwie komórki.")
            table.cell(top,left).merge(table.cell(bottom,right))
        elif operation=="fill":
            seen=set()
            for r in range(top,bottom+1):
                for c in range(left,right+1):
                    tc=table.cell(r,c)._tc
                    if tc in seen:
                        continue
                    seen.add(tc)
                    props=tc.get_or_add_tcPr()
                    old=props.find(qn("w:shd"))
                    if old is not None:
                        props.remove(old)
                    props.insert_element_before(node("shd",val="clear",fill=value),"w:noWrap","w:tcMar","w:vAlign")
        elif operation=="style":
            table.style=value
        elif operation=="header":
            props=table.rows[0]._tr.get_or_add_trPr()
            old=props.find(qn("w:tblHeader"))
            if old is None:
                props.append(node("tblHeader",val="1"))
            else:
                props.remove(old)
        elif operation=="align":
            table.alignment=value
        elif operation in ("delete_row","delete_column"):
            if any(True for k in ("vMerge","gridSpan") for _ in table._tbl.iter(qn("w:"+k))):
                raise ValueError("Usuwanie wierszy i kolumn wymaga tabeli bez scalonych komórek.")
            if operation=="delete_row":
                if bottom-top+1>=len(table.rows):
                    raise ValueError("Tabela musi zachować przynajmniej jeden wiersz.")
                for row in list(table.rows)[top:bottom+1]:
                    table._tbl.remove(row._tr)
            else:
                if right-left+1>=len(table.columns):
                    raise ValueError("Tabela musi zachować przynajmniej jedną kolumnę.")
                for i in range(right,left-1,-1):
                    for row in table.rows:
                        row._tr.remove(row.cells[i]._tc)
                    table._tbl.tblGrid.remove(table.columns[i]._gridCol)
    e.mutate(apply)
    if e.views.currentIndex()==2 and grid.rowCount() and grid.columnCount():
        grid.setCurrentCell(min(top,grid.rowCount()-1),min(left,grid.columnCount()-1))
