"""Small, keyboard-accessible native views used by Wallfice Edu."""

from PySide6.QtCore import Qt, QPointF, QRectF
from PySide6.QtGui import QColor, QPainter, QPen, QPainterPath, QPolygonF, QBrush, QFont
from PySide6.QtWidgets import (
    QFrame,
    QWidget,
    QLabel,
    QHBoxLayout,
    QVBoxLayout,
    QPushButton,
    QComboBox,
    QLineEdit,
    QSizePolicy,
    QGraphicsScene,
    QGraphicsView,
    QGraphicsTextItem,
)
from .dom_widgets import guarded

CSS = """
#edu { background:#f4f6fb; }
#edu QWidget { color:#182d42; font-size:14px; font-family:"Segoe UI","DejaVu Sans"; }
#edu QScrollArea,#edu QWidget#canvas,#edu QWidget#viewport {background:#f4f6fb;border:0}
#edu QFrame#bar {background:#ffffff; border-bottom:1px solid #e4e9f2}
#edu QFrame#panel {background:#ffffff; border:1px solid #dfe6f0; border-radius:16px}
#edu QFrame#hero {background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #103945,stop:1 #146362); border-radius:20px}
#edu QFrame#sky {background:#e8efff; border-radius:13px}
#edu QFrame#mint {background:#ddf6ed; border-radius:13px}
#edu QFrame#rose {background:#fcece3; border-radius:13px}
#edu QFrame#violet {background:#efeafb; border-radius:13px}
#edu QLabel {background:transparent; border:none; padding:0}
#edu QLabel#brand {color:#11665f;font-size:21px;font-weight:800}
#edu QLabel#title {font-size:26px;font-weight:750}
#edu QLabel#heroTitle {font-size:26px;font-weight:750;color:white}
#edu QLabel#heroOver {font-size:12px;color:#99ead5;font-weight:700;letter-spacing:1px}
#edu QLabel#heroSub {color:#dcf7ee; font-size:14px}
#edu QLabel#subtitle {font-size:17px;font-weight:680}
#edu QLabel#number {font-size:24px;font-weight:750}
#edu QLabel#sub {color:#4b6176; font-size:13px}
#edu QLabel#over {color:#13716a; font-size:12px;font-weight:700;letter-spacing:1px}
#edu QLabel#question {font-size:23px;font-weight:650}
#edu QLabel#solution {font-size:19px;font-weight:650;color:#13564e}
#edu QPushButton {border-radius:9px; background:#fff; border:1px solid #d4dfeb;color:#213b52; padding:9px 14px; font-weight:600; min-height:18px}
#edu QPushButton:hover {background:#f0f7fa;border-color:#94b1c3}
#edu QPushButton#primary {background:#087567;color:white;border:1px solid #087567}
#edu QPushButton#primary:hover {background:#095a51}
#edu QPushButton#light {background:#b4f1d8;color:#123e40;border-color:#b4f1d8}
#edu QPushButton#light:hover {background:#d6ffed}
#edu QPushButton#nav {border:1px solid transparent; background:transparent;color:#4c6479;padding:9px 11px;}
#edu QPushButton#active,#edu QPushButton#nav:hover {background:#e4f5ef;color:#075c53;border-color:#e4f5ef;padding:9px 11px}
#edu QPushButton#bad {color:#9e3a32}
#edu QPushButton:disabled {background:#e9eef4;color:#758292;border-color:#dbe5ed}
#edu QPushButton:focus,#edu QLineEdit:focus,#edu QPlainTextEdit:focus,#edu QComboBox:focus {border:2px solid #3972df}
#edu QLineEdit,#edu QPlainTextEdit,#edu QSpinBox,#edu QDateEdit,#edu QComboBox,#edu QTableWidget {
background:white; border:1px solid #cdd9e5; border-radius:8px; padding:7px; color:#152e43; selection-color:white; selection-background-color:#157669; min-height:20px }
#edu QComboBox {padding-right:22px}
#edu QComboBox QAbstractItemView {background:white;color:#1c394b;selection-background-color:#cfeee7;selection-color:#103d39}
#edu QTableWidget {gridline-color:#eaf0f6; padding:0}
#edu QHeaderView::section {background:#ebf1f7;color:#31465a;padding:7px;border:0}
#edu QProgressBar {background:#dfe8f1;border-radius:4px;max-height:8px;border:0}
#edu QProgressBar::chunk {background:#14a187;border-radius:4px}
#edu QCheckBox {spacing:8px}
"""


