"""Case review, handoff and monthly reports."""

import json
from pathlib import Path
from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QInputDialog,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPlainTextEdit,
    QSplitter,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)
from wallfice.office import actions, cases, team, work
from .results import Proof, btn, label


def checked_call(parent, fn):
    try:
        return fn()
    except Exception as exc:
        QMessageBox.warning(parent, "Wallfice", str(exc))


def line(layout, *buttons):
    bar = QHBoxLayout()
    for b in buttons:
        bar.addWidget(b)
    bar.addStretch()
    layout.addLayout(bar)


def item_in(view, title, payload):
    item = QListWidgetItem(title)
    item.setData(Qt.UserRole, payload)
    view.addItem(item)
    return item


def payload(view):
    item = view.currentItem()
    return item.data(Qt.UserRole) if item else None


def entry(fact):
    return actions.Entry(
        fact["sid"], fact["idx"], fact["name"], fact["label"], fact["quote"], []
    )


def draft(parent, title, text):
    dlg = QDialog(parent)
    dlg.setWindowTitle(title)
    layout = QVBoxLayout(dlg)
    layout.addWidget(label(title, "paneTitle"))
    edit = QPlainTextEdit(text)
    layout.addWidget(edit)
    line(
        layout,
        btn(
            "Kopiuj szkic", lambda: QApplication.clipboard().setText(edit.toPlainText())
        ),
        btn("Zamknij", dlg.accept),
    )
    dlg.resize(590, 330)
    dlg.exec()


