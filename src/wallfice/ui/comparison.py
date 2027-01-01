"""Local AI setup, source selection and explicit review inside the desktop app."""

import json
import os
import tempfile
from collections import defaultdict
from pathlib import Path
from threading import Event

from PySide6.QtCore import QLockFile, QThread, Qt, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QDialog,
    QFileDialog,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPlainTextEdit,
    QProgressDialog,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)
from wallfice.ai.analysis import DEFAULT, NAMES, TITLES, analyze
from wallfice.ai.engine import BUILD, MODEL, Server, download
from wallfice.domain.offers import value_of
from wallfice.storage.comparison import apply_review, snapshot

CHECKED = Qt.CheckState.Checked
UNCHECKED = Qt.CheckState.Unchecked


def btn(text, action):
    b = QPushButton(text)
    b.clicked.connect(action)
    return b


def model_path(home):
    try:
        return Path(json.loads((home / "local-ai.json").read_text("utf-8"))["model"])
    except (OSError, ValueError, TypeError, KeyError):
        local = home / "models" / MODEL
        included = Path(__file__).resolve().parents[3] / "models" / MODEL
        return included if not local.exists() and included.is_file() else local


def save_path(home, path):
    with tempfile.NamedTemporaryFile(
        "w", encoding="utf-8", dir=home, delete=False
    ) as t:
        json.dump({"model": str(Path(path).resolve())}, t)
    os.replace(t.name, home / "local-ai.json")


def server(home, cancel, progress):
    srv = Server(
        model_path(home),
        cancel,
        progress,
        os.environ.get("WALLFICE_LLAMA_SERVER") or None,
    )

    srv.profile = cpu_profile(home)
    return srv


def cpu_profile(home):
    from ..ai.cpu import PROFILES
    try:
        profile = (home / "ai-cpu.txt").read_text("utf-8").strip()
        if profile in PROFILES:
            return profile
    except (OSError, UnicodeError):
        pass
    from ..ai.cpu import automatic
    return automatic()


class Worker(QThread):
    progress = Signal(str)

    def __init__(self, parent, job):
        super().__init__(parent)
        self.job, self.cancel, self.result, self.error = job, Event(), None, ""

    def run(self):
        last = ""

        def progress(msg):
            nonlocal last
            if msg != last:
                self.progress.emit(msg)
                last = msg

        try:
            self.result = self.job(self.cancel, progress)
        except Exception as e:
            self.error = str(e) or type(e).__name__


def run_job(w, parent, title, job, done, *, background=False):
    if getattr(w, "ai_worker", None):
        w.notify("Trwa już operacja lokalnego AI.")
        return
    lock = QLockFile(str(w.store.home / "local-ai.lock"))
    lock.setStaleLockTime(0)
    if not lock.tryLock(0):
        w.notify("Inne okno Wallfice wykonuje operację lokalnego AI.")
        return
    worker = Worker(w, job)
    w.ai_worker = worker
    if not background:
        dialog = QProgressDialog("Przygotowanie…", "Anuluj", 0, 0, parent)
        dialog.setWindowTitle(title)
        dialog.setWindowModality(Qt.NonModal if parent is w else Qt.WindowModal)
        dialog.setMinimumWidth(420)
        dialog.setMinimumDuration(0)
        dialog.canceled.connect(worker.cancel.set)
        worker.progress.connect(dialog.setLabelText)

    def finish():
        w.ai_worker = None
        lock.unlock()
        if not background:
            dialog.blockSignals(True)
            dialog.close()
            dialog.deleteLater()
        if worker.error:
            w.notify(worker.error)
            if not worker.cancel.is_set():
                QMessageBox.warning(parent, title, worker.error)
        elif not worker.cancel.is_set():
            done(worker.result)
        worker.deleteLater()

    worker.finished.connect(finish)
    if not background:
        dialog.show()
    worker.start()


