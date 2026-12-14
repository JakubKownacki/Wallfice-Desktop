"""Virtual table: data is fetched for visible cells, including the spreadsheet header row."""

from PySide6.QtCore import QAbstractTableModel, QModelIndex, Qt, Signal
from PySide6.QtGui import QColor, QFont

from wallfice.ai.analysis import NAMES
from wallfice.domain.offers import FIELDS, LABELS, display


class OfferTableModel(QAbstractTableModel):
    invalid = Signal(str)
    edited = Signal(str, int)

    def __init__(self, store, parent=None):
        super().__init__(parent)
        self.store = store
        self.project = None
        self.rows = []
        self.fields = FIELDS[:-1]
        self.labels = LABELS[:-1]

    def load(self, project, rows, fields):
        self.beginResetModel()
        self.project, self.rows, self.fields = project, rows, fields
        custom = self.store.comparison_options(project).get("columns")
        self.labels = [NAMES[k] for k in fields] if custom else LABELS[: len(fields)]
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else max(10, len(self.rows) + 2)

    def columnCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.fields)

    def headerData(self, section, orientation, role=Qt.DisplayRole):
        if role == Qt.DisplayRole:
            return (
                chr(65 + section) if orientation == Qt.Horizontal else str(section + 1)
            )
        return None

    def flags(self, index):
        if not index.isValid():
            return Qt.NoItemFlags
        i, j = index.row(), index.column()
        if i == 0:
            return Qt.ItemIsEnabled
        flags = Qt.ItemIsEnabled | Qt.ItemIsSelectable
        if i <= len(self.rows) and self.fields[j] in (
            "supplier",
            "price",
            "period",
            "currency",
            "scope",
            "seats",
            "tax",
            "cancel",
        ):
            flags |= Qt.ItemIsEditable
        return flags

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid():
            return None
        i, j = index.row(), index.column()
        if i == 0:
            if role == Qt.DisplayRole:
                return self.labels[j]
            if role == Qt.FontRole:
                f = QFont()
                f.setBold(True)
                return f
            if role == Qt.BackgroundRole:
                return QColor("#eaf0ee")
            return None
        if i > len(self.rows):
            return None
        r = self.rows[i - 1]
        field = self.fields[j]
        if role == Qt.DisplayRole:
            return display(r, field)
        if role == Qt.EditRole:
            return (
                str(r.get(field) if r.get(field) is not None else "")
                if field
                in (
                    "supplier",
                    "price",
                    "period",
                    "currency",
                    "scope",
                    "seats",
                    "tax",
                    "cancel",
                )
                else None
            )
        if role == Qt.TextAlignmentRole and field in ("price", "annual", "unit"):
            return Qt.AlignRight | Qt.AlignVCenter
        if role == Qt.ForegroundRole and field == "period" and not r[field]:
            return QColor("#896223")
        if role == Qt.ToolTipRole and field in r["locked"]:
            return "Wartość wpisana ręcznie"
        return None

    def setData(self, index, value, role=Qt.EditRole):
        if role != Qt.EditRole or not (self.flags(index) & Qt.ItemIsEditable):
            return False
        key = self.rows[index.row() - 1]["key"]
        col = index.column()
        field = self.fields[col]
        try:
            self.store.edit(
                self.project,
                key,
                field,
                str(value).replace("zł", "").strip()
                if field == "price"
                else str(value),
            )
        except ValueError as exc:
            self.invalid.emit(str(exc))
            return False
        self.rows[index.row() - 1] = self.store.row(self.project, key)
        self.dataChanged.emit(
            self.index(index.row(), 0), self.index(index.row(), len(self.fields) - 1)
        )
        self.edited.emit(key, col)
        return True
