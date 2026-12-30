"""Read only scoped drafts and explicitly opened local paths, never scan directories."""

from datetime import datetime
import json
from pathlib import Path
from PySide6.QtCore import Qt, QSize, QUrl
from PySide6.QtGui import QDesktopServices, QIcon, QPixmap
from PySide6.QtCore import QThreadPool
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
from wallfice.domain.language import fold
from ..dom_widgets import label, btn, row, guarded, confirm
from .icons import paper, TONES
from . import thumbnails as thumbs


MISSING = "Brak pliku"
CHANGED = "Zmieniono poza aplikacją"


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
    remember_many(store,project,[path])


def remember_many(store,project,paths):
    """One transaction per completed task, even for an entire set of graphics."""
    prev=metadata(store,project)
    fresh=[]
    for p in paths:
        path=Path(p).absolute()
        if not local(path) or not local(path.resolve()):continue
        info=stamp(path)
        if not info:continue
        prev[str(path)]=info
        fresh.append(str(path))
        if len(fresh)>=60:break
    if not fresh:return
    ordered=list(dict.fromkeys(fresh+read_list(store,project,'files3')))[:60]
    values={'files3':ordered,'filemeta3':{p:prev.get(p,[]) for p in ordered}}
    with store.db:
        store.db.executemany("INSERT OR REPLACE INTO hub_setting(project,key,value) VALUES(?,?,?)",
                            [(project,k,json.dumps(v)) for k,v in values.items()])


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
            MISSING
            if not info
            else CHANGED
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


def update_reference(w, project, old, target=None):
    """Update recent paths, pins and file stamps together. Never modify a document."""
    if w.project != project:
        raise ValueError("Projekt się zmienił. Wybierz dokument ponownie.")
    paths = read_list(w.store, project, "files3")
    if not local(old) or old not in paths:
        raise ValueError("Tego pliku nie ma już w historii projektu.")
    pins = read_list(w.store, project, "pinned3")
    info = metadata(w.store, project)
    info.pop(old, None)
    if target is not None:
        target = Path(target)
        if not local(target) or not local(target.resolve()) or not target.is_file():
            raise ValueError("Wybierz istniejący plik na dysku lokalnym.")
        if target.suffix.casefold() != Path(old).suffix.casefold():
            raise ValueError("Nowy plik musi mieć takie samo rozszerzenie jak poprzedni.")
        if stamp(Path(old)):
            raise ValueError("Pierwotny plik jest znowu dostępny. Odśwież listę.")
        new = str(target)
        current = stamp(target)
        if not current:
            raise ValueError("Nie udało się odczytać informacji o pliku.")
        info[new] = current
        paths = list(dict.fromkeys(new if x == old else x for x in paths))
        pins = list(dict.fromkeys(new if x == old else x for x in pins))
    else:
        paths = [x for x in paths if x != old]
        pins = [x for x in pins if x != old]
    values = {"files3": paths, "pinned3": pins, "filemeta3": info}
    with w.store.db:
        w.store.db.executemany(
            "INSERT OR REPLACE INTO hub_setting(project,key,value) VALUES(?,?,?)",
            [(project, k, json.dumps(v)) for k, v in values.items()],
        )