def settings(w):
    dlg = QDialog(w)
    dlg.setWindowTitle("Lokalne AI")
    lay = QVBoxLayout(dlg)
    home = w.store.home
    info = QLabel('Podstawowe narzędzia działają bez pobierania.\nModel przyda się do rozmowy i redagowania tekstu.')
    info.setWordWrap(True)
    lay.addWidget(info)
    ready=QLabel('Model jest na dysku. Sprawdź go przed pierwszą rozmową.' if model_path(home).is_file() else 'Model opcjonalny · do pobrania 2,50 GB')
    ready.setWordWrap(True);lay.addWidget(ready)
    technical=QCheckBox('Więcej ustawień')
    lay.addWidget(technical)
    from PySide6.QtWidgets import QComboBox
    from ..ai.cpu import PROFILES, threads
    profiles = QComboBox()
    profiles.setAccessibleName("Obciążenie procesora przez AI")
    for value in PROFILES:
        profiles.addItem(f"{value}   ·   wątki CPU: {threads(value)}", value)
    profiles.insertItem(0,'Automatycznie   ·   na podstawie pamięci i liczby rdzeni','auto')
    def current_index():
        try:raw=(home/'ai-cpu.txt').read_text('utf-8').strip()
        except (OSError,UnicodeError):raw=''
        return PROFILES.index(raw)+1 if raw in PROFILES else 0
    profiles.setCurrentIndex(current_index())

    def save_profile(index):
        from ..office.backup import atomic_text
        try:
            atomic_text(home/"ai-cpu.txt", profiles.itemData(index))
        except OSError:
            profiles.blockSignals(True)
            profiles.setCurrentIndex(current_index())
            profiles.blockSignals(False)
            QMessageBox.warning(dlg,"Lokalne AI","Nie udało się zapisać ustawienia. Sprawdź miejsce na dysku.")
    profiles.currentIndexChanged.connect(save_profile)
    cpu_title=QLabel("Obciążenie procesora od następnego zadania")
    lay.addWidget(cpu_title)
    lay.addWidget(profiles)
    path = QLabel(str(model_path(home)))
    path.setTextFormat(Qt.PlainText)
    path.setWordWrap(True)
    lay.addWidget(path)
    review = QCheckBox("Importuj do projektu jako materiały do zatwierdzenia")
    review.setChecked(w.store.comparison_options(w.project).get("review_import", False))
    review.toggled.connect(lambda yes: w.store.review_import(w.project, yes))

    def choose():
        p, _ = QFileDialog.getOpenFileName(
            dlg, "Wybierz Qwen Q4_K_M", "", "Model GGUF (*.gguf)"
        )
        if p:
            from .setup_ai import start
            dlg.accept()
            start(w,source=p)

    def get():
        from .setup_ai import start
        dlg.accept()
        start(w)

    def probe(c,p):
        from .setup_ai import test
        return test(home,model_path(home),c,p)

    def success(msg):
        ready.setText(msg)
        path.setText(str(model_path(home)))
        if getattr(w,'dom',None):w.dom.start.side.refresh()

    row = QHBoxLayout()
    local=btn("Wybierz GGUF…",choose);row.addWidget(local)
    detail=QLabel(f'Qwen3-4B-Instruct-2507 · Q4_K_M · llama.cpp {BUILD}')
    from ..ai.cpu import capacity, ram_bytes
    total,free=ram_bytes(),capacity()
    if free and total:
        summary=f'Pamięć RAM do dyspozycji teraz {free/2**30:.1f} z {total/2**30:.1f} GiB.'.replace('.',',',2)
        if free<4*2**30:
            summary+=' Przed uruchomieniem Qwen zamknij zbędne programy. Edytory działają bez tego modelu.'
        memory=QLabel(summary)
        memory.setWordWrap(True)
        lay.addWidget(memory)
    lay.addWidget(detail)
    for advanced in (detail,path,cpu_title,profiles,local):
        advanced.hide();technical.toggled.connect(advanced.setVisible)
    row.addWidget(btn("Pobierz model (2,50 GB)", get))
    row.addWidget(
        btn("Sprawdź model", lambda: run_job(w, dlg, "Sprawdź model", probe, success))
    )
    lay.addLayout(row)
    lay.addWidget(review)
    from wallfice.office import maildesk
    flag=QCheckBox("Analizuj dokumenty i pocztę do lokalnej bazy oraz sugeruj odpowiedzi")
    flag.setChecked(maildesk.settings(w.store,w.project)[0])
    def toggle_ai(yes):
        maildesk.configure(w.store,w.project,yes,maildesk.settings(w.store,w.project)[1]);w.office.restart_index()
    flag.toggled.connect(toggle_ai);lay.addWidget(flag)
    lay.addWidget(btn("Zamknij", dlg.accept))
    dlg.resize(565, 235)
    dlg.exec()


