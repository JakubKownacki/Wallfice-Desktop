"""Small, finite animations of the interface. Never move a layout or a document."""
from weakref import WeakSet

from PySide6.QtCore import Qt, QRectF, QPointF, QVariantAnimation, QEasingCurve
from PySide6.QtGui import QPainter, QPainterPath, QColor, QPen, QLinearGradient, QPixmap, QIcon
from PySide6.QtWidgets import (QWidget, QLabel, QPushButton, QStyle, QStylePainter,
                               QStyleOptionButton, QTabBar, QVBoxLayout)
from shiboken6 import isValid

from . import icons, theme

_enabled = True
_playing = WeakSet()


def enabled():
    return _enabled


def set_enabled(enabled):
    global _enabled
    _enabled = enabled
    if not enabled:
        for tween in list(_playing):
            if isValid(tween):
                tween.stop()
                tween.setCurrentTime(tween.duration() if tween.reveal else 0)


def animation(widget, duration, *, reveal=False):
    tween = QVariantAnimation(widget)
    tween.reveal = reveal
    tween.setDuration(duration)
    tween.setStartValue(0.)
    tween.setEndValue(1.)
    tween.setEasingCurve(QEasingCurve.OutCubic)
    tween.valueChanged.connect(lambda _: widget.update())
    _playing.add(tween)
    return tween


class HoverButton(QPushButton):
    """Use Qt's normal button metrics, accessibility and shortcut handling."""
    anim = None

    def lift(self):
        return self.anim.currentValue() if _enabled and self.anim else 0.

    def enterEvent(self, e):
        if _enabled and self.isEnabled():
            if self.anim is None:
                self.anim = animation(self, 165)
            self.anim.setDirection(QVariantAnimation.Forward)
            self.anim.start()
        super().enterEvent(e)

    def leaveEvent(self, e):
        if _enabled and self.anim:
            self.anim.setDirection(QVariantAnimation.Backward)
            self.anim.start()
        super().leaveEvent(e)

    def paintEvent(self, e):
        lift = self.lift()
        if not lift or self.isDown():
            return super().paintEvent(e)
        option = QStyleOptionButton()
        self.initStyleOption(option)
        p = QStylePainter(self)
        p.drawControl(QStyle.CE_PushButtonBevel, option)
        option.rect.translate(0, -round(lift * 2))
        p.drawControl(QStyle.CE_PushButtonLabel, option)
        p.end()


def badge(glyph, colour):
    pm = QPixmap(96, 96)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(colour))
    p.drawRoundedRect(1, 1, 94, 94, 28, 28)
    glyph.paint(p, 18, 18, 60, 60)
    p.end()
    return QIcon(pm)


class Reveal:
    tween = None

    def showEvent(self, e):
        super().showEvent(e)
        if _enabled:
            if self.tween is None:
                self.tween = animation(self, self.duration, reveal=True)
            self.tween.start()

    def hideEvent(self, e):
        if self.tween:
            self.tween.stop()
        super().hideEvent(e)

    def progress(self):
        return self.tween.currentValue() if _enabled and self.tween else 1.


class Heading(Reveal, QLabel):
    """Keep the text as a native, wrappable QLabel beside the app mark."""
    duration = 310

    def __init__(self):
        super().__init__()
        self.setContentsMargins(39, 0, 0, 0)
        self.setMinimumHeight(34)

    def paintEvent(self, event):
        super().paintEvent(event)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.translate(16, self.height() / 2)
        t = self.progress()
        p.rotate(-18 * (1 - t))
        p.scale(.7 + .3 * t, .7 + .3 * t)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(icons.INK))
        p.drawRoundedRect(-15, -15, 30, 30, 9, 9)
        p.scale(.38, .38)
        p.translate(-30.5, -25)
        icons.monogram(p)
        p.end()


def star(p, x, y, radius, colour):
    path = QPainterPath()
    path.moveTo(x, y - radius)
    for dx, dy in ((1, 0), (0, 1), (-1, 0), (0, -1)):
        path.quadTo(x, y, x + dx * radius, y + dy * radius)
    p.fillPath(path, QColor(colour))


