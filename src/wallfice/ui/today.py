"""Morning review and source-linked actions inside the native Qt workspace."""

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QDialog,
    QHBoxLayout,
    QListWidget,
    QPlainTextEdit,
    QSplitter,
    QVBoxLayout,
    QWidget,
)
from wallfice.office import cases, changes, maildesk, today
from .results import Proof, btn, label
from .workflows import line


def source(office, row):
    cases.scoped(office.w.store, office.w.project, row.sid)
    dlg = QDialog(office.w)
    dlg.setWindowTitle("Źródło · " + row.name)
    dlg.resize(840, 550)
    layout = QVBoxLayout(dlg)
    proof = Proof(office.w.store)
    layout.addWidget(proof)
    proof.show_entry(row)
    line(layout, btn("Zamknij", dlg.accept))
    dlg.exec()


def commands(layout, editor):
    bar = QHBoxLayout()
    for title in ("Krócej", "Bardziej formalnie", "Dopytaj o szczegóły"):
        bar.addWidget(
            btn(
                title,
                lambda command=title: editor.setPlainText(
                    maildesk.quick_edit(editor.toPlainText(), command)
                ),
            )
        )
    bar.addStretch()
    layout.addLayout(bar)


class ActionDialog(QDialog):
    def __init__(self, office, card):
        super().__init__(office.w)
        self.store, self.p, self.card = office.w.store, office.w.project, card
        self.mail = card.mail
        self.thread = (
            maildesk.thread_key(self.store, self.p, *self.mail) if self.mail else None
        )
        self.setWindowTitle(card.title)
        self.resize(1040, 630)
        layout = QVBoxLayout(self)
        layout.addWidget(label(card.title, "title"))
        layout.addWidget(label(card.reason, "sub"))
        self.alert = label("", "paneTitle")
        layout.addWidget(self.alert)
        split = QSplitter()
        layout.addWidget(split, 1)
        left = QWidget()
        pane = QVBoxLayout(left)
        split.addWidget(left)
        self.proof = Proof(self.store)
        split.addWidget(self.proof)
        split.setSizes([545, 455])
        self.sources = QComboBox()
        self.rows = list(card.rows)
        for row in self.rows:
            self.sources.addItem(row.name + " · " + row.label)
        pane.addWidget(label("Źródła odpowiedzi", "kicker"))
        pane.addWidget(self.sources)
        self.sources.currentIndexChanged.connect(self.pick)
        self.pick(0)
        self.editor = QPlainTextEdit()
        self.editor.setAccessibleName("Szkic odpowiedzi")
        pane.addWidget(label("Szkic odpowiedzi", "paneTitle"))
        pane.addWidget(self.editor, 1)
        stored = (
            maildesk.manual_edit(self.store, self.p, *self.mail)
            if self.mail
            else self.store.db.execute(
                "SELECT signature,draft FROM local_drafts WHERE project=? AND slot=?",
                (self.p, card.slot),
            ).fetchone()
        )
        self.editor.setPlainText(stored[1] if stored else card.draft)
        if stored and stored[0] != (self.mail[0] if self.mail else card.fingerprint):
            self.alert.setText(
                "Źródła zmieniły się od Twojej edycji. Sprawdź zachowany szkic."
            )
        self.editor.textChanged.connect(self.save)
        commands(pane, self.editor)
        self.status = label("Ręczne poprawki zapisują się w tym projekcie.", "sub")
        pane.addWidget(self.status)
        line(
            layout,
            btn(
                "Kopiuj szkic",
                lambda: QApplication.clipboard().setText(self.editor.toPlainText()),
            ),
            btn("Zamknij", self.accept),
        )
        if card.case_id:
            line(layout, btn("Ustalenia i dostawa", lambda: office.open_delivery(card.case_id, card.rows[0].sid if card.rows else None)))
        self.poll = QTimer(self)
        self.poll.setInterval(1200)
        self.poll.timeout.connect(self.check)
        self.finished.connect(self.poll.stop)

    def showEvent(self, event):
        super().showEvent(event)
        if self.mail:
            self.poll.start()

    def hideEvent(self, event):
        self.poll.stop()
        super().hideEvent(event)

    def pick(self, index):
        if 0 <= index < len(self.rows):
            self.proof.show_entry(self.rows[index])

    def save(self):
        text = self.editor.toPlainText()
        if self.mail:
            maildesk.save_edit(self.store, self.p, *self.mail, text)
        else:
            with self.store.db:
                self.store.db.execute(
                    "INSERT OR REPLACE INTO local_drafts VALUES(?,?,?,?)",
                    (self.p, self.card.slot, self.card.fingerprint, text),
                )
        self.status.setText("Zapisano ręczną edycję.")

    def check(self):
        for sid, account in maildesk.inbox(self.store, self.p):
            if (
                account != self.mail[1]
                or sid == self.mail[0]
                or maildesk.thread_key(self.store, self.p, sid, account) != self.thread
            ):
                continue
            doc = self.store.source(sid)
            question = (
                maildesk.question_of(doc, [])
                or maildesk.authored(maildesk.body(doc))[:500]
            )
            self.alert.setText("Nowa wiadomość w wątku · " + question)
            row = today.message_entry(doc, question)
            self.mail = (sid, account)
            if row:
                self.rows.append(row)
                self.sources.addItem(row.name + " · " + row.label)
                self.sources.setCurrentIndex(len(self.rows) - 1)
            break


