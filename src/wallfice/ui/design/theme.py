"""Shared Qt surfaces. Document pages and print colours remain independent."""

from dataclasses import dataclass
import re
from weakref import WeakKeyDictionary

from PySide6.QtCore import Qt
from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import QApplication
from wallfice.office import hub


@dataclass(frozen=True)
class Palette:
    base: str
    paper: str
    rail: str
    ink: str
    muted: str
    line: str
    accent: str
    active: str
    hover: str
    button: str
    inverse: str


LIGHT = Palette(
    "#e1eff6",
    "#f8fbfe",
    "#eaf3fa",
    "#142338",
    "#526579",
    "#d3e2ec",
    "#006970",
    "#aaebe8",
    "#e0f3f6",
    "#00747b",
    "#ffffff",
)
DARK = Palette(
    "#0e1927",
    "#1b2b3f",
    "#142337",
    "#edf6ff",
    "#bacde0",
    "#3d5267",
    "#7de2db",
    "#20555e",
    "#28475c",
    "#08757d",
    "#ffffff",
)
HIGH = Palette(
    "#000000",
    "#000000",
    "#000000",
    "#ffffff",
    "#ffffff",
    "#ffffff",
    "#ffef47",
    "#174d7c",
    "#184064",
    "#ffef47",
    "#000000",
)
MODES = ("Jasny", "Systemowy", "Nocny", "Wysoki kontrast")


def colors(mode):
    if mode == "Systemowy":
        return (
            DARK
            if QApplication.styleHints().colorScheme() == Qt.ColorScheme.Dark
            else LIGHT
        )
    return {"Nocny": DARK, "Wysoki kontrast": HIGH}.get(mode, LIGHT)


def common(c):
    font = (
        "Segoe UI Variable"
        if "Segoe UI Variable" in QFontDatabase.families()
        else "Segoe UI"
    )
    return f"""
    QWidget {{font-family:"{font}","DejaVu Sans"; color:{c.ink}}}
    QMainWindow,QDialog,QWidget#dom,QWidget#simpleHome {{background:{c.base}}}
    QFrame#brandBar,QFrame#daily,QFrame#card,QFrame#officeCard,QFrame#historyPanel,QFrame#status,
    QFrame#tools,QWidget#morning,QWidget#desk,QWidget#nav,QWidget#proof {{
        background:{c.paper};border:1px solid {c.line};border-radius:12px}}
    QLabel,QCheckBox,QRadioButton,QGroupBox {{color:{c.ink};background:transparent}}
    QLabel[role="heading"],QLabel[role="title"],QLabel#title,QLabel#paneTitle {{color:{c.ink};font-weight:650}}
    QLabel[role="accent"],QLabel#kicker {{color:{c.accent}}}
    QLabel[role="mini"],QLabel#sub,QLabel#statusText,QLabel#brandMeta {{color:{c.muted}}}
    QPushButton,QComboBox,QAbstractSpinBox,QLineEdit,QPlainTextEdit,QTextEdit,QAbstractItemView,QMenu,QToolTip {{
        background:{c.paper};color:{c.ink};border:1px solid {c.line};border-radius:8px;
        selection-background-color:{c.active};selection-color:{c.ink}}}
    QPushButton {{padding:7px 10px}}
    QLineEdit,QComboBox,QAbstractSpinBox {{padding:5px 8px}}
    QPushButton:hover,QToolButton:hover,QPushButton:checked,QMenu::item:selected {{background:{c.hover};color:{c.accent}}}
    QPushButton:disabled {{color:{c.muted};background:{c.rail}}}
    QPushButton:focus,QLineEdit:focus,QAbstractItemView:focus,QComboBox:focus,QToolButton:focus {{border:1px solid {c.accent}}}
    QPushButton#primary,QPushButton[role="go"] {{background:{c.button};color:{c.inverse};border:1px solid {c.button};font-weight:600}}
    QPushButton[role="go"]:hover {{background:#005e66;color:white}}
    QHeaderView::section {{background:{c.rail};color:{c.muted};border:none;padding:7px}}
    QMenu::item {{padding:7px 22px 7px 12px}}
    QTabWidget::pane {{background:{c.paper};border:1px solid {c.line}}}
    QTabBar#workspaceTabs::tab,QTabBar::tab {{background:{c.rail};color:{c.muted};border:0;padding:7px 12px;border-bottom:2px solid transparent}}
    QTabBar#workspaceTabs::tab:selected,QTabBar::tab:selected {{background:{c.paper};color:{c.accent};border-bottom:2px solid {c.accent}}}
    QTreeWidget::item:selected,QListWidget::item:selected {{background:{c.active};color:{c.ink}}}
    """