class CaseView(QDialog):
    def __init__(self, office, initial=None):
        super().__init__(office.w)
        self.store, self.p = office.w.store, office.w.project
        self.setWindowTitle("Sprawy")
        self.resize(1100, 670)
        layout = QVBoxLayout(self)
        header = QHBoxLayout()
        self.select = QComboBox()
        self.select.setAccessibleName("Wybierz sprawę")
        header.addWidget(self.select, 1)
        header.addWidget(btn("Dostawa", lambda: office.open_delivery(self.c)))
        header.addWidget(btn("Nowa sprawa", self.new))
        header.addWidget(btn("Dopilnuj",lambda:office.open_desk(3,self.c)))
        header.addWidget(btn("Dołącz dokument", self.attach))
        header.addWidget(btn("Przekaż sprawę", lambda: checked_call(self, self.share)))
        layout.addLayout(header)
        self.summary = label("", "paneTitle")
        layout.addWidget(self.summary)
        panels = QSplitter()
        layout.addWidget(panels, 1)
        self.tabs = QTabWidget()
        panels.addWidget(self.tabs)
        self.proof = Proof(self.store)
        panels.addWidget(self.proof)
        panels.setSizes([590, 420])
        self.tabs.currentChanged.connect(self.show_proof)
        self.select.currentIndexChanged.connect(self.load)
        self.fill(initial)
        line(layout, btn("Zamknij", self.accept))

    def fill(self, initial=None):
        self.select.blockSignals(True)
        self.select.clear()
        for case in cases.list_cases(self.store.db, self.p):
            self.select.addItem(case["title"], case["id"])
        if initial:
            self.select.setCurrentIndex(self.select.findData(initial))
        self.select.blockSignals(False)
        self.load()

    def tab(self, title):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        view = QListWidget()
        self.tabs.addTab(widget, title)
        layout.addWidget(view)
        view.currentRowChanged.connect(self.show_proof)
        return view, layout

    def load(self, *args):
        self.c = self.select.currentData()
        previous = max(0, self.tabs.currentIndex())
        self.tabs.blockSignals(True)
        while self.tabs.count():
            widget = self.tabs.widget(0)
            self.tabs.removeTab(0)
            widget.deleteLater()
        self.proof.clear()
        if self.c is None:
            self.summary.setText(
                "Utwórz sprawę lub dodaj dokument z numerem zamówienia albo oferty."
            )
            self.tabs.blockSignals(False)
            return
        self.info = cases.details(self.store, self.p, self.c)
        info = self.info
        self.events, bar = self.tab("Oś czasu")
        for ev in info["events"]:
            title = (
                (work.day_text(ev["date"]) if ev["date"] else "Bez daty")
                + "   ·   "
                + ev["name"]
            )
            item_in(self.events, title + "\n" + ev["quote"], ev)
        line(bar, btn("Odepnij zaznaczony", self.detach))
        self.check, bar = self.tab("Dokumenty")
        for k in json.loads(info["case"]["requirements"]):
            fact = info["found"].get(k)
            item_in(self.check, ("Jest   ·   " if fact else "Brakuje   ·   ") + k, fact)
        ask = btn("Przygotuj prośbę o brakujące dokumenty", self.request)
        ask.setEnabled(bool(info["missing"]))
        line(bar, ask, btn("Zmień listę", self.checklist))
        self.facts, bar = self.tab("Ustalenia")
        for field, items in info["fields"].items():
            chosen = info["choices"].get(field)
            conflict = len({f["value"] for f in items}) > 1
            if chosen:
                line_title = "Wybrano: " + chosen["value"]
            elif conflict:
                line_title = "Różne wartości · wybierz obowiązującą"
            else:
                line_title = "W źródle"
            for f in items:
                item_in(
                    self.facts,
                    field
                    + "   ·   "
                    + f["value"]
                    + "\n"
                    + line_title
                    + "   ·   "
                    + f["name"],
                    dict(f, field=field),
                )
        line(bar, btn("Zatwierdź wybraną wartość", self.choose))
        self.history, bar = self.tab("Historia decyzji")
        for d in info["audit"]:
            src = self.store.source(d["sid"])
            f = dict(d, name=src["name"], label=src["parts"][d["idx"]]["label"])
            item_in(
                self.history,
                d["field"]
                + "   ·   "
                + d["value"]
                + "\n"
                + d["author"]
                + " · "
                + d["stamp"].replace("T", " "),
                f,
            )
        missing = ", ".join(info["missing"])
        last = info["audit"][0] if info["audit"] else None
        self.summary.setText(
            (
                ("Ostatnia decyzja: " + last["field"] + " · " + last["value"] + "\n")
                if last
                else ""
            )
            + ("Brakuje: " + missing if missing else "Lista dokumentów kompletna")
            + ("\nOtwarte pytanie: " + info["question"] if info.get("question") else "")
        )
        self.tabs.setCurrentIndex(min(previous, 3))
        self.tabs.blockSignals(False)
        for view in (self.events, self.check, self.facts, self.history):
            if view.count():
                view.setCurrentRow(0)
        self.show_proof()

    def show_proof(self, *args):
        if not getattr(self, "c", None) or self.tabs.signalsBlocked():
            return
        view = (self.events, self.check, self.facts, self.history)[
            self.tabs.currentIndex()
        ]
        f = payload(view)
        if f:
            self.proof.show_entry(entry(f))
        else:
            self.proof.clear()

    def new(self):
        title, ok = QInputDialog.getText(self, "Nowa sprawa", "Nazwa")
        if not ok:
            return
        code, ok = QInputDialog.getText(self, "Numer sprawy", "Numer, np. ZL-72")
        if not ok:
            return

        def create():
            with self.store.db:
                ident = cases.create(self.store.db, self.p, title, code)
            self.fill(ident)

        checked_call(self, create)

    def attach(self):
        if not self.c:
            return
        existing = {d["id"] for d in self.info["docs"]}
        docs = {
            f"{r['name']}  ·  #{r['id']}": r["id"]
            for r in self.store.sources(self.p)
            if r["id"] not in existing
        }
        if not docs:
            QMessageBox.information(
                self, "Dokumenty", "Wszystkie dokumenty projektu są już dołączone."
            )
            return
        choice, ok = QInputDialog.getItem(
            self, "Dołącz dokument", "Dokument projektu", list(docs), editable=False
        )
        if ok:
            cases.link(self.store, self.p, self.c, docs[choice], True)
            self.load()

    def detach(self):
        f = payload(self.events)
        if f:
            cases.link(self.store, self.p, self.c, f["sid"], False)
            self.load()

    def choose(self):
        f = payload(self.facts)
        if f:
            cases.decide(self.store, self.p, self.c, f["field"], f)
            self.load()

    def request(self):
        names = ", ".join(self.info["missing"])
        draft(
            self,
            "Prośba o dokumenty",
            f"Dzień dobry,\n\nproszę o przesłanie dokumentów do sprawy {self.info['case']['code']}: {names}.\n\nDziękuję i pozdrawiam",
        )

    def checklist(self):
        dlg = QDialog(self)
        dlg.setWindowTitle("Dokumenty wymagane w sprawie")
        layout = QVBoxLayout(dlg)
        boxes = {}
        current = json.loads(self.info["case"]["requirements"])
        for k in cases.TYPES:
            b = QCheckBox(k)
            b.setChecked(k in current)
            layout.addWidget(b)
            boxes[k] = b
        line(layout, btn("Zapisz", dlg.accept), btn("Anuluj", dlg.reject))
        if dlg.exec():
            cases.requirements(
                self.store.db,
                self.p,
                self.c,
                [k for k, b in boxes.items() if b.isChecked()],
            )
            self.load()

    def share(self):
        if not self.c:
            return
        if not team.board(self.store) and not configure_board(self, self.store):
            return
        dlg = QDialog(self)
        dlg.setWindowTitle("Przekaż sprawę")
        dlg.resize(660, 500)
        layout = QVBoxLayout(dlg)
        layout.addWidget(
            label(
                "Osoby z dostępem do folderu zespołu zobaczą nazwę sprawy, osobę odpowiedzialną i zaznaczone materiały."
            )
        )
        owner = QLineEdit()
        owner.setPlaceholderText("Osoba odpowiedzialna")
        layout.addWidget(owner)
        listing = QListWidget()
        layout.addWidget(listing)
        materials = []
        candidates = [
            *self.info["events"],
            *self.info["found"].values(),
            *(f for group in self.info["fields"].values() for f in group),
        ]
        seen = set()
        whole = set()
        docs = {d["id"]: d for d in self.info["docs"]}
        for f in candidates:
            key = f["sid"], f["idx"], f["quote"]
            if key in seen:
                continue
            seen.add(key)
            i = item_in(listing, "Fragment · " + f["name"] + "\n" + f["quote"], None)
            i.setCheckState(Qt.Unchecked)
            materials.append((i, (*key, False)))
            if f["sid"] not in whole and docs[f["sid"]]["ext"] != ".eml":
                whole.add(f["sid"])
                i = item_in(listing, "CAŁY PLIK · " + f["name"], None)
                i.setCheckState(Qt.Unchecked)
                materials.append((i, (*key, True)))

        def save():
            if not owner.text().strip():
                owner.setFocus()
                return
            team.publish(
                self.store,
                self.p,
                self.c,
                owner.text().strip(),
                [m for i, m in materials if i.checkState() == Qt.Checked],
            )
            dlg.accept()
            QMessageBox.information(
                self, "Przekazano", "Sprawa jest już w widoku Zespół."
            )

        line(
            layout,
            btn("Przekaż zaznaczone", lambda: checked_call(dlg, save)),
            btn("Anuluj", dlg.reject),
        )
        dlg.exec()