def text(value, kind="", wrap=True):
    label = QLabel()
    label.setObjectName(kind)
    label.setTextFormat(Qt.PlainText)
    label.setText(str(value))
    label.setWordWrap(wrap)
    label.setTextInteractionFlags(Qt.TextSelectableByMouse)
    if wrap:
        label.setMinimumWidth(1)
        label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
    return label


def button(title, fn, kind=""):
    w = QPushButton(title.replace("&", "&&"))
    w.setObjectName(kind)
    w.setCursor(Qt.PointingHandCursor)
    w.setAccessibleName(title)
    w.setAutoDefault(False)
    w.clicked.connect(guarded(w, fn))
    return w


def panel(kind="panel", pad=18):
    w = QFrame()
    w.setObjectName(kind)
    lay = QVBoxLayout(w)
    lay.setContentsMargins(pad, pad, pad, pad)
    lay.setSpacing(10)
    return w, lay


def line(*items):
    lay = QHBoxLayout()
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(9)
    for w in items:
        if w is None:
            lay.addStretch()
        elif isinstance(w, tuple) and isinstance(w[0], QVBoxLayout):
            lay.addLayout(*w)
        elif isinstance(w, tuple):
            lay.addWidget(*w)
        elif isinstance(w, (QHBoxLayout, QVBoxLayout)):
            lay.addLayout(w)
        else:
            lay.addWidget(w)
    return lay


class Choice(QComboBox):
    # Some desktop themes omit the drop-down marker on styled fields.
    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.fillRect(self.width() - 22, 3, 18, self.height() - 6, QColor("#fff"))
        painter.setPen(QPen(QColor("#3a5369"), 1.8))
        x, y = self.width() - 14, self.height() / 2
        painter.drawPolyline(QPolygonF([QPointF(x - 4, y - 2), QPointF(x, y + 2), QPointF(x + 4, y - 2)]))
        painter.end()


def combo(values, default=None):
    box = Choice()
    box.addItems(list(values))
    box.setSizeAdjustPolicy(QComboBox.AdjustToContents)
    box.setMinimumContentsLength(8)
    if default is not None:
        box.setCurrentText(default)
    return box


def field(value, placeholder, limit=110):
    e = QLineEdit()
    e.setMaxLength(limit)
    e.setText(value)
    e.setPlaceholderText(placeholder)
    e.setAccessibleName(placeholder)
    e.setClearButtonEnabled(True)
    return e


class Book(QWidget):
    """Illustrated open notebook and bookmark, drawn at the actual device scale."""

    def __init__(self):
        super().__init__()
        self.setFixedSize(206, 142)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#297b74"))
        p.drawEllipse(32, 3, 136, 136)
        p.translate(98, 78)
        p.rotate(-10)
        for side in (-1, 1):
            p.save()
            p.scale(side, 1)
            for offset, ink in ((9, "#092e39"), (5, "#79ceb9"), (0, "#fff8e6" if side < 0 else "#fffdf7")):
                path = QPainterPath(QPointF(0, -31 + offset))
                path.quadTo(30, -49 + offset, 73, -36 + offset)
                path.lineTo(73, 40 + offset)
                path.quadTo(30, 26 + offset, 0, 43 + offset)
                path.closeSubpath()
                p.fillPath(path, QColor(ink))
            p.setPen(QPen(QColor("#9ab8b2"), 2))
            for y in range(-19, 25, 11):
                path = QPainterPath(QPointF(12, y))
                path.quadTo(32, y - 8, 60, y - 3)
                p.drawPath(path)
            p.restore()
        p.setBrush(QColor("#ffb76a"))
        p.drawPolygon(
            QPolygonF([QPointF(x, y) for x, y in [(34, -40), (47, -40), (47, -4), (40, -10), (34, -4)]])
        )
        p.setPen(QPen(QColor("#c6f7d8"), 2.4))
        for x, y, r in [(-75, -55, 5), (21, -59, 5), (90, -19, 8), (-89, 3, 7)]:
            p.drawLine(x - r, y, x + r, y)
            p.drawLine(x, y - r, x, y + r)
        p.end()