class Hero(Reveal, QWidget):
    """The film's opening fan, drawn into the free space beside the actions."""
    duration = 340

    def __init__(self, home):
        super().__init__()
        self.home = home
        self.setObjectName("deskHero")

    def paintEvent(self, event):
        c = self.home.colours
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        bounds = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        shape = QPainterPath()
        shape.addRoundedRect(bounds, 12, 12)
        if c == theme.HIGH:
            p.setPen(QPen(QColor(c.line), 2))
            p.drawPath(shape)
            p.end()
            return
        p.setClipPath(shape)
        p.fillPath(shape, QColor(icons.INK))
        w, h = self.width(), self.height()
        space = w - self.layout().minimumSize().width()
        if self.home.show_lake:
            photo = self.home.lake
            if not photo.isNull():
                size = photo.size().scaled(w, h, Qt.KeepAspectRatioByExpanding)
                p.drawPixmap(0, (h - size.height()) // 2, size.width(), size.height(), photo)
                veil = QLinearGradient(0, 0, w, 0)
                veil.setColorAt(0, QColor(8, 29, 51, 248))
                veil.setColorAt(.55, QColor(8, 29, 51, 182))
                veil.setColorAt(1, QColor(8, 29, 51, 38))
                p.fillPath(shape, veil)
        if space > 150 and w > 765:
            progress = self.progress()
            scale = min(space / 460, h / 180, max(.42, (w-590)/430), 1.08)
            p.translate(w - min(space * .62 + 135, w * .355), h * .49)
            p.scale(scale, scale)
            p.setPen(QPen(QColor(64, 226, 205, 51), .95))
            for i in range(10):
                radius = 92 + i * 18 + progress * 12
                p.drawEllipse(QPointF(0, 12), radius, radius)
            p.setPen(Qt.NoPen)
            for x, y, n, tint in [(-207,-38,12,icons.LIME), (183,-61,9,icons.SEA),
                                   (216,32,14,icons.SUN), (-168,60,8,icons.LILAC)]:
                star(p, x, y, n * progress, tint)
            # Stagger the four pages without moving the two live buttons.
            for i, (kind, x, y, tilt) in enumerate((
                ("docx", -115, 8, -16), ("pptx", 115, 8, 16),
                ("xlsx", -40, -8, -6), ("pdf", 40, -1, 7),
            )):
                t = max(0., min(1., (progress - .075 * i) / .775))
                p.save()
                p.translate(x * t, y + (1 - t) * 29)
                p.rotate(tilt * t)
                p.setBrush(QColor(3, 17, 31, 90))
                p.drawRoundedRect(-42, -39, 92, 102, 10, 10)
                p.setRenderHint(QPainter.SmoothPixmapTransform)
                icons.paper(kind).paint(p, -60, -60, 120, 120)
                p.restore()
        p.end()


class EmptyPanel(Reveal, QWidget):
    """Illustrate an empty list without inventing entries or covering the message."""
    duration = 255

    def __init__(self, caption, files=False):
        super().__init__()
        self.files = files
        self.caption = caption
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(0)
        box.addStretch()
        box.addSpacing(55 if theme.current()!=theme.HIGH else 4)
        caption.setAlignment(Qt.AlignCenter)
        box.addWidget(caption)
        box.addStretch()

    def paintEvent(self, e):
        if theme.current() == theme.HIGH:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.translate(self.width() / 2, self.caption.y() - 31)
        p.scale(.72 + .13 * self.progress(), .72 + .13 * self.progress())
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(icons.LILAC if self.files else icons.SEA))
        p.drawEllipse(-27, -27, 54, 54)
        star(p, -38, -14, 8, icons.ORANGE)
        star(p, 36, 12, 6, icons.MINT)
        p.rotate(-8 + 12 * (1 - self.progress()))
        p.setPen(QPen(QColor(icons.INK), 2.4, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.setBrush(QColor(icons.SUN if self.files else "#ffffff"))
        if self.files:
            p.drawRoundedRect(-18, -13, 16, 11, 3, 3)
            p.drawRoundedRect(-18, -9, 36, 23, 3, 3)
            p.setBrush(QColor("#ffffff"))
            p.drawRoundedRect(-12, -5, 24, 13, 2, 2)
            p.setBrush(QColor(icons.SUN))
            p.drawRoundedRect(-18, 0, 36, 14, 3, 3)
        else:
            p.drawRoundedRect(-15, -13, 30, 28, 4, 4)
            p.drawLine(-14, -5, 14, -5)
            for x in (-8, 8):
                p.drawLine(x, -16, x, -10)
            p.drawLine(-5, 4, -1, 8)
            p.drawLine(-1, 8, 6, 1)
        p.end()


class FilmTabs(QTabBar):
    """Move a slim accent between tabs without touching their pages or focus."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self._selected = -1
        self._origin = QRectF()
        self._line = animation(self, 205, reveal=True)
        self.currentChanged.connect(self._select)

    def _select(self, index):
        self._line.stop()
        if _enabled and self.isVisible() and 0 <= self._selected < self.count() and index >= 0:
            self._origin = QRectF(self.tabRect(self._selected))
            self._line.start()
        self._selected = index

    def paintEvent(self, event):
        super().paintEvent(event)
        if not _enabled or self.currentIndex() < 0:
            return
        target = self.tabRect(self.currentIndex())
        if target.isEmpty():
            return
        t = self._line.currentValue() if self._line.state() == QVariantAnimation.Running else 1.
        left = self._origin.left() * (1 - t) + target.left() * t
        width = self._origin.width() * (1 - t) + target.width() * t
        p = QPainter(self)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(icons.MINT))
        p.setRenderHint(QPainter.Antialiasing)
        p.drawRoundedRect(QRectF(left + 5, target.bottom() - 2, max(0, width - 10), 3), 1.5, 1.5)
        p.end()
