"""Local PDF reader. Page images are rendered on demand; table discovery runs separately."""

from math import sqrt
from pathlib import Path

from PySide6.QtCore import Qt, QThread, QTimer, Signal
from PySide6.QtGui import QImage, QKeySequence, QPixmap, QShortcut
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from wallfice.readers.ocr import source_label
from wallfice.domain.pdf_analysis import findings
from wallfice.exporters.excel import export_pdf, table_layout
from wallfice.readers.pdf_tables import read_tables


class TableScan(QThread):
    progress = Signal(int)

    def __init__(self, path, parts, parent):
        super().__init__(parent)
        self.path = path
        self.text_pages = {i for i, part in enumerate(parts, 1) if part["text"].strip()}
        self.result = None
        self.failure = ""

    def run(self):
        try:
            self.result = read_tables(
                self.path,
                self.text_pages,
                self.progress.emit,
                self.isInterruptionRequested,
            )
        except Exception as exc:
            self.failure = str(exc) or type(exc).__name__


def action(caption, func):
    b = QPushButton(caption)
    b.clicked.connect(func)
    b.setAutoDefault(False)
    return b


def grid():
    g = QTableWidget()
    g.setEditTriggers(QAbstractItemView.NoEditTriggers)
    g.setSelectionBehavior(QAbstractItemView.SelectRows)
    g.setAlternatingRowColors(True)
    g.verticalHeader().hide()
    g.horizontalHeader().setStretchLastSection(True)
    return g


def fill_grid(g, headers, rows):
    g.setUpdatesEnabled(False)
    try:
        g.clear()
        g.setColumnCount(len(headers))
        g.setHorizontalHeaderLabels(headers)
        g.setRowCount(len(rows))
        for i, row in enumerate(rows):
            for j, text in enumerate(row):
                value = QTableWidgetItem(str(text))
                value.setToolTip(str(text))
                g.setItem(i, j, value)
        g.resizeColumnsToContents()
        for col in range(g.columnCount()):
            g.setColumnWidth(col, min(g.columnWidth(col), 350))
    finally:
        g.setUpdatesEnabled(True)


