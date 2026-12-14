"""Continuous, paginated editing of DOCX paragraphs, inline objects and tables."""
from copy import deepcopy
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_COLOR_INDEX
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor
from docx.text.paragraph import Paragraph
from docx.text.run import Run
from PySide6.QtCore import Qt, QRectF, QPointF, QSizeF, QTimer
from PySide6.QtGui import QPainter,QPen,QBrush,QTextOption,QKeySequence,QColor, QFont, QTextBlockFormat, QTextCharFormat, QTextCursor, QTextFormat, QTextListFormat
from PySide6.QtWidgets import QTextEdit
from wallfice.editors import word, word_features
from . import word_objects
from .word_flow import Flow, RESIZE, EDGE_DATA, PLACEMENT

def enum_value(value):
    return int(getattr(value,'value',value))


BOLD = enum_value(QFont.Bold)
NORMAL = enum_value(QFont.Normal)
ORIGIN = enum_value(QTextFormat.UserProperty) + 1
RUN = ORIGIN + 1
STYLE = RUN + 1
OBJECT = STYLE + 1
HIGHLIGHTS = {WD_COLOR_INDEX.YELLOW: '#ffff00', WD_COLOR_INDEX.BRIGHT_GREEN: '#00ff00',
              WD_COLOR_INDEX.TURQUOISE: '#00ffff', WD_COLOR_INDEX.PINK: '#ff00ff'}
ALIGNS = {WD_ALIGN_PARAGRAPH.LEFT: Qt.AlignLeft, WD_ALIGN_PARAGRAPH.RIGHT: Qt.AlignRight,
          WD_ALIGN_PARAGRAPH.CENTER: Qt.AlignHCenter, WD_ALIGN_PARAGRAPH.JUSTIFY: Qt.AlignJustify}


def color(fmt):
    return fmt.foreground().color().name().upper() if fmt.foreground().style()!=Qt.NoBrush else None


def family(fmt):
    # Qt 6.8 and Qt 5 expose the singular family getter.
    families = fmt.fontFamilies() or []
    return families[0] if families else ''


def char_format(run,p,defaults):
    attrs=('italic','underline','strike','bold','size','name')
    run_style=run._r.style
    para_style=p._p.style
    key=run_style,para_style
    if key not in defaults:
        vals={}
        for style in (run.style,p.style):
            for _ in range(32):
                if style is None:
                    break
                for attr in attrs:
                    if attr not in vals:
                        v=getattr(style.font,attr)
                        if v is not None:vals[attr]=v
                style=style.base_style
        defaults[key]=vals
    def value(attr):
        val=getattr(run.font,attr)
        return defaults[key].get(attr) if val is None else val
    fmt=QTextCharFormat()
    for attr,method in [('italic',fmt.setFontItalic),('underline',fmt.setFontUnderline),('strike',fmt.setFontStrikeOut)]:
        method(bool(value(attr)))
    fmt.setFontWeight(BOLD if value('bold') else NORMAL)
    size=value('size')
    fmt.setFontPointSize(size.pt if size else 11)
    fmt.setFontFamilies([value('name') or 'Calibri'])
    if run.font.highlight_color in HIGHLIGHTS:
        fmt.setBackground(QColor(HIGHLIGHTS[run.font.highlight_color]))
    if run.font.superscript:
        fmt.setVerticalAlignment(QTextCharFormat.AlignSuperScript)
    elif run.font.subscript:
        fmt.setVerticalAlignment(QTextCharFormat.AlignSubScript)
    if run.font.color.rgb is None:
        for style in (run.style, p.style):
            if style is not None and style.font.color.rgb is not None:
                fmt.setForeground(QColor('#' + str(style.font.color.rgb)))
                break
    if run.font.color.rgb is not None:
        fmt.setForeground(QColor('#'+str(run.font.color.rgb)))
    return fmt


def properties(fmt):
    return (fmt.fontWeight()>=BOLD,fmt.fontItalic(),fmt.fontUnderline(),fmt.fontStrikeOut(),
            family(fmt),fmt.fontPointSize(),color(fmt),
            fmt.background().color().name() if fmt.background().style()!=Qt.NoBrush else None,
            fmt.verticalAlignment())


def signature(block):
    fmt=block.blockFormat()
    parts=[]
    it=block.begin()
    while not it.atEnd():
        frag=it.fragment()
        it+=1
        if frag.isValid():
            char=frag.charFormat()
            parts.append((frag.text(),char.property(RUN),char.property(OBJECT),char.property(RESIZE),char.property(PLACEMENT),properties(char)))
    return (fmt.property(STYLE),enum_value(fmt.alignment()),tuple(parts))


