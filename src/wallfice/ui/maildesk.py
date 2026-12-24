"""Desktop mailbox, draft checks, follow-up goals and the independent AI queue."""

from datetime import date, timedelta
from pathlib import Path
from threading import Event
import time, json
from PySide6.QtCore import QLockFile, Qt, QThread, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDateEdit,
    QDialog,
    QFileDialog,
    QFormLayout,
    QLineEdit,
    QListWidget,
    QPlainTextEdit,
    QSplitter,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)
from wallfice.office import bridge, cases, goals, maildesk as desk, preflight
from wallfice.storage.workspace import Workspace
from . import comparison
from .results import btn, label
from .workflows import checked_call, draft, item_in, line, payload


class Indexer(QThread):
    message = Signal(int, str)

    def __init__(self, home, parent):
        super().__init__(parent)
        self.home = home
        self.cancel = Event()
        self.more = False

    def run(self):
        store = None
        lock = None
        try:
            store = Workspace(self.home)
            projects = [
                r[0]
                for r in store.db.execute(
                    "SELECT project FROM desk_options WHERE enabled ORDER BY project"
                )
            ]
            for p in projects:
                if self.cancel.is_set():
                    return
                desk.refresh(store, p, cancel=self.cancel.is_set)
            if not projects or not comparison.model_path(self.home).is_file():
                return
            needs = [
                p
                for p in projects
                if desk.pending(store, p)
                or any(
                    r["mode"] == "Reguły lokalne" and not r["edited"]
                    for r in desk.replies(store, p)
                )
            ]
            if not needs:
                return
            lock = QLockFile(str(self.home / "local-ai.lock"))
            lock.setStaleLockTime(0)
            if not lock.tryLock(0):
                return
            with comparison.server(self.home, self.cancel, lambda _: None) as model:
                for p in needs:
                    if not desk.settings(store, p)[0] or self.cancel.is_set():
                        continue
                    self.message.emit(
                        p, "Przygotowywanie odpowiedzi i odczyt dokumentów…"
                    )
                    self.more |= bool(
                        desk.refresh(store, p, model, self.cancel.is_set, limit=4)
                    )
                    for _ in range(6):
                        if self.cancel.is_set() or not desk.settings(store, p)[0]:
                            return
                        row = desk.pending(store, p)
                        if not row:
                            break
                        try:
                            desk.analyze_next(store, p, model)
                        except (ValueError, TypeError) as e:
                            with store.db:
                                store.db.execute(
                                    "INSERT OR REPLACE INTO desk_attempts VALUES(?,?,?)",
                                    (row["sid"], time.time(), str(e)[:160]),
                                )
                    self.more |= bool(desk.pending(store, p))
                    self.more |= bool(
                        desk.refresh(store, p, model, self.cancel.is_set, limit=3)
                    )
                    self.message.emit(p, "Zapisano analizę i szkice.")
        except Exception as e:
            if not self.cancel.is_set():
                for p in projects if store and "projects" in locals() else []:
                    self.message.emit(p, "AI wymaga uwagi · " + str(e)[:180])
        finally:
            if lock and lock.isLocked():
                lock.unlock()
            if store:
                store.db.close()


def case_combo(store, p, current=None):
    combo = QComboBox()
    for c in cases.list_cases(store.db, p):
        combo.addItem(c["title"], c["id"])
    if current:
        combo.setCurrentIndex(combo.findData(current))
    return combo


def proof_text(evs):
    return "\n\n".join(f"{e['name']} · {e['label']}\n„{e['quote']}”" for e in evs)


