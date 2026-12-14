"""Paragraph ribbon commands and on-page border feedback."""
import json
from PySide6.QtCore import Qt, QPoint, QPointF
from PySide6.QtGui import QColor,QPen,QTextCursor,QTextCharFormat
from PySide6.QtWidgets import QColorDialog
from docx.shared import Cm
from docx.oxml.ns import qn
from wallfice.editors import word
from wallfice.editors import word_paragraph as native
from . import word_commands as command


def change(e,fn):
    command.require_edit(e)
    e.commit()
    c=e.edit.textCursor()
    anchor,pos=c.anchor(),c.position()
    scroll=e.edit.verticalScrollBar().value()
    first=e.edit.document().findBlock(c.selectionStart())
    last=e.edit.document().findBlock(max(c.selectionStart(),c.selectionEnd()-1))
    indexes=[]
    block=first
    while block.isValid():
        i=e.edit.index_for(block)
        if i not in indexes and i<len(e.paras):
            indexes.append(i)
        if block==last:
            break
        block=block.next()
    def apply(doc):
        fn(doc,word.paragraphs(doc),indexes)
    e.mutate(apply)
    c=e.edit.textCursor()
    end=e.edit.document().characterCount()-1
    c.setPosition(min(anchor,end))
    c.setPosition(min(pos,end),QTextCursor.KeepAnchor)
    e.edit.setTextCursor(c)
    e.edit.verticalScrollBar().setValue(scroll)
    e.edit.setFocus()


def borders(e,mode):
    from .word_flow import TABLE_ID
    from docx.table import Table
    c=e.edit.textCursor()
    qt_table=c.currentTable()
    if e.views.currentIndex()==2:
        grid=e.table_grid
        ranges=grid.selectedRanges()
        if not ranges:
            raise ValueError("Zaznacz komórki tabeli.")
        sel=ranges[0]
        bounds=sel.topRow(),sel.leftColumn(),sel.bottomRow(),sel.rightColumn()
        tid=grid.table_no
    elif qt_table:
        cell=qt_table.cellAt(c)
        r,nr,col,nc=c.selectedTableCells()
        bounds=(r,col,r+nr-1,col+nc-1) if r>=0 else (cell.row(),cell.column(),cell.row()+cell.rowSpan()-1,cell.column()+cell.columnSpan()-1)
        tid=qt_table.format().property(TABLE_ID)
    else:
        def update(doc,ps,ids):
            for i in ids:
                native.border(ps[i],mode,e.border_color,e.border_width,e.border_style)
        change(e,update)
        return
    def apply(doc):
        table=Table(list(doc.element.body.iter(qn("w:tbl")))[tid],doc._body)
        native.cell_border(table,bounds,mode,e.border_color,e.border_width,e.border_style)
    e.mutate(apply)


def shading(e,color):
    change(e,lambda d,ps,ids:[native.shading(ps[i],color) for i in ids])


def choose_color(e,which):
    color=QColorDialog.getColor(QColor(e.border_color if which=="border" else "#e1edfa"),e,
                                "Kolor obramowania" if which=="border" else "Cieniowanie akapitu")
    if color.isValid():
        if which=="border":
            e.border_color=color.name()
            borders(e,e.border_mode)
        else:
            shading(e,color.name())


def listing(e,kind,restart=False):
    change(e,lambda d,ps,ids:native.apply_list(d,ps,ids,kind,restart))


def indent(e,direction):
    def apply(doc,ps,ids):
        labels=native.list_labels(doc,ps)
        for i in ids:
            if i in labels:
                num,level,*_=labels[i]
                native.set_num(ps[i],int(num),max(0,min(8,level+direction)))
            else:
                pf=ps[i].paragraph_format
                val=pf.left_indent.cm if pf.left_indent is not None else 0
                pf.left_indent=Cm(max(0,min(15,val+direction*1.25)))
    change(e,apply)


def paint_edges(canvas,painter,offset):
    from .word_flow import EDGE_DATA
    doc=canvas.document()
    b=canvas.cursorForPosition(QPoint(2,0)).block()
    if b.previous().isValid():
        b=b.previous()
    while b.isValid():
        c=QTextCursor(b)
        rect=doc.documentLayout().blockBoundingRect(b)
        y=canvas.cursorRect(c).y()
        if y>canvas.viewport().height()+20:
            break
        encoded=b.blockFormat().property(EDGE_DATA)
        if encoded:
            sides=json.loads(encoded)
            # Block bounds are relative to the enclosing text frame for table cells.
            view_x=canvas.cursorRect(c).x()
            line=b.layout().lineAt(0)
            x=float(view_x)
            if line.isValid():
                start=line.cursorToX(0)
                start=start[0] if isinstance(start,tuple) else start
                x=view_x-start+line.x()
            width=max(8,rect.width())
            left,right=x-3,x+width+2
            top,bottom=y-2,y+rect.height()+1
            prev=b.previous()
            nxt=b.next()
            same_before=prev.isValid() and prev.blockFormat().property(EDGE_DATA)==encoded and QTextCursor(prev).currentTable()==c.currentTable()
            same_after=nxt.isValid() and nxt.blockFormat().property(EDGE_DATA)==encoded and QTextCursor(nxt).currentTable()==c.currentTable()
            lines={"left":(left,top,left,bottom),"right":(right,top,right,bottom)}
            if not same_before:
                lines["top"]=(left,top,right,top)
            if not same_after:
                lines["bottom"]=(left,bottom,right,bottom)
            elif "between" in sides:
                lines["between"]=(left,bottom,right,bottom)
            for key,coords in lines.items():
                if key not in sides:
                    continue
                kind,color,w=sides[key]
                painter.setPen(QPen(QColor(color),max(.7,w*96/72),{"dashed":Qt.DashLine,"dotted":Qt.DotLine}.get(kind,Qt.SolidLine)))
                painter.drawLine(QPointF(*coords[:2]),QPointF(*coords[2:]))
        b=b.next()