def set_differences(run,fmt,original):
    values = properties(fmt)
    for i,key in enumerate(('bold','italic','underline','strike','name','size','color','highlight','vertical')):
        if values[i]==original[i]:
            continue
        v = values[i]
        if key=='color':
            run.font.color.rgb = RGBColor.from_string(v[1:]) if v else None
        elif key=='highlight':
            run.font.highlight_color = next((k for k, col in HIGHLIGHTS.items() if col == v), None)
        elif key=='vertical':
            run.font.superscript = v == QTextCharFormat.AlignSuperScript
            if v == QTextCharFormat.AlignSubScript:
                run.font.subscript = True
        elif key=='size':
            run.font.size = Pt(v) if v>0 else None
        else:
            setattr(run.font,key,(v or None) if key=='name' else v)
            if key=='name' and run._r.rPr is not None and run._r.rPr.rFonts is not None:
                for attr in ('asciiTheme','hAnsiTheme'):
                    run._r.rPr.rFonts.attrib.pop(qn('w:'+attr),None)


def joinable(p):
    return word.simple(p) and next(p._p.iter(qn('w:sectPr')),None) is None and not any(
        el.tag in (qn('w:sdt'),qn('w:ins'),qn('w:moveTo'),qn('w:customXml')) for el in p._p.iterancestors())


def editable(p):
    if joinable(p):
        return True
    if next(p._p.iter(qn("w:sectPr")), None) is not None or any(
        el.tag in (qn("w:sdt"), qn("w:ins"), qn("w:customXml"), qn("w:moveTo")) for el in p._p.iterancestors()):
        return False
    for el in p._p:
        if el.tag == qn("w:pPr") or word_features.atom(el):
            continue
        if el.tag != qn("w:r") or any(c.tag not in (qn("w:rPr"), qn("w:t"), qn("w:tab"), qn("w:br"))
                                     or (c.tag == qn("w:br") and c.attrib) for c in el):
            return False
    return True


