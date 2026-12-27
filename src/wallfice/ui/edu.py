"""Wallfice Edu. One local window per project, with explicit import and review."""

from datetime import date, timedelta
from pathlib import Path
import math
import re
from PySide6.QtCore import Qt, QDate, QTimer
from PySide6.QtGui import QShortcut
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QScrollArea,
    QPlainTextEdit,
    QDateEdit,
    QSpinBox,
    QFileDialog,
    QProgressBar,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QLabel,
)
from .edu_style import CSS, Book, Chart, panel, line, text, button, field, combo, mind_map
from .edu_session import Sessions
from .dom_widgets import confirm, save, guarded
from .design.theme import fit
from ..office import education as ed
from ..office.edu_store import Library, Deck
from ..domain.language import fold


def open_edu(start, material="", source="", uid=None, prompt=""):
    key = "edu-" + str(start.h.w.project)
    window = start.open_window(key, lambda: Edu(start))
    if uid:
        window.select(uid)
    elif material or prompt:
        window.new(material, source, prompt=prompt)
    return window


def date_field(value):
    w = QDateEdit(QDate(value.year, value.month, value.day))
    w.setDisplayFormat("dd.MM.yyyy")
    w.setCalendarPopup(True)
    w.setMinimumDate(QDate.currentDate())
    return w


def count_field(value, high=5000):
    w = QSpinBox()
    w.setRange(1, high)
    w.setValue(value)
    return w


