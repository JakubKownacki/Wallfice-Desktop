"""Paginate the portable document preview once for display, PDF export and printing."""
import math
from contextlib import closing
from io import BytesIO

import pypdfium2 as pdfium
from docx.oxml.ns import qn
from PySide6.QtCore import Qt, QByteArray, QBuffer, QIODevice, QMarginsF, QRectF, QSizeF
from PySide6.QtGui import (QAbstractTextDocumentLayout, QColor, QFont, QImage, QPageLayout, QPageSize,
    QPainter, QPdfWriter, QPixmap, QTextDocument)
from PySide6.QtWidgets import (QComboBox, QDialog, QFileDialog, QHBoxLayout, QLabel, QPushButton, QScrollArea,
    QSpinBox, QVBoxLayout, QWidget)
from wallfice.editors import word_preview
from wallfice.editors.files import write_file


def document(html, width, height=None):
    text = QTextDocument()
    font = QFont("Calibri", 11)
    from .design.icons import family
    font.setFamilies(["Calibri","Segoe UI",family()])
    # Qt 6.8 can omit the Unicode mapping for a ligature (e.g. tt in
    # "netto"). Keep the same metrics for print, preview and PDF. Disable
    # only optional ligatures, leaving required script shaping enabled.
    for feature in ("liga", "clig"):
        font.setFeature(QFont.Tag(feature), 0)
    text.setDefaultFont(font)
    text.setDocumentMargin(0)
    text.setHtml(html)
    if height is None:
        text.setTextWidth(width)
    else:
        text.setPageSize(QSizeF(width, height))
    return text


def lengths(section):
    def px(value, default):
        return value.inches*96 if value is not None else default
    return tuple(px(v, default) for v, default in ((section.page_width,794),(section.page_height,1123),
        (section.left_margin,96),(section.right_margin,96),(section.top_margin,96),(section.bottom_margin,96)))


def page_layout(section):
    w, h, *_ = lengths(section)
    return QPageLayout(QPageSize(QSizeF(w*.75,h*.75),QPageSize.Point), QPageLayout.Portrait, QMarginsF(), QPageLayout.Point)


def sections_together(previous,current):
    """The break type lives on the section being entered, not the preceding paragraph."""
    from docx.enum.section import WD_SECTION_START
    if current.start_type!=WD_SECTION_START.CONTINUOUS or lengths(previous)!=lengths(current):return False
    def layout(s):
        cols=s._sectPr.find(qn("w:cols"))
        return tuple(cols.get(qn(k),default) if cols is not None else default
                     for k,default in (("w:num","1"),("w:space","720")))
    return layout(previous)==layout(current)

def section_indices(doc):
    sections=list(doc.sections)
    group=0;indices=[0]
    for i,sec in enumerate(sections[1:],1):
        if not sections_together(sections[i-1],sec):group+=1
        indices.append(group)
    return indices

def flows(doc):
    groups, current = [], []
    for child in doc.element.body:
        if child.tag != qn("w:sectPr"):
            current.append(child)
        if child.tag == qn("w:p") and child.find("./"+qn("w:pPr")+"/"+qn("w:sectPr")) is not None:
            groups.append(current)
            current = []
    groups.append(current)
    merged=[]
    for idx,section,parts in zip(section_indices(doc),doc.sections,groups):
        if idx==len(merged):merged.append((section,[]))
        merged[idx][1].extend(parts)
    for section, group in merged:
        w,h,l,r,t,b = lengths(section)
        cols = section._sectPr.find(qn("w:cols"))
        n = max(1,min(16,int(cols.get(qn("w:num"),1)))) if cols is not None else 1
        gap = int(cols.get(qn("w:space"),720))/15 if cols is not None else 48
        width = max(20,(w-l-r-(n-1)*gap)/n)
        height = max(20,h-t-b)
        html=word_preview.content(doc,nodes=group,margins=False)
        # Native footnotes keep their native placement in DOCX. Include their complete
        # text after this section in the portable print rendering.
        refs={ref.get(qn("w:id")) for child in group for ref in child.iter(qn("w:footnoteReference"))}
        if refs:
            from docx.opc.constants import RELATIONSHIP_TYPE as RT
            from docx.oxml import parse_xml
            try:
                part=doc.part.part_related_by(RT.FOOTNOTES)
            except KeyError:
                part=None
            if part is not None:
                from html import escape
                notes=[]
                for note in parse_xml(part.blob):
                    key=note.get(qn("w:id"))
                    if key in refs:
                        value=" ".join("".join(t.text or "" for t in p.iter(qn("w:t"))) for p in note.findall(qn("w:p")))
                        notes.append("<p><sup>"+escape(key)+"</sup> "+escape(value)+"</p>")
                html=html.replace("</body>","<hr/>"+"".join(notes)+"</body>")
        body = document(html, width, height)
        yield section, body, n, gap, width, height


