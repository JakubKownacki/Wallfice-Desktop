"""Read only scoped drafts and explicitly opened local paths, never scan directories."""

from datetime import datetime
import json
from pathlib import Path
from PySide6.QtCore import Qt, QSize, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QTreeWidget,
    QTreeWidgetItem,
    QHeaderView,
    QMenu,
    QDialog,
    QVBoxLayout,
    QLineEdit,
    QComboBox,
    QAbstractItemView,
    QFileDialog,
    QSizePolicy,
)
from wallfice.office import hub, guard
from ..dom_widgets import label, btn, row, guarded, confirm
from .icons import paper, TONES


def read_list(store, project, key):
    try:
        value = json.loads(hub.get(store, project, key, "[]"))
        return (
            [s for s in value if isinstance(s, str)] if isinstance(value, list) else []
        )
    except (ValueError, TypeError):
        return []


def local(path):
    return not str(path).startswith(("//", "\\\\")) and Path(path).is_absolute()


def stamp(path):
    try:
        st = path.stat()
        return [st.st_mtime_ns, st.st_size] if path.is_file() else []
    except OSError:
        return []


def remember(store, project, path):
    path = Path(path).absolute()
    if not local(path) or not path.is_file():
        return
    paths = [str(path)] + [
        p for p in read_list(store, project, "files3") if p != str(path)
    ]
    hub.put(store, project, "files3", json.dumps(paths[:60]))
    prev = metadata(store, project)
    hub.put(
        store,
        project,
        "filemeta3",
        json.dumps(
            {
                p: stamp(Path(p)) if p == str(path) else prev.get(p, [])
                for p in paths[:60]
            }
        ),
    )


def metadata(store, project):
    try:
        v = json.loads(hub.get(store, project, "filemeta3", "{}"))
        return v if isinstance(v, dict) else {}
    except (ValueError, TypeError):
        return {}


def entries(w, limit=500):
    store, p = w.store, w.project
    pinned = read_list(store, p, "pinned3")
    prev = metadata(store, p)
    rows = []
    for raw in read_list(store, p, "files3")[:60]:
        if not local(raw):
            continue
        path = Path(raw)
        info = stamp(path)
        status = (
            "Brak pliku"
            if not info
            else "Zmieniono poza aplikacją"
            if info != prev.get(raw)
            else ""
        )
        when = (
            datetime.fromtimestamp(info[0] / 1e9).strftime("%Y-%m-%d  %H:%M")
            if info
            else "—"
        )
        rows.append(
            (
                raw,
                path.name,
                path.suffix.lower()[1:],
                when,
                info[1] if info else None,
                status,
            )
        )
    sql = """WITH docs AS (
        SELECT id,kind,title,length(data) bytes FROM editor_files WHERE project=?
        UNION ALL SELECT id,'xlsx',title,length(original) FROM sheet_drafts WHERE project=?)
        SELECT d.* FROM docs d LEFT JOIN recent_work r ON r.kind=d.kind AND r.draft=d.id AND r.project=?
        ORDER BY r.seq DESC,d.id DESC LIMIT ?"""
    for ident, kind, name, size in store.db.execute(sql, (p, p, p, limit)):
        rows.append((f"{kind}:{ident}", name, kind, "Szkic projektu", size, ""))
    return sorted(rows, key=lambda item: item[0] not in pinned)


def open_entry(s, p, entry):
    w = s.h.w
    if w.project != p:
        raise ValueError("Projekt się zmienił. Wybierz dokument ponownie.")
    key, name, kind, *_ = entry
    if not local(key):
        ident = int(key.split(":")[1])
        guard.check_draft(w.store, p, kind, ident)
        s.h.change(False, False)
        return w.office.simple.open_saved(kind, ident)
    path = Path(key)
    if not path.is_file():
        if not confirm(
            s, "Plik przeniesiono lub usunięto. Wskazać jego nowe położenie?"
        ):
            return
        return s.h.openfile()
    if stamp(path) != metadata(w.store, p).get(key) and not confirm(
        s, "Plik zmienił się poza Wallfice. Otworzyć aktualną wersję z dysku?"
    ):
        return
    if s.paths and not confirm(s, "Zastąpić bieżącą listę załączników?"):
        return
    s.assign([path])
    s.run("open")


class FileRow(QTreeWidgetItem):
    def __lt__(self, other):
        table = self.treeWidget()
        if table and table.sortColumn() == 2:

            def size(item):
                value = item.data(0, Qt.UserRole)[4]
                return -1 if value is None else value

            return size(self) < size(other)
        return super().__lt__(other)


