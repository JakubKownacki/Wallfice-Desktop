from datetime import date
import re
from PySide6.QtCore import Qt
from PySide6.QtGui import QTextCursor, QColor, QImage, QPixmap
from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QSplitter,
    QWidget,
    QTableWidget,
    QTableWidgetItem,
    QAbstractItemView,
    QListWidget,
    QPlainTextEdit,
    QTabWidget,
    QInputDialog,
    QFileDialog,
    QMessageBox,
    QApplication,
    QScrollArea,
)
from wallfice.office import actions, work
from .design.motion import Heading, HoverButton
from wallfice.readers.files import pdf_attachment


def label(text, name=None):
    v = Heading() if name == "title" else QLabel()
    v.setText(str(text))
    v.setTextFormat(Qt.PlainText)
    v.setWordWrap(True)
    if name:
        v.setObjectName(name)
    return v


def btn(text, fn):
    b = HoverButton(text)
    b.setCursor(Qt.PointingHandCursor)
    b.clicked.connect(lambda _: fn())
    return b


def display(row, j, kind):
    v = row.values[j]
    if v is None or v == "":
        return "—"
    if kind == "invoice" and j == 1:
        return work.money(v, row.values[2])
    if kind == "offers" and j in (2, 4, 8):
        return work.money(v, "PLN" if j == 8 else row.values[6] or "PLN")
    if isinstance(v, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", v):
        return work.day_text(v)
    return str(v)


class Proof(QWidget):
    def __init__(self, store, parent=None):
        super().__init__(parent)
        self.store = store
        layout = QVBoxLayout(self)
        self.title = label("Wybierz pozycję", "paneTitle")
        layout.addWidget(self.title)
        self.tabs = QTabWidget()
        self.text = QPlainTextEdit()
        self.text.setReadOnly(True)
        self.tabs.addTab(self.text, "Tekst źródła")
        self.image = QLabel()
        self.image.setAlignment(Qt.AlignCenter)
        self.scroll = QScrollArea()
        self.scroll.setWidget(self.image)
        self.tabs.addTab(self.scroll, "Oryginał")
        layout.addWidget(self.tabs)
        self.data = None
        self.loaded = False
        self.tabs.currentChanged.connect(self.render)

    def clear(self):
        self.data = None
        self.loaded = False
        self.title.setText("Wybierz pozycję ze źródłem")
        self.text.clear()
        self.image.clear()
        self.tabs.setCurrentIndex(0)
        self.tabs.setTabEnabled(1, False)

    def show_entry(self, row):
        if not row:
            return
        src = self.store.source(row.sid)
        if not src or not 0 <= row.idx < len(src["parts"]):
            return
        self.title.setText(row.name + " · " + row.label)
        part = src["parts"][row.idx]
        self.text.setPlainText(part["text"])
        self.text.moveCursor(QTextCursor.Start)
        self.text.setExtraSelections([])
        start = part["text"].find(row.quote) if row.quote else -1
        if start >= 0:
            cursor = self.text.textCursor()
            begin = len(part["text"][:start].encode("utf-16-le")) // 2
            cursor.setPosition(begin)
            cursor.setPosition(
                begin + len(row.quote.encode("utf-16-le")) // 2, QTextCursor.KeepAnchor
            )
            self.text.setTextCursor(cursor)
            from PySide6.QtWidgets import QTextEdit

            mark = QTextEdit.ExtraSelection()
            mark.cursor = self.text.textCursor()
            mark.format.setBackground(QColor("#ffe6a3"))
            self.text.setExtraSelections([mark])
            self.text.centerCursor()
        self.data = (src, row.idx)
        self.loaded = False
        visual = src["ext"] in (".pdf", ".png", ".jpg", ".jpeg") or (
            src["ext"] == ".eml"
            and re.search(r"\.pdf · Strona \d+$", part["label"], re.I)
        )
        self.tabs.setTabEnabled(1, bool(visual))
        if not visual:
            self.tabs.setCurrentIndex(0)
        elif self.tabs.currentIndex() == 1:
            self.render(1)

    def render(self, index):
        if index != 1 or not self.data or self.loaded:
            return
        self.loaded = True
        src, idx = self.data
        path = self.store.files / (src["hash"] + src["ext"])
        try:
            if src["ext"] in (".png", ".jpg", ".jpeg"):
                pix = QPixmap(str(path))
            else:
                import pypdfium2 as pdfium

                if src["ext"] == ".eml":
                    attach, n = pdf_attachment(path, src, idx)
                    doc = pdfium.PdfDocument(attach["data"])
                    idx = n - 1
                else:
                    doc = pdfium.PdfDocument(str(path))
                try:
                    page = doc[idx]
                    try:
                        scale = min(1.7, 1600 / max(1, *page.get_size()))
                        bitmap = page.render(scale=scale, rev_byteorder=True)
                        try:
                            rgb = bitmap.to_pil().convert("RGB")
                            pix = QPixmap.fromImage(
                                QImage(
                                    rgb.tobytes(),
                                    rgb.width,
                                    rgb.height,
                                    rgb.width * 3,
                                    QImage.Format_RGB888,
                                ).copy()
                            )
                        finally:
                            bitmap.close()
                    finally:
                        page.close()
                finally:
                    doc.close()
            if pix.isNull():
                raise ValueError("Brak obrazu.")
            self.image.setPixmap(
                pix.scaledToWidth(
                    max(340, self.scroll.viewport().width() - 16),
                    Qt.SmoothTransformation,
                )
            )
            self.image.adjustSize()
        except Exception as exc:
            self.image.setText("Podgląd niedostępny · " + str(exc))
            self.image.adjustSize()


class ResultDialog(QDialog):
    def __init__(self, office, result):
        super().__init__(office.w)
        self.office = office
        self.store = office.w.store
        self.p = office.w.project
        self.result = result
        self.selected = 0
        if result.kind == "invoice" and result.filters is None:
            self.result = actions.invoice_query(
                self.store, self.p, "", result, date.today(), ("", "")
            )
        self.setWindowTitle(result.title)
        self.resize(1050, 660)
        self.outer = QVBoxLayout(self)
        self.body = QWidget()
        self.outer.addWidget(self.body)
        self.build()

    def build(self):
        a = self.result
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.addWidget(label(a.title, "title"))
        layout.addWidget(label(a.reason, "sub"))
        if a.filters is not None:
            chips = QHBoxLayout()
            layout.addLayout(chips)
            chips.addWidget(btn("Rodzaj · Faktury", self.change_type))
            chips.addWidget(btn("Okres · " + (a.filters[0] or "Dowolny"), self.period))
            chips.addWidget(btn("Temat · " + (a.filters[1] or "Wszystkie"), self.topic))
            chips.addStretch()
        split = QSplitter()
        layout.addWidget(split, 1)
        pane = QWidget()
        left = QVBoxLayout(pane)
        split.addWidget(pane)
        self.proof = Proof(self.store)
        split.addWidget(self.proof)
        split.setSizes([630, 390])
        self.editor = None
        self.grid = None
        self.list = None
        self.before = None
        self.after = None
        if a.kind in ("invoice", "search", "answer", "check"):
            grid = QTableWidget(len(a.rows), len(a.columns))
            self.grid = grid
            grid.setHorizontalHeaderLabels(a.columns)
            grid.setEditTriggers(QAbstractItemView.NoEditTriggers)
            grid.setSelectionBehavior(QAbstractItemView.SelectRows)
            grid.setAlternatingRowColors(True)
            for i, r in enumerate(a.rows):
                for j, v in enumerate(r.values):
                    item = QTableWidgetItem(display(r, j, a.kind))
                    item.setToolTip(item.text())
                    if isinstance(v, (int, float)):
                        item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                    grid.setItem(i, j, item)
            grid.resizeColumnsToContents()
            for j in range(grid.columnCount()):
                grid.setColumnWidth(j, min(330, grid.columnWidth(j)))
            grid.horizontalHeader().setStretchLastSection(True)
            left.addWidget(grid)
            grid.currentCellChanged.connect(lambda i, *_: self.select(i))
            if a.rows:
                grid.setCurrentCell(0, 0)
        else:
            self.list = QListWidget()
            left.addWidget(self.list)
            for r in a.rows:
                v = r.values
                title = (
                    work.day_text(v[0]) + "   ·   " + v[1] + "\n" + v[2]
                    if a.kind == "dates"
                    else v[0] + "   ·   " + v[1]
                    if a.kind == "offers"
                    else r.name
                )
                if a.kind == "dates":
                    delta = (date.fromisoformat(v[0]) - date.today()).days
                    group = (
                        "Po terminie"
                        if delta < 0
                        else "Dziś"
                        if delta == 0
                        else "W tym tygodniu"
                        if delta <= 6 - date.today().weekday()
                        else "Później"
                    )
                    title = group + "   ·   " + title
                self.list.addItem(title)
            if a.kind == "offers":
                self.list.setMaximumHeight(min(240, max(52, 39 * len(a.rows))))
                pair = QHBoxLayout()
                left.addLayout(pair)
                self.before = btn("Przed", self.previous)
                self.after = btn(
                    "Po zmianie", lambda: self.proof.show_entry(a.rows[self.selected])
                )
                pair.addWidget(self.before)
                pair.addWidget(self.after)
                self.calc = label("")
                left.addWidget(self.calc)
                left.addStretch()
            if a.draft or a.kind == "waiting":
                self.question = label("", "paneTitle")
                left.addWidget(self.question)
                self.editor = QPlainTextEdit()
                self.editor.setAccessibleName("Szkic odpowiedzi")
                left.addWidget(self.editor, 2)
            self.list.currentRowChanged.connect(self.select)
            if a.rows:
                self.list.setCurrentRow(0)
            elif a.kind == "waiting":
                left.addWidget(
                    label("Brak wysłanych pytań oczekujących co najmniej trzy dni.")
                )
        bar = QHBoxLayout()
        layout.addLayout(bar)
        if a.rows:
            if self.editor:
                bar.addWidget(
                    btn(
                        "Kopiuj szkic",
                        lambda: QApplication.clipboard().setText(
                            self.editor.toPlainText()
                        ),
                    )
                )
            else:
                bar.addWidget(btn("Zapisz XLSX", lambda: self.save("xlsx")))
            bar.addWidget(btn("Zapisz DOCX", lambda: self.save("docx")))
        if a.kind == "offers" and a.rows:
            bar.addWidget(btn("Otwórz sprawę", self.open_case))
        if a.kind == "invoice":
            bar.addWidget(btn("Zapisz raport miesięczny", self.report))
            bar.addWidget(btn("Rób tak zawsze", lambda: self.office.open_automation(
                3,"cost",self.result.filters[1] if self.result.filters else "")))
        bar.addStretch()
        bar.addWidget(btn("Zamknij", self.accept))
        self.outer.replaceWidget(self.body, w)
        self.body.hide()
        self.body.deleteLater()
        self.body = w

    def select(self, i):
        if not 0 <= i < len(self.result.rows):
            return
        self.selected = i
        r = self.result.rows[i]
        self.proof.show_entry(r)
        if self.before:
            self.before.setEnabled(bool(r.original))
            self.before.setText("Przed\n" + display(r, 8, "offers"))
            self.after.setText("Obecnie\n" + display(r, 2, "offers"))
            self.calc.setText(
                "Okres · "
                + str(r.values[3] or "brak danych")
                + "    Rocznie · "
                + display(r, 4, "offers")
            )
        if self.editor:
            self.question.setText(r.quote)
            self.editor.setPlainText(
                self.result.draft
                or f"Dzień dobry,\n\nwracam do sprawy „{r.values[0]}”. Czy mogę prosić o odpowiedź na moje pytanie?\n\n{r.quote}\n\nPozdrawiam"
            )

    def open_case(self):
        row = self.result.rows[self.selected]
        case = self.store.db.execute(
            "SELECT id FROM work_cases WHERE project=? AND code=?",
            (self.p, row.values[0]),
        ).fetchone()
        self.office.open_cases(case[0] if case else None)

    def previous(self):
        self.proof.show_entry(self.result.rows[self.selected].original)

    def change_type(self):
        catalog = actions.actions(self.store, self.p)
        choice, ok = QInputDialog.getItem(
            self,
            "Rodzaj wyniku",
            "Zestawienie",
            [a.title for a in catalog],
            editable=False,
        )
        if ok:
            selected = next(a for a in catalog if a.title == choice)
            self.result = (
                actions.invoice_query(
                    self.store, self.p, "", selected, date.today(), ("", "")
                )
                if selected.kind == "invoice"
                else selected
            )
            self.setWindowTitle(self.result.title)
            self.build()

    def period(self):
        val, ok = QInputDialog.getText(
            self,
            "Okres",
            "Rok, rok-miesiąc lub puste pole",
            text=self.result.filters[0],
        )
        if ok:
            val = val.strip()
            if val and not re.fullmatch(r"(?:19|20)\d\d(?:-(?:0[1-9]|1[0-2]))?", val):
                QMessageBox.warning(self, "Okres", "Podaj miesiąc w formacie RRRR-MM.")
                return
            self.refilter(val, self.result.filters[1])

    def topic(self):
        val, ok = QInputDialog.getText(
            self, "Temat", "Słowa z dokumentu", text=self.result.filters[1]
        )
        if ok:
            self.refilter(self.result.filters[0], val.strip())

    def refilter(self, period, topic):
        base = next(
            (x for x in actions.actions(self.store, self.p) if x.kind == "invoice"),
            actions.Result("invoice", "Rejestr faktur", "", self.result.columns, []),
        )
        self.result = actions.invoice_query(
            self.store, self.p, "", base, date.today(), (period, topic)
        )
        self.build()

    def report(self):
        topic = (self.result.filters or ("", ""))[1]
        name, ok = QInputDialog.getText(
            self, "Raport miesięczny", "Nazwa", text="Faktury " + topic
        )
        if not ok:
            return
        folder = QFileDialog.getExistingDirectory(self, "Folder na gotowe raporty")
        if folder:
            try:
                work.add_report(self.store, self.p, name, topic, folder)
                self.office.schedule()
                QMessageBox.information(
                    self,
                    "Zapisano",
                    "Raport za zamknięty miesiąc powstanie podczas synchronizacji.",
                )
            except Exception as e:
                QMessageBox.warning(self, "Raport", str(e))

    def save(self, ext):
        a = self.result
        name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', " ", a.title)[:75]
        path, _ = QFileDialog.getSaveFileName(
            self, "Zapisz wynik", name + "." + ext, f"*.{ext}"
        )
        if path:
            try:
                if not path.lower().endswith("." + ext):
                    path += "." + ext
                if self.editor:
                    a = actions.Result(
                        a.kind,
                        a.title,
                        a.reason,
                        a.columns,
                        [a.rows[self.selected]],
                        self.editor.toPlainText(),
                    )
                actions.save_result(
                    path, a, self.editor.toPlainText() if self.editor else None
                )
            except Exception as e:
                QMessageBox.warning(self, "Zapis", str(e))
