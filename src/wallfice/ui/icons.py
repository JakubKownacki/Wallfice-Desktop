from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap, QPolygonF


RESOURCES = Path(__file__).resolve().parents[1] / "resources"


def icon(name, color="#34465c", size=24):
    if name == "brand":
        return QIcon(str(RESOURCES / "wallfice.ico"))
    pm = QPixmap(48, 48)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(2, 2)
    p.setPen(QPen(QColor(color), 1.6, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))

    def path(points):
        p.drawPolyline(QPolygonF([QPointF(x, y) for x, y in points]))

    if name in ("folder", "add"):
        path([(2, 7), (2, 5), (9, 5), (11, 7), (21, 7), (21, 19), (2, 19), (2, 7)])
        if name == "add":
            path([(8, 13), (15, 13)])
            path([(11.5, 10), (11.5, 16)])
    elif name == "table":
        p.drawRoundedRect(QRectF(3, 4, 18, 16), 1, 1)
        path([(3, 10), (21, 10)])
        path([(3, 15), (21, 15)])
        path([(10, 4), (10, 20)])
    elif name == "undo":
        path([(8, 5), (3, 10), (8, 15)])
        path([(3, 10), (14, 10), (18, 12), (19, 15), (18, 18), (14, 19), (10, 19)])
    elif name == "home":
        p.drawRoundedRect(QRectF(2.5, 4, 19, 13), 1, 1)
        path([(12, 17), (12, 20)])
        path([(8, 20), (16, 20)])
    elif name == "calendar":
        p.drawRoundedRect(QRectF(3, 5, 18, 16), 1, 1)
        path([(3, 10), (21, 10)])
        path([(7, 3), (7, 7)])
        path([(17, 3), (17, 7)])
    elif name == "mail":
        p.drawRoundedRect(QRectF(2, 5, 20, 14), 1, 1)
        path([(2, 6), (12, 13), (22, 6)])
    elif name == "search":
        p.drawEllipse(QRectF(3,3,13,13))
        path([(14,14),(21,21)])
    elif name == "open":
        path([(12, 4), (20, 4), (20, 12)])
        path([(20, 4), (10, 14)])
        path([(8, 6), (4, 6), (4, 20), (18, 20), (18, 16)])
    elif name == "arrow":
        path([(3, 12), (20, 12), (14, 6)])
        path([(20, 12), (14, 18)])
    else:
        path([(5, 2), (15, 2), (20, 7), (20, 21), (5, 21), (5, 2)])
        path([(15, 2), (15, 7), (20, 7)])
        path([(8, 12), (17, 12)])
        path([(8, 16), (15, 16)])
    p.end()
    return QIcon(pm)
