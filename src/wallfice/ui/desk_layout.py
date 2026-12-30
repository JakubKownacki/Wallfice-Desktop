"""Profile-local dashboard layout. Editing changes only the list, never the live grid."""

import json
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QLabel,
    QAbstractItemView,
    QMessageBox,
)
from wallfice.office import hub

KEY = "desk_layout_1"
NAMES = [
    "Utwórz nowy",
    "Twój dzień",
    "Ostatnie pliki i projekty",
    "Szybkie działania",
    "Przypięte pliki",
    "Ulubione narzędzia",
    "Wznów pracę",
]
DEFAULT = [(i, i < 4, False) for i in range(len(NAMES))]


def read(store):
    try:
        raw = json.loads(hub.get(store, 0, KEY, "[]"))
    except (ValueError, TypeError):
        return DEFAULT.copy()
    result = {}
    if isinstance(raw, list):
        for r in raw:
            if (
                isinstance(r, list)
                and len(r) == 3
                and type(r[0]) is int
                and 0 <= r[0] < len(NAMES)
                and all(type(b) is bool for b in r[1:])
            ):
                result[r[0]] = tuple(r)
    for r in DEFAULT:
        result.setdefault(r[0], r)
    return list(result.values())


class LayoutDialog(QDialog):
    def __init__(self, d):
        super().__init__(d)
        self.d = d
        self.setWindowTitle("Dostosuj pulpit")
        col = QVBoxLayout(self)
        col.addWidget(QLabel("Zaznacz widżety. Przeciągnij je lub użyj przycisków."))
        self.items = l = QListWidget()
        l.setAccessibleName("Widżety pulpitu")
        l.setDragDropMode(QAbstractItemView.InternalMove)
        l.setDefaultDropAction(Qt.MoveAction)
        l.setDropIndicatorShown(True)
        l.setStyleSheet(
            "QListWidget::item{padding:9px} QListWidget::item:selected{background:#006b71;color:white}"
        )
        col.addWidget(l)

        def buttons(*pairs):
            row = QHBoxLayout()
            col.addLayout(row)
            for title, fn in pairs:
                b = QPushButton(title)
                b.clicked.connect(fn)
                row.addWidget(b)

        buttons(
            ("W &górę", lambda: self.move_by(-1)),
            ("W &dół", lambda: self.move_by(1)),
            ("Zmień &rozmiar", self.toggle),
        )
        buttons(
            ("Przywróć układ domyślny", lambda: self.fill(DEFAULT)),
            ("Anuluj", self.reject),
            ("Zastosuj", self.apply),
        )
        self.fill(d.arrangement)
        self.resize(495, 455)

    def fill(self, rows):
        self.items.clear()
        for i, on, big in rows:
            a = QListWidgetItem(self.items)
            a.setFlags(a.flags() & ~Qt.ItemIsDropEnabled)
            a.setCheckState(Qt.Checked if on else Qt.Unchecked)
            self.label(a, i, big)
        self.items.setCurrentRow(0)

    def label(self, a, i, big):
        a.setData(Qt.UserRole, (i, big))
        a.setText(NAMES[i] + ("   ·   pełna szerokość" if big else "   ·   standardowy"))

    def toggle(self):
        a = self.items.currentItem()
        if a:
            i, big = a.data(Qt.UserRole)
            self.label(a, i, not big)

    def move_by(self, n):
        l = self.items
        i = l.currentRow()
        if i >= 0 and 0 <= i + n < l.count():
            l.insertItem(i + n, l.takeItem(i))
            l.setCurrentRow(i + n)

    def apply(self):
        rows = []
        for n in range(self.items.count()):
            a = self.items.item(n)
            i, big = a.data(Qt.UserRole)
            rows.append((i, a.checkState() == Qt.Checked, big))
        try:
            hub.put(self.d.s.store, 0, KEY, json.dumps(rows))
        except Exception as exc:
            QMessageBox.warning(self, "Układ pulpitu", str(exc))
            return
        self.d.arrangement = rows
        self.d.mode = None
        self.d.reflow(self.d.width())
        self.d.refresh()
        self.accept()
