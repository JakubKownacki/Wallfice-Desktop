"""One reviewed project, several local, independent files."""
import json
from pathlib import Path
import re
import sqlite3

from PySide6.QtCore import QStandardPaths, QUrl, Qt
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QFileDialog, QFrame,
    QGridLayout, QHeaderView, QLineEdit, QPlainTextEdit, QScrollArea, QTableWidget,
    QTableWidgetItem, QVBoxLayout, QWidget)
from ...office import guard, hub, project_pack as pack
from ...office.intent import clean
from ..dom_widgets import btn, label, row, notice
from .theme import bind
from .library import local, remember


def requested(text):
    q = clean(text)
    types = {k for k, pattern in (("pptx", r"prezentacj\w*|slajdy|pptx"),
                                  ("docx", r"dokument\w*|docx"), ("pdf", "pdf"),
                                  ("xlsx", r"kosztorys\w*|arkusz\w*|xlsx"),
                                  ("html", r"stron[ae]|witryn[ae]|www|html"))
             if re.search(r"\b(?:" + pattern + r")\b", q)}
    return types or {"pptx", "docx", "html"}


def topic(text):
    match = re.search(r"(?:[„\x22]([^”\x22]+)[”\x22]|(?:\s+(?:dla|o|na temat)\s+|:\s*)(.+))", text, re.I)
    return (match[1] or match[2]).strip(" .") if match else ""