class Chart(QWidget):
    def __init__(self, days):
        super().__init__()
        self.days = days
        self.setFixedHeight(148)
        self.setAccessibleName(
            "Liczba odpowiedzi i trafień. " + " · ".join(f"{d} {n}, poprawnych {g}" for d, n, g in days)
        )

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        span = self.width() / len(self.days)
        top = max([1] + [n for _, n, _ in self.days])
        for i, (day, total, good) in enumerate(self.days):
            x = (i + 0.5) * span
            p.setPen(Qt.NoPen)
            for n, color in ((total, "#f1b08a"), (good, "#138875")):
                h = n * 85 / top
                if h:
                    p.setBrush(QColor(color))
                    p.drawRoundedRect(QRectF(x - 13, 112 - h, 26, h), 4, 4)
            p.setPen(QColor("#405665"))
            for y, v in ((90 - total * 85 / top, str(total)), (117, day)):
                p.drawText(QRectF(x - span / 2, y, span, 22), Qt.AlignCenter, v)
        p.end()


class MapView(QGraphicsView):
    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.resetTransform()
        factor = min(1.0, (self.viewport().width() - 14) / max(1, self.sceneRect().width()))
        if factor > 0:
            self.scale(factor, factor)
            self.verticalScrollBar().setValue(self.verticalScrollBar().minimum())


def mind_map(deck, cards):
    scene = QGraphicsScene()
    view = MapView(scene)
    scene.setParent(view)
    view.setRenderHint(QPainter.Antialiasing)
    view.setDragMode(QGraphicsView.ScrollHandDrag)
    view.setAccessibleName("Mapa pojęć. Przeciągnij, aby przesunąć.")
    view.setMinimumHeight(410)
    view.setStyleSheet("QGraphicsView{border:0;background:#f6f9fc}")

    def bubble(x, y, value, fg, bg, width):
        item = QGraphicsTextItem()
        item.setPlainText(value)
        item.setDefaultTextColor(QColor(fg))
        item.setTextWidth(width - 18)
        font = QFont("Segoe UI")
        font.setPixelSize(14)
        font.setBold(True)
        item.setFont(font)
        h = max(44, item.boundingRect().height() + 12)
        path = QPainterPath()
        path.addRoundedRect(QRectF(x, y - h / 2, width, h), 12, 12)
        scene.addPath(path, QPen(Qt.NoPen), QBrush(QColor(bg)))
        item.setPos(x + 9, y - item.boundingRect().height() / 2)
        scene.addItem(item)
        return h

    def connect(x, y, x2, y2):
        path = QPainterPath(QPointF(x, y))
        path.cubicTo(x + 65, y, x2 - 55, y2, x2, y2)
        edge = scene.addPath(path, QPen(QColor("#95b8bc"), 2))
        edge.setZValue(-1)

    y = 0
    for i, c in enumerate(cards):
        q = c.q[:55] + ("…" if len(c.q) > 55 else "")
        a = c.main[:64] + ("…" if len(c.main) > 64 else "")
        b = bubble(225, y, q, "#174457", ("#deefe9", "#e5e9fb", "#fdebdc")[i % 3], 212)
        h = bubble(475, y, a, "#304357", "#ffffff", 215)
        connect(437, y, 475, y)
        connect(164, 0, 225, y)
        y += max(h, b) + 27
    bubble(0, 0, deck.title[:55], "#ffffff", "#166760", 164)
    view.setSceneRect(scene.itemsBoundingRect().adjusted(-16, -16, 16, 16))
    view.setAlignment(Qt.AlignLeft | Qt.AlignTop)
    view.centerOn(345, 0)
    return view
