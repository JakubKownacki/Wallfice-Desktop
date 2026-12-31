"""Page-space hit testing, zoom, search and review tools for the PDF editor."""
from contextlib import closing
from PySide6.QtCore import Qt,QRectF,QPointF
from PySide6.QtGui import QImage,QPixmap,QPainter,QColor,QPen,QPolygonF,QKeySequence,QShortcut
from PySide6.QtWidgets import QCheckBox,QLabel,QLineEdit,QComboBox,QHBoxLayout,QFileDialog,QInputDialog
import pypdfium2 as pdfium
from wallfice.editors import pdf,pdf_review
from wallfice.editors.files import write_file


class PageImage(QLabel):
    def __init__(self,editor):
        super().__init__()
        self.editor=editor
        self.boxes={}
        self.outline=[]
        self.original=None
        self.stroke=[]
        self.corner=None
        self.pins={}
        self.setToolTip('Kliknij tekst lub wciśnij Ctrl i przeciągnij, aby zaznaczyć prostokąt.')

    def point_at(self,event):
        point=event.position().toPoint()
        hits=[(box.width()*box.height(),ident) for ident,box in self.boxes.items() if box.adjusted(-2,-2,2,2).contains(point)]
        if not hits:return False
        ident=min(hits)[1]
        e=self.editor
        n=e.objects.findData(ident)
        if n<0:return False
        e.objects.setCurrentIndex(n)
        selected(e)
        return True

    def mousePressEvent(self,event):
        e=self.editor
        if event.button()==Qt.LeftButton:
            for index,rect in self.pins.items():
                if rect.contains(event.position()) and not e.draw.isChecked():
                    e.notes.setCurrentIndex(e.notes.findData(index))
                    e.safe(e.edit_note)
                    return
            if e.pin_mode.isChecked():
                o,x,y=self.mapping
                point=tuple(o[i]+event.position().x()*(x[i]-o[i])+event.position().y()*(y[i]-o[i]) for i in range(2))
                e.pin_mode.setChecked(False)
                e.safe(lambda:e.comment(point))
                return
        if event.button()==Qt.LeftButton and (e.highlighter.isChecked() or event.modifiers() & Qt.ControlModifier or self.editor.area.isChecked()):
            self.corner=event.position()
            return
        if event.button()==Qt.LeftButton and self.editor.place_text.isChecked():
            e=self.editor
            o,x,y=self.mapping
            a,b=(o[i]+event.position().x()*(x[i]-o[i])+event.position().y()*(y[i]-o[i]) for i in range(2))
            with pdfium.PdfDocument(e.draft.data) as doc,closing(doc[e.current_index]) as page:
                x,y=pdf.to_view(page,a,b)
            e.place_text.setChecked(False)
            e.safe(lambda:e.insert_text((max(0,x),max(0,y))))
            return
        if event.button()==Qt.LeftButton and self.editor.draw.isChecked():
            self.stroke=[event.position().toPoint()]
            self.update()
            return
        if event.button()==Qt.LeftButton:self.point_at(event)
        super().mousePressEvent(event)

    def mouseMoveEvent(self,event):
        if self.corner is not None:
            self.outline=[QRectF(self.corner,event.position()).normalized().intersected(QRectF(self.rect()))]
            self.update()
            return
        if self.stroke:
            if len(self.stroke)<11999 and self.rect().contains(event.position().toPoint()) and (self.stroke[-1]-event.position().toPoint()).manhattanLength()>1:
                self.stroke.append(event.position().toPoint())
                self.update()
            return
        super().mouseMoveEvent(event)

    def paintEvent(self,event):
        super().paintEvent(event)
        if self.corner is not None and self.outline:
            painter=QPainter(self)
            col=QColor('#'+self.editor.marker.currentData()) if self.editor.highlighter.isChecked() else QColor('#54abe7')
            col.setAlpha(145)
            painter.fillRect(self.outline[0],col)
            painter.end()
        if len(self.stroke)>1:
            painter=QPainter(self)
            try:
                painter.setPen(QPen(QColor('#'+self.editor.ink_color.currentData()),max(1,self.editor.pen_size.value()*self.scale)))
                painter.drawPolyline(QPolygonF([QPointF(pt) for pt in self.stroke]))
            finally:painter.end()

    def mouseReleaseEvent(self,event):
        if self.corner is not None:
            box=QRectF(self.corner,event.position()).normalized().intersected(QRectF(self.rect()))
            self.corner=None
            e=self.editor
            e.find_hit=None
            e.region=None
            e.selected_boxes=[]
            self.outline=[]
            if min(box.width(),box.height())>3:
                o,x,y=self.mapping
                def mapped(p):
                    return tuple(o[i]+p.x()*(x[i]-o[i])+p.y()*(y[i]-o[i]) for i in range(2))
                a,b=mapped(box.topLeft())
                c,d=mapped(box.bottomRight())
                e.region=min(a,c),min(b,d),max(a,c),max(b,d)
                e.selected_boxes=[e.region]
                self.outline=[box]
                e.status.setText("Zaznaczono obszar. Wybierz czynność w menu Narzędzia PDF.")
            elif e.highlighter.isChecked():
                self.point_at(event)
            if e.highlighter.isChecked() and e.selected_boxes:
                e.safe(lambda:mark(e))
            else:self.paint_selection()
            return
        if self.stroke and event.button()==Qt.LeftButton:
            if self.rect().contains(event.position().toPoint()) and self.stroke[-1]!=event.position().toPoint():
                self.stroke.append(event.position().toPoint())
            points=self.stroke
            self.stroke=[]
            self.update()
            if len(points)>1:
                o,x,y=self.mapping
                page_points=[(o[0]+pt.x()*(x[0]-o[0])+pt.y()*(y[0]-o[0]),
                              o[1]+pt.x()*(x[1]-o[1])+pt.y()*(y[1]-o[1])) for pt in points]
                e=self.editor
                e.safe(lambda:e.apply(pdf_review.ink(e.draft.data,e.current_index,page_points,e.ink_color.currentData(),e.pen_size.value())))
            return
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self,event):
        if self.editor.highlighter.isChecked() or self.editor.pin_mode.isChecked():return
        if event.button()==Qt.LeftButton and not self.editor.draw.isChecked() and self.point_at(event):
            self.editor.safe(self.editor.replace)
        else:super().mouseDoubleClickEvent(event)

    def paint_selection(self):
        if self.original is None:return
        pix=self.original.copy()
        p=QPainter(pix)
        try:
            p.setPen(QPen(QColor('#2778ab'),1))
            p.setBrush(QColor(84,171,231,55))
            for rect in self.outline:p.drawRect(rect)
        finally:p.end()
        self.setPixmap(pix)
        self.setFixedSize(pix.size())