class ProjectDialog(QDialog):
    def __init__(self, parent, w, text="", sheet=None):
        super().__init__(parent)
        self.w, self.store, self.project = w, w.store, w.project
        self.source_sheet = sheet.draft.id if sheet else None
        self.check_project()
        self.setWindowTitle("Wallfice   /   Materiały projektu")
        self.setObjectName("projectCreator")
        screen = self.screen().availableGeometry()
        self.resize(min(820, screen.width()-24), min(808, screen.height()-64))
        bind(self, "QLabel#projectHeading{font-size:23px;font-weight:700} QLabel#projectTotal{font-weight:700}")
        body = QVBoxLayout(self)
        body.setContentsMargins(18, 14, 18, 16)
        body.setSpacing(10)
        head = label("Utwórz projekt" if not sheet else "Z kosztorysu do gotowych plików")
        head.setObjectName("projectHeading")
        body.addWidget(head)
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setFrameShape(QFrame.NoFrame)
        body.addWidget(area, 1)
        pane = QWidget()
        area.setWidget(pane)
        form = QVBoxLayout(pane)
        form.setContentsMargins(4, 4, 12, 4)
        form.setSpacing(9)
        self.name = QLineEdit()
        self.name.setAccessibleName("Nazwa projektu")
        self.name.setMaxLength(90)
        self.name.setPlaceholderText("Nazwa projektu, np. Pracownia nad jeziorem")
        self.name.setText(sheet.draft.title if sheet else topic(text))
        form.addWidget(label("1   Nazwij projekt i opisz, co chcesz zrobić", "title"))
        self.plan = QPlainTextEdit()
        self.plan.setPlaceholderText("Każdy akapit stanie się osobnym punktem na slajdach i na stronie.")
        self.plan.setAccessibleName("Plan projektu")
        self.plan.setMinimumHeight(98)
        self.plan.setMaximumHeight(110)
        self.idea = text
        self.ai = btn("Zaproponuj plan z AI", self.suggest, "Grid2X2")
        self.ai.setToolTip("Lokalny model otrzyma wyłącznie nazwę i polecenie z pulpitu. Nie ustala cen.")
        form.addLayout(row((self.name, 1), self.ai))
        form.addWidget(self.plan)
        self.note = label("Plan możesz wpisać samodzielnie. Pliki powstaną na tym komputerze.", "mini", True)
        form.addWidget(self.note)
        form.addWidget(label("2   Wybierz, co utworzyć", "title"))
        self.outputs = {}
        options = QGridLayout()
        for i, (key, title) in enumerate(pack.FORMATS.items()):
            option = QCheckBox(title)
            option.setChecked(key in ({"pptx", "pdf", "xlsx"} if sheet else requested(text)))
            options.addWidget(option, i // 3, i % 3)
            self.outputs[key] = option
        form.addLayout(options)
        self.costs = QCheckBox("Dodaj kwoty do materiałów")
        self.costs.setChecked(self.outputs["xlsx"].isChecked())
        self.prices = QCheckBox("Pokaż ceny również na stronie")
        self.basis = QComboBox()
        self.basis.addItems(["netto", "brutto"])
        self.basis.setAccessibleName("Rodzaj cen w złotych")
        form.addLayout(row(self.costs, self.basis, None, self.prices))
        self.budget = QWidget()
        panel = QVBoxLayout(self.budget)
        panel.setContentsMargins(0, 0, 0, 0)
        self.table = QTableWidget(0, 4)
        self.table.setAccessibleName("Kosztorys w złotych")
        self.table.setHorizontalHeaderLabels(["Pozycja", "Ilość", "Jednostka", "Cena jedn. (zł)"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.table.setColumnWidth(1, 84)
        self.table.setColumnWidth(2, 100)
        self.table.setColumnWidth(3, 142)
        self.table.setMinimumHeight(112)
        self.table.setMaximumHeight(144)
        panel.addWidget(self.table, 1)
        self.total = label("", wrap=True)
        self.total.setObjectName("projectTotal")
        panel.addLayout(row(btn("+ Pozycja", self.add), btn("Usuń wiersz", self.remove), (self.total, 1)))
        form.addWidget(self.budget, 1)
        self.table.itemChanged.connect(self.recount)
        self.basis.currentTextChanged.connect(self.recount)
        if sheet:
            rows, basis = pack.from_book(sheet.book)
            self.basis.setCurrentText(basis)
            for values in rows:
                self.add(values)
        else:
            self.add()
        self.costs.toggled.connect(self.sync)
        self.outputs["xlsx"].toggled.connect(self.sync)
        self.outputs["html"].toggled.connect(self.sync)
        self.sync()
        form.addWidget(label("3   Wybierz miejsce zapisu", "title"))
        desktop = Path(QStandardPaths.writableLocation(QStandardPaths.DesktopLocation) or Path.home())
        self.folder = desktop if desktop.is_dir() else Path.home()
        self.location = label(str(self.folder), "mini", True)
        form.addLayout(row((self.location, 1), btn("Zmień folder", self.choose, "FolderOpen")))
        self.separate = QCheckBox("Załóż także nowy projekt w Wallfice")
        self.separate.setChecked(not sheet)
        self.separate.setVisible(not sheet)
        form.addWidget(self.separate)
        form.addWidget(label("Każdy zapis tworzy nowy folder. Strona index.html działa lokalnie. "
                             "Nic nie zostanie opublikowane. Zmiany w gotowych plikach są niezależne.", "mini", True))
        self.go = btn("Utwórz pliki", self.generate, "Save", "go")
        self.go.setObjectName("createProjectFiles")
        self.go.setDefault(True)
        body.addLayout(row(btn("Anuluj", self.reject), None, self.go))
        self.paths = {}
        self.name.setFocus()

    def sync(self, *_):
        sheet = self.outputs["xlsx"].isChecked()
        if sheet:
            self.costs.setChecked(True)
        self.costs.setEnabled(not sheet)
        self.budget.setVisible(self.costs.isChecked())
        self.basis.setVisible(self.costs.isChecked())
        self.prices.setVisible(self.costs.isChecked() and self.outputs["html"].isChecked())

    def add(self, values=("", "", "szt.", "", "")):
        n = self.table.rowCount()
        self.table.blockSignals(True)
        self.table.insertRow(n)
        for col, value in enumerate(values[:4]):
            text = str(value).replace(".", ",") if col in (1, 3) else str(value)
            self.table.setItem(n, col, QTableWidgetItem(text))
        self.table.item(n, 0).setData(Qt.UserRole, values[4])
        self.table.setCurrentCell(n, 0)
        self.table.blockSignals(False)
        self.recount()

    def remove(self):
        if self.table.currentRow() >= 0:
            self.table.removeRow(self.table.currentRow())
            self.recount()

    def rows(self):
        rows = []
        for i in range(self.table.rowCount()):
            values = [self.table.item(i, c).text().strip() for c in range(4)]
            if not any((values[0], values[1], values[3])) and values[2] == "szt.":
                continue
            category = self.table.item(i, 0).data(Qt.UserRole) or pack.estimate.category(values[0])
            rows.append((*values, category))
        return rows

    def recount(self, *_):
        try:
            entries = pack.items(self.rows())
            self.total.setText("Razem " + self.basis.currentText() + "   " +
                               pack.cash(sum(x.cost for x in entries)) + " zł" if entries else "Wpisz ilość i cenę.")
        except ValueError as exc:
            self.total.setText(str(exc))

    def choose(self):
        folder = QFileDialog.getExistingDirectory(self, "Gdzie zapisać projekt?", str(self.folder))
        if folder:
            self.folder = Path(folder)
            self.location.setText(folder)

    def check_project(self):
        if self.project != self.w.project or self.store is not self.w.store:
            raise ValueError("Bieżący projekt się zmienił. Otwórz formularz ponownie.")

        if self.source_sheet is not None:
            rows = self.store.db.execute(
                "SELECT sid FROM artifact_evidence WHERE project=? AND kind='xlsx' AND draft=?",
                (self.project, self.source_sheet))
            if any(not guard.allows(self.store, self.project, r[0], "document") for r in rows):
                raise ValueError("Wycofano zgodę na użycie źródła kosztorysu w dokumentach. Sprawdź Prywatność.")

    def suggest(self):
        from .. import comparison
        from ..dom_widgets import confirm
        self.check_project()
        name = self.name.text().strip()
        idea = " ".join((self.idea, name)).strip()
        if not idea:
            return notice(self, "Najpierw wpisz temat lub nazwę projektu.")
        if self.plan.toPlainText().strip() and not confirm(self, "Zastąpić bieżący plan nową propozycją?"):
            return
        home = self.store.home
        if not comparison.model_path(home).is_file():
            comparison.settings(self.w)
            if not comparison.model_path(home).is_file():
                return

        def job(cancel, progress):
            with comparison.server(home, cancel, progress) as engine:
                progress("Piszę cztery punkty planu na tym komputerze…")
                return pack.propose(engine, idea)

        def finish(result):
            if self.isVisible() and self.project == self.w.project and self.store is self.w.store:
                self.plan.setPlainText(result)
                self.note.setText("Propozycja lokalnego AI. Sprawdź treść przed utworzeniem plików.")

        comparison.run_job(self.w, self, "Plan projektu", job, finish)

    def generate(self):
        self.check_project()
        if not local(self.folder):
            return notice(self, "Wybierz folder na tym komputerze.")
        title = self.name.text().strip()
        if not title:
            self.name.setFocus()
            return notice(self, "Wpisz nazwę projektu.")
        options = [k for k, b in self.outputs.items() if b.isChecked()]
        rows = self.rows() if self.costs.isChecked() else []
        if self.costs.isChecked() and not rows:
            return notice(self, "Wpisz pozycje i ceny albo wyłącz kosztorys oraz kwoty.")
        try:
            files = pack.render(title, self.plan.toPlainText(), rows, self.basis.currentText(),
                                options, web_prices=self.prices.isChecked() and bool(rows))
            self.paths = pack.save(self.folder, title, files)
        except OSError:
            return notice(self, "Nie udało się zapisać kompletu. Sprawdź wolne miejsce i dostęp do folderu. "
                                "Wcześniejsze pliki pozostały bez zmian.")
        try:
            dest = self.store.new_project(title) if self.separate.isChecked() else self.project
            for path in self.paths.values():
                remember(self.store, dest, path)
            if self.source_sheet is None:
                self.save_form(dest, title, rows, options)
            if dest != self.project:
                self.w.project = dest
                self.w.refresh()
        except (sqlite3.Error, OSError):
            notice(self, "Pliki zapisano. Nie udało się połączyć ich z biblioteką projektu. "
                         "Otwórz folder wyników, aby zachować dostęp.")
        self.accept()

    def save_form(self, dest, title, rows, options):
        hub.put(self.store, dest, "lastProjectPack", json.dumps({
                "title": title, "plan": self.plan.toPlainText(), "basis": self.basis.currentText(),
                "rows": rows, "options": options, "costs": self.costs.isChecked()}))


def open_project(parent, w, text="", sheet=None):
    dialog = ProjectDialog(parent, w, text, sheet)
    if not sheet and not text:
        previous = hub.get(w.store, w.project, "lastProjectPack")
        if previous:
            def resume():
                dialog.check_project()
                data = json.loads(previous)
                dialog.name.setText(data["title"])
                dialog.plan.setPlainText(data["plan"])
                dialog.basis.setCurrentText(data["basis"])
                dialog.table.setRowCount(0)
                for values in data["rows"] or [("", "", "szt.", "", "")]:
                    dialog.add(values)
                for k, b in dialog.outputs.items():
                    b.setChecked(k in data["options"])
                dialog.costs.setChecked(data["costs"])
                dialog.separate.setChecked(False)
                dialog.prices.setChecked(False)
                dialog.note.setText("Wczytano ostatni formularz tego projektu. Zmiany w wyeksportowanych plikach pozostają oddzielne.")
                restore.hide()
            restore = btn("Wczytaj ostatni formularz tego projektu", resume, "Clock")
            dialog.layout().insertWidget(1, restore)
    ok = dialog.exec()
    paths = dialog.paths
    dialog.deleteLater()
    if not ok or not paths:
        return
    folder = next(iter(paths.values())).parent
    result = QDialog(parent)
    result.setWindowTitle("Wallfice   /   Gotowe pliki")
    result.resize(510, 310)
    bind(result, "")
    box = QVBoxLayout(result)
    box.setContentsMargins(22, 18, 22, 18)
    box.addWidget(label("Pliki są gotowe", "title"))
    box.addWidget(label(str(folder), "mini", True))
    selected = []

    def choose(key):
        selected.append(key)
        result.accept()

    for k, path in paths.items():
        caption = "Zobacz stronę w przeglądarce" if k == "html" else "Otwórz  " + path.name
        box.addWidget(btn(caption, lambda key=k: choose(key)))
    box.addLayout(row(btn("Pokaż folder", lambda: choose("folder"), "FolderOpen"), None,
                      btn("Zamknij", result.reject)))
    result.exec()
    result.deleteLater()
    if not selected:
        return
    key = selected[0]
    if key in ("html", "folder"):
        path = folder if key == "folder" else paths[key]
        if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(path))):
            notice(parent, "Otwórz folder projektu w Eksploratorze plików.")
    elif getattr(w, "dom", None):
        w.dom.editor(paths[key])
    else:
        w.office.simple.open_path(paths[key])