def margin_document(doc,area,page,total,width):
    # Reading an absent linked definition must not create one in the document.
    ancestor=area
    while ancestor is not None and ancestor.is_linked_to_previous:
        ancestor=ancestor._prior_headerfooter
    if ancestor is None:
        return None
    html=word_preview.content(doc,nodes=ancestor._element,owner=ancestor.part,
                              page_number=page,total_pages=total,margins=False)
    return document(html,width)


def draw_margin(doc, area, page, total, painter, left, y, width, above=False):
    text=margin_document(doc,area,page,total,width)
    if text is None:
        return
    painter.save()
    painter.translate(left, y - text.size().height() if above else y)
    text.drawContents(painter)
    painter.restore()


def paint(doc, device, ranges=None):
    parts = list(flows(doc))
    total = sum(math.ceil(text.pageCount()/cols) for _,text,cols,*_ in parts)
    painter = QPainter()
    page = printed = 0
    try:
        for section,text,cols,gap,width,height in parts:
            layout = page_layout(section)
            device.setPageLayout(layout)
            w,h,left,right,top,bottom = lengths(section)
            for start in range(0,text.pageCount(),cols):
                page += 1
                if ranges is not None and not ranges.isEmpty() and not ranges.contains(page):
                    continue
                if printed:
                    if not device.newPage():
                        raise OSError("Nie udało się utworzyć kolejnej strony.")
                elif not painter.begin(device):
                    raise OSError("Nie można rozpocząć drukowania.")
                printed += 1
                painter.save()
                painter.scale(device.logicalDpiX()/96, device.logicalDpiY()/96)
                for col in range(min(cols,text.pageCount()-start)):
                    offset = (start+col)*height
                    painter.save()
                    painter.translate(left+col*(width+gap),top-offset)
                    rect = QRectF(0,offset,width,height)
                    painter.setClipRect(rect)
                    text.drawContents(painter, rect)
                    painter.restore()
                variant = "first_page_" if start==0 and section.different_first_page_header_footer else (
                    "even_page_" if page%2==0 and doc.settings.odd_and_even_pages_header_footer else "")
                for kind in ("header","footer"):
                    area = getattr(section,variant+kind)
                    distance = getattr(section,kind+"_distance")
                    d = distance.inches*96 if distance is not None else 42
                    draw_margin(doc,area,page,total,painter,left,d if kind=="header" else h-d,w-left-right,kind=="footer")
                painter.restore()
    finally:
        if painter.isActive():
            painter.end()


def has_revisions(doc):
    from docx.oxml.ns import qn
    return any(next(doc.element.iter(qn("w:"+key)),None) is not None
               for key in ("ins","del","delText","moveFrom","moveTo"))

def pdf_bytes(doc,*,review=False):
    if not review and has_revisions(doc):
        from wallfice.editors import word
        from docx.oxml.ns import qn
        doc=word.load(word.saved(doc))
        for i,p in enumerate(word.paragraphs(doc)):
            if any(el.tag in (qn("w:ins"),qn("w:del")) for el in p._p):
                word.resolve(doc,i,True)
        if has_revisions(doc):
            raise ValueError("Złożone zmiany wymagają rozstrzygnięcia przed eksportem dla klienta.")
    data = QByteArray()
    buf = QBuffer(data)
    buf.open(QIODevice.WriteOnly)
    writer = QPdfWriter(buf)
    writer.setResolution(96)
    paint(doc,writer)
    del writer
    buf.close()
    return bytes(data)


def print_doc(e):
    from PySide6.QtPrintSupport import QPrinter, QPrintDialog
    e.commit()
    printer = QPrinter(QPrinter.HighResolution)
    printer.setDocName(e.draft.title)
    printer.setFullPage(True)
    printer.setPageLayout(page_layout(e.doc.sections[0]))
    dialog = QPrintDialog(printer, e)
    if dialog.exec() == QDialog.Accepted:
        paint(e.doc,printer,printer.pageRanges())
        e.status.setText("Dokument przekazano do drukarki.")


