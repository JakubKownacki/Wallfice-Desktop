"""Compact command strip and lazy page previews shared by the document editors."""
from .design.theme import bind as bind_theme, mark
from PySide6.QtCore import Qt,QSize,QTimer
from PySide6.QtGui import QKeySequence,QShortcut,QIcon
from PySide6.QtWidgets import (QFrame,QWidget,QLabel,QHBoxLayout,QVBoxLayout,QToolButton,QMenu,
    QTabBar,QStackedWidget,QScrollArea,QListWidget,QListWidgetItem,QAbstractItemView,QSizePolicy)
import logging
from .word_icons import glyph

class Strip(QFrame):
    def __init__(self,editor,accent):
        super().__init__()
        self.e=editor;self.color=accent;self.setObjectName('editStrip')
        bind_theme(self,"""
        QFrame#editStrip{background:#f5f7fa;border:1px solid #dfe4eb;border-radius:8px;}
        QTabBar::tab{padding:7px 12px;color:#294058;background:transparent;border-bottom:3px solid transparent;font-size:13px;}
        QTabBar::tab:selected{color:ACCENT;border-bottom:3px solid ACCENT;font-weight:600;}
        QTabBar::tab:hover{background:#e8eef5}
        QToolButton{color:#23354a;background:transparent;border:1px solid transparent;border-radius:5px;padding:4px 6px;font-size:13px;}
        QToolButton:hover,QToolButton:checked{background:#e4edf6;border-color:#c3d6e4}
        QToolButton:pressed{background:#d6e6f4}
        QToolButton::menu-indicator{width:0}
        QToolButton#saveButton{color:white;background:ACCENT;padding:5px 12px}
        QLabel{background:transparent;color:#4b6176;font-size:12px}
        QComboBox,QSpinBox,QLineEdit{background:white;border:1px solid #cdd7e0;border-radius:5px;color:#173451;padding:5px}
        QWidget#stripPage{background:white}
        QScrollArea{border:0;background:white}
        """.replace('ACCENT',accent),True)
        root=QVBoxLayout(self);root.setSpacing(0);root.setContentsMargins(2,1,2,1)
        self.top=QHBoxLayout();self.top.setSpacing(2);root.addLayout(self.top)
        self.tabs=QTabBar();self.tabs.setExpanding(False);self.tabs.setDrawBase(False)
        self.stack=QStackedWidget();self.tabs.currentChanged.connect(self.stack.setCurrentIndex)
        self.stack.setFixedHeight(52);root.addWidget(self.stack)
        self.hotkeys=[];self.bar=self.top

    def title(self):
        from . import commands_local
        search=self.command("Polecenia","Search",lambda:commands_local.search(self.e),tiny=True)
        commands_local.setup(self.e,search)
        if getattr(self.e, "kind", "") == "pdf":
            search.hide()
        self.top.addSpacing(9);self.top.addWidget(self.tabs,1)
        more=self.command("Więcej", "Grid2X2")
        more.setObjectName("moreTools")
        more.setFocusPolicy(Qt.StrongFocus)
        more.setToolTip("Wszystkie grupy narzędzi")
        menu=QMenu(more)
        more.setMenu(menu)
        more.setPopupMode(QToolButton.InstantPopup)

        def select(index):
            self.tabs.setCurrentIndex(index)
            self.stack.show()

        def groups():
            menu.clear()
            for index in range(self.tabs.count()):
                if self.tabs.isTabVisible(index):
                    action=menu.addAction(self.tabs.tabText(index))
                    action.setCheckable(True)
                    action.setChecked(self.tabs.currentIndex()==index)
                    action.setEnabled(self.tabs.isTabEnabled(index))
                    action.triggered.connect(lambda _, i=index: select(i))
            menu.addSeparator()
            menu.addAction("Pokaż narzędzia" if self.stack.isHidden() else "Zwiń narzędzia",
                           lambda:self.stack.setVisible(self.stack.isHidden()))

        menu.aboutToShow.connect(groups)
        self.tabs.tabBarClicked.connect(lambda i: self.stack.show() if i>=0 else None)
        self.tabs.tabBarDoubleClicked.connect(lambda *_:self.stack.setVisible(self.stack.isHidden()))

    def page(self,caption):
        page=QWidget();page.setObjectName('stripPage')
        box=QHBoxLayout(page);box.setContentsMargins(6,1,6,1);box.setSpacing(3)
        box.setAlignment(Qt.AlignLeft|Qt.AlignVCenter)
        area=QScrollArea();area.setWidgetResizable(True);area.setWidget(page)
        area.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        area.horizontalScrollBar().setStyleSheet("QScrollBar:horizontal{height:8px}")
        area.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Fixed);area.setFixedHeight(52)
        self.stack.addWidget(area);self.tabs.addTab(caption);self.bar=box

    def sep(self):
        line=QFrame();line.setStyleSheet("background:#dfe6ec");line.setFixedSize(1,24)
        self.bar.addSpacing(3);self.bar.addWidget(line);self.bar.addSpacing(3)

    def hot(self,key,fn,context=None):
        s=QShortcut(QKeySequence(key),context or self.e)
        s.setContext(Qt.WidgetWithChildrenShortcut)
        s.activated.connect(lambda:self.e.safe(fn));self.hotkeys.append(s)

    def command(self,title,icon,fn=None,key='',tiny=False,primary=False,menu=None):
        b=QToolButton();b.setText(title+(' ▾' if menu else ''))
        b.setAccessibleName(title);b.setToolTip(title+('  ·  '+key if key else ''))
        b.setToolButtonStyle(Qt.ToolButtonIconOnly if tiny else Qt.ToolButtonTextBesideIcon)
        b.setFocusPolicy(Qt.NoFocus);b.setAutoRaise(True)
        if primary:b.setObjectName('saveButton')
        if primary:b.setIcon(glyph(icon,'white'))
        else:mark(b,icon)
        b.setIconSize(QSize(18,18))
        if fn:b.clicked.connect(lambda _:self.e.safe(fn))
        if key:self.hot(key,fn)
        if menu:
            popup=QMenu(b);b.setMenu(popup);b.setPopupMode(QToolButton.InstantPopup)
            for name,action in menu:popup.addAction(name,lambda _=False,action=action:self.e.safe(action))
        self.bar.addWidget(b)
        return b