def configure_board(parent, store):
    directory = QFileDialog.getExistingDirectory(
        parent, "Folder wspólny dla zespołu lub wybranych osób"
    )
    if directory:
        team.configure(store, directory)
        return True
    return False


class Board(QDialog):
    def __init__(self, office):
        super().__init__(office.w)
        self.store = office.w.store
        self.setWindowTitle("Zespół")
        self.resize(760, 560)
        layout = QVBoxLayout(self)
        self.cases = QComboBox()
        layout.addWidget(self.cases)
        self.info = label("")
        layout.addWidget(self.info)
        self.material = QListWidget()
        layout.addWidget(self.material, 2)
        self.history = QListWidget()
        layout.addWidget(self.history, 1)
        form = QFormLayout()
        layout.addLayout(form)
        self.owner = QLineEdit()
        self.status = QComboBox()
        self.status.addItems(["Do zrobienia", "W toku", "Czekamy", "Zakończona"])
        form.addRow("Odpowiedzialny", self.owner)
        form.addRow("Stan", self.status)
        line(
            layout,
            btn("Zapisz", lambda: checked_call(self, self.save)),
            btn("Otwórz plik", lambda: checked_call(self, self.open_file)),
            btn("Odśwież", self.refresh),
            btn("Wybierz folder", self.configure),
        )
        self.cases.currentIndexChanged.connect(lambda: checked_call(self, self.load))
        self.refresh()

    def configure(self):
        if checked_call(self, lambda: configure_board(self, self.store)):
            self.refresh()

    def refresh(self):
        folder = team.board(self.store)
        self.cases.clear()
        if not folder or not folder.is_dir():
            self.info.setText(
                "Wskaż ten sam folder sieciowy na obu stanowiskach. Uprawnienia dostępu ustawia właściciel folderu."
            )
            return
        for path in sorted(folder.glob("*/sprawa.json")):
            d = team.read(folder, path.parent.name)
            self.cases.addItem(d["title"], d["id"])
        if not self.cases.count():
            self.info.setText(
                "Brak przekazanych spraw. W widoku Sprawy wybierz „Przekaż sprawę”."
            )

    def load(self):
        self.data = None
        self.material.clear()
        self.history.clear()
        key = self.cases.currentData()
        if not key:
            return
        d = team.read(team.board(self.store), key)
        self.data = d
        self.info.setText(d["code"] + " · " + d["owner"] + " · " + d["status"])
        self.owner.setText(d["owner"])
        self.status.setCurrentText(d["status"])
        for m in d["material"]:
            item_in(
                self.material,
                ("Cały plik · " if "file" in m else "Fragment · ")
                + m["name"]
                + "\n"
                + m["quote"],
                m,
            )
        for e in reversed(d["events"]):
            self.history.addItem(
                e["stamp"][:19].replace("T", " ")
                + f" · {e['author']} → {e['owner']} · {e['status']}"
            )

    def save(self):
        if not getattr(self, "data", None):
            return
        team.change(
            team.board(self.store),
            self.data["id"],
            self.data["version"],
            self.owner.text().strip(),
            self.status.currentText(),
        )
        self.load()

    def open_file(self):
        m = payload(self.material)
        if m and m.get("file"):
            QDesktopServices.openUrl(
                QUrl.fromLocalFile(
                    str(team.material_path(team.board(self.store), self.data["id"], m))
                )
            )


