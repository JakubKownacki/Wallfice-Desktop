"""Insert a transparent freehand illustration into the current paragraph."""
from io import BytesIO

from PySide6.QtCore import Qt, QByteArray, QBuffer, QIODevice, QPointF
from PySide6.QtGui import QColor, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (QColorDialog, QComboBox, QDialog, QDialogButtonBox, QHBoxLayout,
    QLabel, QPushButton, QSpinBox, QVBoxLayout, QWidget)
from docx.shared import Cm
from .word_commands import inline, require_edit


class Pad(QWidget):
    def __init__(self,parent):
        super().__init__(parent)
        self.setMinimumSize(500,270)
        self.strokes=[]
        self.color=QColor("#1c3e68")
        self.width_px=3
        self.highlighter=False

    def mousePressEvent(self,event):
        if event.button()==Qt.LeftButton:
            color=QColor(self.color)
            color.setAlpha(85 if self.highlighter else 255)
            self.strokes.append((color,self.width_px*(4 if self.highlighter else 1),[event.position()]))
            self.update()

    def mouseMoveEvent(self,event):
        if self.strokes and event.buttons() & Qt.LeftButton:
            self.strokes[-1][2].append(event.position())
            self.update()

    def paint_strokes(self,painter):
        from PySide6.QtGui import QPainterPath
        painter.setRenderHint(QPainter.Antialiasing)
        for color,w,points in self.strokes:
            painter.setPen(QPen(color,w,Qt.SolidLine,Qt.RoundCap,Qt.RoundJoin))
            if len(points)==1:
                painter.drawPoint(points[0])
            else:
                path=QPainterPath(points[0])
                for p in points[1:]:
                    path.lineTo(p)
                painter.drawPath(path)

    def paintEvent(self,event):
        painter=QPainter(self)
        painter.fillRect(self.rect(),Qt.white)
        self.paint_strokes(painter)
        painter.end()

    def png(self):
        canvas=QPixmap(self.size())
        canvas.fill(Qt.transparent)
        painter=QPainter(canvas)
        self.paint_strokes(painter)
        painter.end()
        img=canvas.toImage()
        # The source document should contain the drawing at its actual aspect ratio.
        if self.strokes:
            from PySide6.QtCore import QRectF
            points=[p for _,_,stroke in self.strokes for p in stroke]
            pad=max(w for _,w,_ in self.strokes)/2+3
            x,y=min(p.x() for p in points),min(p.y() for p in points)
            bounds=QRectF(x-pad,y-pad,max(p.x() for p in points)-x+pad*2,
                          max(p.y() for p in points)-y+pad*2).toAlignedRect().intersected(img.rect())
            img=img.copy(bounds)
        data=QByteArray()
        buf=QBuffer(data)
        buf.open(QIODevice.WriteOnly)
        img.save(buf,"PNG")
        buf.close()
        return bytes(data),max(0.5,min(14,img.width()*2.54/96))


def draw(e,marker=False):
    require_edit(e)
    dialog=QDialog(e)
    dialog.setWindowTitle("Rysowanie w dokumencie")
    layout=QVBoxLayout(dialog)
    pad=Pad(dialog)
    row=QHBoxLayout()
    layout.addLayout(row)
    pen=QComboBox()
    pen.addItems(["Pióro","Zakreślacz"])
    pen.setCurrentIndex(int(marker))
    pad.highlighter=marker
    if marker:
        pad.color=QColor("#E2B300")
    pen.currentIndexChanged.connect(lambda value:setattr(pad,"highlighter",bool(value)))
    row.addWidget(pen)
    row.addWidget(QLabel("Grubość"))
    width=QSpinBox()
    width.setRange(1,12)
    width.setValue(3)
    width.valueChanged.connect(lambda value:setattr(pad,"width_px",value))
    row.addWidget(width)
    color=QPushButton("Kolor…")
    def select():
        picked=QColorDialog.getColor(pad.color,dialog,"Kolor tuszu")
        if picked.isValid():
            pad.color=picked
    color.clicked.connect(select)
    row.addWidget(color)
    undo=QPushButton("Cofnij kreskę")
    def undo_stroke():
        if pad.strokes:
            pad.strokes.pop()
            pad.update()
    undo.clicked.connect(undo_stroke)
    row.addWidget(undo)
    row.addStretch()
    layout.addWidget(pad)
    buttons=QDialogButtonBox(QDialogButtonBox.Ok|QDialogButtonBox.Cancel)
    buttons.button(QDialogButtonBox.Ok).setText("Wstaw rysunek")
    buttons.accepted.connect(dialog.accept)
    buttons.rejected.connect(dialog.reject)
    layout.addWidget(buttons)
    if dialog.exec()!=QDialog.Accepted or not pad.strokes:
        return
    data,width_cm=pad.png()
    def picture(doc):
        p=doc.add_paragraph()
        p.add_run().add_picture(BytesIO(data),width=Cm(width_cm))
        p._p.getparent().remove(p._p)
        return p.runs[0]._r
    inline(e,picture)