def qt_image(bitmap):
    """Own the pixels before PDFium releases its backing buffer."""
    fmt = {
        "BGR": QImage.Format_BGR888,
        "RGB": QImage.Format_RGB888,
        "L": QImage.Format_Grayscale8,
        "RGBA": QImage.Format_RGBA8888,
        "RGBX": QImage.Format_RGBX8888,
    }.get(bitmap.mode)
    if fmt is not None:
        pixels = memoryview(bitmap.buffer).cast("B")
        image = QImage(pixels, bitmap.width, bitmap.height, bitmap.stride, fmt)
        if not image.isNull():
            return image.copy()
    rgba = bitmap.to_pil().convert("RGBA")
    raw = rgba.tobytes()
    return QImage(raw, rgba.width, rgba.height, rgba.width*4, QImage.Format_RGBA8888).copy()


def render(e,i):
    data=e.draft.data
    e.region=None
    if e.search_data is not data:
        e.find_hit=None
        e.search_data=data
    found=e.find_hit if e.find_hit and e.find_hit[0]==i else None
    e.selected_boxes=found[3] if found else []
    image=e.preview
    with pdfium.PdfDocument(data) as d:
        d.init_forms()
        with closing(d[i]) as page:
            objects=pdf.page_text_objects(page)
            w,h=page.get_size()
            view=e.scroll.viewport()
            vw,vh=(max(80,view.width()-18),max(80,view.height()-8)) if view.isVisible() else (720,710)
            z=e.zoom.currentIndex()
            scale=vw/max(w,1) if z==5 else min(vw/max(w,1),vh/max(h,1)) if not z else (0,.75,1,1.5,2,1,3,4,.5)[z]*96/72
            image.scale=min(scale,3200/max(w,h,1))
            with closing(page.render(scale=min(scale,3200/max(w,h,1)),draw_annots=True)) as bitmap:
                conv=bitmap.get_posconv(page)
                image.mapping=conv.to_page(0,0),conv.to_page(1,0),conv.to_page(0,1)
                image.stroke=[]
                image.corner=None
                def project(box):
                    l,b,r,t=box
                    x1,y1=conv.to_bitmap(l,b)
                    x2,y2=conv.to_bitmap(r,t)
                    return QRectF(min(x1,x2),min(y1,y2),max(1,abs(x2-x1)),max(1,abs(y2-y1)))
                image.pins={}
                for j,ref in enumerate(e.doc.pages[i].get("/Annots",[])):
                    a=ref.get_object()
                    if a.get("/Subtype")=="/Text" and a.get("/Rect"):
                        image.pins[j]=project(tuple(map(float,a["/Rect"])))
                image.boxes={idx:project(box) for idx,_,box in objects}
                image.outline=[project(b) for b in e.selected_boxes]
                image.original=QPixmap.fromImage(qt_image(bitmap))
    e.objects.blockSignals(True)
    e.objects.clear()
    for idx,text,_ in objects:e.objects.addItem(text,idx)
    e.objects.setPlaceholderText("Kliknij tekst na stronie lub wybierz element z listy…")
    e.objects.setCurrentIndex(0 if objects else -1)
    e.objects.blockSignals(False)
    e.object_bounds={idx:box for idx,_,box in objects}
    image.paint_selection()


