"""Paginate the current worksheet or selection for PDF, preview and printing."""
import math
from PySide6.QtCore import QByteArray,QBuffer,QIODevice,QMarginsF,QRectF,Qt
from PySide6.QtGui import QFont,QPageLayout,QPageSize,QPainter,QPdfWriter,QColor
from PySide6.QtWidgets import QFileDialog,QDialog
from wallfice.editors.files import write_file
from wallfice.sheets import advanced as x
from wallfice.sheets.book import tag,valid_addr
from wallfice.sheets.grid_actions import coord
from .sheet_ribbon import bounds

def set_paper(e,key,setting):
    e.flush();_,name,addr=e.current()
    parts,root=x.sheet_parts(e.book,name)
    later={'headerFooter','rowBreaks','colBreaks','customProperties','cellWatches','ignoredErrors','drawing','legacyDrawing','legacyDrawingHF','picture','oleObjects','controls','tableParts','extLst'}
    from lxml import etree as xml
    if key=='margins':
        node=root.find(tag('pageMargins'))
        if node is None:
            node=xml.Element(tag('pageMargins'),header='0.3',footer='0.3')
            x.insert_ordered(root,node,later|{'pageSetup'})
        for side in ('left','right','top','bottom'):node.set(side,str(setting))
    else:
        node=root.find(tag('pageSetup'))
        if node is None:
            node=xml.Element(tag('pageSetup'));x.insert_ordered(root,node,later)
        node.set(key,str(setting))
    e.book.replace_package(x.packed(parts));e.rebuild(e.draft);e.focus_cell(name,addr);e.changed()

def page_layout(tab):
    paper={'1':QPageSize.Letter,'5':QPageSize.Legal,'8':QPageSize.A3,'9':QPageSize.A4}.get(tab.paper,QPageSize.A4)
    orientation=QPageLayout.Landscape if tab.landscape else QPageLayout.Portrait
    margins=QMarginsF(*(inch*25.4 for inch in tab.margins))
    return QPageLayout(QPageSize(paper),orientation,margins,QPageLayout.Millimeter)

