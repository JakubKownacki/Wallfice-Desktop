"""One reviewed project, several local, independent files."""
import json
from pathlib import Path
import re
import sqlite3

from PySide6.QtCore import QStandardPaths, QUrl, Qt
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QFileDialog, QFrame,
    QGridLayout, QHeaderView, QLineEdit, QPlainTextEdit, QScrollArea, QSizePolicy, QTableWidget,
    QTableWidgetItem, QVBoxLayout, QWidget)
from ...office import guard, hub, project_pack as pack
from ...office.intent import clean
from ..dom_widgets import btn, label, row, notice, confirm
from .theme import bind
from .library import local, remember


def requested(text):
    q = clean(text)
    q = re.sub(r"\bz (?:mojego |ostatniego )?kosztorysu\b", "", q)
    types = {k for k, pattern in (("pptx", r"prezentacj\w*|slajdy|pptx"),
                                  ("docx", r"dokument\w*|docx|word(?:zie)?"), ("pdf", "pdf"),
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
        if sheet and sheet.draft.project != self.project:
            raise ValueError("Otwórz kosztorys w jego projekcie.")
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
        head = label("Utwórz projekt" if not sheet else "Z kosztorysu do gotowych plików", "heading")
        head.setObjectName("projectHeading")
        body.addWidget(head)
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setFrameShape(QFrame.NoFrame)
        body.addWidget(area, 1)
        pane = QWidget()
        pane.setObjectName("projectForm")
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
        self.idea = "" if topic(text) else text
        self.ai = btn("Zaproponuj plan z AI", self.suggest, "Grid2X2")
        self.ai.setToolTip("Model pracuje na nazwie i ewentualnym poleceniu z pulpitu. Nie otrzymuje tabeli cen.")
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
        self.full = QCheckBox("Pakiet firmowy z logo, harmonogramem, prognozą i kopią ZIP")
        self.full.setToolTip("Tworzy też katalog PDF i materiały DOCX. Do prognozy wpisujesz własne kwoty.")
        form.addWidget(self.full)
        def select_all(on):
            for b in self.outputs.values():
                if on:
                    b.setChecked(True)
                b.setEnabled(not on)
            if on:
                self.costs.setChecked(True)
        self.full.toggled.connect(select_all)
        self.costs = QCheckBox("Uwzględnij ceny")
        self.import_sheet = btn("Wczytaj z arkusza…", self.choose_sheet)
        self.import_sheet.setToolTip("Użyj zapisanego kosztorysu z tego projektu.")
        self.import_sheet.setVisible(not sheet and bool(self.drafts()))
        self.costs.setChecked(self.outputs["xlsx"].isChecked())
        self.prices = QCheckBox("Pokaż ceny na stronie")
        self.basis = QComboBox()
        self.basis.addItems(["netto", "brutto"])
        self.basis.setAccessibleName("Rodzaj cen w złotych")
        form.addLayout(row(self.costs, self.basis, self.import_sheet, None, self.prices))
        self.budget = QWidget()
        self.budget.setMaximumHeight(204)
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
            from ...office.desk_commands import positions
            rows=positions(text)
            if rows:
                self.basis.setCurrentText('netto' if 'netto' in text.lower() else 'brutto')
                self.costs.setChecked(True)
                for values in rows:self.add(values)
            else:self.add()
        self.costs.toggled.connect(self.sync)
        for output in self.outputs.values():
            output.toggled.connect(self.sync)
        self.sync()

        desktop = Path(QStandardPaths.writableLocation(QStandardPaths.DesktopLocation) or Path.home())
        self.folder = desktop if desktop.is_dir() else Path.home()
        self.location = QLineEdit(str(self.folder))
        self.location.setAccessibleName("Folder zapisu")
        self.location.setReadOnly(True)
        self.location.setToolTip(str(self.folder))
        body.addLayout(row("3   Zapisz w", (self.location, 1), btn("Zmień folder", self.choose, "FolderOpen")))
        self.separate = QCheckBox("Załóż także nowy projekt w Wallfice")
        self.separate.setChecked(not sheet)
        self.separate.setVisible(not sheet)
        body.addWidget(self.separate)
        form.addWidget(label("Powstanie nowy folder. Pliki można edytować niezależnie. "
                             "Strona nie zostanie opublikowana.", "mini", True))
        self.go = btn("Utwórz pliki", self.generate, "Save", "go")
        self.go.setObjectName("createProjectFiles")
        self.go.setDefault(True)
        self.sync()
        body.addLayout(row(btn("Anuluj", self.reject), None, self.go))
        self.paths = {}
        self.name.setFocus()
        self.plan.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        self.table.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)

        self.full.setChecked(bool(re.search(r"\b(?:biznesplan|logo|kompletny projekt|pakiet firmowy)\b",clean(text))))

    def drafts(self):
        return list(self.store.db.execute(
            "SELECT id, title FROM sheet_drafts WHERE project=? ORDER BY id DESC",
            (self.project,)))

    def choose_sheet(self):
        from PySide6.QtWidgets import QInputDialog
        self.check_project()
        drafts = self.drafts()
        if not drafts:
            return notice(self, "Brak zapisanych arkuszy w tym projekcie. Możesz wpisać ceny ręcznie.")
        options = {f"{title}  ·  nr {key}":key for key, title in drafts}
        choice, ok = QInputDialog.getItem(self, "Wybierz zapisany arkusz",
            "Kosztorys Wallfice z bieżącego projektu", list(options), 0, False)
        if ok and (not self.rows() or confirm(self, "Zastąpić wiersze formularza pozycjami z arkusza?")):
            self.use_sheet(options[choice])

    def use_sheet(self, ident):
        from ...sheets.workspace import Draft
        self.check_project()
        draft = Draft.open(self.store, self.project, ident)
        previous = self.source_sheet
        self.source_sheet = draft.id
        try:
            self.check_project()
            rows, basis = pack.from_book(draft.book)
        except Exception:
            self.source_sheet = previous
            raise
        self.table.setRowCount(0)
        self.basis.setCurrentText(basis)
        for values in rows:
            self.add(values)
        if not self.name.text().strip():
            self.name.setText(draft.title)
        self.separate.setChecked(False)
        self.separate.setEnabled(False)
        self.costs.setChecked(True)
        self.prices.setChecked(False)
        self.note.setText("Wczytano zapisany kosztorys. Sprawdź kwoty. Pliki pozostaną w bieżącym projekcie.")

    def sync(self, *_):
        sheet = self.outputs["xlsx"].isChecked()
        if sheet:
            self.costs.setChecked(True)
        self.costs.setEnabled(not sheet)
        self.budget.setVisible(self.costs.isChecked())
        self.basis.setVisible(self.costs.isChecked())
        show_prices = self.costs.isChecked() and self.outputs["html"].isChecked()
        if not show_prices:
            self.prices.setChecked(False)
        self.prices.setVisible(show_prices)
        if hasattr(self, "go"):
            self.go.setEnabled(any(box.isChecked() for box in self.outputs.values()))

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
            self.location.setToolTip(folder)

    def check_project(self):
        if self.project != self.w.project or self.store is not self.w.store:
            raise ValueError("Bieżący projekt się zmienił. Otwórz formularz ponownie.")

        if self.source_sheet is not None:
            if not self.store.db.execute(
                    "SELECT 1 FROM sheet_drafts WHERE project=? AND id=?",
                    (self.project, self.source_sheet)).fetchone():
                raise ValueError("Nie ma tego kosztorysu w bieżącym projekcie.")
            rows = self.store.db.execute(
                "SELECT sid FROM artifact_evidence WHERE project=? AND kind='xlsx' AND draft=?",
                (self.project, self.source_sheet))
            if any(not guard.allows(self.store, self.project, r[0], "document") for r in rows):
                raise ValueError("Wycofano zgodę na użycie źródła kosztorysu w dokumentach. Sprawdź Prywatność.")

    def suggest(self):
        from .. import comparison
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
            if self.full.isChecked():
                from ...office.business_kit import extend
                files = extend(files,title,self.plan.toPlainText(),rows,self.basis.currentText())
            self.paths = pack.save(self.folder, title, files, business=self.full.isChecked())
        except OSError:
            return notice(self, "Nie udało się zapisać kompletu. Sprawdź wolne miejsce i dostęp do folderu. "
                                "Wcześniejsze pliki pozostały bez zmian.")
        try:
            dest = self.store.new_project(title) if self.separate.isChecked() else self.project
            for kind,path in self.paths.items():
                if kind in pack.FORMATS or kind in ("marketing","forecast","dates","png"):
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
                if dialog.source_sheet is not None:
                    return notice(dialog, "Zamknij formularz i wczytaj poprzedni przed importem arkusza.")
                data = json.loads(previous)
                dialog.name.setText(data["title"])
                dialog.plan.setPlainText(data["plan"])
                dialog.basis.setCurrentText(data["basis"])
                dialog.table.setRowCount(0)
                for values in data["rows"] or [("", "", "szt.", "", "")]:
                    dialog.add(values)
                dialog.full.setChecked(False)
                for k, b in dialog.outputs.items():
                    b.setChecked(k in data["options"])
                dialog.costs.setChecked(data["costs"])
                dialog.separate.setChecked(False)
                dialog.prices.setChecked(False)
                dialog.note.setText("Wczytano ostatni formularz tego projektu. Zmiany w wyeksportowanych plikach pozostają oddzielne.")
                restore.hide()
            restore = btn("Wczytaj ostatni formularz tego projektu", resume, "Clock")
            dialog.layout().insertWidget(1, restore)
    if not sheet and re.search(r"\bz (?:mojego |ostatniego )?kosztorysu\b", clean(text)):
        from PySide6.QtCore import QTimer
        from ..dom_widgets import guarded
        QTimer.singleShot(0, guarded(dialog, dialog.choose_sheet))
    ok = dialog.exec()
    paths = dialog.paths
    export_name = dialog.name.text()
    dialog.deleteLater()
    if not ok or not paths:
        return
    folder = next(iter(paths.values())).parent
    result = QDialog(parent)
    result.setWindowTitle("Wallfice   /   Zapis projektu")
    result.resize(510, 310)
    bind(result, "")
    box = QVBoxLayout(result)
    box.setContentsMargins(22, 18, 22, 18)
    box.addWidget(label("Zapisano i odczytano pliki", "title"))
    box.addWidget(label(str(folder), "mini", True))
    selected = []

    def choose(key):
        selected.append(key)
        result.accept()

    if "audit" in paths:
        box.addWidget(label("Projekt.zip zawiera prywatne finanse. Sprawdź treść, uzupełnij prognozy i daty. Dla innych osób utwórz oddzielny ZIP.","mini",True))
        box.addLayout(row(btn("Sprawdź zmiany",lambda:show_changes(result,folder)),btn("ZIP dla klienta lub na hosting…",lambda:recipient(result,export_name),role="go")))
    for k, path in paths.items():
        if k not in pack.FORMATS:
            continue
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

def show_changes(parent,folder=None):
    from ...office.business_kit import changed
    if folder is None:
        folder = QFileDialog.getExistingDirectory(parent,"Wybierz folder pakietu firmowego")
        if not folder:
            return
    try:
        diff = changed(folder)
    except (OSError,ValueError,TypeError,KeyError):
        return notice(parent,"Nie można odczytać spisu plików. Wskaż folder zawierający Kontrola.json.")
    from PySide6.QtWidgets import QMessageBox
    box=QMessageBox(parent)
    box.setWindowTitle("Wallfice   /   Kontrola projektu")
    box.setTextFormat(Qt.PlainText)
    box.setText("Zmiany lub brak plików od eksportu\n"+"\n".join(diff)+"\nUtwórz nową kopię przed przeniesieniem. ZIP zawiera stan z chwili eksportu." if diff else "Pliki są zgodne z ostatnim eksportem.")
    if not diff:
        box.exec()
        return
    box.setStandardButtons(QMessageBox.Close)
    refresh=box.addButton("Przelicz z arkusza…", QMessageBox.ActionRole)
    box.exec()
    if box.clickedButton() is not refresh:return
    from ...office.business_kit import linked_inputs,refresh_copy
    if not confirm(parent,"Odczytać Kosztorys.xlsx i Biznesplan.docx z tego folderu? Program sprawdzi formuły i pobierze akapity planu."):return
    try:
        approved=linked_inputs(folder)
        title,body,rows,basis,total,_=approved
        if not confirm(parent,f"{title}  ·  {len(rows)} pozycji  ·  {total} {basis}\\n\\n{body[:450]}\\n\\nZapisać nowy pakiet obok poprzedniego? Trafią do niego akapity planu i przeliczone ceny. Strona będzie bez cen. Ręczne zmiany układu, daty, prognozy i pozostałe poprawki zostaną w starym folderze."):return
        dest=refresh_copy(folder,approved)
    except ValueError as exc:
        return notice(parent,str(exc))
    except Exception:
        return notice(parent,"Nie można odtworzyć projektu. Sprawdź pliki źródłowe i dostęp do folderu.")
    QMessageBox.information(parent,"Zapisano kopię","Sprawdź treść i terminy w nowym folderze.\\n"+str(dest["zip"].parent))



def recipient(parent,title):
    from ...office.business_kit import recipient_pack
    from ..dom_widgets import save
    d=QDialog(parent)
    bind(d,"")
    d.setWindowTitle("Wallfice   /   Materiały do przekazania")
    d.resize(555,410)
    box=QVBoxLayout(d)
    box.setContentsMargins(21,18,21,18)
    box.setSpacing(12)
    mode=QComboBox()
    mode.addItems(["Dla klienta","Na hosting"])
    box.addWidget(label("Co trafi do paczki?", "title"))
    box.addWidget(mode)
    contents=label("", "mini", True)
    def refresh():
        contents.setText("index.html   ·   Logo.svg" if mode.currentIndex() else "Oferta.docx   ·   Oferta.pdf   ·   Prezentacja.pptx   ·   Logo.png")
    mode.currentIndexChanged.connect(refresh)
    refresh()
    box.addWidget(contents)
    name=QLineEdit(title)
    name.setAccessibleName("Publiczna nazwa")
    name.setMaxLength(90)
    text=QPlainTextEdit()
    text.setAccessibleName("Opis dla odbiorcy")
    text.setPlaceholderText("Wpisz publiczny opis oferty i dane kontaktowe. Każdy punkt zacznij w nowym wierszu.")
    box.addWidget(name)
    box.addWidget(text)
    box.addWidget(label("Do ZIP trafią tylko powyższe dane i znak z nazwy. Sprawdź, czy treść można udostępnić. Niczego nie wyślemy.", "mini", True))
    def write():
        web=bool(mode.currentIndex())
        data=recipient_pack(name.text(),text.toPlainText(),web)
        path=save(d,"Strona" if web else "Dla klienta",".zip",data)
        if path:
            if path.read_bytes()!=data:raise ValueError("Nie udało się potwierdzić zapisu ZIP.")
            d.accept()
            from PySide6.QtWidgets import QMessageBox
            QMessageBox.information(parent,"Zapisano ZIP","Sprawdź treść przed przekazaniem.\n"+str(path))
    go=btn("Zapisz ZIP…",write,"Save","go")
    def ready():
        go.setEnabled(bool(name.text().strip() and text.toPlainText().strip()))
    text.textChanged.connect(ready)
    name.textChanged.connect(ready)
    ready()
    box.addLayout(row(btn("Anuluj",d.reject),None,go))
    d.exec()
    d.deleteLater()