def dashboard(c):
    return f"""
    QWidget#dom,QWidget#domPage,QScrollArea#domScroll,QScrollArea#railScroll,QWidget#clearPane,
    QStackedWidget#startPages,QWidget#startPage {{background:transparent;border:0}}
    QFrame#navigation {{background:{c.rail};border-radius:18px;border:1px solid {c.line}}}
    QFrame#surface {{background:{c.paper};border:1px solid {c.line};border-radius:18px}}
    QFrame#navigation QPushButton {{text-align:left;padding:10px 9px;border-radius:10px;font-size:14px;border:1px solid transparent;background:transparent;color:{c.ink}}}
    QFrame#navigation QPushButton:hover {{background:{c.hover}}}
    QFrame#navigation QPushButton:checked {{background:{c.active};font-weight:500}}
    QFrame#navigation QPushButton:focus,QPushButton[role="link"]:focus {{border:1px solid {c.accent}}}
    QLineEdit#universal {{padding:7px 13px;border-radius:19px;font-size:15px;background:{c.paper};color:{c.ink};border:1px solid {c.line};min-height:24px}}
    QLineEdit#universal:focus {{border-color:{c.accent}}}
    QLabel#headline {{font-size:36px;font-weight:700;color:{c.ink}}}
    QLabel#tagline {{font-size:17px;color:{c.ink}}}
    QLabel#section {{font-size:19px;color:{c.ink};font-weight:700}}
    QPushButton#openLocal {{font-size:17px;padding:10px 22px;border-radius:13px;font-weight:600}}
    QPushButton[role="link"] {{background:transparent;border:1px solid transparent;padding:4px;color:{c.accent};font-size:13px}}
    QPushButton[role="link"]:hover {{background:{c.hover}}}
    QPushButton[role="item"] {{text-align:left;padding:8px;border-radius:10px;font-size:14px;background:{c.rail};color:{c.ink}}}
    QPushButton[role="item"]:hover {{background:{c.hover};border-color:{c.accent}}}
    QTreeWidget#recent {{border:none;background:transparent;font-size:13px}}
    QTreeWidget#recent::item {{border-bottom:1px solid {c.line};padding:5px 2px}}
    QTreeWidget#recent::item:hover {{background:{c.hover}}}
    QFrame#surface QHeaderView::section {{font-size:12px;padding:6px;color:{c.muted}}}
    """


