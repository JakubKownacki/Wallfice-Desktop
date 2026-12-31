"""Shared Qt surfaces. Document pages and print colours remain independent."""

from dataclasses import dataclass
import re
from weakref import WeakKeyDictionary

from PySide6.QtCore import Qt, QObject, QEvent
from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import (QApplication, QDialogButtonBox, QMessageBox, QPushButton,
    QInputDialog, QWidget, QDialog, QFileDialog, QVBoxLayout, QHBoxLayout, QScrollArea, QFrame)
from wallfice.office import hub
from . import icons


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
    "#f3f6f5", "#ffffff", "#f0f5f6", icons.INK, "#496277", "#d9e4e6",
    "#00685f", "#b2f6e5", "#daf9f0", icons.MINT, "#081d33",
)
DARK = Palette(
    "#081d33", "#0f2d45", "#153950", "#f9faf0", "#b9d1de", "#2a4c63",
    icons.SEA, "#1c5860", "#1a4459", icons.MINT, "#081d33",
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


def fit_window(win):
    """Keep local tool windows inside the usable screen, including at high DPI."""
    if QWidget.isMaximized(win) or QWidget.isFullScreen(win) or QWidget.isMinimized(win):
        return
    screen=QWidget.screen(win)
    if screen is None:
        return
    bounds=screen.availableGeometry()
    width,height=max(360,bounds.width()-24),max(240,bounds.height()-56)
    if QWidget.width(win)<=width and QWidget.height(win)<=height:
        return
    target=QWidget.size(win)
    layout=QWidget.layout(win)
    if not isinstance(layout,(QVBoxLayout,QHBoxLayout)):
        return
    # Keep controls at their native sizes when even the minimum cannot fit.
    m=layout.minimumSize().expandedTo(QWidget.minimumSize(win))
    if (m.width()>width or m.height()>height) and not win.property("wfScrollHost"):
        win.setProperty("wfScrollHost",True)
        page=QWidget()
        page.setObjectName("toolContent")
        page.setLayout(layout)
        area=QScrollArea()
        area.setWidgetResizable(True)
        area.setFrameShape(QFrame.NoFrame)
        area.setAccessibleName(QWidget.windowTitle(win) or "Narzędzia")
        area.setWidget(page)
        win.setMinimumSize(0,0)
        frame=QVBoxLayout(win)
        frame.setContentsMargins(0,0,0,0)
        frame.addWidget(area)
        if win.isVisible():
            area.show()
    QWidget.resize(win,min(width,target.width()),min(height,target.height()))
    x=max(bounds.left()+5,min(QWidget.x(win),bounds.right()-QWidget.width(win)-10))
    y=max(bounds.top()+4,min(QWidget.y(win),bounds.bottom()-QWidget.height(win)-46))
    QWidget.move(win,x,y)


class DialogLanguage(QObject):
    """Qt standard buttons also need Polish labels on a non-Polish system."""
    words={'cancel':'Anuluj','close':'Zamknij','yes':'Tak','no':'Nie','save':'Zapisz',
           'open':'Otwórz','retry':'Spróbuj ponownie','abort':'Przerwij','ignore':'Pomiń',
           'discard':'Odrzuć','save all':'Zapisz wszystko','yes to all':'Tak dla wszystkich',
           'no to all':'Nie dla wszystkich','apply':'Zastosuj','restore defaults':'Przywróć domyślne',
           'help':'Pomoc','reset':'Przywróć','choose':'Wybierz','select folder':'Wybierz folder'}

    def eventFilter(self,obj,event):
        if event.type()==QEvent.Show:
            if isinstance(obj,QPushButton) and isinstance(obj.parentWidget(),(QDialogButtonBox,QMessageBox)):
                text=obj.text().replace('&','').strip().casefold()
                if text in self.words:
                    obj.setText(self.words[text])
                if isinstance(obj.window(),QInputDialog) and text=='ok':
                    obj.setText('Wybierz' if obj.window().comboBoxItems() else 'Zatwierdź')
            elif isinstance(obj,QInputDialog) and not obj.property('wfStandard'):
                obj.setProperty('wfStandard',True)
                obj.setMinimumWidth(max(340,obj.minimumWidth()))
                obj.setWindowIcon(QApplication.windowIcon())
            elif isinstance(obj,QMessageBox):
                obj.setWindowIcon(QApplication.windowIcon())
            elif (isinstance(obj,QWidget) and obj.isWindow()
                  and obj.windowType() in (Qt.Window,Qt.Dialog)
                  and (type(obj).__module__.startswith("wallfice.") or type(obj) is QDialog)
                  and obj.parentWidget() is not None and not isinstance(obj,QFileDialog)):
                fit_window(obj)
        return False


def polish_dialogs():
    app=QApplication.instance()
    if app and not getattr(app,'wallficeDialogs',None):
        app.wallficeDialogs=DialogLanguage(app)
        app.installEventFilter(app.wallficeDialogs)


def current():
    return _current


def fit(widget, width, height, *, min_height=420):
    # Qt reports logical pixels (already adjusted for Windows display scaling).
    screen = widget.screen().availableGeometry()
    widget.resize(min(width, max(600, screen.width()-24)),
                  min(height, max(min_height, screen.height()-64)))


def colors(mode):
    if mode == "Systemowy":
        return (
            DARK
            if QApplication.styleHints().colorScheme() == Qt.ColorScheme.Dark
            else LIGHT
        )
    return {"Nocny": DARK, "Wysoki kontrast": HIGH}.get(mode, LIGHT)


def chrome(c):
    # Only the interface uses the display face. Keep the document's own fonts.
    return f"""
    QLabel,QPushButton,QToolButton,QMenu,QTabBar,QCheckBox,QRadioButton,QGroupBox,
    QComboBox,QHeaderView,QTreeWidget,QListWidget,QStatusBar,QToolTip {{
        font-family:"{icons.family()}","Segoe UI","DejaVu Sans"}}
    QMenu::item:disabled {{color:{c.muted};background:transparent}}
    QToolTip {{font-size:13px}}
    QDialogButtonBox QPushButton {{padding:6px 13px}}
    QTableView {{gridline-color:{c.line}}}
    QGroupBox {{border:1px solid {c.line};border-radius:11px;margin-top:12px;padding-top:9px}}
    QGroupBox::title {{subcontrol-origin:margin;left:9px;padding:0 6px;color:{c.accent}}}
    QProgressBar {{border:1px solid {c.line};border-radius:6px;color:{c.ink};background:{c.rail};text-align:center}}
    QProgressBar::chunk {{background:{c.active};border-radius:5px}}
    QStatusBar,QToolBar {{background:{c.paper};color:{c.ink};border:0}}
    QSplitter::handle {{background:{c.line}}}
    """


def common(c):
    font = (
        "Segoe UI Variable"
        if "Segoe UI Variable" in QFontDatabase.families()
        else "Segoe UI"
    )
    return f"""
    QWidget {{font-family:"{font}","DejaVu Sans"; color:{c.ink}}}
    {chrome(c)}
    QMainWindow,QDialog,QWidget#dom,QWidget#simpleHome {{background:{c.base}}}
    QWidget#toolContent {{background:{c.base}}}
    QWidget#kitForm {{background:{c.paper};border-radius:7px}}
    QWidget#kitForm QLineEdit {{background:{c.rail};border-radius:5px}}
    QDialog#companyKit QLabel[role="heading"] {{font-size:21px}}
    QDialog#companyKit QPushButton[role="go"] {{padding:8px 14px}}
    QFrame#brandBar,QFrame#daily,QFrame#card,QFrame#officeCard,QFrame#historyPanel,QFrame#status,
    QFrame#tools,QWidget#morning,QWidget#desk,QWidget#nav,QWidget#proof {{
        background:{c.paper};border:1px solid {c.line};border-radius:8px}}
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
    QPushButton[role="go"]:hover,QPushButton#primary:hover {{background:{icons.SEA if c != HIGH else c.button};color:{c.inverse};border-color:{c.accent}}}
    QPushButton[role="go"]:focus,QPushButton#primary:focus {{border:1px solid {c.ink}}}
    QPushButton[role="go"]:disabled {{background:{c.rail};color:{c.muted};border-color:{c.line}}}
    QHeaderView::section {{background:{c.rail};color:{c.muted};border:none;padding:7px}}
    QMenu::item {{padding:7px 22px 7px 12px}}
    QTabWidget::pane {{background:{c.paper};border:1px solid {c.line}}}
    QTabBar#workspaceTabs::tab,QTabBar::tab {{background:{c.rail};color:{c.muted};border:0;padding:7px 12px;border-bottom:2px solid transparent}}
    QTabBar#workspaceTabs::tab:selected,QTabBar::tab:selected {{background:{c.paper};color:{c.accent};border-bottom:2px solid {c.accent}}}
    QScrollArea#pdfPaperScroll,QScrollArea#pdfPaperScroll>QWidget {{background:{c.rail};border-radius:8px}}
    QDialog#pdfStudio QComboBox {{padding:3px 8px;min-height:21px}}
    QWidget#projectForm,QDialog#projectCreator QScrollArea,QDialog#projectCreator QScrollArea>QWidget {{background:{c.base};border:0}}
    QDialog#projectCreator QCheckBox::indicator {{width:15px;height:15px;background:{c.paper};border:1px solid {c.muted};border-radius:4px}}
    QDialog#projectCreator QCheckBox::indicator:checked {{background:{c.button};border:3px solid {c.paper};width:11px;height:11px}}
    QDialog#projectCreator QCheckBox:focus {{color:{c.accent};text-decoration:underline}}
    QWidget#dom QLineEdit,QWidget#dom QComboBox,QWidget#dom QPlainTextEdit,QWidget#dom QListWidget,
    QWidget#dom QAbstractSpinBox,QWidget#dom QTextEdit,QWidget#dom QTableWidget {{
        color:{c.ink};background:{c.paper};alternate-background-color:{c.rail};border-color:{c.line}}}
    QWidget#dom QListWidget::item,QDialog#projectPicker QListWidget::item {{border:0;border-bottom:1px solid {c.line};padding:6px;border-radius:6px}}
    QDialog#projectPicker QListWidget::item:hover,QWidget#dom QListWidget::item:hover {{background:{c.hover};color:{c.ink}}}
    QDialog#projectPicker QListWidget::item:selected,QWidget#dom QListWidget::item:selected {{background:{c.active};color:{c.ink}}}
    QFrame#brandBar QLabel#brandLogo {{background:transparent}}
    QFrame#rail {{background:{icons.INK if c != HIGH else c.base}}}
    QTabBar#workspaceTabs {{background:{c.rail}}}
    QTabBar#workspaceTabs::tab:selected {{background:{c.active};color:{c.ink};border-bottom:2px solid {c.accent}}}
    QTabBar#workspaceTabs::tab:hover {{background:{c.hover};color:{c.ink}}}
    QWidget#simpleHome QPushButton#homeTile[action] {{background:{c.paper};color:{c.ink};border:1px solid {c.line};border-radius:7px}}
    QWidget#simpleHome QPushButton#homeTile[action]:hover,QWidget#simpleHome QPushButton#homeTile[action]:focus {{background:{c.hover};border-color:{c.accent}}}
    QWidget#simpleHome QPushButton#primary,QFrame#daily QPushButton#dailyAction {{background:{c.button};color:{c.inverse};border:1px solid {c.button};border-radius:9px}}
    QFrame#dropDom,QFrame#resultDom,QPushButton[role="tag"] {{background:{c.rail};border-color:{c.line};color:{c.accent}}}
    QPushButton[role="tag"]:hover {{background:{c.hover};border-color:{c.accent}}}
    QWidget#completeCatalog QWidget#surface {{background:{c.base};border:0}}
    QWidget#completeCatalog QScrollArea {{background:transparent;border:0}}
    QWidget#completeCatalog QLabel[role="accent"] {{font-size:15px;font-weight:650;padding:5px}}
    QWidget#dom QCheckBox::indicator {{width:14px;height:14px;border:1px solid {c.muted};border-radius:4px;background:{c.paper}}}
    QWidget#dom QCheckBox::indicator:checked {{background:{c.button};border:2px solid {c.accent};width:12px;height:12px}}
    QWidget#dom QCheckBox:focus {{color:{c.accent};text-decoration:underline}}
    QWidget#completeCatalog QPushButton[role="catalog"] {{min-height:48px;border-radius:8px;background:{c.paper};border:1px solid {c.line}}}
    QWidget#completeCatalog QPushButton[role="catalog"]:hover,QWidget#completeCatalog QPushButton[role="catalog"]:focus {{background:{c.hover};border-color:{c.accent}}}
    QToolButton#favoriteStar {{font-family:"Segoe UI Symbol","DejaVu Sans";font-size:21px;color:{c.muted};background:transparent;border:none;border-radius:7px;padding:0}}
    QToolButton#favoriteStar:checked {{color:{'#945409' if c==LIGHT else icons.SUN}}}
    QToolButton#favoriteStar:hover {{background:{c.active};color:{c.ink}}}
    QTreeWidget::item:selected,QListWidget::item:selected {{background:{c.active};color:{c.ink}}}
    QScrollBar:vertical {{background:transparent;width:12px;margin:2px}}
    QScrollBar:horizontal {{background:transparent;height:12px;margin:2px}}
    QScrollBar::handle:vertical {{background:{c.muted};min-height:28px;border-radius:4px}}
    QScrollBar::handle:horizontal {{background:{c.muted};min-width:28px;border-radius:4px}}
    QScrollBar::handle:hover {{background:{c.accent}}}
    QScrollBar::add-line,QScrollBar::sub-line {{width:0;height:0;border:none}}
    QScrollBar::sub-page,QScrollBar::add-page {{background:transparent}}
    QMenu {{padding:5px;border:1px solid {c.line};border-radius:11px}}
    QMenu::item {{border-radius:6px;padding:6px 21px 6px 10px}}
    QMenu::separator {{height:1px;background:{c.line};margin:4px 8px}}
    QToolTip {{border:1px solid {c.line};background:{c.paper};color:{c.ink};padding:6px}}
    QDialogButtonBox QPushButton,QMessageBox QPushButton {{min-width:72px;border-radius:9px}}
    QDialogButtonBox QPushButton:default {{background:{c.button};color:{c.inverse};border:1px solid {c.button}}}
    QInputDialog,QMessageBox,QProgressDialog {{background:{c.paper}}}
    QInputDialog QLineEdit,QInputDialog QComboBox {{background:{c.rail};min-height:24px;padding:6px 10px}}
    QInputDialog QLabel,QProgressDialog QLabel {{padding:6px 1px;color:{c.ink}}}
    QComboBox::drop-down {{border:0;width:18px}}
    QComboBox QAbstractItemView {{background:{c.paper};selection-background-color:{c.active};selection-color:{c.ink};outline:0}}
    QCalendarWidget QWidget#qt_calendar_navigationbar {{background:{c.rail};border-radius:9px}}
    QCalendarWidget QToolButton {{background:transparent;color:{c.ink};padding:5px;border:0}}
    QCalendarWidget QToolButton:hover {{background:{c.active};border-radius:7px}}
    QCalendarWidget QAbstractItemView {{background:{c.paper};color:{c.ink};alternate-background-color:{c.rail}}}
    QCalendarWidget QMenu {{background:{c.paper};color:{c.ink}}}
    QFrame#rescueIntro {{background:{c.paper};border:1px solid {c.line};border-radius:18px}}
    QFrame#rescueStep {{background:{c.rail};border:1px solid {c.line};border-radius:8px}}
    QLabel#stepNum {{background:transparent;color:{c.ink};border-radius:15px;font-weight:700;font-size:15px}}
    QListWidget#musicQueue {{background:{c.paper};alternate-background-color:{c.rail};border-radius:8px;padding:3px}}
    QListWidget#musicQueue::item {{border:none;padding:6px;border-radius:9px}}
    QListWidget#musicQueue::item:selected {{background:{c.active};color:{c.ink}}}
    """


def dashboard(c):
    return f"""
    QWidget#dom,QWidget#domPage,QScrollArea#domScroll,QScrollArea#railScroll,QWidget#clearPane,
    QStackedWidget#startPages,QWidget#startPage {{background:transparent;border:0}}
    QFrame#navigation {{background:{icons.INK if c != HIGH else c.base};border-radius:11px;border:1px solid {c.line if c==HIGH else icons.INK}}}
    QFrame#surface {{background:{c.paper};border:1px solid {c.line};border-radius:9px}}
    QFrame#navigation QPushButton {{text-align:left;padding:9px 10px;border-radius:7px;font-size:15px;border:1px solid transparent;background:transparent;color:#f9faf0}}
    QFrame#navigation QPushButton:hover {{background:{'#204961' if c!=HIGH else c.hover};color:#ffffff}}
    QFrame#navigation QPushButton:checked {{background:{icons.SEA if c!=HIGH else c.active};color:{icons.INK if c!=HIGH else c.ink};font-weight:700}}
    QFrame#navigation QPushButton:focus {{border:1px solid {icons.LIME if c!=HIGH else c.accent}}}
    QPushButton[role="link"]:focus {{border:1px solid {c.accent}}}
    QPushButton[role="create"] {{min-height:94px;max-height:123px;padding:0;border:0}}
    QPushButton#commandMenu {{border-radius:16px;min-width:20px}}
    QPushButton#commandMenu::menu-indicator {{width:0}}
    QLineEdit#universal {{padding:7px 13px;border-radius:7px;font-size:15px;background:{c.paper};color:{c.ink};border:1px solid {c.line};min-height:24px}}
    QLineEdit#universal:focus {{border-color:{c.accent}}}
    QPushButton#aiGo {{font-size:14px;padding:10px 14px;border-radius:7px}}
    QPushButton#commandMenu {{max-width:60px}}
    QFrame#surface QScrollArea {{border:0;background:{c.paper}}}
    QWidget#dom QPushButton[role="tag"] {{font-size:13px}}
    QLineEdit#universal {{font-family:"{icons.family()}","Segoe UI"}}
    QPushButton#connection {{color:{c.accent};font-weight:600;background:{c.hover};border:1px solid {c.line};border-radius:16px}}
    QPushButton#connection:hover,QPushButton#connection:focus {{border-color:{c.accent}}}
    QLabel#headline {{font-family:"{icons.family()}","Segoe UI";font-size:29px;font-weight:700;color:#ffffff}}
    QLabel#tagline {{font-size:14px;color:{icons.SEA if c!=HIGH else c.ink}}}
    QPushButton#newLocalProject {{font-size:14px;font-weight:600;padding:8px 14px;border-radius:6px;color:#ffffff;background:#173d53;border:1px solid #6c95a6}}
    QPushButton#newLocalProject:hover,QPushButton#newLocalProject:focus {{border-color:{icons.SEA};background:#21526a;color:#fff}}
    QPushButton[deskAction="true"] {{color:#ffffff;background:#173d53;border:1px solid #547485;font-size:13px;border-radius:6px;padding:6px 11px}}
    QPushButton[deskAction="true"]:hover,QPushButton[deskAction="true"]:focus {{background:#21526a;border-color:{icons.SEA}}}
    QWidget#preferencePage,QWidget#preferencePage>QWidget {{background:{c.paper}}}
    QListWidget#preferenceIndex {{padding:2px;background:{c.rail};border-radius:6px;font-size:14px}}
    QWidget#preferencePage QPushButton[role="item"] {{padding:8px 12px;border-radius:6px}}
    QLabel#section {{font-size:18px;color:{c.ink};font-weight:700}}
    QPushButton#openLocal {{font-size:14px;padding:8px 16px;border-radius:6px;font-weight:700}}
    QPushButton[role="link"] {{background:transparent;border:1px solid transparent;padding:4px;color:{c.accent};font-size:13px}}
    QPushButton[role="link"]:hover {{background:{c.hover}}}
    QPushButton[role="item"] {{text-align:left;padding:8px;border-radius:7px;font-size:14px;background:{c.rail};color:{c.ink}}}
    QPushButton[shortcutTile="true"] {{min-height:42px;padding:9px 11px;font-weight:600}}
    QPushButton[role="item"]:hover {{background:{c.hover};border-color:{c.accent}}}
    QTreeWidget#recent {{border:none;background:transparent;font-size:14px}}
    QTreeWidget#recent::item {{border-bottom:1px solid {c.line};padding:5px 2px}}
    QTreeWidget#recent::item:hover {{background:{c.hover}}}
    QFrame#surface QHeaderView::section {{font-size:12px;padding:6px;color:{c.muted}}}
    """


def editor(c):
    return f"""
    {chrome(c)}
    QFrame#studio {{background:{c.paper};border:1px solid {c.line};border-radius:9px}}
    QDialog#sheetOffice > QPushButton,QDialog#sheetOffice > QToolButton {{color:{c.ink};background:{c.paper};border:1px solid {c.line};padding:5px 10px;border-radius:8px}}
    QDialog#sheetOffice > QPushButton:hover,QDialog#sheetOffice > QPushButton:focus {{background:{c.active};border-color:{c.accent}}}
    QDialog#sheetOffice > QLabel,QDialog#sheetOffice QLabel#sheetStats {{color:{c.muted};background:transparent}}
    QFrame#studio QScrollArea>QWidget,QFrame#studio QScrollArea>QWidget>QWidget,
    QFrame#studio QScrollArea,QWidget#studioInner {{background:{c.paper};border:0}}
    QFrame#studio QPushButton,QDialog#wordWindow QFrame#studio QPushButton,QFrame#editStrip QToolButton {{
        background:{c.rail};color:{c.ink};border:0;border-radius:5px;padding:5px 9px;font-size:14px}}
    QFrame#studio QPushButton:hover,QDialog#wordWindow QFrame#studio QPushButton:hover,
    QFrame#studio QPushButton:focus,QFrame#editStrip QToolButton:hover {{background:{c.active};color:{c.ink}}}
    QFrame#studio QPushButton#moreTools,QDialog#wordWindow QFrame#studio QPushButton#moreTools {{
        background:{c.button};color:{c.inverse};font-weight:600}}
    QFrame#editStrip QTabBar::tab {{padding:8px 12px;border:0;border-radius:7px}}
    QFrame#editStrip QTabBar::tab:selected {{background:{c.active};color:{c.ink}}}
    QDialog#wordWindow,QWidget#wordStage,QScrollArea#paperScroll {{background:{c.base}}}
    QFrame#wordNav QLabel#navTitle,QTabWidget#wordViews QTabBar::tab,QFrame#wordGroup QCheckBox {{color:{c.ink}}}
    QDialog#wordWindow QMenu {{background:{c.paper};color:{c.ink};border-color:{c.line}}}
    QDialog#wordWindow QMenu::item:selected {{background:{c.active};color:{c.ink}}}
    QDialog#wordWindow QPushButton:checked {{background:{c.active};color:{c.ink}}}
    QDialog#wordWindow QComboBox,QDialog#wordWindow QLineEdit {{background:{c.rail};color:{c.ink}}}
    QFrame#wordTitle,QFrame#sheetTitle,QFrame#editStrip {{background:{c.rail};border:1px solid {c.line};border-radius:7px}}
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
    QFrame#editStrip QToolButton#moreTools {{background:{c.paper};color:{c.accent};border:1px solid {c.line};border-radius:8px;padding:5px 8px}}
    QFrame#editStrip QToolButton#moreTools:focus,QFrame#editStrip QToolButton#moreTools:hover {{border-color:{c.accent}}}
    QFrame#editStrip QTabBar::tab:selected {{background:{c.active};color:{c.ink};border:0;border-radius:8px}}
    QTabWidget#sheetTabs QTabBar::tab {{background:{c.rail};color:{c.ink}}}
    QTabWidget#sheetTabs QTabBar::tab:selected,QTabWidget#wordViews QTabBar::tab:selected {{background:{c.active};color:{c.ink};border-bottom-color:{c.accent}}}
    QListWidget#thumbNav {{background:{c.rail};border-color:{c.line}}}
    QListWidget#thumbNav::item {{color:{c.muted}}}
    QListWidget#thumbNav::item:selected {{background:{c.active};border-color:{c.accent};color:{c.ink}}}
    QTableView#sheetGrid {{background:white;color:#142338;selection-background-color:#c3e9e9;selection-color:#142338}}
    QDialog#sheetOffice,QFrame#sheetActions {{background:{c.base};color:{c.ink}}}
    QFrame#studio QPushButton:checked,QDialog#wordWindow QFrame#studio QPushButton:checked {{
        background:{c.active};color:{c.ink};font-weight:600}}
    QFrame#studio QPushButton::menu-indicator {{width:0}}
    QFrame#studio QPushButton#moreTools:checked,QDialog#wordWindow QFrame#studio QPushButton#moreTools:checked {{
        background:{c.button};color:{c.inverse}}}
    QTabWidget#wordRibbon::pane,QTabWidget#sheetRibbon::pane,QWidget#ribbonPage,QScrollArea#ribbonScroll {{
        background:{c.base};border:0;padding:0;margin:0}}
    QScrollArea#ribbonScroll > QWidget > QWidget {{background:{c.base}}}
    QFrame#wordGroup,QFrame#sheetGroup {{
        background:{c.paper};border:1px solid {c.line};border-radius:9px}}
    QFrame#wordGroup QLabel#categoryHeading,QFrame#sheetGroup QLabel#categoryHeading {{
        color:{c.accent};font-size:13px;font-weight:650;padding:1px 3px;background:transparent}}
    QFrame#wordGroup QToolButton,QFrame#wordGroup QPushButton,QFrame#sheetGroup QPushButton,
    QFrame#wordGroup QToolButton#homeCommand,QFrame#sheetActions QPushButton {{
        background:{c.rail};border:1px solid transparent;color:{c.ink};border-radius:8px;
        min-width:19px;min-height:20px;padding:3px 5px}}
    QFrame#wordGroup QPushButton::menu-indicator,QFrame#sheetGroup QPushButton::menu-indicator {{width:9px}}
    QFrame#wordGroup QPushButton:menu,QFrame#sheetGroup QPushButton:menu {{padding-right:14px}}
    QFrame#wordGroup QToolButton::menu-button {{width:12px;border:0;background:{c.hover};border-radius:4px}}
    QFrame#wordGroup QToolButton#homeCommand:hover,QFrame#wordGroup QToolButton:hover,
    QFrame#wordGroup QPushButton:hover,QFrame#sheetGroup QPushButton:hover {{background:{c.hover};border-color:{c.accent}}}
    QFrame#wordGroup QToolButton#homeCommand:checked,QFrame#wordGroup QToolButton:checked,
    QFrame#wordGroup QPushButton:checked,QFrame#sheetGroup QPushButton:checked {{background:{c.active};color:{c.ink}}}
    QFrame#wordGroup QToolButton:disabled,QFrame#sheetGroup QPushButton:disabled,
    QFrame#wordGroup QPushButton:disabled {{color:{c.muted};background:transparent}}
    QFrame#wordGroup QComboBox,QFrame#wordGroup QDoubleSpinBox,QFrame#sheetGroup QComboBox,
    QDialog#sheetOffice QLineEdit,QFrame#wordTitle QLineEdit,QFrame#sheetActions QLineEdit {{
        background:{c.rail};color:{c.ink};border:1px solid {c.line};border-radius:7px;min-height:22px;padding:2px 4px}}
    QFrame#wordGroup QComboBox QLineEdit,QFrame#sheetGroup QComboBox QLineEdit {{
        padding:0;border:0;min-height:17px;background:transparent;color:{c.ink}}}
    QFrame#studio QMenu,QTabWidget#wordRibbon QMenu,QTabWidget#sheetRibbon QMenu {{
        background:{c.paper};color:{c.ink};border:1px solid {c.line};padding:6px}}
    QFrame#studio QMenu::item,QTabWidget#wordRibbon QMenu::item,QTabWidget#sheetRibbon QMenu::item {{
        border-radius:6px;padding:7px 20px 7px 26px}}
    QFrame#studio QMenu::item:selected,QTabWidget#wordRibbon QMenu::item:selected,QTabWidget#sheetRibbon QMenu::item:selected {{
        background:{c.active};color:{c.ink}}}
    QScrollArea#ribbonScroll QScrollBar:horizontal {{height:10px;background:{c.base};border:0;margin:0}}
    QScrollArea#ribbonScroll QScrollBar::handle:horizontal {{background:{c.accent};border-radius:4px;min-width:36px}}
    QScrollArea#ribbonScroll QScrollBar::add-line:horizontal,QScrollArea#ribbonScroll QScrollBar::sub-line:horizontal {{width:0}}
    QFrame#wordTitle QPushButton,QFrame#sheetTitle QPushButton {{background:{c.paper};color:{c.ink};border:0;padding:5px 9px;border-radius:5px}}
    QFrame#sheetTitle QPushButton:hover,QFrame#wordTitle QPushButton:hover {{background:{c.hover}}}
    QFrame#editStrip {{background:{icons.INK if c!=HIGH else c.base};border:1px solid {c.line};border-radius:8px}}
    QFrame#editStrip QTabBar::tab {{color:#ffffff;background:transparent}}
    QFrame#editStrip QTabBar::tab:hover {{background:#28516a}}
    QFrame#editStrip QTabBar::tab:selected {{color:{c.inverse};background:{icons.SEA if c!=HIGH else c.button}}}
    QFrame#editStrip QToolButton#saveButton {{background:{c.button};color:{c.inverse}}}
    QFrame#wordTitle,QFrame#sheetTitle {{background:{icons.INK if c!=HIGH else c.base};border-radius:7px}}
    QFrame#wordTitle QLabel,QFrame#sheetTitle QLabel,QFrame#wordTitle QLabel#wordState {{color:#ffffff;background:transparent}}
    QFrame#wordTitle QPushButton#saveLocal,QFrame#sheetTitle QPushButton#saveLocal {{color:{c.inverse};background:{c.button}}}
    QFrame#wordTitle QPushButton:focus,QFrame#sheetTitle QPushButton:focus,QFrame#studio QPushButton:focus,QFrame#editStrip QToolButton:focus {{border:1px solid {c.accent};background:{c.active};color:{c.ink}}}
    QFrame#wordTitle QPushButton#saveLocal:hover,QFrame#sheetTitle QPushButton#saveLocal:hover {{background:{icons.SEA if c!=HIGH else c.button}}}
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
    primary = button.property("role") == "go" or button.objectName() in ("saveButton", "saveLocal")
    ink = _current.inverse if primary else "#196c4c" if sheet and _current==LIGHT else _current.accent
    if button.property("role")=="nav":
        ink=icons.INK if button.isChecked() and _current!=HIGH else "#ffffff"
    button.setIcon(glyph(key,ink))


def bind(widget, original, editing=False):
    _bound[widget] = (original, editing)
    render(widget, original, editing)


def render(widget, original, editing):
    if callable(original):
        widget.setStyleSheet(original(_current))
    elif editing:
        widget.setStyleSheet(original + editor(_current))
    else:
        widget.setStyleSheet(original + common(_current))


def apply(home, mode):
    global _current
    polish_dialogs()
    c = home.colours = _current = colors(mode)
    w = home.w
    if hub.get(w.store, 0, 'theme10', 'Jasny') != mode: hub.put(w.store, 0, 'theme10', mode)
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