class Desk(QDialog):
    def __init__(self, office, start=0, case=None):
        super().__init__(office.w)
        self.office = office
        self.w = office.w
        self.store = self.w.store
        self.p = self.w.project
        self.current_case = case
        self.setWindowTitle("Asystent poczty")
        self.resize(970, 660)
        layout = QVBoxLayout(self)
        self.head = label("Asystent poczty", "title")
        layout.addWidget(self.head)
        self.tabs = QTabWidget()
        layout.addWidget(self.tabs)
        for title, fn in [
            ("Odpowiedzi", self.inbox),
            ("Baza analiz", self.index),
            ("Sprawdź szkic", self.review),
            ("Dopilnuj", self.tracking),
            ("Gmail w przeglądarce", self.browser),
        ]:
            w = QWidget()
            lay = QVBoxLayout(w)
            from PySide6.QtWidgets import QScrollArea
            area = QScrollArea()
            area.setWidgetResizable(True)
            area.setWidget(w)
            area.setAccessibleName(title)
            self.tabs.addTab(area, title)
            fn(lay)
        self.tabs.setCurrentIndex(start)
        line(layout, btn("Zamknij", self.accept))
        self.gversion = None
        self.view_version = None
        self.poll = QTimer(self)
        self.poll.setInterval(2500)
        self.poll.timeout.connect(self.update_status)
        self.finished.connect(self.poll.stop)
        self.update_status()

    def showEvent(self, event):
        super().showEvent(event)
        self.poll.start()

    def hideEvent(self, event):
        self.poll.stop()
        super().hideEvent(event)

    def inbox(self, layout):
        flag, learn = desk.settings(self.store, self.p)
        self.enabled = QCheckBox(
            "Analizuj źródła projektu i przygotowuj odpowiedzi w tle"
        )
        self.enabled.setChecked(flag)
        self.style = QCheckBox("Dopasuj styl do wiadomości wysłanych z tego konta")
        self.style.setChecked(learn)
        self.enabled.toggled.connect(self.toggle)
        self.style.toggled.connect(self.toggle)
        layout.addWidget(self.enabled)
        line(layout, self.style, btn("Wyczyść profil stylu", self.reset_style))
        self.status = label("")
        layout.addWidget(self.status)
        split = QSplitter()
        layout.addWidget(split, 1)
        self.incoming = QListWidget()
        split.addWidget(self.incoming)
        box = QWidget()
        right = QVBoxLayout(box)
        split.addWidget(box)
        split.setSizes([280, 600])
        self.question = label("", "paneTitle")
        right.addWidget(self.question)
        self.editor = QPlainTextEdit()
        right.addWidget(self.editor, 2)
        from .today import commands

        commands(right, self.editor)
        right.addWidget(label("Podstawa szkicu", "sub"))
        self.proof_select = QComboBox()
        line(right, self.proof_select, btn("Otwórz źródło", self.open_proof))
        self.evidence = QPlainTextEdit()
        self.evidence.setPlaceholderText(
            "Brak potwierdzonego źródła dla tej odpowiedzi."
        )
        self.evidence.setReadOnly(True)
        right.addWidget(self.evidence, 1)
        self.incoming.currentRowChanged.connect(self.pick_reply)
        self.key = None
        self.loaded_text = ""
        self.rows_digest = None
        self.editor.textChanged.connect(self.autosave)
        line(
            right,
            btn("Zapisz moje zmiany", lambda: checked_call(self, self.save)),
            btn(
                "Kopiuj szkic",
                lambda: QApplication.clipboard().setText(self.editor.toPlainText()),
            ),
            btn("Sprawdź szkic", self.check_reply),
        )

        self.contact_button=btn("Za chwilę dzwonię", self.contact)
        line(right,self.contact_button,btn("Czytaj wiadomość i załączniki",lambda:self.office.open_inbox(self.key[0] if self.key else None)))

    def contact(self):
        from .delivery import Delivery
        from . import delivery_forms
        if not self.key:
            return
        sid=self.key[0]
        doc=cases.scoped(self.store,self.p,sid)
        cid=desk.linked_case(self.store,self.p,doc)
        if not cid:
            parts=self.store.db.execute("SELECT DISTINCT c.title,c.id FROM dl_fragment f JOIN work_cases c ON c.id=f.case_id WHERE f.sid=? AND c.project=?",(sid,self.p)).fetchall()
            choices=[(r[0],r[1]) for r in parts] or [(r["title"],r["id"]) for r in cases.list_cases(self.store.db,self.p)]
            if not choices:return
            try:cid=delivery_forms.choose(self,"Sprawa do rozmowy",choices)
            except delivery_forms.Cancelled:return
        session=Delivery(self.office,cid,sid,1)
        session.safe(session.call)

    def reset_style(self):
        desk.clear_style(self.store, self.p)
        self.style.setChecked(False)
        self.office.restart_index()
        self.update_status()

    def autosave(self):
        if self.key:
            desk.save_edit(self.store, self.p, *self.key, self.editor.toPlainText())
            self.loaded_text = self.editor.toPlainText()

    def open_proof(self):
        from .today import source
        from .workflows import entry

        ev = self.proof_select.currentData()
        if ev:
            source(self.office, entry(ev))

    def toggle(self):
        desk.configure(
            self.store, self.p, self.enabled.isChecked(), self.style.isChecked()
        )
        self.office.restart_index()
        if self.enabled.isChecked():
            self.office.schedule(50)
        self.rows_digest = None
        if not self.enabled.isChecked():
            self.key = None
            self.incoming.clear()
            self.editor.clear()
            self.evidence.clear()
            self.question.clear()
        self.update_status()

    def update_status(self):
        if self.tabs.currentIndex() == 3:
            version = (
                self.store.db.execute("PRAGMA data_version").fetchone()[0],
                date.today(),
            )
            if self.gversion != version:
                self.gversion = version
                self.load_goals()
        db = self.store.db
        stamp = (
            db.execute("PRAGMA data_version").fetchone()[0],
            db.total_changes,
            self.office.index_messages.get(self.p, ""),
            comparison.model_path(self.store.home).is_file(),
        )
        if self.view_version == stamp and self.rows_digest is not None:
            return
        self.view_version = stamp
        total, done = desk.progress(self.store, self.p)
        available = comparison.model_path(self.store.home).is_file()
        notices = self.office.index_messages.get(self.p, "")
        if self.enabled.isChecked():
            self.status.setText(
                (
                    f"Analiza AI: {done} z {total} źródeł. "
                    if available
                    else "Reguły lokalne są aktywne. Aby włączyć analizę AI, wybierz model w zakładce Baza analiz. "
                )
                + notices
            )
        else:
            self.status.setText(
                "Włącz analizę dla tego projektu. Źródła wybierzesz w oknie Foldery i Gmail."
            )
        sync_time = desk.last_success(self.store, self.p)
        self.status.setText(
            self.status.text() + "  Ostatnia udana synchronizacja Gmail · " + sync_time
        )
        self.nstatus.setText(f"Źródła z zakończoną analizą: {done} / {total}")
        rows = desk.replies(self.store, self.p)
        digest = [
            (r["sid"], r["account"], r["draft"], r["mode"], r["signature"])
            for r in rows
        ]
        if digest != self.rows_digest:
            # Never refresh away a user's unsaved typing.
            if (
                self.editor.toPlainText() != self.loaded_text
                and self.key
                and any((r["sid"], r["account"]) == self.key for r in rows)
            ):
                return
            oldkey = self.key
            oldthread = desk.thread_key(self.store, self.p, *oldkey) if oldkey else None
            self.rows_digest = digest
            self.incoming.blockSignals(True)
            self.incoming.clear()
            sel = 0
            for i, r in enumerate(rows):
                item_in(self.incoming, r["name"] + "\n" + r["mode"], dict(r))
                if (
                    oldkey
                    and r["account"] == oldkey[1]
                    and desk.thread_key(self.store, self.p, r["sid"], r["account"])
                    == oldthread
                ):
                    sel = i
            self.incoming.blockSignals(False)
            if rows:
                self.incoming.setCurrentRow(sel)
            else:
                self.pick_reply()

    def pick_reply(self, *_):
        r = payload(self.incoming)
        self.key = (r["sid"], r["account"]) if r else None
        self.contact_button.setEnabled(bool(r))
        self.loaded_text = r["draft"] if r else ""
        if self.editor.toPlainText() != self.loaded_text:
            self.editor.blockSignals(True)
            self.editor.setPlainText(self.loaded_text)
            self.editor.blockSignals(False)
        self.question.setText(
            (
                ("Nowa wiadomość w wątku · " if "Nowa wiadomość" in r["mode"] else "")
                + r["question"]
            )
            if r
            else "Brak wiadomości wymagających odpowiedzi."
        )
        refs = json.loads(r["evidence"]) if r else []
        self.evidence.setPlainText(proof_text(refs))
        self.proof_select.clear()
        for ev in refs:
            doc = cases.scoped(self.store, self.p, ev["sid"])
            idx = next(
                (
                    i
                    for i, part in enumerate(doc["parts"])
                    if ev["label"] == part["label"] and ev["quote"] in part["text"]
                ),
                None,
            )
            if idx is not None:
                self.proof_select.addItem(
                    ev["name"] + " · " + ev["label"], dict(ev, idx=idx)
                )

    def save(self):
        if self.key:
            desk.save_edit(self.store, self.p, *self.key, self.editor.toPlainText())
            self.loaded_text = self.editor.toPlainText()
            self.rows_digest = None
            self.update_status()

    def check_reply(self):
        if self.key:
            self.text.setPlainText(self.editor.toPlainText())
            c = desk.linked_case(self.store, self.p, self.store.source(self.key[0]))
            if c:
                self.case.setCurrentIndex(self.case.findData(c))
            self.tabs.setCurrentIndex(2)

    def index(self, layout):
        self.nstatus = label("")
        layout.addWidget(self.nstatus)
        self.note_filter = QLineEdit()
        self.note_filter.setPlaceholderText("Szukaj w nazwach i cytatach…")
        layout.addWidget(self.note_filter)
        self.note_page = 0
        self.notes_list = QListWidget()
        layout.addWidget(self.notes_list)
        self.source_note = QPlainTextEdit()
        self.source_note.setReadOnly(True)
        layout.addWidget(self.source_note)

        def select():
            f = payload(self.notes_list)
            if f:
                src = self.store.source(f["sid"])
                self.source_note.setPlainText(src["parts"][f["part"]]["text"])

        self.notes_list.currentRowChanged.connect(select)
        line(
            layout,
            btn("Odśwież cytaty", self.load_notes),
            btn("Wybierz lub pobierz model AI", lambda: comparison.settings(self.w)),
        )

        def jump(delta):
            self.note_page = max(0, self.note_page + delta)
            self.load_notes()

        line(
            layout,
            btn("Poprzednie", lambda: jump(-1)),
            btn("Następne", lambda: jump(1)),
        )
        self.note_filter.textChanged.connect(lambda _: jump(-self.note_page))
        self.load_notes()

    def load_notes(self):
        self.notes_list.clear()
        self.source_note.clear()
        from wallfice.office.catalog import ACTIVE

        records = self.store.db.execute(
            f"""SELECT n.items,s.id,s.name FROM desk_notes n JOIN office_docs d ON d.sid=n.sid JOIN sources s ON s.id=n.sid WHERE d.project=? AND {ACTIVE} AND (instr(lower(s.name),lower(?)) OR instr(lower(n.items),lower(?)) OR ?='') ORDER BY s.id DESC,n.chunk LIMIT 100 OFFSET ?""",
            (
                self.p,
                self.note_filter.text(),
                self.note_filter.text(),
                self.note_filter.text(),
                self.note_page * 100,
            ),
        )
        for row in records:
            for a in json.loads(row["items"]):
                item_in(
                    self.notes_list,
                    row["name"] + " · " + a["kind"] + "\n" + a["quote"],
                    dict(a, sid=row["id"]),
                )

    def review(self, layout):
        self.case = case_combo(self.store, self.p, self.current_case)
        layout.addWidget(self.case)
        self.text = QPlainTextEdit()
        self.text.setPlaceholderText("Wklej szkic do sprawdzenia…")
        layout.addWidget(self.text, 1)
        self.attachments = QListWidget()
        self.attachments.setMaximumHeight(80)
        layout.addWidget(self.attachments)
        self.findings = QPlainTextEdit()
        self.findings.setReadOnly(True)
        layout.addWidget(self.findings, 2)
        line(
            layout,
            btn("Dodaj załączniki", self.add_files),
            btn(
                "Usuń zaznaczony",
                lambda: self.attachments.takeItem(self.attachments.currentRow()),
            ),
            btn("Sprawdź przed wysłaniem", self.inspect),
        )

        demo = self.store.db.execute(
            "SELECT value FROM office_prefs WHERE name='demo09'"
        ).fetchone()
        if demo and str(self.p) == demo[0]:

            def sample():
                path = (
                    Path(__file__).resolve().parents[3]
                    / "examples"
                    / "Kontrola-wysylki"
                    / "LT-4-oferta-pierwotna.pdf"
                )
                self.text.setPlainText(
                    "Potwierdzam cenę 110 zł netto miesięcznie. W załączeniu oferta LT-4."
                )
                self.attachments.clear()
                item_in(self.attachments, path.name, str(path))
                self.inspect()

            layout.addWidget(btn("Sprawdź przykładową ofertę LT-4", sample))

    def add_files(self):
        paths, _ = QFileDialog.getOpenFileNames(self, "Załączniki do porównania")
        for path in paths:
            item_in(self.attachments, Path(path).name, path)

    def inspect(self):
        c = self.case.currentData()
        if not c:
            self.findings.setPlainText(
                "Najpierw utwórz sprawę lub otwórz przykład LT-4."
            )
            return
        paths = [
            Path(self.attachments.item(i).data(Qt.UserRole))
            for i in range(self.attachments.count())
        ]
        from wallfice.readers.files import read_file

        text = self.text.toPlainText()
        p = self.p
        home = self.store.home

        def job(cancel, progress):
            store = Workspace(home)
            docs = []
            errors = []
            try:
                for path in paths:
                    if cancel.is_set():
                        raise InterruptedError("Anulowano.")
                    progress("Odczyt · " + path.name)
                    try:
                        docs.append(read_file(path, cancel=cancel.is_set))
                    except InterruptedError:
                        raise
                    except Exception:
                        errors.append(path.name)
                return preflight.review(store, p, c, text, docs, errors)
            finally:
                store.db.close()

        def show(r):
            items = [
                r["summary"] + " · " + r["case"],
                f"Porównane wartości: {r['checks']}. Przeczytane pliki: "
                + (", ".join(r["files"]) or "brak"),
            ]
            for n in r["issues"]:
                items.append(n["title"] + "\n" + proof_text(n["sources"]))
            self.findings.setPlainText("\n\n".join(items))

        comparison.run_job(self.w, self, "Sprawdzanie szkicu", job, show)

    def tracking(self, layout):
        self.goals = QListWidget()
        layout.addWidget(self.goals)
        self.completed = QCheckBox("Pokaż również zakończone")
        layout.addWidget(self.completed)
        self.completed.toggled.connect(self.load_goals)
        self.gdetail = QPlainTextEdit()
        self.gdetail.setReadOnly(True)
        layout.addWidget(self.gdetail)
        self.goals.currentRowChanged.connect(self.show_goal)
        line(
            layout,
            btn("Dopilnuj nowej sprawy", self.new_goal),
            btn("Przygotuj przypomnienie", self.remind),
            btn("Odśwież", self.load_goals),
            btn("Zakończ śledzenie", self.archive),
        )
        self.load_goals()

    def load_goals(self, *_):
        self.goals.clear()
        self.gdetail.clear()
        for row in self.store.db.execute(
            "SELECT * FROM follow_goals WHERE project=? AND archived=0 ORDER BY due,id",
            (self.p,),
        ):
            val = goals.evaluate(self.store, self.p, row)
            if val["complete"] and not self.completed.isChecked():
                continue
            state = (
                "Gotowe"
                if val["complete"]
                else (
                    "Po terminie"
                    if row["due"] < date.today().isoformat()
                    else "Czekamy"
                )
            )
            item_in(
                self.goals,
                state + " · " + row["due"] + " · " + row["title"],
                dict(row=dict(row), result=val),
            )
        if self.goals.count():
            self.goals.setCurrentRow(0)

    def show_goal(self, *_):
        item = payload(self.goals)
        if item:
            r = item["result"]
            self.gdetail.setPlainText(
                "Oczekujemy od: "
                + item["row"]["sender"]
                + "\n"
                + (
                    "Pozostało: " + ", ".join(r["missing"])
                    if r["missing"]
                    else "Wszystkie warunki spełnione."
                )
                + "\n\n"
                + proof_text([e for e in (r["price"], r["paper"]) if e])
            )

    def new_goal(self):
        dlg = QDialog(self)
        dlg.setWindowTitle("Dopilnuj tego")
        form = QFormLayout(dlg)
        combo = case_combo(self.store, self.p, self.current_case)
        form.addRow("Sprawa", combo)
        text = QLineEdit()
        text.setPlaceholderText(
            "Do piątku dostawca ma potwierdzić 110 zł i przesłać WZ"
        )
        form.addRow("Polecenie", text)
        sender = QLineEdit()
        form.addRow("Adres dostawcy", sender)
        due = QDateEdit(date.today() + timedelta(days=3))
        due.setCalendarPopup(True)
        form.addRow("Do dnia", due)
        amount = QLineEdit()
        form.addRow("Kwota do potwierdzenia", amount)
        unit = QComboBox()
        unit.addItems(["PLN", "EUR", "USD"])
        form.addRow("Waluta", unit)
        doc = QComboBox()
        doc.addItem("")
        doc.addItems(list(cases.TYPES))
        form.addRow("Oczekiwany załącznik", doc)

        def parse():
            v = goals.parse(text.text())
            amount.setText(v["amount"])
            unit.setCurrentText(v["unit"])
            doc.setCurrentText(v["document"])
            if v["due"]:
                due.setDate(v["due"])

        def save():
            if combo.currentData() is None:
                raise ValueError("Wybierz sprawę.")
            goals.create(
                self.store,
                self.p,
                combo.currentData(),
                text.text(),
                sender.text(),
                due.date().toPython().isoformat(),
                amount.text(),
                unit.currentText(),
                doc.currentText(),
            )
            dlg.accept()
            self.load_goals()

        text.editingFinished.connect(parse)
        form.addRow(
            btn("Rozpoznaj warunki", parse),
            btn("Zacznij pilnować", lambda: checked_call(dlg, save)),
        )
        dlg.resize(620, 320)
        dlg.exec()

    def remind(self):
        item = payload(self.goals)
        if item and item["result"]["missing"]:
            code = cases.get(self.store.db, self.p, item["row"]["case_id"])["code"]
            draft(
                self,
                "Przypomnienie do " + item["row"]["sender"],
                "Dzień dobry,\n\nwracam do sprawy "
                + code
                + ". Proszę jeszcze o "
                + " oraz ".join(item["result"]["missing"])
                + ".\n\nPozdrawiam",
            )

    def archive(self):
        item = payload(self.goals)
        if item:
            with self.store.db:
                self.store.db.execute(
                    "UPDATE follow_goals SET archived=1 WHERE project=? AND id=?",
                    (self.p, item["row"]["id"]),
                )
            self.load_goals()

    def browser(self, layout):
        layout.addWidget(label("Wallfice dla Gmaila", "paneTitle"))
        layout.addWidget(
            label(
                "W Chrome lub Edge otwórz stronę rozszerzeń, włącz tryb dewelopera i wybierz „Załaduj rozpakowane”. Wskaż folder rozszerzenie-gmail. Kliknij ikonę rozszerzenia i wklej kod dla tego projektu. Po odświeżeniu Gmaila w oknie tworzenia wiadomości pojawi się „Sprawdź przed wysłaniem”."
            )
        )
        box = QLineEdit()
        box.setReadOnly(True)
        box.setPlaceholderText("Kod parowania projektu")
        layout.addWidget(box)
        status = label("")
        layout.addWidget(status)

        def pair():
            from wallfice.office import guard
            if guard.offline:return status.setText("Tryb offline. Zmień ustawienie w sekcji Prywatność.")
            if not self.office.service:
                self.office.service = bridge.Service(self.store.home)
            token = bridge.pair(self.store, self.p)
            box.setText(token)
            QApplication.clipboard().setText(token)
            status.setText("Kod skopiowany. Wklej go w ustawieniach rozszerzenia.")

        def revoke():
            bridge.unpair(self.store, self.p)
            box.clear()
            status.setText("Odłączono projekt od przeglądarki.")

        path = Path(__file__).resolve().parents[3] / "rozszerzenie-gmail"
        line(
            layout,
            btn(
                "Otwórz folder rozszerzenia",
                lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(path))),
            ),
            btn("Sparuj", lambda: checked_call(self, pair)),
            btn("Rozłącz", revoke),
        )
        layout.addStretch()