class WordCanvas(QTextEdit):
    def __init__(self,parent):
        super().__init__(parent)
        self.setAcceptRichText(False)
        self.setFont(QFont('Calibri',11))
        self.document().setDocumentMargin(32)
        self.setStyleSheet('QTextEdit {background:white;color:#1f2933;border:1px solid #c7d0d9;}')
        self.editor=parent
        self.flow=None
        self.paper_size=QSizeF(794,1123)
        self.setLineWrapMode(QTextEdit.FixedPixelWidth)
        self.setLineWrapColumnOrWidth(794)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOn)
        self.setMouseTracking(True)
        self.drag=None
        self.ghost=None

    def load_document(self,doc,paras,index,data,tracking):
        self.tracking=tracking
        self.start,self.stop=0,len(paras)-1
        self.setReadOnly(False)
        self.flow=Flow(self,doc,paras,data,tracking)
        self.objects=self.flow.objects
        self.setTextCursor(QTextCursor(self.flow.block(index)))
        self.document().setModified(False)

    def materialize(self):
        return self.flow.serialize()

    def index_for(self,block):
        return self.flow.index(block) if self.flow else 0

    def block_for(self,index):
        return self.flow.block(index)

    def paragraph_offset(self,block,position):
        raw=block.text().encode("utf-16-le")
        value=len(raw[:2*(position-block.position())].decode("utf-16-le"))
        first=self.block_for(self.index_for(block))
        while first.isValid() and first.blockNumber()<block.blockNumber():
            value+=len(first.text())
            first=first.next()
        return value

    def position_in_paragraph(self,index,offset):
        block=self.block_for(index)
        while block.isValid():
            text=block.text()
            nxt=block.next()
            if offset<len(text) or not nxt.isValid() or self.index_for(nxt)!=index:
                return block.position()+len(text[:max(0,offset)].encode("utf-16-le"))//2
            offset-=len(text)
            block=nxt

    def configure_paper(self,w,h):
        self.paper_size=QSizeF(w,h)
        self.setLineWrapColumnOrWidth(round(w))
        self.document().setPageSize(self.paper_size)

    def resizeEvent(self,event):
        super().resizeEvent(event)
        if hasattr(self,"paper_size") and self.document().pageSize()!=self.paper_size:
            self.document().setPageSize(self.paper_size)

    def showEvent(self,event):
        super().showEvent(event)
        self.document().setPageSize(self.paper_size)

    def picture(self,position=None):
        if not self.flow or self.tracking:
            return None
        c=self.textCursor()
        if position is None:
            if c.selectionEnd()-c.selectionStart()!=1:
                return None
            position=c.selectionStart()
        if position<0 or position>=self.document().characterCount()-1:
            return None
        c.setPosition(position)
        c.setPosition(position+1,QTextCursor.KeepAnchor)
        fmt=c.charFormat()
        node=self.objects.get(fmt.property(OBJECT))
        if not fmt.isImageFormat() or node is None or not word_objects.dimensions(node):
            return None
        return c,fmt.toImageFormat()

    def picture_rect(self,pic):
        c,fmt=pic
        c=QTextCursor(c)
        c.setPosition(c.selectionStart())
        h=fmt.height()
        line=c.block().layout().lineForTextPosition(c.positionInBlock())
        if not line.isValid():
            return QRectF()
        origin=self.cursorRect(c)
        return QRectF(origin.left(),origin.top()+line.ascent()-h,fmt.width(),h)

    def set_picture_size(self,cx,cy):
        active=self.picture()
        if not active:
            raise ValueError("Kliknij zdjęcie w dokumencie.")
        cx,cy=int(cx),int(cy)
        if not (36000<=cx<=20116800 and 36000<=cy<=20116800):
            raise ValueError("Wymiary zdjęcia muszą mieścić się w zakresie 0,1–55,88 cm.")
        c,fmt=active
        fmt.setWidth(cx/9525)
        fmt.setHeight(cy/9525)
        fmt.setProperty(RESIZE,[cx,cy])
        c.setCharFormat(fmt)
        self.setTextCursor(c)
        self.editor.commit()
        self.editor.picture_state()
        self.viewport().update()

    @staticmethod
    def handles(rect):
        return {key:QRectF(pt.x()-4,pt.y()-4,8,8) for key,pt in (
            ("nw",rect.topLeft()),("ne",rect.topRight()),("sw",rect.bottomLeft()),("se",rect.bottomRight()),
            ("e",QPointF(rect.right(),rect.center().y())),("s",QPointF(rect.center().x(),rect.bottom())))}

    def hit_picture(self,pos):
        near=self.cursorForPosition(pos.toPoint()).position()
        for i in (near,near-1):
            pic=self.picture(i)
            if pic and self.picture_rect(pic).adjusted(-2,-2,2,2).contains(pos):
                return pic
        return None

    def mousePressEvent(self,event):
        if event.button()==Qt.LeftButton:
            pos=event.position()
            pic=self.picture()
            if pic:
                rect=self.picture_rect(pic)
                handle=next((k for k,r in self.handles(rect).items() if r.adjusted(-2,-2,2,2).contains(pos)),None)
                if handle:
                    self.drag=(handle,pos,rect)
                    self.ghost=rect
                    event.accept()
                    return
            pic=self.hit_picture(pos)
            if pic:
                self.setTextCursor(pic[0])
                self.drag=("move",pos,self.picture_rect(pic))
                self.ghost=self.drag[2]
                self.editor.picture_state(activate=True)
                self.viewport().update()
                event.accept()
                return
        super().mousePressEvent(event)

    def mouseMoveEvent(self,event):
        pos=event.position()
        if self.drag:
            handle,origin,rect=self.drag
            dx,dy=pos.x()-origin.x(),pos.y()-origin.y()
            if handle=="move":
                self.ghost=rect.translated(dx,dy)
                self.viewport().update()
                event.accept()
                return
            w=rect.width()+(-dx if "w" in handle else dx if "e" in handle else 0)
            h=rect.height()+(-dy if "n" in handle else dy if "s" in handle else 0)
            if self.editor.picture_lock.isChecked():
                scale=h/rect.height() if handle=="s" or (len(handle)>1 and abs(dy/rect.height())>abs(dx/rect.width())) else w/rect.width()
                scale=max(max(4/rect.width(),4/rect.height()),min(scale,2112/max(rect.width(),rect.height())))
                w,h=rect.width()*scale,rect.height()*scale
            w,h=max(4,min(2112,w)),max(4,min(2112,h))
            self.ghost=QRectF(rect.right()-w if "w" in handle else rect.left(),
                              rect.bottom()-h if "n" in handle else rect.top(),w,h)
            self.viewport().update()
            event.accept()
            return
        super().mouseMoveEvent(event)
        pic=self.picture()
        if pic:
            for k,r in self.handles(self.picture_rect(pic)).items():
                if r.adjusted(-2,-2,2,2).contains(pos):
                    self.viewport().setCursor({"se":Qt.SizeFDiagCursor,"nw":Qt.SizeFDiagCursor,"ne":Qt.SizeBDiagCursor,
                        "sw":Qt.SizeBDiagCursor,"e":Qt.SizeHorCursor,"s":Qt.SizeVerCursor}[k])
                    return
        self.viewport().setCursor(Qt.ArrowCursor if self.hit_picture(pos) else Qt.IBeamCursor)

    def mouseReleaseEvent(self,event):
        if self.drag and event.button()==Qt.LeftButton:
            rect=self.ghost
            changed=rect!=self.drag[2]
            handle,origin,_=self.drag
            self.drag=self.ghost=None
            if handle=="move":
                if (event.position()-origin).manhattanLength()>6:
                    self.editor.safe(lambda:self.move_picture(self.cursorForPosition(event.position().toPoint())))
            elif changed:
                self.editor.safe(lambda:self.set_picture_size(round(rect.width()*9525),round(rect.height()*9525)))
            self.viewport().update()
            event.accept()
            return
        super().mouseReleaseEvent(event)
        if getattr(self,"format_brush",None) is not None and self.textCursor().hasSelection():
            self.mergeCurrentCharFormat(self.format_brush)
            self.format_brush=None
            self.editor.status.setText("Zastosowano skopiowany format.")

    def move_picture(self,target):
        active=self.picture()
        if not active or self.isReadOnly():return
        c,fmt=active
        from .word_flow import REGION
        if not target.blockFormat().property(REGION):
            raise ValueError("Upuść zdjęcie w akapicie dokumentu.")
        dest=target.position()
        if c.selectionStart()<=dest<=c.selectionEnd():return
        c.beginEditBlock()
        try:
            if dest>c.selectionStart():dest-=1
            c.removeSelectedText()
            c.setPosition(dest)
            c.insertImage(fmt)
            c.setPosition(dest,QTextCursor.KeepAnchor)
        finally:
            c.endEditBlock()
        self.setTextCursor(c)
        self.editor.commit()
        self.editor.picture_state()

    def mouseDoubleClickEvent(self,event):
        pic=self.hit_picture(event.position())
        if pic:
            self.setTextCursor(pic[0])
            self.editor.picture_state(activate=True)
            self.editor.picture_width.setFocus()
            self.editor.picture_width.selectAll()
            return
        super().mouseDoubleClickEvent(event)

    def paintEvent(self,event):
        super().paintEvent(event)
        if not self.flow:
            return
        painter=QPainter(self.viewport())
        offset=self.verticalScrollBar().value()
        h=self.paper_size.height()
        for page in range(max(1,int(offset/h)),int((offset+self.viewport().height())/h)+1):
            y=int(page*h-offset)
            painter.fillRect(0,y-3,self.viewport().width(),8,QColor("#dde2e8"))
            painter.setPen(QColor("#b2bac4"))
            painter.drawLine(0,y-3,self.viewport().width(),y-3)
        self.flow.paint_margins(painter,offset)
        from .word_paragraph_ui import paint_edges
        paint_edges(self,painter,offset)
        pic=self.picture()
        if pic:
            rect=self.ghost or self.picture_rect(pic)
            painter.setPen(QPen(QColor("#2875bb"),1.5,Qt.DashLine if self.ghost else Qt.SolidLine))
            painter.drawRect(rect)
            painter.setBrush(Qt.white)
            for box in self.handles(rect).values():
                painter.drawRect(box)
        painter.end()

    def keyPressEvent(self,event):
        # QTextEdit would add an unbound row on Tab in the final cell.
        c=self.textCursor()
        table=c.currentTable()
        if table and event.key()==Qt.Key_Tab and not event.modifiers() and table.cellAt(c)==table.cellAt(table.lastCursorPosition()):
            c=table.lastCursorPosition()
            c.movePosition(QTextCursor.NextCharacter)
            self.setTextCursor(c)
            return
        super().keyPressEvent(event)

    def set_paragraph_style(self,name):
        cursor = self.textCursor()
        left,right = cursor.selectionStart(),cursor.selectionEnd()
        start = self.document().findBlock(left)
        last = self.document().findBlock(max(left,right-1))
        cursor.beginEditBlock()
        while start.isValid():
            at = QTextCursor(start)
            fmt = at.blockFormat()
            fmt.setProperty(STYLE,name)
            at.setBlockFormat(fmt)
            if start==last:
                break
            start=start.next()
        cursor.endEditBlock()