class Reports(QDialog):
    def __init__(self, office):
        super().__init__(office.w)
        self.office = office
        self.store = office.w.store
        self.p = office.w.project
        self.setWindowTitle("Raporty miesięczne")
        self.resize(700, 440)
        layout = QVBoxLayout(self)
        self.templates = QListWidget()
        self.files = QListWidget()
        layout.addWidget(label("Harmonogram", "paneTitle"))
        layout.addWidget(self.templates)
        layout.addWidget(label("Gotowe pliki", "paneTitle"))
        layout.addWidget(self.files)
        line(
            layout,
            btn("Nowy raport", lambda: checked_call(self, self.add)),
            btn("Wstrzymaj / wznów", self.toggle),
            btn("Otwórz plik", self.open),
            btn("Odśwież", self.refresh),
        )
        self.templates.currentRowChanged.connect(self.runs)
        self.refresh()

    def refresh(self):
        self.templates.clear()
        for r in self.store.db.execute(
            "SELECT * FROM work_reports WHERE project=? ORDER BY name", (self.p,)
        ):
            item_in(
                self.templates,
                r["name"] + " · " + ("Co miesiąc" if r["enabled"] else "Wstrzymano"),
                r["id"],
            )
        if self.templates.count():
            self.templates.setCurrentRow(0)

    def runs(self):
        self.files.clear()
        for r in self.store.db.execute(
            "SELECT month,path FROM work_runs WHERE report=? ORDER BY month DESC",
            (payload(self.templates),),
        ):
            item_in(self.files, r[0] + " · " + r[1], r[1])

    def add(self):
        name, ok = QInputDialog.getText(self, "Raport z faktur", "Nazwa raportu")
        if not ok:
            return
        topic, ok = QInputDialog.getText(
            self,
            "Temat",
            "Słowa tematu, np. transport. Puste pole obejmuje wszystkie faktury.",
        )
        if not ok:
            return
        dest = QFileDialog.getExistingDirectory(self, "Folder raportów")
        if dest:
            work.add_report(self.store, self.p, name, topic, dest)
            self.office.schedule()
            self.refresh()

    def toggle(self):
        with self.store.db:
            self.store.db.execute(
                "UPDATE work_reports SET enabled=1-enabled WHERE id=? AND project=?",
                (payload(self.templates), self.p),
            )
        self.office.schedule()
        self.refresh()

    def open(self):
        path = payload(self.files)
        if path and Path(path).is_file():
            QDesktopServices.openUrl(QUrl.fromLocalFile(path))
