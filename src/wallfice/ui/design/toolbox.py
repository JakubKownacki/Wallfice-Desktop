"""One set of tool groups for both editors. Keep the underlying Qt commands."""
from PySide6.QtCore import Qt, QTimer, QSize
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QMenu, QPushButton,
                               QScrollArea, QSizePolicy, QVBoxLayout, QWidget)
from .theme import mark


def group(frame, title):
    box = QVBoxLayout(frame)
    box.setContentsMargins(10, 5, 10, 7)
    box.setSpacing(4)
    caption = QLabel(title)
    caption.setObjectName("categoryHeading")
    frame.setAccessibleName(title)
    box.addWidget(caption)
    rows = []
    for _ in range(2):
        row = QHBoxLayout()
        row.setSpacing(4)
        row.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        box.addLayout(row, 1)
        rows.append(row)
    return rows


def page(tabs, text, stretch=False):
    area = QScrollArea()
    area.setObjectName("ribbonScroll")
    area.setFrameShape(QFrame.NoFrame)
    area.setAccessibleName(text)
    area.setWidgetResizable(True)
    area.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
    pane = QWidget()
    pane.setObjectName("ribbonPage")
    row = QHBoxLayout(pane)
    row.setContentsMargins(0, 0, 0, 0)
    row.setSpacing(8)
    if stretch:
        row.addStretch()
    else:
        row.setAlignment(Qt.AlignLeft)
    area.setWidget(pane)
    tabs.addTab(area, text)
    return row


_LABELS = {
    "Plik": ("Plik", "FolderOpen"),
    "Narzędzia główne": ("Format", "Paintbrush"),
    "Wstawianie": ("Wstaw", "Image"),
    "Układ": ("Strona", "PanelTop"),
    "Recenzja": ("Sprawdź", "SpellCheck"),
    "Widok": ("Widok", "Eye"),
    "Formuły": ("Oblicz", "Sigma"),
    "Dane": ("Dane", "Table2"),
}


class Categories(QWidget):
    """Shortcuts on wide screens. All pages, including contextual ones, in one menu."""
    def __init__(self, tabs, more):
        super().__init__()
        self.tabs = tabs
        self.more = more
        tabs.tabBar().hide()
        tabs.setFixedHeight(126)
        self.row = QHBoxLayout(self)
        self.row.setSpacing(6)
        self.row.setContentsMargins(0, 0, 0, 0)
        self.buttons = {}
        self.menu = QMenu(self)
        self.menu.aboutToShow.connect(self.populate)
        self.all = self.button("Wszystkie", "Grid2X2")
        self.all.setAccessibleName("Wszystkie grupy narzędzi")
        self.all.setMenu(self.menu)
        for i in range(tabs.count()):
            if tabs.tabText(i) in _LABELS:
                button = self.button(*_LABELS[tabs.tabText(i)])
                button.setToolTip(tabs.tabText(i))
                button.setCheckable(True)
                button.clicked.connect(lambda _, i=i: self.choose(i))
                self.buttons[i] = button
            bar = tabs.widget(i).horizontalScrollBar()
            bar.rangeChanged.connect(self.update_scroll)
            bar.valueChanged.connect(self.update_scroll)
        self.row.addStretch(1)
        self.back = self.button("", "ChevronLeft")
        self.forward = self.button("", "ChevronRight")
        for b, step, name in [(self.back,-1,"Poprzednie narzędzia"), (self.forward,1,"Dalsze narzędzia")]:
            b.setAccessibleName(name)
            b.setToolTip(name)
            b.clicked.connect(lambda _, step=step: self.move_page(step))
        tabs.currentChanged.connect(self.refresh)
        self.refresh()

    def button(self, name, icon):
        b = QPushButton(name)
        b.setAutoDefault(False)
        mark(b, icon)
        b.setIconSize(QSize(17, 17))
        self.row.addWidget(b)
        return b

    def choose(self, index):
        self.tabs.setCurrentIndex(index)
        self.refresh()

    def populate(self):
        self.menu.clear()
        for i in range(self.tabs.count()):
            if self.tabs.isTabVisible(i):
                action = self.menu.addAction(self.tabs.tabText(i))
                action.setCheckable(True)
                action.setChecked(self.tabs.currentIndex()==i)
                action.setEnabled(self.tabs.isTabEnabled(i))
                action.triggered.connect(lambda _, i=i: self.choose(i))

    def move_page(self, step):
        bar = self.tabs.currentWidget().horizontalScrollBar()
        bar.setValue(bar.value()+step*max(90,bar.pageStep()*3//4))

    def update_scroll(self, *_):
        if not hasattr(self, "back") or not self.tabs.currentWidget():
            return
        bar = self.tabs.currentWidget().horizontalScrollBar()
        self.back.setVisible(bar.maximum()>0)
        self.forward.setVisible(bar.maximum()>0)
        self.back.setEnabled(bar.value()>0)
        self.forward.setEnabled(bar.value()<bar.maximum())

    def refresh(self, *_):
        current = self.tabs.currentIndex()
        self.all.setText("Wszystkie" if current in self.buttons else self.tabs.tabText(current))
        for index, button in self.buttons.items():
            button.setChecked(index==current)
        self.update_scroll()

    def showEvent(self, event):
        super().showEvent(event)
        self.refresh()