class Preview(QWidget):
    def __init__(self,parent):
        super().__init__(parent)
        self.data = b""
        self.key = None
        self.text = ""
        layout = QVBoxLayout(self)
        bar = QHBoxLayout()
        layout.addLayout(bar)
        bar.addWidget(QLabel("Strona"))
        self.page = QSpinBox()
        self.page.setMinimum(1)
        self.total = QLabel()
        bar.addWidget(self.page)
        bar.addWidget(self.total)
        bar.addStretch()
        self.zoom = QComboBox()
        self.zoom.addItems(["60%","80%","100%","125%","150%","200%"])
        self.zoom.setCurrentIndex(1)
        bar.addWidget(self.zoom)
        self.scroll = QScrollArea()
        self.scroll.setAlignment(Qt.AlignHCenter | Qt.AlignTop)
        self.sheet = QLabel()
        self.scroll.setWidget(self.sheet)
        layout.addWidget(self.scroll)
        self.zoom.currentIndexChanged.connect(self.render)
        self.page.valueChanged.connect(self.render)

    def update_doc(self,doc,key):
        if self.key==key:
            return
        self.data = pdf_bytes(doc,review=True)
        with pdfium.PdfDocument(self.data) as pdf:
            self.page.setMaximum(len(pdf))
            self.total.setText(f"z {len(pdf)}")
        self.text = document(word_preview.content(doc),600).toPlainText()
        self.key = key
        self.render()

    def toPlainText(self):
        return self.text

    def render(self,*args):
        if not self.data:
            return
        factor = int(self.zoom.currentText().rstrip("%"))/100*96/72
        with pdfium.PdfDocument(self.data) as pdf, closing(pdf[self.page.value()-1]) as page, closing(page.render(scale=factor)) as bmp:
            pic = bmp.to_pil().convert("RGB")
            img = QImage(pic.tobytes(),pic.width,pic.height,pic.width*3,QImage.Format_RGB888).copy()
        self.sheet.setPixmap(QPixmap.fromImage(img))
        self.sheet.adjustSize()


def canvas_size(doc):
    values=[lengths(s) for s in doc.sections]
    return tuple((max if i<2 else min)(v) for i,v in enumerate(zip(*values)))


def align_sections(flow,doc,joining=False):
    """Align editable text with the print layout. Never add breaks to the XML."""
    if len(doc.sections)<2:
        return
    from PySide6.QtCore import QSignalBlocker
    from PySide6.QtGui import QTextCursor,QTextFormat
    from .word_flow import prop
    from collections import defaultdict,deque
    from bisect import bisect_right
    def key(s):
        return " ".join(s.replace("\ufffc","").replace("\u200b","").split())
    surface=flow.canvas
    qdoc=surface.document()
    width,_,left,right,_,_=canvas_size(doc)
    positions=defaultdict(deque)
    offsets=[]
    section_map=section_indices(doc)
    for sec,(section,body,cols,gap,cw,h) in enumerate(flows(doc)):
        w,_,l,r,_,_=lengths(section)
        offsets.append(((width-w)/2+l-left,(width-w)/2+r-right))
        block=body.begin()
        last=0
        while block.isValid():
            page=int(body.documentLayout().blockBoundingRect(block).top()//h)//cols
            text=key(block.text())
            if text:
                positions[sec,text].append(page>last)
                last=page
            block=block.next()
    block=qdoc.begin()
    marker=prop(49)
    edit=QTextCursor(qdoc)
    with QSignalBlocker(surface):
        if joining:edit.joinPreviousEditBlock()
        else:edit.beginEditBlock()
        try:
            while block.isValid():
                fmt=block.blockFormat()
                cursor=QTextCursor(block)
                sec=section_map[max(0,min(len(section_map)-1,bisect_right(flow.section_starts,flow.index(block))-1))]
                matches=positions[sec,key(block.text())]
                forced=matches.popleft() if matches else False
                if not cursor.currentTable():
                    base=fmt.property(marker) or [fmt.leftMargin(),fmt.rightMargin(),fmt.pageBreakPolicy().value]
                    l,r=offsets[sec]
                    policy=QTextFormat.PageBreakFlags(int(base[2]))
                    if forced:policy|=QTextFormat.PageBreak_AlwaysBefore
                    goal=(base[0]+l,base[1]+r,policy)
                    if goal!=(fmt.leftMargin(),fmt.rightMargin(),fmt.pageBreakPolicy()):
                        fmt.setProperty(marker,base)
                        fmt.setLeftMargin(goal[0])
                        fmt.setRightMargin(goal[1])
                        fmt.setPageBreakPolicy(policy)
                        cursor.setBlockFormat(fmt)
                block=block.next()
        finally:
            edit.endEditBlock()