class ChangeDialog(QDialog):
    def __init__(self, office):
        super().__init__(office.w)
        self.office, self.store, self.p = office, office.w.store, office.w.project
        self.setWindowTitle("Zmiany w projekcie")
        self.resize(1080, 635)
        layout = QVBoxLayout(self)
        layout.addWidget(label("Co się zmieniło od ostatniego otwarcia", "title"))
        self.filter = QComboBox()
        self.filter.addItems(["Od ostatniego otwarcia", "Cała historia"])
        layout.addWidget(self.filter)
        split = QSplitter()
        layout.addWidget(split, 1)
        left = QWidget()
        pane = QVBoxLayout(left)
        self.items = QListWidget()
        self.items.setWordWrap(True)
        pane.addWidget(self.items, 1)
        self.note = label("")
        pane.addWidget(self.note)
        self.case = QComboBox()
        for case in cases.list_cases(self.store.db, self.p):
            self.case.addItem(case["title"], case["id"])
        self.assign = btn("Zapisz powiązanie", self.assign_case)
        line(pane, self.case, self.assign)
        self.before = btn("Wcześniejsze źródło", lambda: self.show_proof(True))
        self.after = btn("Nowe źródło", lambda: self.show_proof(False))
        line(pane, self.before, self.after)
        split.addWidget(left)
        self.proof = Proof(self.store)
        split.addWidget(self.proof)
        split.setSizes([530, 510])
        self.items.currentRowChanged.connect(self.select)
        self.filter.currentIndexChanged.connect(self.fill)
        line(layout, btn("Zamknij", self.accept))
        self.fill()

    def fill(self, *_):
        cutoff = (
            self.office.watermarks[self.p] if self.filter.currentIndex() == 0 else 0
        )
        self.items.blockSignals(True)
        self.items.clear()
        self.rows = []
        for doc in changes.uncertain(self.store, self.p):
            text = "Wybierz sprawę · " + doc["name"]
            self.rows.append((doc, None))
            self.items.addItem(text)
        for ev in sorted(
            changes.project_changes(self.store, self.p),
            key=lambda e: e.evidence["sid"],
            reverse=True,
        ):
            if ev.evidence["sid"] <= cutoff:
                continue
            self.rows.append((None, ev))
            self.items.addItem(
                f"{ev.day}  ·  {ev.code}  ·  {ev.mode}\n{ev.field} · {ev.summary}"
            )
        self.items.blockSignals(False)
        if self.rows:
            self.items.setCurrentRow(0)
        else:
            self.select(-1)

    def select(self, index):
        doc, ev = self.rows[index] if 0 <= index < len(self.rows) else (None, None)
        self.sid = doc["id"] if doc else ev.evidence["sid"] if ev else None
        self.case.setEnabled(bool(self.sid))
        self.assign.setEnabled(bool(self.sid and self.case.count()))
        self.before.setEnabled(bool(ev and ev.previous))
        self.after.setEnabled(bool(self.sid))
        self.case.setCurrentIndex(self.case.findData(ev.case_id) if ev else -1)
        if doc:
            self.note.setText("Powiązanie niepewne. Wybierz właściwą sprawę.")
        elif ev:
            self.note.setText(
                "Wcześniejszy zapis pozostaje do weryfikacji."
                if ev.mode == "Rozbieżność"
                else (
                    "Dotychczasowe ustalenie · " + ev.baseline
                    if ev.mode == "Propozycja" and ev.baseline
                    else ev.mode
                )
            )
        else:
            self.note.setText("Brak zmian w tym okresie.")
        self.show_proof(False)

    def show_proof(self, before):
        index = self.items.currentRow()
        if not 0 <= index < len(self.rows):
            self.proof.clear()
            return
        doc, ev = self.rows[index]
        if doc:
            row = today.message_entry(doc, maildesk.question_of(doc, []))
        else:
            row = today.entry(ev.previous if before and ev.previous else ev.evidence)
        if row:
            self.proof.show_entry(row)
        else:
            self.proof.clear()

    def assign_case(self):
        cid = self.case.currentData()
        if self.sid and cid:
            changes.assign(self.store, self.p, self.sid, cid)
            self.fill()
            self.office.restart_index()