class Edu(QWidget, Sessions):
    def __init__(self, start):
        super().__init__(start.h.w, Qt.Window)
        self.start = start
        self.host = start.h.w
        self.lib = Library(start.h.db, self.host.project)
        self.deck = None
        self.clock = None
        self.in_review = False
        self.editor_open = False
        self.busy = False
        self.setWindowTitle("Wallfice Edu  ·  Nauka")
        self.setObjectName("edu")
        self.setStyleSheet(CSS)
        self.setAttribute(Qt.WA_StyledBackground)
        self.setAcceptDrops(True)
        self.setMinimumSize(640, 420)
        fit(self, 1100, 810)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        top, b = panel("bar", 12)
        layout.addWidget(top)
        bar = line(text("Wallfice Edu", "brand", False), None)
        self.nav = {}
        for name, fn in [("Biblioteka", self.home), ("Trening", self.overview), ("Postępy", self.stats)]:
            bt = button(name, fn, "nav")
            self.nav[name] = bt
            bar.addWidget(bt)
        bar.addWidget(button("+ Nowy", self.new, "primary"))
        b.addLayout(bar)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.viewport().setObjectName("viewport")
        layout.addWidget(self.scroll, 1)
        self.footer, self.actions = panel("bar", 12)
        self.footer.hide()
        layout.addWidget(self.footer)
        self.timer = QTimer(self)
        self.timer.setInterval(500)
        self.timer.timeout.connect(self.tick_exam)
        self.draft_timer = QTimer(self)
        self.draft_timer.setSingleShot(True)
        self.draft_timer.setInterval(800)
        self.draft_timer.timeout.connect(self.save_draft)
        QShortcut("Ctrl+N", self, activated=guarded(self, self.new))
        QShortcut("Ctrl+S", self, activated=guarded(self, self.save_shortcut))
        QShortcut(
            "F11",
            self,
            activated=lambda: self.showNormal() if self.isFullScreen() else self.showFullScreen(),
        )
        QShortcut("Esc", self, activated=lambda: self.showNormal() if self.isFullScreen() else None)
        self.home()

    def save_shortcut(self):
        if getattr(self, "save_current", None):
            self.save_current()
        elif self.editor_open:
            self.save_draft()
            self.draft_status.setText("Szkic zapisany na tym komputerze.")
        elif self.deck:
            self.export("Notatki")

    def page(self, tab):
        self.save_current = None
        if self.editor_open:
            self.save_draft()
        self.editor_open = False
        self.draft_timer.stop()
        self.timer.stop()
        self.footer.hide()
        self.clock = None
        for key, w in self.nav.items():
            w.setObjectName("active" if key == tab else "nav")
            w.style().unpolish(w)
            w.style().polish(w)
        if hasattr(self, "book"):
            del self.book
        old = self.scroll.takeWidget()
        if old:
            old.hide()
            old.deleteLater()
        canvas = QWidget()
        canvas.setObjectName("canvas")
        canvas.setMinimumWidth(1)
        self.body = QVBoxLayout(canvas)
        self.body.setSpacing(15)
        self.body.setContentsMargins(22, 19, 22, 22)
        self.canvas = canvas
        self.wrap_buttons = []
        self.scroll.setWidget(canvas)
        self.scroll.verticalScrollBar().setValue(0)
        QTimer.singleShot(0, self.reflow)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "wrap_buttons"):
            self.reflow()

    def reflow(self):
        if not self.isVisible():
            return
        for w in self.wrap_buttons:
            label = w.findChild(QLabel)
            if label:
                height = label.heightForWidth(max(100, self.scroll.viewport().width() - 150))
                w.setMinimumHeight(max(51, height + 32))
        if hasattr(self, "book"):
            self.book.setVisible(self.width() >= 800)

    def closeEvent(self, event):
        if self.busy:
            event.ignore()
            return
        if self.editor_open:
            self.save_draft()
        self.draft_timer.stop()
        self.timer.stop()
        super().closeEvent(event)

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls() and not self.busy:
            event.acceptProposedAction()

    def dropEvent(self, event):
        paths = [Path(u.toLocalFile()) for u in event.mimeData().urls() if u.isLocalFile()]
        if paths:
            event.acceptProposedAction()
            guarded(self, lambda: self.import_files(paths))()

    def job(self, title, job, done):
        from .comparison import run_job

        old = self.canvas

        def completed(data):
            if self.canvas == old and self.lib.project == str(self.host.project):
                guarded(self, lambda: done(data))()

        run_job(self.host, self, title, job, completed)
        worker = getattr(self.host, "ai_worker", None)
        if worker:
            self.busy = True
            worker.finished.connect(self.free)

    def free(self):
        self.busy = False

    def ai(self, title, task, done):
        from . import comparison

        home = self.host.store.home
        if not comparison.model_path(home).is_file():
            comparison.settings(self.host)
            if not comparison.model_path(home).is_file():
                return

        def job(cancel, p):
            with comparison.server(home, cancel, p) as engine:
                return task(engine, cancel, p)

        self.job(title, job, done)

    def demo(self):
        self.new(ed.DEMO, "Przykład Wallfice Edu", "Woda i jej przemiany", "Przyroda", "Stany skupienia")

    def home(self):
        rows = self.lib.list()
        self.deck = self.lib.load(rows[0][0]) if rows else None
        self.in_review = False
        self.page("Biblioteka")
        d = self.deck
        self.body.addLayout(
            line((text("Twoja nauka", "title"), 1), button("Z pliku lub zdjęcia", self.import_files))
        )
        hero, box = panel("hero", 22)
        self.body.addWidget(hero)
        content = QVBoxLayout()
        content.setSpacing(10)
        content.addWidget(text("DO POWTÓRKI" if d else "PIERWSZA LEKCJA", "heroOver"))
        content.addWidget(text(d.title if d else "Czego chcesz się nauczyć?", "heroTitle"))
        if d:
            n = len(self.lib.queue(d, "Na dziś"))
            session = self.lib.session(d.uid)
            if session:
                n = len(session["ids"]) - session["step"]
            content.addWidget(
                text(
                    f"{d.subject}   /   {d.chapter or 'Ogólne'}    ·    Zadania na dziś · {n}"
                    if n
                    else "Na dziś wszystko gotowe. Możesz przećwiczyć cały zestaw.",
                    "heroSub",
                )
            )
            action = "Kontynuuj" if session else "Zacznij powtórkę" if n else "Ćwicz ponownie"
            content.addLayout(
                line(
                    button(action, self.resume if n else lambda: self.begin("Fiszki", "Całość"), "light"),
                    button("Wybierz tryb", self.overview),
                    None,
                )
            )
        else:
            content.addWidget(
                text(
                    "Wklej notatki, dodaj zdjęcie lub przeciągnij PDF. Przygotujesz pytania i rozłożysz naukę na kolejne dni.",
                    "heroSub",
                )
            )
            content.addLayout(
                line(
                    button("Dodaj materiał", self.new, "light"), button("Otwórz przykład", self.demo), None
                )
            )
        self.book = Book()
        self.book.setVisible(self.width() >= 800)
        holder = QHBoxLayout()
        holder.addLayout(content, 1)
        holder.addWidget(self.book)
        box.addLayout(holder)
        if self.lib.draft():
            self.body.addLayout(
                line(
                    (text("Masz zapisany szkic materiału.", "sub"), 1),
                    button("Wznów szkic", self.restore_draft),
                )
            )
        if not d:
            cards = line()
            for title, desc, kind in [
                ("01   Zbierz", "Zdjęcia, dokumenty i własne definicje w jednym zeszycie.", "sky"),
                ("02   Ćwicz", "Fiszki, quizy i odpowiedzi głosowe. Wybierz swój sposób.", "mint"),
                ("03   Sprawdź", "Próbny egzamin i powrót do pytań, które sprawiły trudność.", "violet"),
            ]:
                w, b = panel(kind, 16)
                b.addWidget(text(title, "subtitle"))
                b.addWidget(text(desc, "sub"))
                b.addStretch()
                cards.addWidget(w, 1)
            self.body.addLayout(cards)
            self.body.addWidget(
                text(
                    "Materiały zostają w bieżącym projekcie na komputerze. Do podstawowych ćwiczeń nie potrzeba modelu AI.",
                    "sub",
                )
            )
            self.body.addStretch()
            return
        self.badges()
        subjects = combo(["Wszystkie"] + sorted({r[1] for r in rows}))
        subjects.setMaximumWidth(185)
        search = field("", "Szukaj w zestawach…")
        self.body.addLayout(line(text("Zeszyty", "subtitle", False), (search, 1), subjects))
        grid = QVBoxLayout()
        self.body.addLayout(grid)

        def rebuild(*_):
            while grid.count():
                w = grid.takeAt(0).widget()
                w.hide()
                w.deleteLater()
            found = [
                r
                for r in rows
                if (not subjects.currentIndex() or subjects.currentText() == r[1])
                and fold(search.text()) in fold(" ".join(r[1:4]))
            ]
            if not found:
                grid.addWidget(text("Nie znaleziono pasującego zestawu.", "sub"))
            for uid, subject, chapter, name, exam in found:
                w, b = panel(pad=14)
                col = QVBoxLayout()
                col.addWidget(text(subject + "   /   " + (chapter or "Ogólne"), "over"))
                col.addWidget(text(name, "subtitle"))
                b.addLayout(
                    line(
                        (col, 1),
                        text(date.fromisoformat(exam).strftime("%d.%m.%Y"), "sub", False),
                        button("Otwórz", lambda uid=uid: self.select(uid)),
                    )
                )
                grid.addWidget(w)

        subjects.currentIndexChanged.connect(rebuild)
        search.textChanged.connect(rebuild)
        rebuild()
        self.body.addStretch()

    def select(self, uid):
        self.deck = self.lib.load(uid)
        self.in_review = False
        self.overview()

    def badges(self):
        history, streak = self.lib.attempts()
        num, good, _ = history.get(date.today().isoformat(), (0, 0, 0))
        total = sum(v[0] for v in history.values())
        r = line()
        for title, val, color in [
            ("Odpowiedzi dziś", num, "mint"),
            ("Seria dni", streak, "sky"),
            ("Poziom", 1 + total // 25, "violet"),
        ]:
            w, b = panel(color, 14)
            b.addWidget(text(str(val), "number"))
            b.addWidget(text(title, "sub"))
            r.addWidget(w, 1)
        self.body.addLayout(r)

    def overview(self):
        if self.in_review:
            return self.edit_cards(preview=True)
        d = self.deck
        if not d:
            return self.home()
        self.page("Trening")
        self.body.addLayout(
            line(
                (text(d.subject + "  /  " + (d.chapter or "Ogólne"), "over"), 1),
                button("Edytuj karty", self.edit_cards),
                button("Usuń", self.remove, "bad"),
            )
        )
        self.body.addWidget(text(d.title, "title"))
        due = self.lib.queue(d, "Termin")
        errors = self.lib.queue(d, "Błędy")
        daily = self.lib.queue(d, "Na dziś")
        if self.lib.session(d.uid):
            self.body.addLayout(
                line(
                    (text("Dokończ rozpoczętą rundę.", "sub"), 1),
                    button("Kontynuuj", self.resume, "primary"),
                )
            )
        w, b = panel()
        self.body.addWidget(w)
        b.addWidget(text("Wybierz ćwiczenie", "subtitle"))
        b.addWidget(
            text(
                f"Karty w zestawie · {len(d.cards)}     Do powtórki · {len(due)}     Błędy · {len(errors)}",
                "sub",
            )
        )
        mode = combo(ed.MODES)
        scope = combo(["Na dziś", "Do powtórki", "Całość", "Błędy"], "Na dziś" if daily else "Całość")
        language = combo(ed.LANGS)
        minutes = count_field(45, 240)
        minutes.setSuffix(" min")
        b.addLayout(line((mode, 1), scope, language, minutes))
        info = text("", "sub")
        b.addWidget(info)

        def change(*_):
            exam = mode.currentIndex() >= 8
            language.setVisible(mode.currentIndex() == 7)
            minutes.setVisible(exam)
            if exam:
                scope.setCurrentText("Całość")
            scope.setEnabled(not exam)
            info.setText(
                (
                    "Próbny arkusz z Twoich materiałów. Ćwiczenie autorskie, poza oficjalnym formatem CKE. Klucz po zakończeniu."
                    if exam
                    else "Włącz mikrofon lub wczytaj krótkie nagranie. Wybierz język odpowiedzi."
                    if mode.currentIndex() == 7
                    else "Tryb pełnoekranowy włączysz klawiszem F11. Esc przywraca okno."
                )
            )

        mode.currentIndexChanged.connect(change)
        change()

        def start():
            self.begin(
                mode.currentText(), scope.currentText(), ed.LANGS[language.currentText()], minutes.value()
            )

        b.addLayout(
            line(
                button("Rozpocznij", start, "primary"),
                *([button("Tylko błędy", lambda: self.begin("Wpisywanie", "Błędy"))] if errors else []),
                None,
                button("Zapisz test", lambda: self.export("Test")),
            )
        )
        w, b = panel("mint")
        self.body.addWidget(w)
        b.addLayout(line((text("Plan do sprawdzianu", "subtitle"), 1), button("Ustaw plan", self.plan)))
        b.addWidget(
            text(
                f"Termin · {d.exam:%d.%m.%Y}     Dzisiejsza porcja · {len(daily)}     Cel dzienny · {d.goal}",
                "sub",
            )
        )
        self.body.addLayout(
            line(
                button("Notatki i mapa", self.notebook),
                button("Korepetytor", self.coach),
                button("Wyniki", self.stats),
                None,
            )
        )
        self.body.addStretch()

    def remove(self):
        if confirm(self, "Usunąć ten zestaw wraz z jego historią nauki? Wpisy w kalendarzu pozostaną."):
            self.lib.remove(self.deck.uid)
            self.home()

    def stats(self):
        if not self.deck or not self.deck.uid:
            return self.home()
        d = self.deck
        self.page("Postępy")
        self.body.addWidget(text("Postępy w projekcie", "title"))
        self.badges()
        history, streak = self.lib.attempts()
        total = sum(row[0] for row in history.values())
        earned = [
            name
            for name, ok in (
                ("Pierwszy krok", total >= 1),
                ("Trzy dni z rzędu", streak >= 3),
                ("Setka", total >= 100),
                ("Cel dnia", history.get(date.today().isoformat(), (0, 0, 0))[0] >= d.goal),
            )
            if ok
        ]
        self.body.addWidget(
            text(
                "Odznaki  ·  " + "    /    ".join(earned)
                if earned
                else "Odpowiedz na pierwsze pytanie, aby zdobyć odznakę.",
                "sub",
            )
        )
        p, b = panel()
        self.body.addWidget(p)
        days = [date.today() - timedelta(days=i) for i in reversed(range(7))]
        b.addWidget(text("Ostatnie 7 dni", "subtitle"))
        b.addWidget(
            text("Zielone słupki oznaczają trafienia, pomarańczowe błędy. Liczymy wszystkie próby.", "sub")
        )
        b.addWidget(
            Chart([(day.strftime("%d.%m"), *history.get(day.isoformat(), (0, 0, 0))[:2]) for day in days])
        )
        self.body.addWidget(text(d.title, "subtitle"))
        status = self.lib.status(d)
        n = sum(level > 0 for level, _, _ in status)
        self.body.addWidget(text(f"Zaliczone karty  ·  {n} z {len(d.cards)}", "sub"))
        bar = QProgressBar()
        bar.setTextVisible(False)
        bar.setRange(0, len(d.cards))
        bar.setValue(n)
        self.body.addWidget(bar)
        difficult = self.lib.difficult(d)
        if difficult:
            card, content = panel("sky")
            content.addWidget(text("Najczęstsze pomyłki w tym zestawie", "subtitle"))
            for prompt, misses, attempts in difficult:
                content.addWidget(text(f"{misses} z {attempts} prób z błędem   ·   {prompt}"))
            self.body.addWidget(card)
        errors = self.lib.queue(d, "Błędy")
        if errors:
            self.body.addLayout(
                line(
                    (text("Do poprawy", "subtitle"), 1),
                    button("Powtórz błędy", lambda: self.begin("Wpisywanie", "Błędy"), "primary"),
                )
            )
            self.body.addWidget(text("\n".join("• " + d.cards[i].q for i in errors[:10])))
        self.body.addLayout(line(button("Wróć do zestawu", self.overview), None))
        self.body.addStretch()

    def import_files(self, paths=None, prompt=""):
        if not paths:
            names = QFileDialog.getOpenFileNames(
                self,
                "Dodaj materiały",
                "",
                "Materiały (*.pdf *.png *.jpg *.jpeg *.webp *.bmp *.tiff *.txt *.md *.docx *.pptx *.epub)",
            )[0]
            paths = list(map(Path, names))
        if not paths:
            return
        if len(paths) > 25:
            raise ValueError("Dodaj maksymalnie 25 plików za jednym razem.")
        old = self.raw.toPlainText() if self.editor_open else ""

        def read(cancel, progress):
            from ..office import personal

            parts = []
            for i, path in enumerate(paths):
                if cancel.is_set():
                    raise InterruptedError("Anulowano odczyt.")
                progress(f"Odczyt materiału   {i + 1} / {len(paths)}")
                try:
                    if path.suffix.lower() in (".epub", ".md"):
                        from .library_view import pages

                        part = "\n".join(body for _, body in pages(path))
                    else:
                        part = personal.text_from(path, cancel.is_set)
                except ValueError as exc:
                    raise ValueError(f"{path.name} · {exc}") from exc
                if not part.strip():
                    raise ValueError(
                        f"Brak czytelnej treści w {path.name}. Spróbuj wyraźniejszego zdjęcia."
                    )
                parts.append(part.strip())
                if sum(map(len, parts)) + len(old) > ed.MAX_TEXT:
                    raise ValueError("Podziel materiał na rozdziały.")
            return "\n\n".join(parts)

        def done(material):
            source = ", ".join(p.name for p in paths)
            if self.editor_open:
                self.origins = ", ".join(filter(None, [self.origins, source]))
                self.raw.setPlainText("\n\n".join(filter(None, [old, material])))
                if not self.name.text().strip():
                    self.name.setText(paths[0].stem)
                self.save_draft()
            else:
                self.new(material, source, paths[0].stem, prompt=prompt)

        self.job("Odczyt i OCR", read, done)

    def save_draft(self):
        if not self.editor_open:
            return
        self.lib.draft(
            dict(
                material=self.raw.toPlainText(),
                source=self.origins,
                title=self.name.text(),
                subject=self.subject.text(),
                chapter=self.chapter.text(),
                prompt=self.goal_text.text(),
                days=date.today().toordinal(),
                deadline=self.deadline.date().toString(Qt.ISODate),
                count=self.count.value(),
            )
        )
        self.draft_status.setText("Szkic zapisany lokalnie")

    def restore_draft(self):
        draft = self.lib.draft()
        draft.pop("days", None)
        self.new(**draft, restore=True)

    def new(
        self,
        material="",
        source="",
        title="",
        subject="",
        chapter="",
        prompt="",
        deadline=None,
        count=8,
        restore=False,
    ):
        if self.editor_open:
            self.save_draft()
        old = self.lib.draft()
        if old and not restore and (old.get("material") or old.get("title")):
            if not confirm(self, "Zastąpić poprzedni szkic nowym materiałem?"):
                return
        self.page("Nowy")
        self.in_review = False
        self.editor_open = True
        self.origins = source
        self.body.addLayout(
            line((text("Nowy zestaw", "title"), 1), button("Wczytaj / OCR", self.import_files))
        )
        block, b = panel()
        self.body.addWidget(block)
        self.name = field(title, "Nazwa zestawu, np. Ruch jednostajny")
        self.subject = field(subject, "Przedmiot")
        self.chapter = field(chapter, "Dział lub zeszyt")
        b.addLayout(line((self.subject, 1), (self.chapter, 1)))
        b.addWidget(self.name)
        self.goal_text = field(prompt, "Cel, np. za 3 dni mam sprawdzian z biologii", 300)
        b.addLayout(line((self.goal_text, 1), text("Termin", "sub", False)))
        self.deadline = date_field(
            date.fromisoformat(deadline) if deadline else date.today() + timedelta(days=7)
        )
        b.itemAt(2).layout().addWidget(self.deadline)

        def auto_goal():
            sentence = fold(self.goal_text.text())
            days = re.search(r"\bza (\d{1,3}) (dni|dzien|tygodni\w*)", sentence)
            offset = (
                int(days[1]) * (7 if days[2].startswith("tyg") else 1)
                if days
                else 1
                if "jutro" in sentence
                else None
            )
            if offset is not None:
                self.deadline.setDate(QDate.currentDate().addDays(offset))
            if not self.subject.text().strip():
                for stem, name in (
                    ("biolog", "Biologia"),
                    ("chemii", "Chemia"),
                    ("historii", "Historia"),
                    ("angiel", "Język angielski"),
                    ("matemat", "Matematyka"),
                    ("fizyk", "Fizyka"),
                    ("geograf", "Geografia"),
                    ("polsk", "Język polski"),
                ):
                    if stem in sentence:
                        self.subject.setText(name)

        self.goal_text.textChanged.connect(auto_goal)
        if not deadline:
            auto_goal()
        self.raw = QPlainTextEdit()
        self.raw.setPlaceholderText(
            "Wklej zdania, równania lub pary pojęcie – definicja. Dodaj zdjęcie zadania, aby odczytać je przez OCR."
        )
        self.raw.setPlainText(material)
        self.raw.setMinimumHeight(155)
        b.addWidget(self.raw, 1)
        self.draft_status = text("", "sub")
        b.addLayout(line((self.draft_status, 1), button("Przykład", self.demo)))
        b.addWidget(
            text(
                "Sprawdź odczytane liczby i znaki. Uzupełnij materiał przed utworzeniem pytań. AI pracuje lokalnie i może się mylić.",
                "sub",
            )
        )
        if not hasattr(self, "count"):
            self.count = count_field(count, 40)
            self.count.setPrefix("Pytania AI · ")
            self.count.setAccessibleName("Liczba pytań od AI")
            self.actions.addLayout(
                line(
                    button("Utwórz zestaw", self.build, "primary"),
                    None,
                    self.count,
                    button("Ułóż z AI", lambda: self.build(True)),
                )
            )
            self.count.valueChanged.connect(self.dirty)
        self.count.setValue(count)
        self.footer.show()
        self.body.addStretch()
        for w in (self.name, self.subject, self.chapter, self.raw, self.goal_text):
            w.textChanged.connect(self.dirty)
        self.deadline.dateChanged.connect(self.dirty)
        if material or prompt:
            self.save_draft()

    def dirty(self, *_):
        if self.editor_open:
            self.draft_status.setText("Zapisywanie szkicu…")
            self.draft_timer.start()

    def build(self, ai=False):
        raw = self.raw.toPlainText().strip()
        if not raw or len(raw) > ed.MAX_TEXT:
            raise ValueError("Dodaj materiał. Jeden zestaw może mieć maksymalnie 500 000 znaków.")
        self.save_draft()
        prompt = self.goal_text.text().strip()
        exam = self.deadline.date().toPython()

        def create(cards):
            if not cards:
                raise ValueError(
                    "Dodaj pełne zdania, działanie lub pary hasło – definicja. Możesz też wybrać AI."
                )
            title = self.name.text().strip() or raw.splitlines()[0][:55]
            self.deck = Deck(
                0,
                self.subject.text().strip() or "Ogólne",
                self.chapter.text().strip(),
                title,
                raw,
                cards,
                exam,
                min(10, max(1, ed.daily_plan(len(cards), date.today(), exam))),
                self.origins,
            )
            if ai:
                self.edit_cards(preview=True)
                return
            self.persist(self.deck)

        if not ai:
            return create(ed.make_cards(raw))
        count = self.count.value()

        def generate(engine, cancel, p):
            if len(raw) > 40000:
                raise ValueError(
                    "Podziel materiał dla AI na części do 40 000 znaków. Tryb zwykły działa także dla większych zestawów."
                )
            from textwrap import wrap

            chunks = wrap(raw, 2600, replace_whitespace=False, drop_whitespace=False)
            if not chunks:
                raise ValueError("Brak materiału dla AI.")
            result = []
            seen = set()
            for i, chunk in enumerate(chunks):
                if len(result) >= count:
                    break
                if cancel.is_set():
                    raise InterruptedError()
                p(f"Pytania AI · fragment {i + 1} / {len(chunks)}")
                limit = math.ceil((count - len(result)) / (len(chunks) - i))
                for _ in range(math.ceil(limit / 8)):
                    if cancel.is_set():
                        raise InterruptedError()
                    more = ed.generate(
                        engine,
                        chunk,
                        min(8, limit, count - len(result)),
                        prompt
                        + (" Pomiń pytania: " + ", ".join(c.q[:40] for c in result[-3:]) if result else ""),
                    )
                    for card in more:
                        if card.q not in seen and len(result) < count:
                            result.append(
                                ed.Card(card.q, card.a, card.source, len(result) + 1, card.explanation)
                            )
                            seen.add(card.q)
            return result

        self.ai("Przygotowanie pytań", generate, create)

    def persist(self, d):
        self.lib.save(d)
        if self.editor_open or getattr(self, "in_review", False):
            self.editor_open = False
            self.lib.draft({})
        self.in_review = False
        self.select(d.uid)

    def edit_cards(self, preview=False):
        d = self.deck
        self.page("Trening")
        self.in_review = preview
        self.body.addWidget(text("Sprawdź propozycje AI" if preview else "Edytuj zestaw", "title"))
        self.body.addWidget(
            text(
                f"Liczba pytań · {len(d.cards)}. Popraw pytania i odpowiedzi. Alternatywy oddziel znakiem |. Zapis kończy przerwaną rundę i zachowuje postęp niezmienionych kart.",
                "sub",
            )
        )
        subject = field(d.subject, "Przedmiot")
        chapter = field(d.chapter, "Dział")
        title = field(d.title, "Nazwa zestawu")
        self.body.addLayout(line((subject, 1), (chapter, 1), (title, 2)))
        table = QTableWidget(len(d.cards), 4)
        table.setHorizontalHeaderLabels(["Pytanie", "Odpowiedź", "Źródło", "Wyjaśnienie"])
        table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        table.setMinimumHeight(255)
        table.verticalHeader().setDefaultSectionSize(54)
        for i, c in enumerate(d.cards):
            for col, value in enumerate((c.q, c.a, c.source, c.explanation)):
                table.setItem(i, col, QTableWidgetItem(value))
        table.setCurrentCell(0, 0)
        self.body.addWidget(table, 1)
        inspection = text("", "sub")
        self.body.addWidget(inspection)

        def view(*a):
            item = table.currentItem()
            inspection.setText(item.text() if item else "")

        view()
        table.currentCellChanged.connect(view)
        table.itemChanged.connect(view)

        def add():
            i = table.rowCount()
            table.insertRow(i)
            table.setCurrentCell(i, 0)
            table.setFocus()

        def store():
            result = []
            for i in range(table.rowCount()):
                q, a, source, why = [
                    table.item(i, j).text().strip() if table.item(i, j) else "" for j in range(4)
                ]
                result.append(ed.Card(q, a, source or q + " – " + a, i + 1, why))
            self.persist(
                Deck(
                    d.uid,
                    subject.text().strip(),
                    chapter.text().strip(),
                    title.text().strip(),
                    d.text,
                    result,
                    d.exam,
                    d.goal,
                    d.source,
                )
            )

        self.save_current = store
        self.body.addLayout(
            line(
                button("+ Karta", add),
                button("Usuń wiersz", lambda: table.removeRow(table.currentRow())),
                None,
                button("Anuluj", self.restore_draft if preview else self.overview),
                button("Zapisz zestaw", store, "primary"),
            )
        )

    def plan(self):
        d = self.deck
        self.page("Trening")
        self.body.addWidget(text("Plan nauki", "title"))
        self.body.addWidget(text(d.title, "subtitle"))
        w, b = panel()
        self.body.addWidget(w)
        deadline = date_field(d.exam)
        goal = count_field(d.goal)
        b.addLayout(
            line(text("Sprawdzian", "sub", False), deadline, None, text("Cel dzienny", "sub", False), goal)
        )
        info = text("", "subtitle")
        b.addWidget(info)
        details = text("", "sub")
        b.addWidget(details)

        def recalc(*_):
            day = deadline.date().toPython()
            n = len(self.lib.queue(d, "Termin"))
            done = self.lib.finished_today(d, date.today())
            quota = max(goal.value(), ed.daily_plan(n + done, date.today(), day))
            left = min(n, max(quota - done, len(self.lib.queue(d, "Błędy"))))
            info.setText(f"Karty do powtórki · {n}. Na dziś · {left}.")
            days = max(1, (day - date.today()).days)
            entries = []
            status = self.lib.status(d)
            for i in range(min(days, 7)):
                when = date.today() + timedelta(days=i)
                future = sum(1 for _, due, _ in status if i and due == when.isoformat())
                entries.append(
                    f"{when:%d.%m}     ·     nowe i zaległe {left if not i else max(0, min(quota, n - left - (i - 1) * quota))}     ·     powroty {future}"
                )
            details.setText(
                "\n".join(entries)
                + "\n\nPlan na maksymalnie 7 najbliższych dni. Po każdej rundzie terminy zależą od wyników. Błędy trafiają na początek kolejki."
            )

        recalc()
        deadline.dateChanged.connect(recalc)
        goal.valueChanged.connect(recalc)

        def store():
            with self.lib.db:
                self.lib.db.execute(
                    "UPDATE edu_sets SET exam=?,goal=? WHERE id=?",
                    (deadline.date().toString(Qt.ISODate), goal.value(), d.uid),
                )
            self.select(d.uid)

        self.save_current = store
        b.addLayout(line(button("Zapisz plan", store, "primary"), button("Anuluj", self.overview), None))
        cal, k = panel("sky")
        self.body.addWidget(cal)
        k.addWidget(text("Przypomnienie o 18.00", "subtitle"))
        earliest = min((due for _, due, _ in self.lib.status(d)), default=date.today().isoformat())
        when = date_field(max(date.today(), date.fromisoformat(earliest)))

        def schedule():
            self.lib.schedule(d, when.date().toPython(), goal.value())
            if "agenda" in self.start.windows:
                self.start.windows["agenda"].refresh()
            success.setText("Dodano. W kalendarzu wybierz termin i kliknij „Otwórz zestaw”.")

        success = text("", "sub")
        k.addLayout(line(when, button("Dodaj do kalendarza", schedule), None))
        k.addWidget(success)
        self.body.addStretch()

    def notebook(self):
        d = self.deck
        self.page("Trening")
        self.body.addLayout(line((text("Notatki i mapa", "title"), 1), button("Wróć", self.overview)))
        self.body.addWidget(text(d.title + "   ·   " + (d.source or "Materiał własny"), "sub"))
        spread = 6
        pages = combo(
            [
                f"{i + 1}–{min(i + spread, len(d.cards))} z {len(d.cards)}"
                for i in range(0, len(d.cards), spread)
            ]
        )
        kind = combo(["Kolorowe notatki", "Mapa pojęć", "Tekst źródłowy"])
        self.body.addLayout(line(kind, pages, None, button("Zapisz DOCX", lambda: self.export("Notatki"))))
        zone = QVBoxLayout()
        self.body.addLayout(zone, 1)

        def draw(*_):
            while zone.count():
                w = zone.takeAt(0).widget()
                w.hide()
                w.deleteLater()
            start = pages.currentIndex() * spread
            cards = d.cards[start : start + spread]
            pages.setVisible(kind.currentIndex() != 2)
            if kind.currentIndex() == 1:
                zone.addWidget(mind_map(d, cards))
            elif kind.currentIndex() == 2:
                w = QPlainTextEdit()
                w.setPlainText(d.text)
                w.setReadOnly(True)
                w.setMinimumHeight(300)
                zone.addWidget(w)
            else:
                for i, c in enumerate(cards, start):
                    w, b = panel(("mint", "sky", "rose", "violet")[i % 4], 15)
                    b.addWidget(text(f"{i + 1}.  " + c.q, "subtitle"))
                    b.addWidget(text(c.a))
                    if c.explanation:
                        b.addWidget(text(c.explanation, "sub"))
                    zone.addWidget(w)

        pages.currentIndexChanged.connect(draw)
        kind.currentIndexChanged.connect(draw)
        draw()

    def export(self, kind):
        import io
        from docx import Document
        from docx.shared import RGBColor, Pt
        from docx.oxml import OxmlElement
        from docx.oxml.ns import qn

        doc = Document()
        d = self.deck
        doc.add_heading(d.title, 0)
        doc.add_paragraph(f"Wallfice Edu   /   {d.subject}   /   {d.chapter}   /   {kind}")
        for i, c in enumerate(d.cards, 1):
            p = doc.add_paragraph()
            p.paragraph_format.keep_with_next = True
            heading = p.add_run(f"{i}.   {c.q}")
            heading.bold = True
            heading.font.size = Pt(12)
            heading.font.color.rgb = RGBColor.from_string("17445A")
            if kind == "Test":
                doc.add_paragraph("_" * 56)
            else:
                bg = OxmlElement("w:shd")
                bg.set(qn("w:fill"), ("E4F6EE", "E9EFFF", "FAECDD", "F0EBFC")[i % 4])
                p._p.get_or_add_pPr().append(bg)
                doc.add_paragraph(c.a)
                if c.explanation:
                    doc.add_paragraph(c.explanation)
        if kind == "Test":
            doc.add_page_break()
            doc.add_heading("Klucz odpowiedzi", 1)
            for i, c in enumerate(d.cards, 1):
                doc.add_paragraph(f"{i}. {c.a}")
        data = io.BytesIO()
        doc.save(data)
        save(self, kind, ".docx", data.getvalue())

    def coach(self):
        self.page("Trening")
        self.body.addLayout(line((text("Korepetytor", "title"), 1), button("Wróć", self.overview)))
        pick = combo([f"Zadanie {i + 1}" for i in range(len(self.deck.cards))])
        self.body.addLayout(line(pick, None))
        question = text("", "subtitle")
        self.body.addWidget(question)
        solution = text("", "sub")
        answer = field("", "Wpisz własną próbę rozwiązania", 1200)
        self.body.addWidget(answer)

        def update(*_):
            answer.clear()
            c = self.deck.cards[pick.currentIndex()]
            question.setText(c.q)
            solution.setText("")
            self.advice.setPlainText("")

        def show():
            c = self.deck.cards[pick.currentIndex()]
            solution.setText(ed.short_hint(c) + "\n\nKlucz · " + c.a + "\n" + c.source)

        self.body.addLayout(line(button("Pokaż kroki i klucz", show), None))
        self.body.addWidget(solution)
        self.tutor_box(lambda: self.deck.cards[pick.currentIndex()], answer.text)
        self.body.addStretch()
        pick.currentIndexChanged.connect(update)
        update()

    def tutor_box(self, card, response):
        w, b = panel("sky")
        self.body.addWidget(w)
        b.addWidget(text("Korepetytor AI", "subtitle"))
        prompt = field("", "Co sprawia trudność? Możesz też poprosić o ocenę odpowiedzi.", 400)
        b.addWidget(prompt)
        self.advice = QPlainTextEdit()
        self.advice.setReadOnly(True)
        self.advice.setMinimumHeight(150)
        self.advice.hide()

        def ask():
            c = card() if callable(card) else card
            value = response() if callable(response) else response
            query = prompt.text()

            def done(result):
                self.advice.show()
                verdict = (
                    ("AI uznaje odpowiedź." if result["correct"] else "AI sugeruje poprawkę.")
                    if value
                    else ""
                )
                self.advice.setPlainText(
                    (verdict + "\n" + result["steps"] + "\n\nĆwiczenie · " + result["exercise"]).strip()
                )
                self.advice.setFocus()
                self.scroll.ensureWidgetVisible(self.advice)

            self.ai("Korepetytor", lambda engine, cancel, p: ed.tutor(engine, c, value, query), done)

        b.addLayout(
            line(
                button("Zapytaj AI", ask),
                (text("Model lokalny może się mylić. Porównaj wynik ze źródłem.", "sub"), 1),
            )
        )
        b.addWidget(self.advice)
