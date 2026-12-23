"""Guided practice in a disposable workspace. Only the step is saved to the user's store."""

from pathlib import Path
from tempfile import TemporaryDirectory
from PySide6.QtCore import Qt, QTimer, QEvent, QObject
from PySide6.QtWidgets import (
    QMenu,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QApplication,
    QMessageBox,
    QSizePolicy,
)
from shiboken6 import isValid
from wallfice.office import hub
from wallfice.editors import pdf, word
from . import word_save
from .workpanes import move

KEY = "practice_step_1"
STEPS = ["Skrót na pulpicie", "Dwa pliki obok siebie", "Drugie okno", "Skupienie", "Poprawka i zapis"]


def stage(d):
    try:
        return max(0, min(4, int(hub.get(d.s.store, 0, KEY, "0"))))
    except ValueError:
        return 0


def help_menu(d):
    if getattr(d.h.w, "practice", False):
        return
    menu = QMenu(d)
    menu.addAction("Poznaj nowe funkcje", lambda: start(d, 0))
    if stage(d):
        menu.addAction("Wznów ćwiczenie", lambda: start(d, stage(d)))
    for i, name in enumerate(STEPS):
        menu.addAction(f"{i+1}. {name}", lambda checked=False, n=i: start(d, n))
    menu.exec(d.guide.mapToGlobal(d.guide.rect().bottomLeft()))
    menu.deleteLater()


def offer(d, new):
    if hub.get(d.s.store, 0, KEY, ""):
        return
    banner = QFrame()
    bar = QHBoxLayout(banner)
    text = QLabel("Poznaj Wallfice w dwie minuty" if new else "Nowości w pracy z plikami")
    text.setWordWrap(True)
    bar.addWidget(text, 1)

    def answer(go):
        hub.put(d.s.store, 0, KEY, "0" if go else "-1")
        banner.hide()
        if go:
            start(d, 0)

    for title, ok in [
        ("Pokaż mi, jak zacząć" if new else "Poznaj nowe funkcje", True),
        ("Pomiń", False),
    ]:
        b = QPushButton(title)
        b.clicked.connect(lambda checked=False, x=ok: answer(x))
        bar.addWidget(b)
    d.layout().insertWidget(0, banner)
    d.banner = banner


def start(d, n):
    tour = getattr(d, "lesson", None)
    if tour and isValid(tour) and not tour.done:
        tour.w.raise_()
        tour.w.activateWindow()
        return
    if hasattr(d, "banner"):
        d.banner.hide()
    d.lesson = Lesson(d, n)


def samples():
    data = pdf.blank()
    for i, name in enumerate(("Projekt", "Materiały", "Montaż")):
        if i:
            data = pdf.change_pages(data, i - 1, "blank")
        data = pdf.insert_text(data, i, "Cennik   /   Pracownia Lipa", 45, 70, 23)
        data = pdf.insert_text(data, i, name + "    " + str([300, 650, 240][i]) + " zł", 45, 136, 18)
    doc = word.load(word.blank())
    doc.add_heading("Oferta dla pracowni", 1)
    doc.add_paragraph("Montaż regału: … zł")
    doc.add_paragraph("Termin wykonania: 7 dni.")
    return data, word.saved(doc)


