"""Desktop entry point for local project memory."""

from pathlib import Path
import sqlite3

from PySide6.QtCore import QDir, Qt, QThread, QTimer, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QAbstractItemView, QComboBox, QDialog, QFileDialog, QHBoxLayout, QHeaderView, QInputDialog,
    QLineEdit, QSplitter, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from wallfice.office import catalog, memory
from wallfice.office.actions import Entry
from .results import Proof, btn, label


class SearchThread(QThread):
    def __init__(self, path, project, query, parent):
        super().__init__(parent)
        self.path, self.project, self.query = path, project, query
        self.hits, self.error = [], ""

    def run(self):
        db = None
        try:
            db = sqlite3.connect(self.path.resolve().as_uri() + "?mode=ro", uri=True)
            db.row_factory = sqlite3.Row
            db.set_progress_handler(lambda: int(self.isInterruptionRequested()), 1000)
            self.hits = memory.search(db, self.project, self.query)
        except sqlite3.Error as exc:
            self.error = str(exc)
        finally:
            if db is not None:
                db.close()


class MemoryDialog(QDialog):
    def __init__(self, office, query=""):
        super().__init__(office.w)
        self.office, self.store, self.project = office, office.w.store, office.w.project
        self.worker = None
        self.hits = []
        self.pending = False
        self.closing = False
        self.setWindowTitle("Pamięć komputera")
        self.resize(930, 650)
        layout = QVBoxLayout(self)
        layout.addWidget(label("Pamięć komputera", "title"))
        bar = QHBoxLayout()
        bar.addWidget(btn("Dodaj folder", self.add_folder))
        bar.addWidget(btn("Wybierz dysk", self.add_drive))
        bar.addWidget(btn("Foldery i Gmail", office.connections))
        bar.addWidget(btn("Skanuj teraz", lambda: office.schedule(0)))
        bar.addStretch()
        layout.addLayout(bar)
        self.status = label("")
        layout.addWidget(self.status)
        line = QHBoxLayout()
        self.query = QLineEdit(query)
        self.query.setPlaceholderText("Gdzie jest ostatnia wycena remontu?")
        self.query.setClearButtonEnabled(True)
        self.query.returnPressed.connect(self.start_search)
        line.addWidget(self.query, 1)
        find = btn("Szukaj", self.start_search)
        find.setObjectName("primary")
        line.addWidget(find)
        layout.addLayout(line)
        self.notice = label("")
        layout.addWidget(self.notice)
        split = QSplitter(Qt.Vertical)
        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["Dokument lub mail", "Miejsce w źródle", "Data"])
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table.setColumnWidth(2, 205)
        self.table.currentCellChanged.connect(self.select)
        split.addWidget(self.table)
        pane = QWidget()
        bottom = QVBoxLayout(pane)
        self.path = label("")
        self.path.setTextInteractionFlags(Qt.TextSelectableByMouse)
        bottom.addWidget(self.path)
        self.proof = Proof(self.store)
        bottom.addWidget(self.proof, 1)
        self.proof.clear()
        split.addWidget(pane)
        split.setSizes([205, 275])
        layout.addWidget(split, 1)
        self.emails = QComboBox()
        self.emails.setMinimumContentsLength(18)
        self.emails.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        controls = QHBoxLayout()
        self.folder = btn("Otwórz folder pliku", self.show_folder)
        controls.addWidget(self.folder)
        controls.addWidget(self.emails, 1)
        self.mail = btn("Otwórz powiązany mail", self.show_mail)
        controls.addWidget(self.mail)
        controls.addWidget(btn("Zamknij", self.accept))
        layout.addLayout(controls)
        self.searched_query = ""
        self.count_revision, self.count = None, 0
        office.sync_finished.connect(self.after_scan)
        self.status_timer = QTimer(self)
        self.status_timer.timeout.connect(self.refresh_status)
        self.status_timer.start(1000)
        self.refresh_status()
        self.select()
        self.start_search()
        self.query.setFocus()

    def refresh_status(self):
        running = self.office.job is not None
        rows = self.store.db.execute("SELECT kind,paused,status FROM office_inputs WHERE project=? ORDER BY id",
                                     (self.project,)).fetchall()
        revision = (self.store.db.total_changes, self.store.db.execute("PRAGMA data_version").fetchone()[0])
        if self.count_revision != revision:
            self.count_revision = revision
            self.count = self.store.db.execute(
                f"SELECT count(*) FROM office_docs d WHERE project=? AND {catalog.ACTIVE}", (self.project,)
            ).fetchone()[0]
        msg = f"Dokumenty i maile w pamięci: {self.count}. "
        if running:
            msg += self.office.state.text()
        elif not rows:
            msg += "Dodaj folder, wybierz dysk lub podłącz pocztę."
        else:
            msg += " · ".join(("Wstrzymano" if row["paused"] else row["status"] or "Oczekuje na odczyt") for row in rows[:2])
        self.status.setText(msg)


    def after_scan(self):
        if not self.closing:
            self.refresh_status()
            if self.query.text().strip():
                self.start_search()

    def add_source(self, folder):
        if not folder:
            return
        if Path(folder).resolve().is_relative_to(self.store.home.resolve()):
            self.notice.setText("Wybierz folder poza katalogiem danych Wallfice.")
            return
        catalog.subscribe(self.store.db, self.project, "folder", folder)
        self.office.schedule(0)
        self.refresh_status()

    def add_folder(self):
        self.add_source(QFileDialog.getExistingDirectory(self, "Folder do indeksowania"))

    def add_drive(self):
        drives = [d.absoluteFilePath() for d in QDir.drives()]
        if drives:
            drive, ok = QInputDialog.getItem(self, "Indeksuj dysk", "Dysk z dokumentami do odczytu", drives, 0, False)
            if ok:
                self.add_source(drive)

    def start_search(self):
        if self.worker:
            self.pending = True
            self.worker.requestInterruption()
            return
        query = self.query.text().strip()
        if not memory.tokens(query):
            self.searched_query = query
            self.display([])
            self.notice.setText("Wpisz temat, fragment treści albo nazwę pliku.")
            return
        self.notice.setText("Szukam w lokalnym indeksie…")
        self.worker = SearchThread(self.store.home / "workspace.sqlite", self.project, query, self)
        self.worker.finished.connect(self.finished_search)
        self.worker.start()

    def finished_search(self):
        worker, self.worker = self.worker, None
        if self.closing or not worker:
            return
        if self.pending:
            self.pending = False
            self.start_search()
        else:
            self.searched_query = worker.query
            self.display(worker.hits)
            if worker.error:
                self.notice.setText("Nie udało się przeszukać indeksu. " + worker.error)
        worker.deleteLater()

    def display(self, hits):
        old = self.table.currentRow()
        sid = self.hits[old].sid if 0 <= old < len(self.hits) else None
        self.hits = hits
        self.table.blockSignals(True)
        self.table.setRowCount(len(hits))
        for row, hit in enumerate(hits):
            for col, value in enumerate((hit.name, hit.label, hit.date)):
                item = QTableWidgetItem(value)
                item.setToolTip(hit.location)
                self.table.setItem(row, col, item)
        if hits:
            self.table.selectRow(next((i for i,h in enumerate(hits) if h.sid == sid),0))
        self.table.blockSignals(False)
        self.select()
        if not hits:
            self.notice.setText("Brak wyników. Sprawdź stan odczytu lub skróć zapytanie.")
        else:
            order = "od najnowszego" if memory.LATEST.search(memory.fold(self.searched_query)) else "według trafności"
            self.notice.setText(f"Wyniki {order} · " + ("pierwsze 60" if len(hits) == 60 else str(len(hits))))

    def select(self, *_):
        self.proof.clear()
        self.emails.clear()
        self.folder.setEnabled(False)
        self.mail.setEnabled(False)
        self.path.setText("")
        row = self.table.currentRow()
        if not 0 <= row < len(self.hits):
            return
        hit = self.hits[row]
        self.path.setText(hit.location)
        self.folder.setEnabled(Path(hit.location).is_absolute())
        entry = memory.evidence(self.store, hit, self.searched_query)
        if entry:
            self.proof.show_entry(entry)
        for mail in memory.related(self.store.db, self.project, hit.digest):
            self.emails.addItem(mail["subject"] + " · " + (mail["sender"] or "brak nadawcy"), mail["id"])
        self.mail.setEnabled(self.emails.count() > 0)
        if not self.emails.count():
            self.emails.addItem("Brak maila z identycznym załącznikiem")

    def show_folder(self):
        hit = self.hits[self.table.currentRow()]
        path = Path(hit.location)
        if not path.is_file() or not QDesktopServices.openUrl(QUrl.fromLocalFile(str(path.parent))):
            self.notice.setText("Pierwotna lokalizacja jest niedostępna. Zapisany fragment widać poniżej.")

    def show_mail(self):
        from .today import source
        sid = self.emails.currentData()
        if sid is None:
            return
        doc = self.store.source(sid)
        if not doc or doc["project"] != self.project or not doc["parts"]:
            return
        idx = next((i for i,part in enumerate(doc["parts"]) if part["label"] == "Treść wiadomości"), 0)
        part = doc["parts"][idx]
        source(self.office, Entry(sid, idx, doc["meta"].get("subject") or doc["name"], part["label"], "", []))

    def done(self, result):
        self.closing = True
        self.status_timer.stop()
        if self.worker:
            self.worker.requestInterruption()
            self.worker.wait()
        super().done(result)