def relocate(s, project, key):
    old = Path(key)
    selected, _ = QFileDialog.getOpenFileName(
        s, "Wskaż nowe położenie dokumentu", str(old.parent) if old.parent.is_dir() else ""
    )
    if not selected:
        return None
    if not confirm(s, f"Podmienić ścieżkę w historii tego projektu?\n\n{key}\n→ {selected}"):
        return None
    update_reference(s.h.w, project, key, selected)
    s.dashboard.refresh_files()
    return Path(selected)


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
        path = relocate(s, p, key)
        if path is None:
            return
        key = str(path)
    from ...office import project_links
    if path.suffix.lower() in project_links.ACCEPT-project_links.OFFICE:
        from ..continue_work import file_menu
        return file_menu(s,s,p,[path],point=s.mapToGlobal(s.rect().center()))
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
        self.setIconSize(QSize(30,30) if full else QSize(49,31))
        if not full:
            self.previews=thumbs.Result(self)
            self.previews.ready.connect(self.apply_preview,Qt.QueuedConnection)
            self.revision=0
        self.setMinimumWidth(0)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Expanding)
        self.setHeaderLabels(["Nazwa", "Zmieniono", "Rozmiar", ""])
        self.header().setStretchLastSection(False)
        self.header().setSectionResizeMode(0, QHeaderView.Stretch)
        date_width = max(158, self.fontMetrics().horizontalAdvance(CHANGED) + 32) if self.full else 158
        for i, width in [(1, date_width), (2, 84), (3, 44)]:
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

    def apply_preview(self,revision,index,payload):
        if revision!=self.revision:
            return
        it=self.topLevelItem(index)
        if it is None:
            return
        if isinstance(payload,str):
            if not payload.strip():
                return
            pm=thumbs.page(payload,it.data(0,Qt.UserRole)[2])
        else:
            pm=QPixmap.fromImage(payload)
        if not pm.isNull():
            it.setIcon(0,QIcon(pm))

    def preview(self,key,kind,size,index):
        if kind not in thumbs.KINDS or not size or size>thumbs.MAX_FILE:
            return
        if local(key):
            source=Path(key)
        else:
            if size>thumbs.MAX_PART or kind=='xlsx':return
            result=self.s.store.db.execute("SELECT data FROM editor_files WHERE project=? AND id=? AND kind=? AND length(data)<=?",
                (self.project,key.split(':',1)[1],kind,thumbs.MAX_PART)).fetchone()
            if not result:return
            source=result[0]
        QThreadPool.globalInstance().start(thumbs.Read(self.previews,self.revision,index,kind,source),-1)

    def refresh(self, query="", mode=0):
        if not self.full:
            self.revision+=1
        self.clear()
        w = self.s.h.w
        self.project = w.project
        pins = read_list(w.store, w.project, "pinned3")
        terms = fold(query).split()
        for e in entries(w, -1 if self.full else 8):
            key, title, kind, when, size, status = e
            haystack = fold(title + " " + kind)
            if not all(word in haystack for word in terms):
                continue
            if (
                (mode == 1 and not local(key))
                or (mode == 2 and local(key))
                or (mode == 3 and key not in pins)
                or (mode == 4 and status != MISSING)
                or (mode == 5 and status != CHANGED)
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
            it.setToolTip(1, status or when)
            it.setIcon(
                0,
                paper("xlsx" if kind == "xlsm" else kind if kind in TONES else "docx"),
            )
            self.addTopLevelItem(it)
            if not self.full and not status:
                self.preview(key,kind,size,self.topLevelItemCount()-1)
            more = btn("•••", lambda it=it: self.menu(it), role="link")
            more.setAccessibleName("Działania · " + title)
            self.setItemWidget(it, 3, more)
            if not self.full and self.topLevelItemCount() == 3:
                break

    def open(self, it):
        if self.full and self is not self.s.dashboard.pins:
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

        def reload_view():
            if self.full:
                self.reload()
            else:
                self.refresh()

        def move():
            if relocate(self.s, p, key) is not None and self.full:
                self.reload()

        def forget():
            if confirm(self, f"Usunąć z ostatnich plików i przypiętych w tym projekcie? Plik pozostanie na dysku.\n\n{key}"):
                update_reference(self.s.h.w, p, key)
                reload_view()

        def pin():
            if self.s.h.w.project != p:
                return
            if key in pins:
                pins.remove(key)
            else:
                pins.append(key)
            hub.put(store, p, "pinned3", json.dumps(pins))
            reload_view()
            if self is not self.s.dashboard.pins:self.s.dashboard.refresh_files()

        m = QMenu(self)
        m.addAction("Otwórz", guarded(self, lambda: self.open(it)))
        if local(key) and stamp(Path(key)):
            from ...office import project_links
            from ..continue_work import dispatch
            def use(k):
                if self.full and self is not self.s.dashboard.pins:self.window().accept()
                dispatch(self.s,p,Path(key),k)
            options=project_links.choices(key)
            if options:
                more=m.addMenu("Użyj dalej")
                for k,caption in options.items():
                    more.addAction(caption,guarded(self,lambda k=k:use(k)))
        m.addAction("Odepnij" if key in pins else "Przypnij", guarded(self, pin))
        if local(key) and Path(key).parent.is_dir():
            m.addAction(
                "Pokaż folder",
                lambda: QDesktopServices.openUrl(
                    QUrl.fromLocalFile(str(Path(key).parent))
                ),
            )
        if local(key):
            if not stamp(Path(key)):
                m.addAction("Wskaż nowe położenie…", guarded(self, move))
            m.addSeparator()
            m.addAction("Usuń z ostatnich…", guarded(self, forget))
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
    mode.addItems(["Wszystkie", "Pliki na dysku", "Szkice projektu", "Przypięte",
                   "Brakujące pliki", "Zmienione poza Wallfice"])
    v.addLayout(row((query, 1), mode, btn("Odśwież", lambda: reload(), "Repeat2")))
    t = Recent(s, True)
    v.addWidget(t, 1)
    info = label("", "mini", True)
    v.addWidget(info)

    def reload():
        t.refresh(query.text(), mode.currentIndex())
        count = t.topLevelItemCount()
        help_text = {4: "W menu ••• wskaż nowe położenie lub usuń wpis z historii.",
                     5: "Przed otwarciem potwierdź, że chcesz użyć wersji z dysku."}
        info.setText((f"Liczba wyników  ·  {count}     " + help_text.get(mode.currentIndex(), ""))
                     if count else "Brak plików w tym widoku.")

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