def editor(c):
    return f"""
    QFrame#studio {{background:{c.paper};border:1px solid {c.line};border-radius:14px}}
    QFrame#studio QScrollArea,QWidget#studioInner {{background:{c.paper};border:0}}
    QFrame#studio QPushButton,QDialog#wordWindow QFrame#studio QPushButton,QFrame#editStrip QToolButton {{
        background:{c.rail};color:{c.ink};border:0;border-radius:9px;padding:7px 12px;font-size:14px}}
    QFrame#studio QPushButton:hover,QDialog#wordWindow QFrame#studio QPushButton:hover,
    QFrame#studio QPushButton:focus,QFrame#editStrip QToolButton:hover {{background:{c.active};color:{c.ink}}}
    QFrame#studio QPushButton#moreTools,QDialog#wordWindow QFrame#studio QPushButton#moreTools {{
        background:{c.button};color:{c.inverse};font-weight:600}}
    QFrame#editStrip QTabBar::tab {{padding:8px 12px;border:0;border-radius:10px}}
    QFrame#editStrip QTabBar::tab:selected {{background:{c.active};color:{c.ink}}}
    QDialog#wordWindow,QWidget#wordStage,QScrollArea#paperScroll {{background:{c.base}}}
    QFrame#wordNav QLabel#navTitle,QTabWidget#wordViews QTabBar::tab,QFrame#wordGroup QCheckBox {{color:{c.ink}}}
    QDialog#wordWindow QMenu {{background:{c.paper};color:{c.ink};border-color:{c.line}}}
    QDialog#wordWindow QMenu::item:selected {{background:{c.active};color:{c.ink}}}
    QDialog#wordWindow QPushButton:checked {{background:{c.active};color:{c.ink}}}
    QDialog#wordWindow QComboBox,QDialog#wordWindow QLineEdit {{background:{c.rail};color:{c.ink}}}
    QFrame#wordTitle,QFrame#sheetTitle,QFrame#editStrip {{background:{c.rail};border:1px solid {c.line};border-radius:10px}}
    QFrame#wordTitle QLabel,QFrame#sheetTitle QLabel,QFrame#wordTitle QPushButton,QFrame#sheetTitle QPushButton,
    QFrame#editStrip QLabel,QFrame#editStrip QToolButton {{color:{c.ink}}}
    QFrame#wordTitle QLabel#wordState,QLabel#sheetGroupTitle,QFrame#wordGroup QLabel#groupCaption {{color:{c.muted}}}
    QLabel#wordBadge {{background:#245ba1;color:#fff}}
    QFrame#sheetTitle QLabel#excelBadge {{background:#177750;color:#fff}}
    QTabWidget#wordRibbon::pane,QTabWidget#sheetRibbon::pane,QFrame#wordGroup,QFrame#sheetGroup,
    QWidget#ribbonPage,QScrollArea#ribbonScroll,QWidget#stripPage,QFrame#editStrip QScrollArea,
    QFrame#sheetTitle QPushButton,QFrame#wordNav,QFrame#wordGroup QPushButton#styleTile {{
        background:{c.paper};color:{c.ink};border-color:{c.line}}}
    QFrame#wordTitle QLineEdit,QFrame#wordGroup QComboBox,QFrame#wordGroup QLineEdit,QFrame#wordGroup QDoubleSpinBox,
    QFrame#sheetGroup QComboBox,QFrame#editStrip QComboBox,QFrame#editStrip QLineEdit,QFrame#editStrip QSpinBox {{
        background:{c.rail};color:{c.ink};border-color:{c.line}}}
    QDialog#wordWindow QPushButton,QFrame#wordGroup QToolButton,QFrame#wordGroup QLabel,QFrame#sheetGroup QPushButton,
    QTabWidget#wordRibbon QTabBar::tab,QTabWidget#sheetRibbon QTabBar::tab,QFrame#editStrip QTabBar::tab {{color:{c.ink}}}
    QDialog#wordWindow QPushButton:hover,QFrame#wordGroup QToolButton:hover,QFrame#sheetGroup QPushButton:hover,
    QTabWidget#wordRibbon QTabBar::tab:selected,QTabWidget#sheetRibbon QTabBar::tab:selected,QFrame#editStrip QTabBar::tab:selected {{
        background:{c.hover};color:{c.accent};border-bottom-color:{c.accent}}}
    QFrame#editStrip QToolButton#saveButton {{background:{c.button};color:{c.inverse}}}
    QTabWidget#sheetTabs QTabBar::tab {{background:{c.rail};color:{c.ink}}}
    QTabWidget#sheetTabs QTabBar::tab:selected,QTabWidget#wordViews QTabBar::tab:selected {{background:{c.active};color:{c.ink};border-bottom-color:{c.accent}}}
    QListWidget#thumbNav {{background:{c.rail};border-color:{c.line}}}
    QListWidget#thumbNav::item {{color:{c.muted}}}
    QListWidget#thumbNav::item:selected {{background:{c.active};border-color:{c.accent};color:{c.ink}}}
    QTableView#sheetGrid {{background:white;color:#142338;selection-background-color:#c3e9e9;selection-color:#142338}}
    """


# Keep specialised metrics but reapply shared colours on all open windows.
_bound = WeakKeyDictionary()
_current = LIGHT


_marks = WeakKeyDictionary()


def mark(button, key, sheet=False):
    if not key:
        return
    from ..word_icons import glyph
    _marks[button]=(key,sheet)
    button.setIcon(glyph(key,"#196c4c" if sheet and _current==LIGHT else _current.accent))


def bind(widget, original, editing=False):
    _bound[widget] = (original, editing)
    render(widget, original, editing)


def render(widget, original, editing):
    if editing:
        widget.setStyleSheet(original + editor(_current))
    else:
        widget.setStyleSheet(original + common(_current))


def apply(home, mode):
    global _current
    c = home.colours = _current = colors(mode)
    w = home.w
    hub.put(w.store, 0, "dark", int(c != LIGHT))
    w.scale_text()
    for obj, args in list(_bound.items()):
        from shiboken6 import isValid

        if isValid(obj):
            render(obj, *args)
    from shiboken6 import isValid
    for button, args in list(_marks.items()):
        if isValid(button):
            mark(button,*args)
    for window in w.satellites:
        window.setStyleSheet(w.styleSheet())
    from ..dom_widgets import STYLE

    home.setStyleSheet(STYLE + common(c) + dashboard(c))
    home.refresh_theme()
    home.update()
