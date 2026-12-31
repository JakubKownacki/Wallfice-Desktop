import json
import re
from html import escape
from pathlib import Path
from threading import Event

from .workpanes import hosts,finish
from PySide6.QtCore import QDate, QSize, Qt, QThread, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QDateEdit,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenu,
    QMessageBox,
    QProgressDialog,
    QSizePolicy,
    QSplitter,
    QTableView,
    QTabWidget,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from wallfice.domain.offers import FIELDS, money, recognize
from wallfice.readers.ocr import IMAGES, needs_ocr, scan_part, source_label

from wallfice.ai.analysis import NAMES
from wallfice.domain.offers import display, ranking
from . import comparison
from .office import Office
from .icons import icon
from .style import STYLE
from .design.motion import HoverButton
from .table_model import OfferTableModel


def label(text, name=None):
    widget = QLabel(text)
    if name:
        widget.setObjectName(name)
    return widget


def button(text, action=None, art=None, name=None):
    b = HoverButton(text)
    if art:
        b.setIcon(icon(art, "#ffffff" if name == "primary" else "#34465c"))
        b.setIconSize(QSize(20, 20))
    if name:
        b.setObjectName(name)
    if action:
        b.clicked.connect(lambda _=False: action())
    b.setCursor(Qt.PointingHandCursor)
    return b


def pane(name, margins=(14, 14, 14, 12), gap=8):
    w = QFrame()
    w.setObjectName(name)
    layout = QVBoxLayout(w)
    layout.setContentsMargins(*margins)
    layout.setSpacing(gap)
    return w, layout


def bar(name, margins, gap):
    w = QFrame()
    w.setObjectName(name)
    lay = QHBoxLayout(w)
    lay.setContentsMargins(*margins)
    lay.setSpacing(gap)
    return w, lay


class Task(QThread):
    done = Signal(object, str)

    def __init__(self, fun, parent):
        super().__init__(parent)
        self.fun = fun

    def run(self):
        try:
            result, error = self.fun(), ""
        except Exception as exc:
            result, error = None, str(exc)
        self.done.emit(result, error)


