"""Original scalable Wallfice document marks and the W monogram."""

from functools import lru_cache
from PySide6.QtCore import Qt, QRectF, QPointF
from PySide6.QtGui import (
    QPixmap,
    QPainter,
    QPainterPath,
    QPen,
    QColor,
    QIcon,
    QLinearGradient,
    QBrush,
)

TONES = {
    "docx": ("#8acaff", "#2068ed"),
    "xlsx": ("#a3e979", "#199846"),
    "pptx": ("#ffc463", "#f26615"),
    "pdf": ("#ff9ca7", "#db2848"),
}


@lru_cache(maxsize=8)
def paper(kind):
    pm = QPixmap(240, 240)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(2.4, 2.4)
    start, end = TONES[kind]
    fill = QLinearGradient(10, 4, 78, 94)
    fill.setColorAt(0, QColor(start))
    fill.setColorAt(1, QColor(end))
    shape = QPainterPath()
    shape.moveTo(23, 5)
    shape.lineTo(62, 5)
    shape.lineTo(92, 35)
    shape.lineTo(92, 81)
    shape.quadTo(92, 95, 78, 95)
    shape.lineTo(22, 95)
    shape.quadTo(8, 95, 8, 81)
    shape.lineTo(8, 20)
    shape.quadTo(8, 5, 23, 5)
    p.fillPath(shape, fill)
    fold = QPainterPath()
    fold.moveTo(62, 5)
    fold.lineTo(62, 24)
    fold.quadTo(62, 35, 73, 35)
    fold.lineTo(92, 35)
    p.fillPath(fold, QColor(255, 255, 255, 210))
    p.setPen(QPen(Qt.white, 4, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    if kind == "docx":
        for y, x in [(37, 50), (50, 75), (63, 67), (76, 46)]:
            p.drawLine(26, y, x, y)
    elif kind == "xlsx":
        for i in range(3):
            for j in range(3):
                p.fillRect(
                    23 + i * 19,
                    38 + j * 15,
                    16,
                    12,
                    QColor(255, 255, 255, 240 - i * 23),
                )
    elif kind == "pptx":
        p.setPen(Qt.NoPen)
        p.setBrush(Qt.white)
        p.drawPie(19, 38, 43, 43, 90 * 16, 270 * 16)
        p.drawPie(23, 34, 43, 43, 0, 90 * 16)
        for y in (54, 64):
            p.fillRect(66, y, 15, 4, Qt.white)
    else:
        font = p.font()
        font.setBold(True)
        font.setPixelSize(27)
        p.setFont(font)
        p.drawText(QRectF(8, 37, 84, 45), Qt.AlignCenter, "PDF")
    p.end()
    return QIcon(pm)


def brand(dark=False):
    pix = QPixmap(420, 100)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(2, 2)
    grad = QLinearGradient(4, 5, 58, 40)
    for x, col in [(0, "#1ad4bd"), (0.56, "#009caa"), (1, "#00607a")]:
        grad.setColorAt(x, QColor(col))
    p.setPen(QPen(QBrush(grad), 9, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.drawPolyline(
        [QPointF(x, y) for x, y in [(6, 13), (18, 37), (31, 13), (44, 37), (55, 13)]]
    )
    p.setPen(QColor("#edf7ff" if dark else "#132435"))
    f = p.font()
    f.setPixelSize(23)
    f.setBold(True)
    p.setFont(f)
    p.drawText(QRectF(68, 0, 110, 50), Qt.AlignVCenter, "Wallfice")
    f.setBold(False)
    f.setPixelSize(16)
    p.setFont(f)
    p.drawText(QRectF(174, 1, 36, 50), Qt.AlignVCenter, "3.0")
    p.end()
    pix.setDevicePixelRatio(2)
    return pix