class Lesson(QObject):
    def __init__(self, d, n):
        super().__init__(d)
        from wallfice.__main__ import open_workspace, Window
        from . import dom

        self.owner = d
        self.done = False
        self.tmp = TemporaryDirectory(prefix="wallfice-nauka-")
        self.store = open_workspace(Path(self.tmp.name))
        w = self.w = Window(
            self.store, dashboard=True, tabbed=True, project=self.store.new_project("Moje dokumenty")
        )
        w.practice = True
        w.lesson = self
        self.away = False
        hub.put(self.store, 0, "theme10", hub.get(d.s.store, 0, "theme10", "Jasny"))
        w.office.timer.stop()
        self.home = dom.install(w, True)
        self.home.timer.stop()
        self.d = self.home.start.dashboard
        self.d.guide.hide()
        self.t = w.views
        self.space = self.t.space
        w.resize(d.h.w.size())
        w.setWindowTitle("Wallfice · Ćwiczenie")
        self.bar = QFrame()
        self.bar.setObjectName("lesson")
        self.bar.setStyleSheet(
            "QFrame#lesson{background:#0d3046;border-radius:8px} #lesson QLabel{color:white} #lesson QPushButton{color:white;background:#155066;padding:7px;border-radius:6px} #lesson QPushButton:focus{border:2px solid #6affdd}"
        )
        row = QHBoxLayout(self.bar)
        self.note = QLabel()
        self.note.setWordWrap(True)
        self.note.setMinimumWidth(140)
        row.addWidget(self.note, 1)
        for label, cb in [
            ("Wstecz", lambda: self.go(max(0, self.n - 1))),
            ("Pomiń", lambda: self.go(self.n + 1)),
            ("Przerwij", self.stop),
        ]:
            b = QPushButton(label)
            b.clicked.connect(cb)
            row.addWidget(b)
        self.pin = QPushButton("Przypnij Dokument")
        self.d.panels[3].layout().insertWidget(1, self.pin)
        self.pin.clicked.connect(lambda: self.d.set_shortcut("docx", 0))
        self.action = QPushButton()
        self.action.clicked.connect(self.act)
        self.outline = QFrame()
        self.outline.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.outline.setStyleSheet("border:3px solid #00bea6;border-radius:5px;background:transparent")
        self.offer = None
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.check)
        w.installEventFilter(self)
        w.show()
        self.go(n)
        self.timer.start(180)

    def eventFilter(self, obj, ev):
        if ev.type() == QEvent.Close and not self.done:
            ev.ignore()
            QTimer.singleShot(0, self.stop)
            return True
        return False

    def files(self):
        from .document_editor import show

        if self.offer is not None and isValid(self.offer) and isValid(self.price):
            return
        a, b = samples()
        self.home.change(False, False)
        show(self.w.office, "pdf", a, "Cennik")
        self.price = self.t.currentWidget()
        self.price.list.setCurrentRow(2)
        show(self.w.office, "docx", b, "Oferta")
        self.offer = self.t.currentWidget()
        self.original = self.offer.edit.toPlainText()

    def screen(self, space):
        if space is self.space:
            outer = self.w.centralWidget()
            # The dashboard and the office share the same top-level layout.
            if not hasattr(self, "wrap"):
                self.wrap = QFrame()
                from PySide6.QtWidgets import QVBoxLayout

                layout = QVBoxLayout(self.wrap)
                layout.setContentsMargins(0, 0, 0, 0)
                layout.addWidget(self.w.takeCentralWidget())
                self.w.setCentralWidget(self.wrap)
                outer.show()
            layout = self.wrap.layout()
        else:
            layout = space.layout()
        if self.bar.parentWidget() is not layout.parentWidget():
            layout.insertWidget(0, self.bar)
            self.bar.show()
        self.action.hide()
        if self.action.parentWidget() is not space.line:
            space.line.layout().insertWidget(1, self.action)
        space.window().raise_()

    def go(self, n):
        if self.done:
            return
        if n >= 5:
            self.stop(True)
            return
        self.n = n
        self.away = False
        hub.put(self.owner.s.store, 0, KEY, n)
        self.outline.hide()
        self.screen(self.space)
        if self.space.focused:
            self.space.restore()
        if n == 0:
            self.home.change(True)
            self.d.set_shortcut("scan", 0)
            self.home.scroll.ensureWidgetVisible(self.pin)
        else:
            self.files()
            self.home.change(False, False)
            if self.offer.tabhost.space is not self.space:
                move(self.offer.tabhost, self.offer.tabhost.indexOf(self.offer), self.t)
            if n == 1:
                if self.space.other.count():
                    self.space.merge()
                self.t.setCurrentWidget(self.offer)
            else:
                if self.offer.tabhost is self.t:
                    self.space.beside(self.price, self.offer)
                self.space.activate(self.offer.tabhost)
                self.offer.edit.setFocus()
                if n == 4:
                    self.space.focus_mode(self.offer.tabhost)
        self.check()
        if n == 0:
            QTimer.singleShot(200, self.reveal)

    def reveal(self):
        if not self.done and self.n == 0:
            self.home.scroll.ensureWidgetVisible(self.pin, 0, 50)

    def act(self):
        if self.n == 1:
            self.space.beside(self.price, self.offer)
        elif self.n == 2:
            t = self.offer.tabhost
            if t.space is self.space:
                if move(t, t.indexOf(self.offer), None):
                    self.screen(self.offer.tabhost.space)
            else:
                self.screen(self.space)
                move(t, t.indexOf(self.offer), self.t)
                self.go(3)
        elif self.n == 4:
            self.offer.export()
        self.check()

    def check(self):
        if self.done or QApplication.activeModalWidget():
            return
        if self.n and (
            not isValid(self.offer)
            or not isValid(self.price)
            or not self.offer.tabhost
            or not self.price.tabhost
        ):
            self.stop()
            return
        if self.n == 0:
            if self.d.keys[0] == "docx":
                return self.go(1)
            target = self.pin
            msg = "Dodaj skrót do dokumentu w szybkich działaniach."
        elif self.n == 1:
            if self.space.other.count():
                return self.go(2)
            target = self.action
            target.setText("Pokaż obok")
            msg = "Otwórz ofertę obok cennika."
        elif self.n == 2:
            away = self.offer.tabhost.space is not self.space
            if away:
                self.away = True
            elif self.away:
                return self.go(3)
            if self.action.parentWidget() is not self.offer.tabhost.space.line:
                self.screen(self.offer.tabhost.space)
            target = self.action
            target.setText("Wróć do okna" if away else "Nowe okno")
            msg = "Przenieś ofertę z powrotem." if away else "Odłącz ofertę do osobnego okna."
        elif self.n == 3:
            if self.space.focused is self.offer.tabhost:
                self.n = 4
                hub.put(self.owner.s.store, 0, KEY, 4)
                return self.check()
            target = self.space.focus_btn
            msg = "Włącz skupienie w ofercie."
        else:
            corrected = (
                "240" in self.offer.edit.toPlainText() and "…" not in self.offer.edit.toPlainText()
            )
            if word_save.target(self.offer) and not self.offer.dirty and corrected:
                return self.stop(True)
            if not corrected:
                target = self.offer.edit
                msg = "Zastąp wielokropek kwotą 240."
            else:
                target = self.action
                target.setText("Zapisz kopię")
                msg = "Wybierz folder na kopię oferty."
        self.action.setVisible(target is self.action)
        if not target.isVisible():
            msg = "Wróć do pulpitu lub karty Oferta, aby kontynuować."
        self.note.setText(f"Krok {self.n+1} z 5   ·   {msg}")
        if self.outline.parentWidget() is not target:
            self.outline.setParent(target)
        self.outline.setGeometry(target.rect())
        self.outline.show()
        self.outline.raise_()

    def stop(self, complete=False):
        if self.done:
            return
        self.done = True
        self.timer.stop()
        if complete:
            hub.put(self.owner.s.store, 0, KEY, -1)
        self.w.hide()
        for win in list(self.w.satellites):
            win.hide()
        for timer in self.w.findChildren(QTimer):
            timer.stop()
        self.w.office.stop()
        self.w.deleteLater()
        self.owner.h.w.raise_()
        self.owner.h.w.activateWindow()
        self.store.db.close()
        self.tmp.cleanup()
        self.owner.h.status.setText(
            "Ćwiczenie zakończone." if complete else "Wróć do ćwiczenia w menu Pomoc."
        )
        self.deleteLater()