class Window(QMainWindow):
    import_status = Signal(str)

    def __init__(self, store, *, dashboard=False, project=None,tabbed=False):
        super().__init__()
        from .viewport import install
        install()
        self.store = store
        self.project = project or store.projects()[0]["id"]
        self.active_source = None
        self.active_doc = None
        self.rows = []
        self.jobs = set()
        self.busy = False
        self.last_note = ""
        self.setWindowTitle("Wallfice · Obszar roboczy")
        from .offline_help import show as manual
        QShortcut(QKeySequence("F1"),self,activated=lambda:manual(self))
        self.setWindowIcon(icon("brand"))
        self.tabbed=tabbed
        self.scale_text()
        QShortcut(
            QKeySequence.StandardKey.ZoomIn, self, activated=lambda: self.scale_text(10)
        )
        QShortcut(
            QKeySequence.StandardKey.ZoomOut,
            self,
            activated=lambda: self.scale_text(-10),
        )
        screen = self.screen().availableGeometry()
        self.resize(min(1360,screen.width()),min(820,max(590,screen.height()-50)))
        self.setMinimumSize(960, 590)
        root = QWidget()
        self.setCentralWidget(root)
        shell = QVBoxLayout(root)
        shell.setContentsMargins(0, 0, 0, 0)
        shell.setSpacing(0)
        brand, b = bar("brandBar", (20, 7, 16, 7), 10)
        mark = label("", "brandLogo")
        mark.setAccessibleName("Wallfice")
        from .design import icons
        self.brand_label = mark
        logo = icons.brand()
        mark.setFixedSize(151, 36)
        mark.setScaledContents(True)
        mark.setPixmap(logo)
        b.addWidget(mark)
        b.addStretch()
        b.addWidget(label("Biuro lokalne", "brandMeta"))
        shell.addWidget(brand)
        toolbar, tools = bar("tools", (14, 8, 14, 8), 8)
        self.add = button("Dodaj pliki", self.choose_files, "add")
        tools.addWidget(self.add)
        self.create = button("Utwórz tabelę", art="table")
        menu = QMenu(self.create)
        menu.addAction("Z odczytanych ofert", self.rebuild)
        menu.addAction("Dodaj wiersz ręcznie…", self.manual_row)
        self.create.setMenu(menu)
        tools.addWidget(self.create)
        self.back = button("Cofnij", self.undo, "undo")
        tools.addWidget(self.back)
        tools.addStretch()
        self.excel = button("Zapisz arkusz XLSX", self.excel_dialog, "table", "primary")
        tools.addWidget(self.excel)
        self.export = button("Zapisz jako DOCX", self.export_dialog, "file")
        tools.addWidget(self.export)
        shell.addWidget(toolbar)
        self.split = QSplitter(Qt.Horizontal)
        self.split.setHandleWidth(1)
        self.split.setChildrenCollapsible(False)
        from .desktop import Tabs
        self.views = Tabs(self) if tabbed else QTabWidget()
        self.office = Office(self)
        self.views.addTab(self.office, "Dzisiaj")
        self.views.addTab(self.split, "Dokumenty i oferty")
        self.views.setCurrentIndex(0 if dashboard else 1)
        self.views.currentChanged.connect(
            lambda index: self.office.refresh() if index == 0 else (self.refresh() if index==1 else None)
        )
        toolbar.setVisible(not dashboard)
        self.views.currentChanged.connect(lambda index: toolbar.setVisible(index == 1))
        shell.addWidget(self.views, 1)
        nav, n = pane("nav", (10, 17, 10, 12), 4)
        nav.setMinimumWidth(166)
        nav.setMaximumWidth(285)
        n.addWidget(label("Obszar roboczy", "paneTitle"))
        n.addSpacing(7)
        self.home_btn = button("  Pulpit", self.home, "home", "navButton")
        self.home_btn.setCheckable(True)
        self.home_btn.setChecked(True)
        self.home_btn.setIcon(icon("home", "#ffffff"))
        n.addWidget(self.home_btn)
        n.addWidget(button("  Projekty", self.projects_dialog, "folder", "navButton"))
        n.addWidget(
            button("  Kalendarz", self.calendar_dialog, "calendar", "navButton")
        )
        n.addWidget(
            button(
                "  Lokalne AI", lambda: comparison.settings(self), "table", "navButton"
            )
        )
        self.report_btn = button(
            "  Wynik porównania", self.comparison_report, "file", "navButton"
        )
        n.addWidget(self.report_btn)
        n.addSpacing(15)
        n.addWidget(label("Pliki projektu", "kicker"))
        self.files = QListWidget()
        self.files.currentItemChanged.connect(self.file_selected)
        self.files.itemDoubleClicked.connect(lambda *_: self.open_original())
        n.addWidget(self.files, 1)
        self.split.addWidget(nav)
        desk, d = pane("desk", (17, 15, 17, 8), 6)
        desk.setMinimumWidth(420)
        self.crumb = label("Pulpit  /  Zakupy", "kicker")
        d.addWidget(self.crumb)
        self.title = label("Porównanie ofert", "title")
        d.addWidget(self.title)
        self.subtitle = label("Licencje dla 3 stanowisk", "sub")
        d.addWidget(self.subtitle)
        d.addSpacing(7)
        self.grid = QTableView()
        self.grid_model = OfferTableModel(store, self.grid)
        self.grid.setModel(self.grid_model)
        self.grid.setAlternatingRowColors(True)
        self.grid.setSelectionMode(QTableView.SingleSelection)
        self.grid.setWordWrap(False)
        self.grid.verticalHeader().setDefaultSectionSize(34)
        self.grid.verticalHeader().setMinimumWidth(32)
        self.grid.horizontalHeader().setDefaultAlignment(Qt.AlignCenter)
        self.grid.setEditTriggers(QTableView.DoubleClicked | QTableView.EditKeyPressed)
        self.grid.selectionModel().currentChanged.connect(
            lambda ix, _: self.cell_selected(ix.row(), ix.column())
        )
        self.grid_model.edited.connect(
            lambda k, j: QTimer.singleShot(0, lambda: self.refresh(k, j))
        )
        self.grid_model.invalid.connect(
            lambda message: QMessageBox.warning(self, "Nieprawidłowa wartość", message)
        )
        d.addWidget(self.grid, 1)
        changed, h = bar("change", (10, 4, 5, 4), 5)
        self.changed = label("", "changeText")
        self.changed.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        h.addWidget(self.changed, 1)
        h.addWidget(button("Historia", self.history_dialog, name="link"))
        d.addWidget(changed)
        row = QHBoxLayout()
        row.setSpacing(5)
        self.prompt = QLineEdit()
        self.prompt.setPlaceholderText(
            "Porównaj te oferty na rok. Pokaż cenę i warunki rezygnacji."
        )
        self.prompt.setClearButtonEnabled(True)
        self.prompt.returnPressed.connect(self.command)
        row.addWidget(self.prompt, 1)
        self.send = button("", self.command, "arrow", "primary")
        self.send.setToolTip("Wykonaj polecenie")
        self.send.setAccessibleName("Wykonaj polecenie")
        row.addWidget(self.send)
        d.addLayout(row)
        tab = QHBoxLayout()
        tag = label("Zestawienie", "kicker")
        tag.setStyleSheet(
            "background:#fff;border-bottom:2px solid #28547b;padding:4px 9px;"
        )
        tab.addWidget(tag)
        tab.addStretch()
        d.addLayout(tab)
        self.split.addWidget(desk)
        proof, pr = pane("proof", (14, 17, 14, 12), 10)
        proof.setMinimumWidth(245)
        self.evidence_title = label("Źródło", "paneTitle")
        pr.addWidget(self.evidence_title)
        self.paper = QTextBrowser()
        self.paper.setOpenExternalLinks(False)
        self.paper.setOpenLinks(False)
        self.paper.anchorClicked.connect(self.input_proof)
        pr.addWidget(self.paper, 1)
        self.open_file = button("Otwórz dokument", self.open_original, "open")
        pr.addWidget(self.open_file)
        self.ocr_button = button("Rozpoznaj skan (OCR)", self.retry_ocr)
        pr.addWidget(self.ocr_button)
        self.split.addWidget(proof)
        self.split.setSizes([225, 745, 390])
        self.split.setStretchFactor(1, 1)
        foot, f = bar("status", (12, 4, 12, 4), 7)
        self.indicator = label("●")
        self.indicator.setStyleSheet("color:#44735f")
        f.addWidget(self.indicator)
        self.status = label("Tryb lokalny · reguły", "statusText")
        f.addWidget(self.status, 1)
        self.count = label("", "statusText")
        f.addWidget(self.count)
        shell.addWidget(foot)
        from .desktop import install,palette
        if tabbed:install(self,shell,b)
        self.shell_keys=[]
        for key, fun in [
            ("Ctrl+O", self.office.simple.open_existing if tabbed else self.choose_files),
            ("Ctrl+Shift+S", self.export_dialog),
            ("Ctrl+Z", self.undo),
            ("Ctrl+K", self.show_guide),
        ]:
            s = QShortcut(QKeySequence(key), self)
            s.activated.connect(fun)
            if key!="Ctrl+K":self.shell_keys.append(s)
        self.views.currentChanged.connect(lambda index:[s.setEnabled(index<2) for s in self.shell_keys])
        self.setAcceptDrops(True)
        self.refresh()
        self.office.schedule(400)

    def show_guide(self):
        if not hasattr(self, "dom"):
            from .desktop import palette
            return palette(self)
        from .tool_commands import catalog_dialog
        start = self.dom.start
        key = next((key for key, button in start.catalog.buttons.items() if button.hasFocus()), None) if getattr(start,"_catalog",None) is not None else None
        catalog_dialog(start, key)

    def home(self):
        self.home_btn.setChecked(True)
        self.grid.setFocus()
        self.refresh()

    def notify(self, msg):
        self.last_note = msg
        self.status.setText(msg)
        self.status.setToolTip(msg)

    def task(self, fun, done, blocking=True):
        if blocking and self.busy:
            return
        if blocking:
            self.busy = True
            self.cancel_work = Event()
            progress = QProgressDialog(
                "Przetwarzanie dokumentów…", "Anuluj", 0, 0, self
            )
            progress.setWindowTitle("Wallfice")
            progress.setWindowModality(Qt.WindowModal)
            progress.canceled.connect(self.cancel_work.set)
            self.import_status.connect(progress.setLabelText, Qt.QueuedConnection)
            progress.show()
        t = Task(fun, self)
        self.jobs.add(t)

        def finish(result, err):
            if blocking:
                self.busy = False
                progress.close()
                progress.deleteLater()
            if err:
                if blocking:
                    self.notify("Operacja wymaga uwagi.")
                    QMessageBox.warning(self, "Wallfice", err)
            else:
                done(result)

        t.done.connect(finish, Qt.QueuedConnection)
        t.finished.connect(lambda: self.jobs.discard(t))
        t.finished.connect(t.deleteLater)
        t.start()

    def refresh(self, key=None, col=1):
        previous=getattr(self,"visible_project",self.project)
        if previous!=self.project and hasattr(self,'dom'):
            from .text_drafts import flush
            if not flush(self.dom):
                self.project=previous
                return
        if previous!=self.project and hasattr(self,'dom'):
            studio=self.dom.start.windows.get('code')
            if studio and studio.workspace_id!=self.project:
                if not studio.close():
                    self.project=previous
                    return
                self.dom.start.windows.pop('code',None)
        if previous!=self.project and self.tabbed and hasattr(self,"side"):
            panes=hosts(self)
            if getattr(self,"ai_worker",None) or not all(t.finish_all() for t in panes):
                self.project=previous
                self.notify("Zakończ pracę asystenta i zapisz dokumenty przed zmianą projektu.")
                return
            for tabs in panes:
                for i in reversed(range(tabs.fixed,tabs.count())):tabs.close_at(i)
            self.side.content.clear()
            self.side.origin=None
            self.side.query.clear()
            self.side.out.clear()
            self.office.simple.command.clear()
            self.office.prompt.clear()
            self.views.setCurrentIndex(0)
        self.visible_project=self.project
        if previous!=self.project and hasattr(self,'dom'):
            from .text_drafts import restore
            self.dom.text_project=self.project
            for index in self.dom.text_state:restore(self.dom,index)
            self.dom.search.clear();self.dom.start.assign([])
        p = next(x for x in self.store.projects() if x["id"] == self.project)
        self.crumb.setText("Pulpit  /  " + p["name"])
        from wallfice.domain.scenario import view_rows

        self.rows = view_rows(
            self.store.rows(self.project), self.store.comparison_options(self.project)
        )
        sources = self.store.sources(self.project)
        self.title.setText("Porównanie ofert")
        self.subtitle.setText(
            "Licencje dla 3 stanowisk"
            if self.rows and all(r["seats"] == 3 for r in self.rows)
            else p["name"]
        )
        self.files.blockSignals(True)
        self.files.clear()
        for src in sources:
            kind = "mail" if src["ext"] == ".eml" else "file"
            color = {".pdf": "#b64442", ".docx": "#356295"}.get(src["ext"], "#39536d")
            item = QListWidgetItem(icon(kind, color), src["name"].replace("_", " "))
            item.setToolTip(src["name"])
            item.setData(Qt.UserRole, src["id"])
            self.files.addItem(item)
        self.files.blockSignals(False)
        options = self.store.comparison_options(self.project)
        self.fields = options.get("columns") or (
            FIELDS if self.store.unit(self.project) else FIELDS[:-1]
        )
        self.report_btn.setVisible(
            bool(options.get("reports") or options.get("requirements"))
        )
        if options.get("columns"):
            self.subtitle.setText(ranking(self.rows))
            self.subtitle.setWordWrap(True)
        g = self.grid
        self.grid_model.load(self.project, self.rows, self.fields)
        g.horizontalHeader().setSectionResizeMode(
            QHeaderView.Interactive if len(self.fields) > 5 else QHeaderView.Stretch
        )
        if len(self.fields) > 5:
            for j, field in enumerate(self.fields):
                g.setColumnWidth(
                    j,
                    260
                    if field == "cancel"
                    else 156
                    if field in ("annual", "unit", "supplier")
                    else 132,
                )
        g.verticalHeader().setMinimumSectionSize(32)
        g.verticalHeader().setSectionResizeMode(
            QHeaderView.Stretch if len(self.rows) < 9 else QHeaderView.Fixed
        )
        sel = next((i + 1 for i, r in enumerate(self.rows) if r["key"] == key), 1)
        col = min(col, len(self.fields) - 1)
        g.setCurrentIndex(self.grid_model.index(sel, col))
        self.cell_selected(sel, col)
        self.count.setText(f"Źródła: {len(sources)}  ·  Oferty w porównaniu: {len(self.rows)}")
        self.export.setEnabled(bool(self.rows))
        self.excel.setEnabled(bool(self.rows or self.store.reminders(self.project)))
        hist = self.store.history(self.project)
        latest = next((h for h in hist if not h["undone"]), None)
        self.back.setEnabled(latest is not None)
        self.changed.setText(
            self.history_text(latest) if latest else "Dodaj dokumenty do tego projektu."
        )
        self.changed.setToolTip(self.changed.text())
        if self.views.currentIndex() == 0:
            self.office.refresh()
        with self.store.db:
            self.store.db.execute(
                "INSERT OR REPLACE INTO office_prefs VALUES('project',?)",
                (str(self.project),),
            )

    def history_text(self, h):
        a, b = json.loads(h["before"]), json.loads(h["after"])
        if a and a["price"] != b["price"]:
            return f"{b['supplier']}: {money(a['price'])} → {money(b['price'])}"
        return f"{h['label']} · {b['supplier']}"

    def cell_selected(self, i, j, *unused):
        if i <= 0 or i > len(self.rows) or j < 0:
            self.render_source(None)
            return
        row = self.rows[i - 1]
        self.evidence_title.setText(f"Źródło komórki {chr(65 + j)}{i + 1}")
        if not row.get("ai") and "proofs" not in row:
            from wallfice.storage.comparison import legacy_proofs

            row["proofs"] = legacy_proofs(self.store, self.project, row)
        self.show_fact(row, self.fields[j])

    def input_proof(self, url):
        field = url.toString().removeprefix("wallfice:")
        i = self.grid.currentIndex().row()
        if field in NAMES and 0 < i <= len(self.rows):
            self.show_fact(self.rows[i - 1], field)

    def comparison_report(self):
        opts = self.store.comparison_options(self.project)
        lines = [ranking(self.rows)]
        for f in opts.get("requirements", []):
            src = self.store.source(f["sid"])
            lines.append(
                f"Wymagania · {comparison.TITLES[f['field']]}: {f['value']} · {src['name']} · {src['parts'][f['idx']]['label']}\n{f['quote']}"
            )
        for r in opts.get("reports", []):
            lines.append(
                f"{r['name']} · części {r['done']}/{r['total']} · potwierdzone pola: {r['valid']}\n"
                + "\n".join(dict.fromkeys(r["notes"]))
            )
        dlg = QDialog(self)
        dlg.setWindowTitle("Wynik porównania")
        lay = QVBoxLayout(dlg)
        box = QTextBrowser()
        box.setPlainText("\n\n".join(lines))
        lay.addWidget(box)
        lay.addWidget(button("Zamknij", dlg.accept))
        dlg.resize(720, 460)
        dlg.exec()

    def show_fact(self, row, field):
        self.evidence_title.setText(NAMES[field])
        if field in ("annual", "unit"):
            self.render_source(None)
            self.evidence_title.setText(NAMES[field])
            per = row.get("scope") == "stanowisko"
            formula = "Cena × liczba okresów w roku"
            if field == "annual" and per:
                formula += " × liczba stanowisk"
                if row.get("scenario_seats"):
                    formula += f" ({row['scenario_origin']}: {row['scenario_seats']})"
            if field == "unit" and not per:
                formula += " / liczba stanowisk"
            links = []
            for k in ("price", "period", "scope", "seats", "currency", "tax"):
                links.append(
                    f'<a href="wallfice:{k}">{escape(NAMES[k])}</a> · {escape(display(row, k))}'
                )
            self.paper.setHtml(
                "<h3>"
                + escape(display(row, field))
                + "</h3><p>"
                + formula
                + "</p><p>"
                + ("<br>".join(links))
                + "</p>"
            )
            return
        proof = row.get("proofs", {}).get(field)
        if field in row["locked"] or not proof:
            self.render_source(None)
            self.evidence_title.setText(NAMES[field])
            self.paper.setPlainText(
                "Korekta ręczna · " + display(row, field)
                if field in row["locked"]
                else "Brak osobnego potwierdzenia tego pola."
            )
            return
        sid = proof["sid"]
        self.files.blockSignals(True)
        for i in range(self.files.count()):
            if self.files.item(i).data(Qt.UserRole) == sid:
                self.files.setCurrentRow(i)
                break
        self.files.blockSignals(False)
        self.render_source(
            sid, dict(row, idx=proof["idx"], quote=proof["quote"]), field
        )

    def file_selected(self, item, *unused):
        if item:
            self.evidence_title.setText("Podgląd źródła")
            self.render_source(item.data(Qt.UserRole))

    def render_source(self, sid, row=None, field=None):
        src = self.store.source(sid) if sid else None
        self.active_source = sid
        self.active_doc = src
        self.pdf_start = row["idx"] + 1 if row else 1
        self.attachment_index = None
        if (
            src
            and row
            and src["ext"] == ".eml"
            and re.search(
                r"\.pdf · Strona \d+$", src["parts"][row["idx"]]["label"], re.I
            )
        ):
            self.attachment_index = row["idx"]
        self.open_file.setEnabled(bool(src))
        self.ocr_button.setVisible(
            bool(
                src
                and any(
                    scan_part(src["ext"], part) and needs_ocr(part)
                    for part in src["parts"]
                )
            )
        )
        if not src:
            self.evidence_title.setText("Źródło")
            self.paper.setHtml(
                '<p style="color:#647582">Wybierz komórkę lub plik projektu.</p>'
            )
            return
        h = escape
        meta = src["meta"]
        is_mail = src["ext"] == ".eml"
        title = meta.get("subject") or src["name"].replace("_", " ")
        caption = src["name"].replace("_", " ")
        chunks = [
            f'<p style="color:#536b7d;font-size:12px">{h(caption)}</p><hr><h3 style="color:#192f45">{h(title)}</h3>'
        ]
        if meta.get("from"):
            chunks.append(f"<p>Od: {h(meta['from'])}</p>")
        locked = bool(
            row
            and (
                field in row["locked"]
                or (
                    field in ("annual", "unit")
                    and {"price", "period"}.intersection(row["locked"])
                )
            )
        )
        if locked:
            chunks.append(
                '<p style="background:#fff0c8"><b>Korekta ręczna.</b> Poniżej tekst oryginalnego dokumentu.</p>'
            )
        if row and field in ("annual", "unit"):
            note = (
                "Cena miesięczna × 12"
                if row["period"] == "miesiąc"
                else "Cena za rok"
                if row["period"] == "rok"
                else "Brak okresu rozliczenia"
            )
            if field == "unit":
                note += f" / liczba stanowisk: {row['seats'] or 'brak danych'}"
            chunks.append("<p><b>Obliczenie:</b> " + h(note) + "</p>")
        thumbnail_parts = (
            src["parts"][:1] if src["ext"] == ".pdf" and not row else src["parts"]
        )
        for idx, part in enumerate(thumbnail_parts):
            if row and idx != row["idx"]:
                continue
            pos = part["text"].find(row["quote"]) if row and row.get("quote") else 0
            start = max(0, pos - 800)
            t = h(part["text"][start : start + 6000])
            if row and row["quote"] and not locked:
                from wallfice.domain.offers import MONEY

                q = h(row["quote"])
                m = re.search(MONEY, row["quote"], re.I)
                segment = h(m.group(0)) if m else q
                painted = q.replace(
                    segment,
                    '<span style="background-color:#ffe4a1"><b>'
                    + segment
                    + "</b></span>",
                    1,
                )
                t = t.replace(q, painted, 1)
            chunks.append(
                '<p style="color:#62727e;font-size:11px">'
                + h(source_label(part))
                + "</p><p>"
                + t.replace("\n", "<br>")
                + "</p>"
            )
        if not any(p["text"] for p in src["parts"]):
            chunks.append("<p>Brak warstwy tekstowej. Otwórz oryginał.</p>")
        self.paper.setHtml("".join(chunks))
        self.open_file.setText(
            "Czytaj załącznik PDF"
            if self.attachment_index is not None
            else "Czytaj i analizuj PDF"
            if src["ext"] == ".pdf"
            else "Otwórz wiadomość"
            if is_mail
            else "Otwórz dokument"
        )

    def open_original(self):
        if self.active_doc:
            path = self.store.files / (self.active_doc["hash"] + self.active_doc["ext"])
            if self.active_doc["ext"] == ".pdf" or self.attachment_index is not None:
                from .pdf_reader import PdfReaderDialog

                try:
                    from contextlib import ExitStack
                    from tempfile import TemporaryDirectory

                    with ExitStack() as stack:
                        doc, page = self.active_doc, self.pdf_start
                        if self.attachment_index is not None:
                            from wallfice.readers.files import pdf_attachment

                            doc, page = pdf_attachment(path, doc, self.attachment_index)
                            path = (
                                Path(stack.enter_context(TemporaryDirectory()))
                                / "zalacznik.pdf"
                            )
                            path.write_bytes(doc["data"])
                        reader = PdfReaderDialog(path, doc, page, self)
                        reader.exec()
                        reader.deleteLater()
                except Exception as exc:
                    QMessageBox.warning(self, "Podgląd PDF", str(exc))
                return
            if not path.exists() or not QDesktopServices.openUrl(
                QUrl.fromLocalFile(str(path.resolve()))
            ):
                QMessageBox.warning(
                    self, "Dokument", "System nie otworzył tego typu pliku."
                )

    def retry_ocr(self):
        src = self.active_doc
        if src:
            self.import_paths(
                [self.store.files / (src["hash"] + src["ext"])],
                retry=True,
                name=src["name"],
            )

    def choose_files(self):
        paths, _ = QFileDialog.getOpenFileNames(
            self,
            "Dodaj pliki do projektu",
            "",
            "Dokumenty (*.pdf *.docx *.pptx *.eml *.txt *.xlsx *.csv *.png *.jpg *.jpeg)",
        )
        if paths:
            self.import_paths(paths)

    def import_paths(self, paths, *, retry=False, name=None):
        pid = self.project
        home = self.store.home
        from wallfice.storage.workspace import Workspace

        def load():
            selected_pdf = None
            store = Workspace(home)
            stats = {"offer": 0, "duplicate": 0, "source": 0}
            errors = []
            try:
                before = len(store.reminders(pid))
                for path in paths:
                    if self.cancel_work.is_set():
                        break
                    try:
                        filename = name or Path(path).name
                        status, sid = store.import_path(
                            pid,
                            path,
                            retry=retry,
                            name=filename,
                            cancel=self.cancel_work.is_set,
                            progress=lambda n, total: self.import_status.emit(
                                f"OCR · {filename} · strona {n} z {total}"
                            ),
                        )
                        stats[status] += 1
                        if len(paths) == 1 and (
                            retry or Path(path).suffix.lower() in {".pdf"} | IMAGES
                        ):
                            selected_pdf = sid
                    except InterruptedError:
                        break
                    except Exception as e:
                        errors.append(f"{Path(path).name}: {e}")
                stats["calendar"] = len(store.reminders(pid)) - before
            finally:
                store.db.close()
            return stats, errors, selected_pdf

        def done(result):
            stats, errs, selected_pdf = result
            self.refresh()
            if selected_pdf and self.project == pid:
                for index in range(self.files.count()):
                    if self.files.item(index).data(Qt.UserRole) == selected_pdf:
                        self.files.setCurrentRow(index)
                        self.file_selected(self.files.item(index))
                        break
            self.notify(
                f"Import · oferty: {stats['offer']} · inne źródła: {stats['source']} · duplikaty: {stats['duplicate']} · terminy: {stats['calendar']}"
            )
            if self.cancel_work.is_set():
                self.notify(
                    "Anulowano import. Wcześniej ukończone pliki są w projekcie."
                )
            if errs:
                QMessageBox.warning(self, "Część plików wymaga uwagi", "\n".join(errs))

        self.notify("Odczytywanie dokumentów…")
        self.task(load, done)

    def dragEnterEvent(self, e):
        if not self.busy and e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        if getattr(self,"dom",None) and self.dom.isVisible():return self.dom.dropEvent(e)
        if not self.busy:
            if getattr(self,"dom",None) and self.tabbed and self.views.currentIndex()>=self.views.fixed:
                from .dom_widgets import guarded
                paths=[Path(u.toLocalFile()) for u in e.mimeData().urls() if u.isLocalFile()]
                if paths and all(p.is_file() for p in paths):
                    guarded(self,lambda:self.dom.external(paths,"--actions"))()
                    e.acceptProposedAction()
                    return
            self.import_paths(
                [u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()]
            )

    def rebuild(self):
        with self.store.db:
            for info in self.store.sources(self.project):
                src = self.store.source(info["id"])
                fact = recognize(src)
                if fact:
                    self.store.apply(self.project, src["id"], fact)
        self.refresh()
        self.notify("Przeliczono tabelę z rozpoznanych ofert.")

    def command(self):
        prompt = self.prompt.text().strip() or self.prompt.placeholderText()
        if re.search(r"\bporównaj\b", prompt, re.I):
            comparison.compare(self, prompt)
            return
        if ("osob" in prompt.lower() or "stanowisk" in prompt.lower()) and (
            "kolumn" in prompt.lower() or "podziel" in prompt.lower()
        ):
            self.store.enable_unit(self.project)
            self.refresh(col=4)
            self.prompt.clear()
            self.notify("Dodano kolumnę: koszt roczny na jedno stanowisko.")
            return
        self.notify(
            "Wpisz „Porównaj te oferty” lub „Dodaj kolumnę z kosztem na osobę”."
        )

    def undo(self):
        if self.store.undo(self.project):
            self.refresh()
            self.notify("Cofnięto ostatnią zmianę tabeli.")

    def export_sources(self):
        ids = {r["sid"] for r in self.rows}
        ids.update(f["sid"] for r in self.rows for f in r.get("proofs", {}).values())
        return {sid: self.store.source(sid) for sid in ids}

    def excel_dialog(self):
        reminders = self.store.reminders(self.project)
        if not self.rows and not reminders:
            return
        dest, _ = QFileDialog.getSaveFileName(
            self,
            "Zapisz zestawienie",
            "Porównanie ofert.xlsx",
            "Skoroszyt (*.xlsx)",
        )
        if not dest:
            return
        if not dest.lower().endswith(".xlsx"):
            dest += ".xlsx"
        try:
            docs = self.export_sources()
            from wallfice.exporters.excel import export_project
            export_project(
                dest,
                self.crumb.text(),
                self.rows,
                docs,
                self.store.unit(self.project),
                reminders,
                self.store.comparison_options(self.project).get("columns"),
            )
            self.notify("Zapisano plik XLSX · " + dest)
        except Exception as exc:
            QMessageBox.warning(self, "Zapis arkusza", str(exc))

    def export_dialog(self):
        if not self.rows:
            return
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Zapisz tabelę jako DOCX",
            "Porównanie ofert.docx",
            "Dokument DOCX (*.docx)",
        )
        if not path:
            return
        if not path.lower().endswith(".docx"):
            path += ".docx"
        try:
            docs = self.export_sources()
            from wallfice.exporters.word import export_word
            export_word(
                path,
                self.title.text()
                + " — "
                + self.crumb.text().removeprefix("Pulpit  /  "),
                self.rows,
                docs,
                self.store.unit(self.project),
                self.store.comparison_options(self.project).get("columns"),
            )
            self.notify("Zapisano: " + path)
        except OSError as e:
            QMessageBox.warning(self, "Zapis dokumentu", str(e))

    def history_dialog(self):
        dlg = QDialog(self)
        dlg.setWindowTitle("Historia zmian")
        lay = QVBoxLayout(dlg)
        lst = QListWidget()
        lay.addWidget(lst)
        for h in self.store.history(self.project):
            lst.addItem(
                f"{h['stamp'].replace('T', ' ')}   {self.history_text(h)}"
                + ("   · cofnięto" if h["undone"] else "")
            )
        if not lst.count():
            lst.addItem("Brak zmian w tym projekcie.")
        lay.addWidget(button("Zamknij", dlg.accept))
        dlg.resize(550, 360)
        dlg.exec()

    def scale_text(self, change=0):
        record = self.store.db.execute(
            "SELECT value FROM office_prefs WHERE name='text_scale'"
        ).fetchone()
        scale = max(80, min(160, (int(record[0]) if record else 100) + change))
        if change:
            with self.store.db:
                self.store.db.execute(
                    "INSERT OR REPLACE INTO office_prefs VALUES('text_scale',?)",
                    (str(scale),),
                )
        from .desktop import SHELL,DARK
        from wallfice.office.hub import get
        extra=SHELL+(DARK if get(self.store,0,"dark")=="1" else "") if self.tabbed else ""
        from .design import theme
        palette=theme.colors(get(self.store,0,'theme10','Jasny'))
        if hasattr(self, "brand_label"):
            from .design.icons import brand
            self.brand_label.setPixmap(brand(palette != theme.LIGHT))
        self.setStyleSheet(
            re.sub(
                r"font-size:(\d+)px",
                lambda m: f"font-size:{round(int(m[1]) * scale / 100)}px",
                STYLE+extra+theme.common(palette),
            )
        )

    def projects_dialog(self):
        dlg = QDialog(self)
        from .design import theme, icons
        dlg.setWindowTitle("Wallfice  ·  Projekty")
        dlg.setObjectName("projectPicker")
        lay = QVBoxLayout(dlg)
        lay.setContentsMargins(22,18,22,18)
        lay.setSpacing(12)
        top = QHBoxLayout()
        logo = QLabel()
        logo.setPixmap(icons.brand(theme.current() != theme.LIGHT))
        top.addWidget(logo)
        top.addStretch()
        top.addWidget(label("Projekty", "paneTitle"))
        lay.addLayout(top)
        from PySide6.QtWidgets import QLineEdit
        search = QLineEdit()
        search.setPlaceholderText("Filtruj projekty po nazwie…")
        search.setAccessibleName("Filtr projektów")
        search.setClearButtonEnabled(True)
        lay.addWidget(search)
        lst = QListWidget()
        lst.setAccessibleName("Projekty na tym komputerze")
        lst.setIconSize(QSize(21,21))
        lay.addWidget(lst)
        for p in self.store.projects():
            from .word_icons import glyph
            item = QListWidgetItem(glyph("FolderOpen",theme.current().accent), p["name"])
            item.setSizeHint(QSize(0,44))
            item.setData(Qt.UserRole, p["id"])
            lst.addItem(item)
            if p["id"] == self.project:
                lst.setCurrentItem(item)

        state = label("", "brandMeta")
        lay.addWidget(state)

        def filter_projects(text):
            from wallfice.office.intent import clean
            keys = clean(text).split()
            visible = []
            for i in range(lst.count()):
                item = lst.item(i)
                show = all(k in clean(item.text()) for k in keys)
                item.setHidden(not show)
                if show:
                    visible.append(item)
            if lst.currentItem() not in visible:
                lst.setCurrentItem(visible[0] if visible else None)
            state.setText(f"Widoczne projekty  ·  {len(visible)} z {lst.count()}" if visible
                          else "Brak wyników. Zmień filtr lub utwórz projekt.")
            open_project.setEnabled(bool(visible))

        def switch():
            if lst.currentItem() and not lst.currentItem().isHidden():
                self.project = lst.currentItem().data(Qt.UserRole)
                dlg.accept()
                self.refresh()
                self.notify("Otwarto projekt.")

        def create():
            name, ok = QInputDialog.getText(dlg, "Nowy projekt", "Nazwa projektu:")
            if ok and name.strip():
                self.project = self.store.new_project(name.strip())
                if comparison.model_path(self.store.home).is_file():
                    self.store.review_import(self.project, True)
                dlg.accept()
                self.refresh()
                self.notify("Projekt gotowy. Dodaj pliki.")

        lst.itemDoubleClicked.connect(lambda *_: switch())
        row = QHBoxLayout()
        row.addWidget(button("Nowy projekt", create))
        open_project = button("Otwórz", switch, name="primary")
        row.addWidget(open_project)
        lay.addLayout(row)
        open_project.setDefault(True)
        search.textChanged.connect(filter_projects)
        filter_projects("")
        dlg.resize(510, 445)
        dlg.exec()
        dlg.deleteLater()

    def calendar_dialog(self):
        dlg = QDialog(self)
        dlg.setWindowTitle("Kalendarz projektu · lokalny")
        lay = QVBoxLayout(dlg)
        lst = QListWidget()
        lay.addWidget(lst)
        source_note = QLabel("Wybierz termin, aby zobaczyć jego źródło.")
        source_note.setWordWrap(True)
        source_note.setTextFormat(Qt.PlainText)
        lay.addWidget(source_note)

        def select(item, previous):
            source_note.setText(
                item.data(Qt.UserRole + 1)
                if item
                else "Wybierz termin, aby zobaczyć jego źródło."
            )

        lst.currentItemChanged.connect(select)

        def refresh():
            lst.clear()
            for r in self.store.reminders(self.project):
                from wallfice.office.events import history
                changes=history(self.store,self.project,r["id"])
                status="Propozycja · " if r["source"] and not changes else ""
                v = QListWidgetItem(status+f"{r['day']}    {r['title']}")
                v.setData(Qt.UserRole, r["id"])
                evidence = (
                    f"{r['part']} · „{r['quote']}”"
                    if r["quote"]
                    else "Termin dodany ręcznie."
                )
                for change in changes:
                    evidence+="\n"+(change["old"] or "Zapisano")+" → "+change["new"]+" · "+change["quote"][:160]
                v.setData(Qt.UserRole + 1, evidence)
                v.setToolTip(evidence)
                lst.addItem(v)
            if lst.count():
                lst.setCurrentRow(0)

        edit = QLineEdit()
        edit.setPlaceholderText("Nazwa terminu lub odnowienia")
        day = QDateEdit(QDate.currentDate())
        day.setCalendarPopup(True)
        day.setDisplayFormat("dd.MM.yyyy")
        ff = QFormLayout()
        ff.addRow("Dzień", day)
        ff.addRow("Sprawa", edit)
        lay.addLayout(ff)

        def add():
            if edit.text().strip():
                self.store.remind(
                    self.project, edit.text().strip(), day.date().toString(Qt.ISODate)
                )
                edit.clear()
                refresh()

        def rm():
            if lst.currentItem():
                self.store.remove_reminder(
                    self.project, lst.currentItem().data(Qt.UserRole)
                )
                refresh()

        row = QHBoxLayout()
        from .daily import export_date
        row.addWidget(button("Eksportuj ICS…",lambda:export_date(dlg,self.store,self.project,
            lst.currentItem().data(Qt.UserRole)) if lst.currentItem() else None))
        def revise(source=False):
            if not lst.currentItem():return
            from .events import propose
            try:
                propose(self,"" if source else day.date().toString(Qt.ISODate),lst.currentItem().data(Qt.UserRole))
                refresh()
            except ValueError as exc:QMessageBox.warning(dlg,"Termin",str(exc))
        def confirm_event():
            if not lst.currentItem():return
            key=lst.currentItem().data(Qt.UserRole)
            from wallfice.office.events import history
            if history(self.store,self.project,key):return
            row=self.store.db.execute("SELECT day,title FROM reminders WHERE project=? AND id=?",(self.project,key)).fetchone()
            if row:
                with self.store.db:
                    self.store.db.execute("INSERT INTO event_history(project,reminder,old,new,quote) VALUES(?,?,?,?,?)",
                        (self.project,key,None,row["day"],"Potwierdzono w kalendarzu"))
                refresh()
        row.addWidget(button("Potwierdź",confirm_event))
        row.addWidget(button("Przenieś na dzień",lambda:revise()))
        row.addWidget(button("Korekta z pliku",lambda:revise(True)))
        row.addWidget(button("Usuń zaznaczony", rm))
        row.addWidget(button("Dodaj termin", add, name="primary"))
        lay.addLayout(row)
        refresh()
        dlg.resize(700, 400)
        dlg.exec()
        self.excel.setEnabled(bool(self.rows or self.store.reminders(self.project)))

    def manual_row(self):
        dlg = QDialog(self)
        dlg.setWindowTitle("Dodaj ofertę ręcznie")
        form = QFormLayout(dlg)
        key = QLineEdit()
        party = QLineEdit()
        price = QLineEdit()
        period = QLineEdit()
        period.setPlaceholderText("rok, miesiąc lub puste")
        for l, w in (
            ("Numer oferty", key),
            ("Dostawca", party),
            ("Cena netto w PLN", price),
            ("Okres", period),
        ):
            form.addRow(l, w)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        form.addRow(buttons)
        buttons.rejected.connect(dlg.reject)

        def commit():
            from wallfice.domain.offers import amount
            from wallfice.readers.files import read_bytes

            k = key.text().strip().upper()
            s = party.text().strip()
            per = period.text().strip().lower()
            try:
                if not k or not s or per not in ("rok", "miesiąc", ""):
                    raise ValueError("Uzupełnij numer, dostawcę i poprawny okres.")
                if self.store.row(self.project, k):
                    raise ValueError("Numer już istnieje. Edytuj odpowiedni wiersz.")
                v = amount(price.text())
                quote = f"{s} · {v} PLN netto · {per or 'brak okresu'}"
                doc = read_bytes("Wpis ręczny.txt", (k + "\n" + quote).encode())
                self.store.ingest(self.project, doc)
                sid = self.store.db.execute(
                    "SELECT id FROM sources WHERE project=? AND hash=?",
                    (self.project, doc["hash"]),
                ).fetchone()[0]
                f = dict(
                    key=k,
                    supplier=s,
                    price=v,
                    period=per or None,
                    seats=None,
                    idx=0,
                    quote=quote,
                    correction=False,
                    date="",
                )
                with self.store.db:
                    self.store.apply(self.project, sid, f, True)
                dlg.accept()
                self.refresh(k)
            except ValueError as e:
                QMessageBox.warning(dlg, "Wartość", str(e))

        buttons.accepted.connect(commit)
        dlg.exec()

    def closeEvent(self, event):
        from .text_drafts import flush
        if getattr(self,"file_task",None):self.file_task.cancel()
        start=getattr(getattr(self,'dom',None),'start',None)
        if start:
            for win in list(start.windows.values()):
                if getattr(win,'job',None) and hasattr(win.job,'stop'):
                    self.notify('Zakończ albo zatrzymaj pracę z plikami przed wyjściem.');event.ignore();return
            retouch=start.windows.get('retouch')
            if retouch and retouch.isVisible() and not retouch.close():event.ignore();return
        from .background import minimize
        if minimize(self):
            event.ignore()
            return
        if getattr(self, "ai_worker", None):
            self.ai_worker.cancel.set()
            self.notify("Anulowanie operacji AI. Po zakończeniu możesz zamknąć okno.")
            event.ignore()
        elif any(t.isRunning() for t in self.jobs):
            self.notify("Poczekaj na zakończenie bieżącej operacji.")
            event.ignore()
        elif getattr(self,"dom",None) and not flush(self.dom):
            event.ignore()
        elif self.tabbed and not (finish(self.views) and all(finish(win.tabs) for win in self.satellites)):
            event.ignore()
        elif not self.office.stop():
            self.notify("Zamykanie po zakończeniu bieżącego odczytu…")
            event.ignore()
        else:
            if self.tabbed:
                from .resume import save
                try:save(self,True)
                except Exception as exc:self.notify("Nie zapisano pozycji kart · "+str(exc))
                self.closing_all=True
                for win in list(self.satellites):win.close()
                self.closing_all=False
            if start:
                lesson=getattr(start.dashboard,"lesson",None)
                if lesson and not lesson.done:lesson.stop()
                for k in ('fala','portrait','casepack','devices','subs','memories','trace','outbox'):
                    if k in start.windows:start.windows[k].close()
            super().closeEvent(event)
