from PySide6.QtWidgets import QDialog,QVBoxLayout,QLabel,QRubberBand
from PySide6.QtCore import QRect,Qt
from PIL import ImageDraw
from .dom_widgets import label,row,btn,save,pixmap,quick

def mask(parent,page):
    original=quick.page_image(page,3200 if page.ext=='.pdf' else 0)
    if original.width*original.height>30000000:raise ValueError("Zmniejsz obraz do 30 megapikseli.")
    dialog=QDialog(parent);dialog.setWindowTitle("Zasłoń dane na kopii")
    area=parent.screen().availableGeometry()
    box=QVBoxLayout(dialog);rects=[]
    class Drawing(QLabel):
        def mousePressEvent(self,e):
            self.start=e.position().toPoint()
            self.band=QRubberBand(QRubberBand.Rectangle,self)
            self.band.setGeometry(QRect(self.start,self.start));self.band.show()
        def mouseMoveEvent(self,e):
            if getattr(self,'band',None):self.band.setGeometry(QRect(self.start,e.position().toPoint()).normalized())
        def mouseReleaseEvent(self,e):
            if not getattr(self,'band',None):return
            pos=self.band.geometry().intersected(self.rect());self.band.hide();self.band.deleteLater();self.band=None
            if pos.width()<3 or pos.height()<3:return
            x,y=original.width/self.width(),original.height/self.height()
            rects.append((int(x*pos.left()),int(y*pos.top()),int(x*(pos.right()+1)),int(y*(pos.bottom()+1))))
            show()
    canvas=Drawing();canvas.setCursor(Qt.CrossCursor)
    def image():
        im=quick.white(original.copy())
        pen=ImageDraw.Draw(im)
        for rect in rects:pen.rectangle(rect,fill='black')
        im.info.clear()
        return im
    def show():
        im=image();im.thumbnail((int(area.width()*.78),int(area.height()*.70)))
        pm=pixmap(im);canvas.setPixmap(pm);canvas.setFixedSize(pm.size())
    def export():
        if not rects:raise ValueError("Najpierw zakryj obszar.")
        if save(dialog,page.path.stem+' - zakryte','.png',quick.encode(image())):dialog.accept()
    box.addWidget(label("Przeciągnij po danych. Zapiszesz tylko widoczną stronę jako nowy obraz PNG.","mini",True))
    box.addWidget(canvas,0,Qt.AlignCenter);show()
    box.addLayout(row(btn('Cofnij',lambda:(rects.pop() if rects else None,show())),None,btn('Zapisz kopię PNG',export,'FileOutput','go')))
    dialog.exec()