class Recent(QTreeWidget):
    def __init__(self, s, full=False):
        super().__init__()
        self.s = s
        self.full = full
        self.setObjectName("recent")
        self.setAccessibleName("Ostatnie dokumenty")
        self.setRootIsDecorated(False)
        self.setAlternatingRowColors(False)
        self.setIconSize(QSize(30, 30))
        self.setMinimumWidth(0)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Expanding)
        self.setHeaderLabels(["Nazwa", "Zmieniono", "Rozmiar", ""])
        self.header().setStretchLastSection(False)
        self.header().setSectionResizeMode(0, QHeaderView.Stretch)
        for i, width in [(1, 158), (2, 84), (3, 44)]:
            self.setColumnWidth(i, width)
        self.setMinimumHeight(155)
        self.itemActivated.connect(guarded_item(self, self.open))
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(lambda pt: self.menu(self.itemAt(pt)))
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.setColumnHidden(2, self.width() < 495)
        self.setColumnHidden(1, self.width() < 405)

    def refresh(self, query="", mode=0):
        self.clear()
        w = self.s.h.w
        self.project = w.project
        pins = read_list(w.store, w.project, "pinned3")
        for e in entries(w, -1 if self.full else 8):
            key, title, kind, when, size, status = e
            if query.casefold() not in (title + " " + kind).casefold():
                continue
            if (
                (mode == 1 and not local(key))
                or (mode == 2 and local(key))
                or (mode == 3 and key not in pins)
            ):
                continue
            pretty = (
                "—"
                if size is None
                else (
                    f"{size / 1048576:.1f} MB".replace(".", ",")
                    if size >= 1048576
                    else f"{size} B"
                    if size < 1024
                    else f"{(size + 1023) // 1024} KB"
                )
            )
            it = FileRow(
                [("★  " if key in pins else "") + title, status or when, pretty, ""]
            )
            it.setData(0, Qt.UserRole, e)
            it.setToolTip(
                0, (key if local(key) else title + " · szkic projektu") + " " + status
            )
            it.setIcon(
                0,
                paper("xlsx" if kind == "xlsm" else kind if kind in TONES else "docx"),
            )
            self.addTopLevelItem(it)
            more = btn("•••", lambda it=it: self.menu(it), role="link")
            more.setAccessibleName("Działania · " + title)
            self.setItemWidget(it, 3, more)
            if not self.full and self.topLevelItemCount() == 3:
                break

    def open(self, it):
        if self.full:
            self.window().accept()
        open_entry(self.s, self.project, it.data(0, Qt.UserRole))

    def menu(self, it):
        if not it:
            return
        key = it.data(0, Qt.UserRole)[0]
        store = self.s.store
        p = self.project
        if p != self.s.h.w.project:
            return
        pins = read_list(store, p, "pinned3")

        def pin():
            if key in pins:
                pins.remove(key)
            else:
                pins.append(key)
            hub.put(store, p, "pinned3", json.dumps(pins))
            if self.full:
                self.reload()
            else:
                self.refresh()

        m = QMenu(self)
        m.addAction("Otwórz", guarded(self, lambda: self.open(it)))
        m.addAction("Odepnij" if key in pins else "Przypnij", guarded(self, pin))
        if local(key) and Path(key).parent.is_dir():
            m.addAction(
                "Pokaż folder",
                lambda: QDesktopServices.openUrl(
                    QUrl.fromLocalFile(str(Path(key).parent))
                ),
            )
        m.exec(self.viewport().mapToGlobal(self.visualItemRect(it).bottomRight()))
        m.deleteLater()


def guarded_item(widget, fn):
    return lambda it, *_: guarded(widget, lambda: fn(it))()


def library(s):
    d = QDialog(s)
    d.setWindowTitle("Pliki · Wallfice")
    d.resize(890, 575)
    v = QVBoxLayout(d)
    v.setContentsMargins(22, 20, 22, 18)
    v.addWidget(label("Pliki", "heading"))
    query = QLineEdit()
    query.setPlaceholderText("Filtruj po nazwie lub formacie")
    query.setAccessibleName("Filtruj pliki i szkice")
    mode = QComboBox()
    mode.setAccessibleName("Pokaż pliki")
    mode.addItems(["Wszystkie", "Pliki na dysku", "Szkice projektu", "Przypięte"])
    v.addLayout(row((query, 1), mode))
    t = Recent(s, True)
    v.addWidget(t, 1)
    empty = label("Brak plików w tym widoku.", "mini")
    v.addWidget(empty)

    def reload():
        t.refresh(query.text(), mode.currentIndex())
        empty.setVisible(not t.topLevelItemCount())

    t.reload = reload
    query.textChanged.connect(reload)
    mode.currentIndexChanged.connect(reload)
    t.setSortingEnabled(True)
    t.sortByColumn(-1, Qt.AscendingOrder)

    def launch(fn):
        d.accept()
        fn()

    v.addLayout(
        row(
            btn("Otwórz plik", lambda: launch(s.h.openfile), "FolderOpen", "go"),
            btn(
                "Materiały projektu",
                lambda: launch(lambda: s.run("project_library")),
                "Files",
            ),
            btn("Znajdź w folderze", lambda: launch(lambda: s.run("find")), "Search"),
            None,
            btn("Zamknij", d.reject),
        )
    )
    reload()
    d.exec()
    d.deleteLater()
    s.dashboard.refresh()
