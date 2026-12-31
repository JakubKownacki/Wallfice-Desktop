"""Vector artwork shared by the Windows icon, chrome and file pickers."""
from functools import lru_cache
from hashlib import sha256

from PySide6.QtCore import Qt, QRectF
from PySide6.QtGui import (
    QPixmap, QPainter, QPainterPath, QPen, QColor, QIcon, QFontDatabase, QFont,
)

from ..icons import RESOURCES

INK = "#0d2a41"
MINT = "#1ccebe"
LIME = "#d5fa68"
SKY = "#79cefe"
ORANGE = "#ff9867"
LILAC = "#cabaff"
SUN = "#ffdf71"
SEA = "#84f5d6"
CORAL = "#ff806e"
GROUP_COLOURS = (SKY, LILAC, CORAL, ORANGE, SEA, SUN, LIME)
TONES = {
    "docx": (SKY, "#369bd4"),
    "xlsx": (LIME, "#94c441"),
    "pptx": (ORANGE, "#e65a34"),
    "pdf": (CORAL, "#cb4051"),
    "www": (LILAC, "#9077da"),
}


@lru_cache(maxsize=1)
def family():
    """Load both weights from the offline package after Qt has started."""
    name = "Segoe UI"
    fonts = {
        "400Regular": "20ccb90498d8ca511bb0be31a74eccd5f29fbe1161852ef72781b703929e98ec",
        "700Bold": "3764a2ce62fa95596c3315c1a0ca379e7cf827ed397c97fc036925b9b20b74dc",
    }
    for weight, expected in fonts.items():
        try:
            with (RESOURCES / f"DMSans_{weight}.ttf").open("rb") as source:
                data = source.read(2_000_000)
        except OSError:
            continue
        if sha256(data).hexdigest() != expected:
            continue
        index = QFontDatabase.addApplicationFontFromData(data)
        if index >= 0:
            names = QFontDatabase.applicationFontFamilies(index)
            if names:
                name = names[0]
    return name


def display_font(size):
    font = QFont(family())
    font.setBold(True)
    font.setPixelSize(size)
    return font


@lru_cache(maxsize=8)
def paper(kind):
    pm = QPixmap(240, 240)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(2.4, 2.4)
    start, end = TONES[kind]
    shape = QPainterPath()
    shape.moveTo(20, 4)
    shape.lineTo(62, 4)
    shape.lineTo(88, 30)
    shape.lineTo(88, 87)
    shape.quadTo(88, 96, 79, 96)
    shape.lineTo(20, 96)
    shape.quadTo(12, 96, 12, 87)
    shape.lineTo(12, 13)
    shape.quadTo(12, 4, 20, 4)
    p.fillPath(shape, QColor(start))
    fold = QPainterPath()
    fold.moveTo(62, 4)
    fold.lineTo(62, 30)
    fold.lineTo(88, 30)
    p.fillPath(fold, QColor(end))
    ink = QColor(INK)
    p.setPen(QPen(ink, 5, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    if kind == "docx":
        for y, x in [(37, 49), (50, 72), (63, 72), (76, 53)]:
            p.drawLine(28, y, x, y)
    elif kind == "xlsx":
        for i in range(3):
            for j in range(3):
                p.fillRect(25 + i * 18, 38 + j * 15, 14, 11, ink)
    elif kind == "pptx":
        p.setPen(Qt.NoPen)
        p.setBrush(ink)
        p.drawPie(27, 38, 42, 42, 90 * 16, 270 * 16)
        p.drawPie(32, 33, 42, 42, 0, 90 * 16)
    elif kind=="www":
        p.setPen(QPen(ink, 4, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawEllipse(27,35,46,46)
        p.drawEllipse(40,35,20,46)
        p.drawLine(28,58,72,58)
    else:
        p.setFont(display_font(26))
        p.drawText(QRectF(8, 35, 84, 45), Qt.AlignCenter, "PDF")
    p.end()
    return QIcon(pm)


def monogram(p):
    """The folded W in the original artwork's coordinate system (1254 square)."""
    p.save()
    p.translate(0.5, 9.6)
    p.scale(60 / 870, 60 / 870)
    p.translate(-192, -414)
    w = QPainterPath()
    w.moveTo(1000, 414)
    w.lineTo(969, 414)
    w.quadTo(942, 414, 929, 439)
    w.lineTo(808, 676)
    w.quadTo(806, 680, 804, 676)
    w.lineTo(688, 452)
    w.cubicTo(661, 402, 593, 402, 566, 452)
    w.lineTo(449, 676)
    w.quadTo(447, 680, 445, 676)
    w.lineTo(329, 452)
    w.cubicTo(289, 378, 164, 423, 198, 503)
    w.lineTo(365, 811)
    w.cubicTo(402, 876, 492, 876, 525, 811)
    w.lineTo(625, 618)
    w.quadTo(627, 614, 629, 618)
    w.lineTo(728, 811)
    w.cubicTo(764, 876, 855, 876, 889, 811)
    w.lineTo(1056, 505)
    w.quadTo(1062, 494, 1062, 484)
    w.closeSubpath()
    p.fillPath(w, QColor("#19ccbf"))
    fold = QPainterPath()
    fold.moveTo(1000, 414)
    fold.lineTo(1062, 484)
    fold.lineTo(1000, 484)
    p.fillPath(fold, QColor("#089c97"))
    p.restore()


@lru_cache(maxsize=4)
def brand(dark=False, compact=False):
    pix = QPixmap(122 if compact else 420, 100)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(2, 2)
    monogram(p)
    if not compact:
        p.setPen(QColor("#f9faf0" if dark else INK))
        p.setFont(display_font(28))
        p.drawText(QRectF(70, 0, 128, 50), Qt.AlignVCenter, "Wallfice")
    p.end()
    pix.setDevicePixelRatio(2)
    return pix