class Thumbnails(QListWidget):
    def __init__(self,move=None):
        super().__init__()
        self.setObjectName("thumbNav");self.setSpacing(3);self.setWordWrap(False)
        self.setMinimumWidth(128);self.setMaximumWidth(228)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        bind_theme(self,"""QListWidget#thumbNav{background:#f1f4f8;border:1px solid #dfe5ec;border-radius:7px}
            QListWidget#thumbNav::item{border-radius:6px;border:2px solid transparent;padding:4px;color:#52667c}
            QListWidget#thumbNav::item:selected{background:#e1effa;border-color:#2678bb;color:#143f65}
            QListWidget#thumbNav::item:hover{border-color:#b1ccdf}""",True)
        self.timer=QTimer(self);self.timer.setSingleShot(True);self.timer.timeout.connect(self.pump)
        self.verticalScrollBar().valueChanged.connect(self.schedule)
        self.move_entry=move
        if move:
            self.setDragDropMode(QAbstractItemView.InternalMove);self.setDefaultDropAction(Qt.MoveAction)
    def dropEvent(self,event):
        if event.source()!=self or not self.move_entry:return event.ignore()
        pos=event.position().toPoint();target=self.indexAt(pos).row();source=self.currentRow()
        if target<0:target=self.count()-1
        if source>=0 and target!=source:self.move_entry(source,target)
        event.ignore()
    def configure(self,captions,size,render):
        self.timer.stop();self.clear();self.render_thumb=render
        self.setIconSize(size);self.setUniformItemSizes(True)
        for i,title in enumerate(captions):
            item=QListWidgetItem(str(i+1));item.setToolTip(str(i+1)+'   '+title[:160])
            item.setSizeHint(QSize(size.width()+32,size.height()+14))
            self.addItem(item)
        self.schedule()
    def schedule(self,*_):
        # Resize and scrolling must not continually postpone the first visible tile.
        if not self.timer.isActive():
            self.timer.start(0)
    def showEvent(self,event):
        super().showEvent(event)
        self.pump()
    def resizeEvent(self,event):
        super().resizeEvent(event);self.schedule()
    def pump(self):
        if not self.isVisible() or not self.count() or not hasattr(self,'render_thumb'):return
        for i in range(self.count()):
            it=self.item(i)
            if it.data(Qt.UserRole+7) or not self.visualItemRect(it).intersects(self.viewport().rect().adjusted(0,-100,0,100)):continue
            it.setData(Qt.UserRole+7,True)
            try:it.setIcon(QIcon(self.render_thumb(i)))
            except Exception as error:
                logging.getLogger(__name__).warning("Miniatura %d niedostępna (%s)",i+1,type(error).__name__)
                it.setIcon(glyph("FileText","#7793a9"))
            self.timer.start(8);break