def render(e,device,selected,origin_at_margin=False):
    view,name,_=e.current()
    tab=e.book.sheets[name]
    if selected:
        r,c,rr,cc=bounds(e)
    else:
        r=c=1;rr,cc=tab.last_row,tab.last_col
    h,v=view.horizontalHeader(),view.verticalHeader()
    view.model().ensure(rr,cc)
    left,top=h.sectionPosition(c-1),v.sectionPosition(r-1)
    right=h.sectionPosition(cc-1)+h.sectionSize(cc-1)
    bottom=v.sectionPosition(rr-1)+v.sectionSize(rr-1)
    objects=[]
    for item in view.items:
        box=view.geometry_for(item).translated(h.offset(),v.offset())
        objects.append((item,box))
        if not selected:
            right=max(right,box.right());bottom=max(bottom,box.bottom())
    area=device.pageLayout().paintRectPixels(96)
    if area.width()<1 or area.height()<1:raise ValueError('Marginesy nie zostawiają miejsca na wydruk.')
    factor=min(1.,area.width()/max(1,right-left))
    page_height=area.height()/factor
    count=max(1,math.ceil((bottom-top)/page_height))
    if count>1000:raise ValueError('Wybierz zakres do wydruku. Cały arkusz przekracza 1000 stron.')
    coords={}
    for addr in tab.base.keys()|tab.changes.keys()|tab.styles.keys():
        i,j=valid_addr(addr)
        if r<=i<=rr and c<=j<=cc and not (view.isRowHidden(i-1) or view.isColumnHidden(j-1)):
            y=v.sectionPosition(i-1)
            coords.setdefault(int((y-top)/page_height),[]).append((i,j,addr))
    merged={(t,l):(b,rt) for l,t,rt,b in tab.merges}
    painter=QPainter()
    if not painter.begin(device):raise OSError('Nie można rozpocząć wydruku.')
    try:
        pages=device.pageRanges() if hasattr(device,'pageRanges') else None
        printed=0
        for page in range(count):
            if pages is not None and not pages.isEmpty() and not pages.contains(page+1):continue
            if printed and not device.newPage():raise OSError('Nie można utworzyć kolejnej strony.')
            printed+=1
            painter.save()
            painter.scale(device.logicalDpiX()/96,device.logicalDpiY()/96)
            if not origin_at_margin:painter.translate(area.x(),area.y())
            painter.scale(factor,factor)
            start=top+page*page_height
            painter.translate(-left,-start)
            crop=QRectF(left,start,max(1,right-left),min(page_height,max(1,bottom-start)))
            painter.setClipRect(crop)
            # Include rows that straddle the page break.
            for bucket in (page-1,page):
                for i,j,addr in coords.get(bucket,[]):
                    end_r,end_c=merged.get((i,j),(i,j))
                    bx,by=h.sectionPosition(j-1),v.sectionPosition(i-1)
                    rect=QRectF(bx,by,h.sectionPosition(end_c-1)+h.sectionSize(end_c-1)-bx,
                                v.sectionPosition(end_r-1)+v.sectionSize(end_r-1)-by)
                    if not rect.intersects(crop):continue
                    idx=view.model().index(i-1,j-1)
                    brush=idx.data(Qt.BackgroundRole)
                    if brush:painter.fillRect(rect,brush)
                    painter.setFont(idx.data(Qt.FontRole) or QFont('Calibri',11))
                    painter.setPen(idx.data(Qt.ForegroundRole) or QColor('#17271f'))
                    style=e.book.appearance(name,addr)
                    text_rect=rect.adjusted(3,1,-2,-1)
                    painter.save()
                    painter.setClipRect(rect,Qt.IntersectClip)
                    flags=int(idx.data(Qt.TextAlignmentRole))|(int(Qt.TextWordWrap) if style.get('wrap') else 0)
                    painter.drawText(text_rect,flags,e.book.display(name,addr))
                    painter.restore()
                    from PySide6.QtGui import QPen
                    for side,(line,ink) in style.get('edges',{}).items():
                        pen=QPen(QColor(ink),2 if line in ('thick','double','medium') else 1)
                        if line=='dotted':pen.setStyle(Qt.DotLine)
                        elif 'dash' in line.lower():pen.setStyle(Qt.DashLine)
                        painter.setPen(pen)
                        points={'left':(rect.topLeft(),rect.bottomLeft()),'right':(rect.topRight(),rect.bottomRight()),
                                'top':(rect.topLeft(),rect.topRight()),'bottom':(rect.bottomLeft(),rect.bottomRight())}
                        painter.drawLine(*points[side])
            for item,box in objects:
                if box.intersects(crop):
                    image=view.object_image(item,box)
                    if not image.isNull():painter.drawImage(box,image)
            painter.restore()
    finally:
        painter.end()
    return count

def pdf(e,selected=False):
    e.flush()
    path,_=QFileDialog.getSaveFileName(e,'Eksportuj arkusz do PDF',e.current()[1]+'.pdf','PDF (*.pdf)')
    if not path:return
    data=QByteArray();buf=QBuffer(data);buf.open(QIODevice.WriteOnly)
    writer=QPdfWriter(buf)
    writer.setResolution(96)
    writer.setPageLayout(page_layout(e.book.sheets[e.current()[1]]))
    # QPdfWriter's paint coordinates are relative to the printable area.
    pages=render(e,writer,selected,True)
    del writer
    buf.close()
    write_file(path if path.lower().endswith('.pdf') else path+'.pdf',bytes(data))
    e.status.setText(f'Zapisano PDF · liczba stron: {pages}')

def print_dialog(e,preview=False):
    from PySide6.QtPrintSupport import QPrinter,QPrintDialog,QPrintPreviewDialog
    e.flush()
    printer=QPrinter(QPrinter.HighResolution)
    printer.setPageLayout(page_layout(e.book.sheets[e.current()[1]]))
    if preview:
        dlg=QPrintPreviewDialog(printer,e)
        dlg.paintRequested.connect(lambda device:e.perform(lambda:render(e,device,False,True)))
        dlg.exec()
    else:
        dlg=QPrintDialog(printer,e)
        if dlg.exec()==QDialog.Accepted:render(e,printer,False,True)