def selected(e):
    idx=e.objects.currentData()
    if idx is None or idx not in e.object_bounds:return
    e.find_hit=None
    e.region=None
    e.selected_boxes=[e.object_bounds[idx]]
    e.preview.outline=[e.preview.boxes[idx]]
    e.preview.paint_selection()


def find(e,reverse=False):
    term=e.find_text.text().strip()
    if not term:return
    previous=e.find_hit if e.last_query==term and e.find_hit and e.find_hit[0]==e.current_index else None
    hit=pdf_review.find_text(e.draft.data,term,previous,e.current_index,reverse)
    e.last_query=term
    e.find_hit=hit
    if not hit:
        e.display(e.current_index)
        e.status.setText('Nie znaleziono tekstu. Dla strony ze skanem możesz użyć OCR.')
        return
    if e.current_index!=hit[0]:
        e.list.setCurrentRow(hit[0])
    else:e.display(hit[0])
    rect=e.preview.outline[0]
    e.scroll.ensureVisible(int(rect.center().x()),int(rect.center().y()))
    e.status.setText('Znaleziono na stronie '+str(hit[0]+1)+'.')


def mark(e):
    if not e.selected_boxes:
        e.highlighter.toggle()
        return
    e.apply(pdf_review.highlight(e.draft.data,e.current_index,e.selected_boxes,e.marker.currentData()))


def extract(e):
    spec,ok=QInputDialog.getText(e,'Wydziel strony','Oddziel numery stron przecinkiem, a zakresy zapisz z łącznikiem.',text=str(e.current_index+1))
    if not ok:return
    data=pdf_review.extract(e.draft.data,spec)
    path,_=QFileDialog.getSaveFileName(e,'Zapisz wybrane strony',e.draft.title+' - strony.pdf','PDF (*.pdf)')
    if path:
        if not path.lower().endswith('.pdf'):path+='.pdf'
        write_file(path,data)
        e.status.setText('Zapisano wybrane strony · '+path)