def choose_sources(w):
    sources = w.store.sources(w.project)
    if not sources:
        w.notify("Dodaj pliki do projektu, aby je porównać.")
        return []
    dlg = QDialog(w)
    dlg.setWindowTitle("Porównaj · wybierz źródła")
    lay = QVBoxLayout(dlg)
    listing = QListWidget()
    lay.addWidget(listing)
    for s in sources:
        item = QListWidgetItem(s["name"])
        item.setCheckState(CHECKED)
        item.setData(Qt.UserRole, s["id"])
        listing.addItem(item)
    row = QHBoxLayout()

    def mark(state):
        for i in range(listing.count()):
            listing.item(i).setCheckState(state)

    row.addWidget(btn("Wszystkie", lambda: mark(CHECKED)))
    row.addWidget(btn("Wyczyść", lambda: mark(UNCHECKED)))
    row.addStretch()
    row.addWidget(btn("Anuluj", dlg.reject))
    row.addWidget(btn("Analizuj", dlg.accept))
    lay.addLayout(row)
    dlg.resize(500, 350)
    if not dlg.exec():
        return []
    return [
        w.store.source(listing.item(i).data(Qt.UserRole))
        for i in range(listing.count())
        if listing.item(i).checkState() == CHECKED
    ]


class Review(QDialog):
    def __init__(self, w, result, docs, baseline):
        super().__init__(w)
        self.result, self.docs, self.baseline = (
            result,
            {s["id"]: s for s in docs},
            baseline,
        )
        self.setWindowTitle("Porównaj · sprawdź propozycje")
        self.resize(990, 650)
        lay = QVBoxLayout(self)
        reports = result["reports"]
        done = sum(
            1
            for r in reports
            if r["done"] and r["done"] == r["total"] and not r.get("unread")
        )
        lay.addWidget(
            QLabel(
                f"Przeanalizowane w całości: {done}/{len(reports)} plików. Zaznacz ustalenia do zapisania."
            )
        )
        tabs = QTabWidget()
        lay.addWidget(tabs)
        pane = QWidget()
        inner = QVBoxLayout(pane)
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(
            ["Zapisz", "Oferta / rodzaj", "Pole", "Dotychczas", "Propozycja"]
        )
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.horizontalHeader().setStretchLastSection(True)
        inner.addWidget(self.table, 2)
        self.proof = QPlainTextEdit()
        self.proof.setReadOnly(True)
        inner.addWidget(self.proof, 1)
        tabs.addTab(pane, "Propozycje i dowody")
        self.entries = []
        all_values = defaultdict(set)
        for f in result["offers"]:
            all_values[(f["key"], f["field"])].add(str(f["value"]))
        seen = set()
        seen_value = set()
        for kind in ("offers", "requests", "dates"):
            for f in result[kind]:
                k, field = f.get("key", ""), f["field"]
                sig = (kind, k, field, str(f["value"]), f["sid"])
                if sig in seen:
                    continue
                seen.add(sig)
                old = baseline.get(k) or {}
                locked = field in old.get("locked", []) and old.get(field) != f["value"]
                conflict = len(all_values[(k, field)]) > 1
                checked = not locked and not conflict and sig[:-1] not in seen_value
                if kind == "dates":
                    checked = False
                    if any(
                        r["day"] == f["value"]
                        and (r["source"] == f["sid"] or r["quote"] == f["quote"])
                        for r in w.store.reminders(w.project)
                    ):
                        continue
                seen_value.add(sig[:-1])
                i = self.table.rowCount()
                self.table.insertRow(i)
                box = QTableWidgetItem(
                    "Spór" if conflict else "Blokada" if locked else ""
                )
                box.setCheckState(CHECKED if checked else UNCHECKED)
                self.table.setItem(i, 0, box)
                oldval = value_of(old, field) if old else None
                for j, v in enumerate(
                    [
                        k or ("Wymagania" if kind == "requests" else "Kalendarz"),
                        TITLES[field],
                        oldval,
                        f["value"],
                    ],
                    1,
                ):
                    self.table.setItem(
                        i, j, QTableWidgetItem(str(v) if v is not None else "—")
                    )
                self.entries.append((kind, f, locked))
        self.table.resizeColumnsToContents()
        self.table.currentCellChanged.connect(self.show_proof)
        if self.entries:
            self.table.setCurrentCell(0, 0)
        elif reports:
            self.proof.setPlainText(
                "Brak potwierdzonych propozycji. Sprawdź raport źródeł."
            )
        self.checks = {}
        cols = QWidget()
        grid = QGridLayout(cols)
        for i, k in enumerate(DEFAULT):
            box = QCheckBox(NAMES[k])
            box.setChecked(k in result["columns"])
            self.checks[k] = box
            grid.addWidget(box, i // 3, i % 3)
        tabs.addTab(cols, "Kolumny tabeli i eksportu")
        report = QPlainTextEdit()
        report.setReadOnly(True)
        report.setPlainText(
            "\n\n".join(
                f"{r['name']} · części {r['done']}/{r['total']} · potwierdzone pola: {r['valid']}\n"
                + "\n".join(dict.fromkeys(r["notes"]))
                for r in reports
            )
        )
        tabs.addTab(report, "Pliki i braki")
        row = QHBoxLayout()
        row.addStretch()
        successful = any(r["done"] for r in reports)
        row.addWidget(btn("Odrzuć" if successful else "Zamknij", self.reject))
        apply_button = btn("Zastosuj", self.accept)
        apply_button.setEnabled(successful)
        row.addWidget(apply_button)
        lay.addLayout(row)

    def show_proof(self, row, *_):
        if not 0 <= row < len(self.entries):
            return
        _, f, locked = self.entries[row]
        src = self.docs[f["sid"]]
        self.proof.setPlainText(
            f"{src['name']} · {src['parts'][f['idx']]['label']} · {f['part']}\n\n{f['quote']}"
            + (
                "\n\nZaznaczenie wymaga potwierdzenia nadpisania ręcznej edycji."
                if locked
                else ""
            )
        )

    def selection(self):
        picked = {"offers": [], "requests": [], "dates": []}
        overrides = []
        for i, (kind, f, locked) in enumerate(self.entries):
            if self.table.item(i, 0).checkState() == CHECKED:
                picked[kind].append(f)
                if locked:
                    overrides.append((f["key"], f["field"]))
        return (
            picked,
            overrides,
            [k for k, box in self.checks.items() if box.isChecked()],
        )


def compare(w, prompt):
    if getattr(w, "ai_worker", None):
        w.notify("Trwa już analiza.")
        return
    if not model_path(w.store.home).is_file():
        settings(w)
        if not model_path(w.store.home).is_file():
            return
    docs = choose_sources(w)
    if not docs:
        return
    project = w.project
    baseline = snapshot(w.store, project)

    def work(c, p):
        with server(w.store.home, c, p) as model:
            return analyze(model, prompt, docs, c, p)

    def finish(result):
        if w.project != project:
            w.notify("Zmieniono projekt. Uruchom porównanie w wybranym projekcie.")
            return
        dlg = Review(w, result, docs, baseline)
        while dlg.exec():
            selected, overrides, cols = dlg.selection()
            if (
                overrides
                and QMessageBox.question(
                    dlg,
                    "Ręczne poprawki",
                    "Zastąpić zaznaczone ręczne poprawki?\n"
                    + "\n".join(k + " · " + NAMES[f] for k, f in overrides),
                )
                != QMessageBox.Yes
            ):
                continue
            try:
                changed = apply_review(
                    w.store,
                    project,
                    selected["offers"],
                    cols,
                    baseline,
                    {s["id"] for s in docs},
                    overrides,
                    selected["requests"],
                    selected["dates"],
                    result["reports"],
                    prompt,
                )
            except ValueError as e:
                QMessageBox.warning(w, "Sprawdź propozycje", str(e))
                if "po rozpoczęciu" in str(e):
                    return
                continue
            w.refresh()
            w.notify(f"Zastosowano porównanie · zmienione oferty: {changed}.")
            return
        w.notify("Odrzucono propozycje.")

    run_job(w, w, "Porównanie z lokalnym AI", work, finish)