class PdfReaderDialog(QDialog):
    def __init__(self, path, src, start_page=1, parent=None):
        super().__init__(parent)
        import pypdfium2 as pdfium

        self.path = path
        self.src = src
        self.parts = src["parts"]
        self.doc = pdfium.PdfDocument(str(path))
        self.total = len(self.doc)
        if not self.total:
            self.doc.close()
            raise ValueError("Dokument PDF nie zawiera stron.")
        self.facts = findings(self.parts)
        self.tables = None
        self.table_errors = {}
        self.worker = None
        self.pending_export = None
        self.closing = None
        self.hits = []
        self.page = max(1, min(self.total, start_page))
        self.setWindowTitle("Wallfice · " + src["name"])
        self.resize(1110, 730)
        self.setMinimumSize(720, 440)
        root = QVBoxLayout(self)
        heading = QHBoxLayout()
        title = QLabel(src["name"])
        title.setTextFormat(Qt.PlainText)
        title.setObjectName("title")
        heading.addWidget(title, 1)
        self.export_button = action("Zapisz analizę jako XLSX", self.choose_export)
        self.export_button.setObjectName("primary")
        heading.addWidget(self.export_button)
        root.addLayout(heading)
        nav = QHBoxLayout()
        self.prev = action("‹", lambda: self.page_box.setValue(self.page - 1))
        self.next = action("›", lambda: self.page_box.setValue(self.page + 1))
        self.prev.setAccessibleName("Poprzednia strona")
        self.next.setAccessibleName("Następna strona")
        self.page_box = QSpinBox()
        self.page_box.setRange(1, self.total)
        self.page_box.setValue(self.page)
        self.page_box.setKeyboardTracking(False)
        self.page_box.valueChanged.connect(self.go_page)
        nav.addWidget(self.prev)
        nav.addWidget(QLabel("Strona"))
        nav.addWidget(self.page_box)
        nav.addWidget(QLabel(f"z {self.total}"))
        nav.addWidget(self.next)
        self.zoom = QComboBox()
        self.zoom.addItems(["Dopasuj szerokość", "75%", "100%", "150%", "200%"])
        nav.addWidget(self.zoom)
        nav.addStretch()
        self.search = QLineEdit()
        self.search.setPlaceholderText("Szukaj w całym PDF…")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self.search_changed)
        self.search.returnPressed.connect(self.next_hit)
        nav.addWidget(self.search)
        self.find_next = action("Następna strona z wynikiem", self.next_hit)
        self.find_next.setEnabled(False)
        nav.addWidget(self.find_next)
        root.addLayout(nav)
        split = QSplitter(Qt.Horizontal)
        root.addWidget(split, 1)
        self.scroll = QScrollArea()
        self.scroll.setAlignment(Qt.AlignHCenter | Qt.AlignTop)
        self.scroll.setStyleSheet(
            "QScrollArea {background:#d9dddf;border:1px solid #bec8cb;}"
        )
        self.picture = QLabel()
        self.scroll.setWidget(self.picture)
        split.addWidget(self.scroll)
        self.tabs = QTabWidget()
        self.text_view = QPlainTextEdit()
        self.text_view.setReadOnly(True)
        self.tabs.addTab(self.text_view, "Tekst strony")
        self.fact_grid = grid()
        self.fact_grid.cellDoubleClicked.connect(self.show_finding)
        self.tabs.addTab(self.fact_grid, "Kwoty i daty")
        table_pane = QWidget()
        layout = QVBoxLayout(table_pane)
        self.table_choice = QComboBox()
        self.table_choice.currentIndexChanged.connect(self.show_table)
        layout.addWidget(self.table_choice)
        self.table_grid = grid()
        layout.addWidget(self.table_grid)
        self.table_hint = QLabel()
        self.table_hint.setWordWrap(True)
        layout.addWidget(self.table_hint)
        self.tabs.addTab(table_pane, "Tabele")
        self.tabs.currentChanged.connect(self.tab_changed)
        split.addWidget(self.tabs)
        split.setSizes([650, 440])
        split.setChildrenCollapsible(False)
        self.state = QLabel()
        self.state.setTextFormat(Qt.PlainText)
        root.addWidget(self.state)
        self.draw_timer = QTimer(self)
        self.draw_timer.setSingleShot(True)
        self.draw_timer.timeout.connect(self.render_page)
        self.zoom.currentIndexChanged.connect(lambda *_: self.draw_timer.start(0))
        split.splitterMoved.connect(lambda *_: self.draw_timer.start(50))
        self.search_shortcut = QShortcut(QKeySequence.Find, self)
        self.search_shortcut.activated.connect(self.search.setFocus)
        self.go_page(self.page)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "draw_timer"):
            self.draw_timer.start(60)

    def render_page(self):
        if self.doc is None:
            return
        page = self.doc[self.page - 1]
        bitmap = None
        try:
            width, height = page.get_size()
            if min(width, height) <= 0:
                raise ValueError("Nieprawidłowy rozmiar strony.")
            target = max(120, self.scroll.viewport().width() - 18)
            scale = (
                target / width
                if self.zoom.currentIndex() == 0
                else (0.75, 1, 1.5, 2)[self.zoom.currentIndex() - 1] * 96 / 72
            )
            scale = min(
                scale, sqrt(4800000 / (width * height)), 5500 / max(width, height)
            )
            bitmap = page.render(scale=scale, rev_byteorder=True)
            image = QImage(
                bitmap.buffer,
                bitmap.width,
                bitmap.height,
                bitmap.stride,
                QImage.Format_RGB888,
            ).copy()
            self.picture.setPixmap(QPixmap.fromImage(image))
            self.picture.resize(image.size())
        except Exception as exc:
            self.picture.setText(f"Nie udało się wyświetlić strony. {exc}")
            self.picture.adjustSize()
        finally:
            if bitmap is not None:
                bitmap.close()
            page.close()

    def go_page(self, page):
        self.page = page
        self.prev.setEnabled(page > 1)
        self.next.setEnabled(page < self.total)
        text = self.parts[page - 1]["text"] if page <= len(self.parts) else ""
        self.text_view.setPlainText(
            text
            or "Brak tekstu do odczytu. Możesz obejrzeć oryginalną stronę po lewej."
        )
        self.select_match()
        current = [f for f in self.facts if f.page == page]
        fill_grid(
            self.fact_grid,
            ["Rodzaj", "Wartość", "Treść źródłowa"],
            [(f.kind, f.literal, f.quote) for f in current],
        )
        self.tabs.setTabText(1, f"Kwoty i daty ({len(current)})")
        self.update_tables()
        self.update_status()
        self.scroll.verticalScrollBar().setValue(0)
        self.draw_timer.start(0)

    def show_finding(self, row, col):
        value = self.fact_grid.item(row, 1)
        if value:
            self.tabs.setCurrentIndex(0)
            cursor = self.text_view.textCursor()
            cursor.setPosition(0)
            self.text_view.setTextCursor(cursor)
            self.text_view.find(value.text())
            self.text_view.setFocus()

    def select_match(self):
        query = self.search.text().strip()
        if query and self.page in self.hits:
            self.text_view.find(query)

    def search_changed(self, query):
        query = query.strip().casefold()
        self.hits = [
            i
            for i, p in enumerate(self.parts, 1)
            if query and query in p["text"].casefold()
        ]
        self.find_next.setEnabled(len(self.hits) > 1)
        if self.hits:
            self.tabs.setCurrentIndex(0)
            target = self.page if self.page in self.hits else self.hits[0]
            if target != self.page:
                self.page_box.setValue(target)
            else:
                self.go_page(target)
        else:
            self.go_page(self.page)

    def next_hit(self):
        if self.hits:
            at = self.hits.index(self.page) + 1 if self.page in self.hits else 0
            self.page_box.setValue(self.hits[at % len(self.hits)])

    def update_status(self):
        if self.search.text().strip():
            msg = f"Wyniki na stronach: {len(self.hits)} z {self.total}."
        else:
            msg = (
                f"Strony: {self.total}   ·   Znalezione kwoty i daty: {len(self.facts)}"
            )
        if self.tables is not None:
            msg += f"   ·   Rozpoznane tabele: {len(self.tables)}"
            if self.table_errors:
                msg += f"   ·   Strony wymagające sprawdzenia: {len(self.table_errors)}"
        if self.page <= len(self.parts) and self.parts[self.page - 1].get("ocr"):
            msg += "   ·   " + source_label(self.parts[self.page - 1])
        self.state.setText(msg)

    def tab_changed(self, index):
        if index == 2 and self.tables is None:
            self.scan()

    def scan(self):
        if self.worker is not None or self.tables is not None:
            return
        self.worker = TableScan(self.path, self.parts, self)
        self.table_hint.setText("Odczytywanie tabel…")
        self.worker.progress.connect(
            lambda page: self.table_hint.setText(
                f"Odczyt tabel · strona {page} z {self.total}"
            )
        )
        self.worker.finished.connect(self.scanned)
        self.worker.start()

    def scanned(self):
        thread = self.worker
        self.worker = None
        thread.deleteLater()
        if self.closing is not None:
            self.done(self.closing)
            return
        if thread.failure:
            self.pending_export = None
            self.export_button.setEnabled(True)
            self.table_hint.setText(
                "Odczyt tabel przerwany. Przejdź do innej karty i wróć, aby ponowić."
            )
            QMessageBox.warning(self, "Odczyt tabel", thread.failure)
            return
        self.tables, self.table_errors = thread.result
        self.update_tables()
        self.update_status()
        if self.pending_export:
            self.save_export()

    def update_tables(self):
        options = [
            (i, t) for i, t in enumerate(self.tables or []) if t.page == self.page
        ]
        self.table_choice.blockSignals(True)
        self.table_choice.clear()
        for i, t in options:
            self.table_choice.addItem(f"Tabela {t.ordinal} · strona {t.page}", i)
        self.table_choice.blockSignals(False)
        self.table_choice.setEnabled(bool(options))
        self.show_table(self.table_choice.currentIndex())
        if self.tables is not None:
            hint = (
                "Sprawdź podział wierszy i kolumn z oryginałem."
                if options
                else "Na tej stronie nie wykryto tabeli z liniami wyznaczającymi komórki."
            )
            if not options and self.parts[self.page - 1].get("ocr") == "ok":
                hint = "Tekst OCR znajdziesz na karcie Tekst strony. Układ tabeli widać w oryginale."
            if self.page in self.table_errors:
                hint = "Wystąpił błąd odczytu tabeli na tej stronie."
            self.table_hint.setText(hint)

    def show_table(self, index):
        if index < 0 or self.tables is None:
            fill_grid(self.table_grid, [], [])
            return
        t = self.tables[self.table_choice.itemData(index)]
        headers, body = table_layout(t.rows)
        fill_grid(self.table_grid, headers, body[:250])
        self.table_choice.setToolTip(
            f"Wiersze danych: {len(body)}. Podgląd obejmuje do 250 wierszy. Eksport obejmuje całą tabelę."
        )

    def choose_export(self):
        dest, _ = QFileDialog.getSaveFileName(
            self,
            "Zapisz analizę PDF",
            Path(self.src["name"]).stem + " — analiza.xlsx",
            "Skoroszyt (*.xlsx)",
        )
        if not dest:
            return
        self.pending_export = dest if dest.lower().endswith(".xlsx") else dest + ".xlsx"
        self.export_button.setEnabled(False)
        if self.tables is None:
            self.tabs.setCurrentIndex(2)
            self.scan()
        else:
            self.save_export()

    def save_export(self):
        dest = self.pending_export
        self.pending_export = None
        self.export_button.setEnabled(True)
        try:
            export_pdf(dest, self.src, self.facts, self.tables, self.table_errors)
            self.state.setText("Zapisano plik XLSX · " + dest)
        except Exception as exc:
            QMessageBox.warning(self, "Zapis arkusza", str(exc))

    def done(self, result):
        if self.worker is not None:
            self.closing = result
            self.worker.requestInterruption()
            self.setEnabled(False)
            self.state.setText("Kończenie odczytu bieżącej strony…")
            return
        self.draw_timer.stop()
        if self.doc is not None:
            self.doc.close()
            self.doc = None
        super().done(result)
