"""Project dashboard, background synchronisation and source-linked artifacts."""

import imaplib
from datetime import date, timedelta
import os
import re
from pathlib import Path
from threading import Event
from PySide6.QtCore import QLockFile, Qt, QThread, QTimer, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QInputDialog,
    QMenu,
    QDateEdit,
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
    QScrollArea,
)
from wallfice.office import actions, assistant, catalog, sync, mail_retention
from wallfice.storage.workspace import Workspace
from . import comparison, workflows
from . import maildesk as desk_ui
from wallfice.office import guard,bridge, maildesk, goals
from .results import ResultDialog
from . import today as morning_ui
from wallfice.office import changes, today
from wallfice.office import backup, google_mail, work
from wallfice.storage.workspace import default_home


def button(text, action):
    b = QPushButton(text)
    b.clicked.connect(lambda _: action())
    return b


def caption(text="", style=None):
    w = QLabel(text)
    w.setTextFormat(Qt.PlainText)
    w.setWordWrap(True)
    if style:
        w.setObjectName(style)
    return w


class SyncJob(QThread):
    updated = Signal(int, str)

    def __init__(self, home, sessions, parent):
        super().__init__(parent)
        self.home = home
        self.sessions = sessions
        self.stop = Event()
        self.more = False
        self.error = ""
        self.projects = set()

    def run(self):
        lock = QLockFile(str(self.home / "office-sync.lock"))
        lock.setStaleLockTime(0)
        if not lock.tryLock(0):
            return
        store = None
        try:
            store = Workspace(self.home)
            db = store.db
            pending_projects = set()
            incomplete_projects = set()
            for p in store.projects():
                if self.stop.is_set():
                    return
                from wallfice.office import project_facts
                before = db.total_changes
                if project_facts.backfill(store, p["id"], self.stop.is_set):
                    self.more = True
                from wallfice.office.prices import backfill as index_costs
                if index_costs(store, p["id"], self.stop.is_set):
                    self.more = True
                if catalog.backfill(store, p["id"], self.stop.is_set):
                    self.more = True
                    pending_projects.add(p["id"])
                    incomplete_projects.add(p["id"])
                if db.total_changes != before:
                    self.projects.add(p["id"])
            for source in db.execute(
                "SELECT * FROM office_inputs WHERE paused=0 ORDER BY id"
            ).fetchall():
                if self.stop.is_set():
                    return
                p = source["project"]
                if guard.offline and source["kind"]!="folder":
                    pending_projects.add(p)
                    continue
                idx = source["id"]

                def tell(name):
                    self.updated.emit(p, "Odczyt · " + name[:130])

                try:
                    if source["kind"] == "folder":
                        more = sync.folders(store, source, self.stop.is_set, tell)
                    else:
                        password = self.sessions.get(idx)
                        if not password and source["secret"]:
                            password = sync.protected(source["secret"], True).decode()
                        fetcher = (
                            google_mail.synchronize
                            if source["kind"] == "google"
                            else sync.gmail
                        )
                        more = fetcher(store, source, password, self.stop.is_set, tell)
                    self.more |= more
                    if more:
                        pending_projects.add(p)
                        incomplete_projects.add(p)
                except InterruptedError:
                    return
                except (OSError, imaplib.IMAP4.error, ValueError, RuntimeError) as exc:
                    pending_projects.add(p)
                    catalog.finish(db, idx, "Wymaga uwagi · " + str(exc)[:240])
                self.projects.add(p)
            for project in store.projects():
                pid = project["id"]
                if self.stop.is_set():
                    return
                from wallfice.office import automation, organizer
                rule = organizer.settings(store, pid)
                if rule and rule["enabled"]:
                    try:
                        outcome = organizer.apply(store, pid, automatic=True, stop=self.stop.is_set)
                        if outcome.count:
                            self.projects.add(pid)
                            self.more = True
                        if outcome.errors:
                            self.error = "Porządkowanie · " + outcome.detail
                    except (OSError,ValueError) as exc:
                        self.error = "Porządkowanie · " + str(exc)
                try:
                    automation.run(store,pid,stop=self.stop.is_set,scheduled=pid not in incomplete_projects)
                except (OSError,ValueError) as exc:
                    self.error = "Automatyzacje · " + str(exc)
                if pid not in pending_projects and pid not in incomplete_projects:
                    from wallfice.office import operator
                    try:
                        if operator.evaluate(store,pid,stop=self.stop.is_set):self.projects.add(pid)
                    except (ValueError,OSError) as exc:self.error="Reguły · "+str(exc)
                if pid not in pending_projects:
                    try:
                        work.generate_reports(store, pid, stop=self.stop.is_set)
                    except (OSError, ValueError) as exc:
                        self.error = "Raport · " + str(exc)
            if not self.stop.is_set() and not self.more:
                try:guard.daily(store)
                except Exception as exc:self.error="Kopia dzienna · "+str(exc)[:240]
        except Exception as exc:
            self.error = str(exc)[:320]
        finally:
            if store:
                store.db.close()
            lock.unlock()


class Office(QWidget):
    sync_finished = Signal()

    def __init__(self, w):
        super().__init__()
        self.w = w
        self.job = None
        self.closing = False
        self.rescan = False
        self.sessions = {}
        self.index_job = None
        self.index_messages = {}
        self.index_again = False
        self.service = None
        if not guard.offline and w.store.db.execute("SELECT 1 FROM desk_bridge LIMIT 1").fetchone():
            try:
                self.service = bridge.Service(w.store.home)
            except OSError:
                self.index_messages[w.project] = (
                    "Port rozszerzenia zajęty. Zamknij drugi egzemplarz Wallfice."
                )

        self.cards = []
        self.last_project = None
        self.watermarks = {}
        self.review_version = None
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        content = QWidget()
        content.setObjectName("morning")
        scroll.setWidget(content)
        from PySide6.QtWidgets import QStackedWidget
        from .simple_home import Home
        self.pages = QStackedWidget()
        self.simple = Home(self)
        self.pages.addWidget(self.simple)
        self.pages.addWidget(scroll)
        outer.addWidget(self.pages)
        outer = QVBoxLayout(content)
        outer.setContentsMargins(24, 16, 24, 16)
        outer.setSpacing(10)
        top = QHBoxLayout()
        self.head = caption("Dzisiaj", "title")
        top.addWidget(button("Wróć do prostego pulpitu", lambda: self.pages.setCurrentIndex(0)))
        top.addWidget(self.head, 1)
        top.addWidget(button("Sprawy", lambda: self.open_cases()))
        top.addWidget(button("Dostawy", self.open_delivery))
        menu = QMenu(self)
        menu.addAction("Pierwszy kosztorys · konfiguracja",lambda: self.first_run.reopen())
        menu.addAction("Dokument · DOCX", lambda: self.open_document("docx"))
        menu.addAction("Dokument PDF", lambda: self.open_document("pdf"))
        menu.addSeparator()
        menu.addAction("Przykład 0.14 · kosztorys remontu", self.estimate_demo)
        menu.addAction("Przykład 0.13 · automatyzacje", self.automation_demo)
        menu.addAction("Przykład 0.12 · kontrola dostawy", self.delivery_demo)
        menu.addAction(
            "Czekam na odpowiedź",
            lambda: self.result(work.waiting_result(w.store, w.project)),
        )
        menu.addAction("Raporty miesięczne", lambda: workflows.Reports(self).exec())
        menu.addAction(
            "Zespół",
            lambda: workflows.checked_call(self, lambda: workflows.Board(self).exec()),
        )
        menu.addAction("Projekty", w.projects_dialog)
        menu.addAction("Otwórz przykładową sprawę", self.demo)
        menu.addSeparator()
        menu.addAction("Powiększ tekst", lambda: w.scale_text(10))
        menu.addAction("Pomniejsz tekst", lambda: w.scale_text(-10))
        menu.addAction("Utwórz kopię zapasową", self.backup)
        menu.addAction("Przywróć kopię", self.restore_backup)
        menu.addAction("Wybierz profil danych", self.profile)
        menu.addAction("Aktualizacja programu…", self.update_release)
        tools = QPushButton("Więcej")
        tools.setMenu(menu)
        top.addWidget(tools)
        top.addWidget(button("Foldery i Gmail", self.connections))
        self.now = button("Odśwież", self.scan)
        top.addWidget(self.now)
        outer.addLayout(top)
        self.state = caption("", "sub")
        outer.addWidget(self.state)
        self.box = QVBoxLayout()
        self.box.setSpacing(8)
        area = QHBoxLayout()
        area.setSpacing(16)
        decisions = QVBoxLayout()
        from .first_run import FirstRun
        self.first_run=FirstRun(self)
        decisions.addWidget(self.first_run)
        self.attention=caption("Wymaga uwagi", "sectionTitle")
        decisions.addWidget(self.attention)
        decisions.addLayout(self.box)
        decisions.addStretch()
        area.addLayout(decisions, 3)
        history = QFrame()
        history.setObjectName("historyPanel")
        hist = QVBoxLayout(history)
        hist.setContentsMargins(16, 14, 16, 12)
        hist.addWidget(caption("Od ostatniego otwarcia", "sectionTitle"))
        self.news_box = QVBoxLayout()
        hist.addLayout(self.news_box)
        hist.addStretch()
        hist.addWidget(button("Zobacz historię zmian", self.open_changes))
        area.addWidget(history, 1)
        outer.addLayout(area)
        outer.addSpacing(8)
        outer.addWidget(caption("Co chcesz zrobić?", "paneTitle"))
        line = QHBoxLayout()
        self.prompt = QLineEdit()
        self.prompt.setPlaceholderText(
            "Np. Zrób tabelę faktur za transport z listopada 2026"
        )
        self.prompt.setClearButtonEnabled(True)
        self.prompt.returnPressed.connect(self.execute)
        line.addWidget(self.prompt, 1)
        run = button("Wykonaj", self.execute)
        run.setObjectName("primary")
        line.addWidget(run)
        outer.addLayout(line)
        links = QHBoxLayout()
        self.desk_button = button("Asystent poczty", lambda: self.open_desk())
        files = QHBoxLayout()
        files.addWidget(button("Poczta projektu", self.open_inbox))
        files.addWidget(button("Dokument DOCX",lambda:self.open_document("docx")))
        files.addWidget(button("PDF",lambda:self.open_document("pdf")))
        files.addWidget(button("Arkusz",self.open_sheet))
        files.addStretch()
        outer.addLayout(files)
        links.addWidget(button("Pamięć komputera", self.open_memory))
        links.addWidget(button("Automatyzacje", self.open_automation))
        links.addWidget(self.desk_button)
        links.addWidget(
            button("Ustawienia lokalnego AI", lambda: comparison.settings(w))
        )
        self.restore = button("Przywróć ukryte sugestie", self.show_hidden)
        links.addWidget(self.restore)
        links.addStretch()
        outer.addLayout(links)
        outer.addStretch()
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.scan)

    def schedule(self, ms=200):
        if getattr(self,"suspended",False):return
        if self.job:
            self.rescan = True
        elif not self.closing:
            self.timer.start(ms)

    def scan(self):
        if getattr(self,"suspended",False):return
        if self.job or self.closing:
            return
        self.timer.stop()
        self.job = SyncJob(self.w.store.home, dict(self.sessions), self)
        self.now.setEnabled(False)

        def notice(p, msg):
            if p == self.w.project:
                self.state.setText(msg)

        self.job.updated.connect(notice, Qt.QueuedConnection)
        self.job.finished.connect(self.finished)
        self.job.start()

    def finished(self):
        job = self.job
        self.job = None
        self.now.setEnabled(True)
        job.deleteLater()
        if self.closing:
            QTimer.singleShot(0, self.w.close)
            return
        self.refresh()
        self.start_index()
        if job.error:
            self.state.setText("Synchronizacja wymaga uwagi · " + job.error)
        self.sync_finished.emit()
        immediate = self.rescan
        self.rescan = False
        self.schedule(100 if immediate else 3500 if job.more else 60000)

    def stop(self):
        self.closing = True
        self.timer.stop()
        if self.job:
            self.job.stop.set()
        if self.index_job:
            self.index_job.cancel.set()
        if self.service:
            self.service.close()
            self.service = None
        return self.job is None and self.index_job is None

    def open_automation(self, tab=0, kind="cost", topic=""):
        from .automation import AutomationDialog
        dlg = AutomationDialog(self,tab,kind,topic)
        dlg.exec()
        dlg.deleteLater()

    def open_sheet(self, query="", path=None):
        from .sheet_editor import show
        show(self,query,path)

    def open_inbox(self,sid=None):
        from .inbox import Inbox
        dialog=Inbox(self,sid)
        dialog.exec()
        dialog.deleteLater()

    def open_document(self,kind):
        from .document_editor import show
        show(self,kind)

    def estimate_demo(self):
        store=self.w.store
        row=store.db.execute("SELECT value FROM office_prefs WHERE name='demo14'").fetchone()
        if row and any(str(p["id"])==row[0] for p in store.projects()):
            project=int(row[0])
        else:
            project=store.new_project("Przykład 0.14 · Remont biura")
            path=Path(__file__).resolve().parents[3]/"examples"/"Kosztorys-0.14"/"Oferta-remontu-biura.csv"
            store.import_path(project,path)
            with store.db:
                store.db.execute("INSERT OR REPLACE INTO office_prefs VALUES('demo14',?)",(str(project),))
        self.w.project=project
        self.w.refresh()
        self.open_sheet("Zrób kosztorys remontu biura")

    def open_memory(self, query=""):
        from .memory import MemoryDialog
        dialog = MemoryDialog(self, query)
        dialog.exec()
        dialog.deleteLater()

    def open_desk(self, tab=0, case=None, goal=None):
        dlg = desk_ui.Desk(self, tab, case)
        if goal:
            for index in range(dlg.goals.count()):
                if dlg.goals.item(index).data(Qt.UserRole)["row"]["id"] == goal:
                    dlg.goals.setCurrentRow(index)
                    break
        dlg.exec()
        dlg.deleteLater()
        self.refresh()

    def restart_index(self):
        if self.index_job:
            self.index_job.cancel.set()
            self.index_again = True
        else:
            self.start_index()

    def start_index(self):
        if getattr(self,"suspended",False):return
        if self.closing or self.index_job:
            return
        if not self.w.store.db.execute(
            "SELECT 1 FROM desk_options WHERE enabled LIMIT 1"
        ).fetchone():
            return
        job = desk_ui.Indexer(self.w.store.home, self)
        self.index_job = job
        job.message.connect(
            lambda p, msg: self.index_messages.update({p: msg}), Qt.QueuedConnection
        )

        def done():
            self.index_job = None
            retry = self.index_again or job.more
            self.index_again = False
            job.deleteLater()
            if self.closing:
                QTimer.singleShot(0, self.w.close)
            else:
                self.refresh()
                if retry:
                    QTimer.singleShot(1800, self.start_index)

        job.finished.connect(done)
        job.start()

    def refresh(self):
        w = self.w
        p = w.project
        count = (
            len(maildesk.replies(w.store, p)) if maildesk.settings(w.store, p)[0] else 0
        )
        self.desk_button.setText(
            f"Asystent poczty · {count} do odpowiedzi" if count else "Asystent poczty"
        )
        project_name = next(r["name"] for r in w.store.projects() if r["id"] == p)
        self.head.setText("Dzisiaj")
        if p not in self.watermarks:
            self.watermarks[p] = changes.open_project(w.store, p)
        if self.last_project != p:
            self.prompt.clear()
            self.simple.command.clear()
            self.last_project = p
        while self.box.count():
            item = self.box.takeAt(0)
            if item.widget():
                item.widget().hide()
                item.widget().deleteLater()
        version = (
            p,
            date.today(),
            w.store.db.total_changes,
            w.store.db.execute("PRAGMA data_version").fetchone()[0],
        )
        if version != self.review_version:
            self.review_events = changes.project_changes(w.store, p)
            self.cards = today.cards(w.store, p, self.review_events)
            self.uncertain_count = len(changes.uncertain(w.store, p))
            self.review_version = version
        events = self.review_events
        while self.news_box.count():
            old = self.news_box.takeAt(0).widget()
            old.hide()
            old.deleteLater()
        recent = [
            ev
            for ev in sorted(events, key=lambda e: e.evidence["sid"], reverse=True)
            if ev.evidence["sid"] > self.watermarks[p]
            and (ev.previous or ev.mode == "Propozycja")
        ]
        uncertain = self.uncertain_count
        for ev in recent[:3]:
            self.news_box.addWidget(caption(ev.day + "   ·   " + ev.code, "kicker"))
            self.news_box.addWidget(caption(ev.field + " · " + ev.mode, "paneTitle"))
            self.news_box.addWidget(caption(ev.summary, "sub"))
        if uncertain:
            self.news_box.addWidget(
                button(
                    f"Wybierz sprawę dla wiadomości ({uncertain})", self.open_changes
                )
            )
        if not recent and not uncertain:
            self.news_box.addWidget(
                caption("Brak nowych rozbieżności lub propozycji.", "sub")
            )
        for act in self.cards:
            card = QFrame()
            card.setObjectName("officeCard")
            layout = QVBoxLayout(card)
            layout.setSpacing(3)
            headline = QHBoxLayout()
            headline.addWidget(caption(act.title, "paneTitle"), 1)
            layout.addLayout(headline)
            layout.addWidget(caption(act.reason, "sub"))
            controls = QHBoxLayout()
            main = button(act.cta, lambda a=act: self.open_card(a))
            main.setObjectName("primary")
            controls.addWidget(main)
            if act.kind == "goal":
                src = button(
                    "Źródło · zapisany warunek", lambda a=act: self.open_card(a)
                )
                src.setObjectName("link")
                controls.addWidget(src)
            elif act.rows:
                name = act.rows[0].name
                src = button(
                    "Źródło · " + (name if len(name) <= 32 else name[:29] + "…"),
                    lambda a=act: morning_ui.source(self, a.rows[0]),
                )
                src.setObjectName("link")
                src.setToolTip(name + " · " + act.rows[0].label)
                controls.addWidget(src)
            controls.addStretch()
            layout.addLayout(controls)
            menu = QMenu(card)
            for action, text in (
                ("done", "Gotowe"),
                ("later", "Odłóż do…"),
                ("wrong", "Nietrafione…"),
            ):
                menu.addAction(
                    text, lambda checked=False, a=act, k=action: self.set_state(a, k)
                )
            state_btn = QPushButton("Decyzja")
            state_btn.setMenu(menu)
            headline.addWidget(state_btn)
            self.box.addWidget(card)
        sources = w.store.db.execute(
            "SELECT * FROM office_inputs WHERE project=? ORDER BY id", (p,)
        ).fetchall()
        total = w.store.db.execute(
            f"SELECT count(*) FROM office_docs d WHERE project=? AND {catalog.ACTIVE}",
            (p,),
        ).fetchone()[0]
        problems = sum("Wymaga uwagi" in str(x["status"]) for x in sources)
        pending = any(not x["last_run"] and not x["paused"] for x in sources)
        message = f"{project_name} · Odczytane dokumenty i maile: {total}."
        if problems:
            message += " Otwórz „Więcej narzędzi”, a następnie „Foldery i Gmail”, aby sprawdzić źródła."
        elif pending:
            message += " Trwa przygotowanie odczytu."
        elif not sources and not total:
            message += " Dodaj folder, z którego Wallfice ma czerpać informacje."
        self.simple.summary.setText(message)
        self.simple.today.refresh(count,project_name)
        onboarding=self.first_run.update_state(sources,total)
        self.attention.setVisible(not onboarding or bool(self.cards))
        if not self.cards and not onboarding:
            self.box.addWidget(
                caption(
                    "Brak bieżących sugestii. Możesz wpisać własne polecenie lub podłączyć materiały przez „Foldery i Gmail”."
                )
            )
        if not total and not sources:
            self.box.addWidget(button("Wypróbuj na przykładowej sprawie", self.demo))
        errors = sum("Wymaga uwagi" in x["status"] for x in sources)
        when = max((x["last_run"] for x in sources), default="")
        self.state.setText(
            f"{project_name}    ·    Dokumenty i maile: {total}    ·    Podłączone źródła: {len(sources)}"
            + ("  ·  Ostatnie sprawdzenie: " + when[11:16] if when else "")
            + (f"  ·  Źródła wymagające uwagi: {errors}" if errors else "")
        )
        self.restore.setVisible(
            bool(
                w.store.db.execute(
                    "SELECT 1 FROM office_dismiss WHERE project=? UNION ALL SELECT 1 FROM work_states WHERE project=? LIMIT 1",
                    (p, p),
                ).fetchone()
            )
        )

    def open_delivery(self, cid=None, sid=None, tab=0):
        from .delivery import Delivery
        workflows.checked_call(self, lambda: Delivery(self, cid, sid, tab).exec())
        self.refresh()

    def automation_demo(self):
        from wallfice.office import automation, roster
        store = self.w.store
        marker = store.db.execute("SELECT value FROM office_prefs WHERE name='demo13'").fetchone()
        if marker and any(str(row["id"]) == marker[0] for row in store.projects()):
            project = int(marker[0])
        else:
            project = store.new_project("Przykład 0.13 · Biuro")
            folder = Path(__file__).resolve().parents[3] / "examples" / "Biuro-0.13"
            catalog.subscribe(store.db, project, "folder", str(folder))
            automation.enable_cost(store, project)
            team = [[name, "1-5", "08:00", "16:00", "40", "recepcja", "", ""] for name in ("Anna", "Beata", "Marek")]
            roster.configure(store, project, team, [["1-5", "08:00", "16:00", "recepcja", "2"]])
            with store.db:
                store.db.execute("INSERT OR REPLACE INTO office_prefs VALUES('demo13',?)", (str(project),))
        self.w.project = project
        self.w.refresh()
        self.open_automation()

    def delivery_demo(self):
        from wallfice.office.delivery_demo import demo
        def open_example():
            p,c = demo(self.w.store)
            self.w.project = p
            self.w.refresh()
            self.open_delivery(c)
        workflows.checked_call(self, open_example)

    def open_changes(self):
        morning_ui.ChangeDialog(self).exec()
        self.refresh()

    def open_card(self, a):
        if a.kind == "delivery":
            self.open_delivery(a.case_id, a.rows[0].sid)
        elif a.kind in ("decision", "waiting"):
            morning_ui.ActionDialog(self, a).exec()
        elif a.kind == "goal":
            self.open_desk(3, a.case_id, int(a.slot))
        elif a.kind in ("dates", "check"):
            morning_ui.source(self, a.rows[0])
        else:
            self.result(a)

    def hide_card(self, a):
        actions.dismiss(self.w.store, self.w.project, a)
        self.refresh()

    def show_hidden(self):
        with self.w.store.db:
            self.w.store.db.execute(
                "DELETE FROM work_states WHERE project=?", (self.w.project,)
            )
            self.w.store.db.execute(
                "DELETE FROM office_dismiss WHERE project=?", (self.w.project,)
            )
        self.refresh()

    def execute(self):
        prompt = self.prompt.text().strip()
        if not prompt:
            return
        w = self.w
        p = w.project
        home = w.store.home
        from wallfice.office import automation
        from wallfice.domain.language import fold
        if "najdrozsz" in fold(prompt) and any(t in fold(prompt) for t in ("pozyc","kosztorys","wykres")) and not fold(prompt).startswith(("gdzie","znajdz")):
            from .sheet_editor import show_ranking
            show_ranking(self)
            return
        from wallfice.office.scope import split_folder
        from wallfice.office.desk_commands import plan
        from wallfice.office import annual,operator
        from .operator import rules,planner
        phrase=fold(prompt)
        if re.search(r"\b(?:porownaj|zestaw|policz)\b.*\b(?:pelny koszt|koszyki?|cale zamowienie|dostawcow z transportem)\b",phrase) and not operator.model_guard(prompt):
            from .cart import orders
            orders(w)
            return
        if (operator.parse_rule(prompt) or [""])[0]=="weekly":
            rules(self,prompt)
            return
        steps_requested=operator.steps(prompt)
        if not steps_requested and re.search(r"\b(?:nie|nigdy|anuluj)\b",phrase):
            QMessageBox.information(w,"Wstrzymano","Nie wykonano działania. Podaj jednoznaczne polecenie.")
            return
        if "presentation" in steps_requested or "event" in steps_requested or (steps_requested and ("nie " in phrase or operator.constraints(prompt)[1])) or ("report" in steps_requested and re.search(r"\b(?:dla|z klient|bez dostawc)",phrase)):
            planner(self,prompt)
            return
        if re.search(r"\b(?:zawsze|codziennie|kazd\w*|co tydzien|gdy|jesli|jezeli|w poniedzialek|regul\w*)\b",phrase) and operator.parse_rule(prompt) and any(t in phrase for t in ("folder","powiadom","ponagl","regul","przypom","kopiu","zapisuj")):
            rules(self,prompt)
            return
        if len(operator.steps(prompt))>1 and re.search(r"\b(?:i|potem|nastepnie|oraz)\s+(?:zrob|przygotuj|napisz|porownaj|stworz|wycen|pokaz)\b",phrase):
            planner(self,prompt)
            return
        request=annual.request(prompt)
        if request:
            from .daily import yearly
            yearly(self,*request)
            return
        task = plan(prompt)
        if task and task.kind in ("ambiguous", "scope_required"):
            self.simple.perform(task)
            return
        if task and task.kind == "estimate":
            from .quote import bundle_requested, prepare_quote
            if bundle_requested(prompt):
                prepare_quote(self, prompt, task)
            else:
                self.simple.perform(task)
            return
        if "ofert" in fold(prompt) and "kosztorys" in fold(prompt) and ("klient" in fold(prompt) or re.search(r"\b(?:przygotuj|stworz|zrob|napisz) (?:mi )?oferte\b", fold(prompt))):
            from .document_editor import from_estimate
            from_estimate(self)
            return
        if not task and split_folder(fold(prompt))[1] and "kosztorys" in fold(prompt):
            QMessageBox.information(w, "Kosztorys", "Podaj ilość i jednostkę, np. „wyceń 10 palet z folderu Alfa”.")
            return
        if task:
            self.simple.perform(task)
            return
        if re.search(r"\bkosztorys\w*",fold(prompt)) and not re.match(r"^(?:gdzie|znajdz|odszukaj|wyszukaj)\b",fold(prompt)):
            self.open_sheet(prompt)
            return
        if automation.cost_command(prompt):
            automation.enable_cost(w.store,p)
            if self.job:self.schedule(0)
            else:self.scan()
            self.open_automation()
            return
        if "rob tak zawsze" in fold(prompt) or ("poprzedni tydzien" in fold(prompt) and "poniedzial" in fold(prompt)):
            self.open_automation(3)
            return
        if "grafik" in fold(prompt) and any(t in fold(prompt) for t in ("pracy","zmian","pracownik")):
            self.open_automation(2)
            return
        from wallfice.office.memory import lookup
        if lookup(prompt):
            self.open_memory(prompt)
            return
        standard = actions.command(w.store, p, prompt)
        if standard is not None:
            self.result(standard)
            return
        has_model = comparison.model_path(home).is_file()

        def work(cancel, progress):
            db = Workspace(home)
            try:
                from wallfice.office.desk_commands import interpret
                if has_model and re.search(r"\b(?:stworz|przygotuj|zrob|napisz|opracuj|wygeneruj|sporzadz|zestaw|podsumuj)\b", fold(prompt)):
                    with comparison.server(home, cancel, progress) as model:
                        requested = interpret(prompt, model)
                        if requested:
                            return requested
                        from contextlib import nullcontext
                        return assistant.run(db, p, prompt, lambda: nullcontext(model), cancel, progress)
                return assistant.run(
                    db,
                    p,
                    prompt,
                    (
                        (lambda: comparison.server(home, cancel, progress))
                        if has_model
                        else None
                    ),
                    cancel,
                    progress,
                )
            finally:
                db.db.close()

        def completed(result):
            from wallfice.office.desk_commands import Plan
            if w.project == p:
                if isinstance(result, Plan):
                    self.simple.perform(result)
                else:
                    self.result(result)

        comparison.run_job(
            w,
            w,
            "Praca z dokumentami",
            work,
            completed,
        )

    def result(self, a):
        if a.kind == "reply" and a.rows:
            ready = next(
                (
                    x
                    for x in maildesk.replies(self.w.store, self.w.project)
                    if x["sid"] == a.rows[0].sid
                ),
                None,
            )
            if ready:
                from dataclasses import replace

                a = replace(a, draft=ready["draft"])
        ResultDialog(self, a).exec()

    def open_cases(self, initial=None):
        workflows.CaseView(self, initial).exec()
        self.refresh()

    def set_state(self, a, action):
        until = reason = ""
        if action == "later":
            dlg = QDialog(self)
            dlg.setWindowTitle("Kiedy przypomnieć?")
            layout = QVBoxLayout(dlg)
            pick = QDateEdit(date.today() + timedelta(days=1))
            pick.setMinimumDate(date.today() + timedelta(days=1))
            pick.setCalendarPopup(True)
            layout.addWidget(pick)
            layout.addWidget(button("Odłóż", dlg.accept))
            if not dlg.exec():
                return
            until = pick.date().toPython().isoformat()
        elif action == "wrong":
            reason, ok = QInputDialog.getItem(
                self,
                "Nietrafiona sugestia",
                "Powód",
                [
                    "To newsletter",
                    "Nie dotyczy mnie",
                    "Sprawa jest już zakończona",
                    "Inny powód",
                ],
                editable=True,
            )
            if not ok:
                return
        work.state(self.w.store, self.w.project, a, action, until, reason)
        self.refresh()

    def demo(self):
        store = self.w.store
        marker = store.db.execute(
            "SELECT value FROM office_prefs WHERE name='demo09'"
        ).fetchone()
        pid = int(marker[0]) if marker else store.new_project("Przykład · Dostawa LT-4")
        folder = Path(__file__).resolve().parents[3] / "examples" / "Sprawa-LT-4"
        for path in sorted(folder.glob("*")):
            if path.is_file():
                store.import_path(pid, path)
        with store.db:
            store.db.execute(
                "INSERT OR REPLACE INTO office_prefs VALUES('demo09',?)", (str(pid),)
            )
        self.w.project = pid
        self.w.refresh()
        obj = store.db.execute(
            "SELECT id FROM work_cases WHERE project=? AND code='LT-4'", (pid,)
        ).fetchone()
        self.open_cases(obj[0] if obj else None)

    def update_release(self):
        import subprocess

        root = Path(__file__).resolve().parents[3]
        if os.name != "nt" or not (root / "Wallfice-Setup.exe").is_file():
            QMessageBox.information(
                self,
                "Aktualizacja",
                "Aby zaktualizować Wallfice, zamknij program i uruchom instalator nowszego wydania. Po instalacji otwórz Wallfice z menu Start. Projekty znajdują się w osobnym katalogu danych użytkownika.",
            )
            return
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Wybierz nowszy podpisany instalator",
            "",
            "Instalator Windows (*.exe)",
        )
        if not path:
            return

        def verify(cancel, progress):
            cmd = [
                "powershell.exe",
                "-NoProfile",
                "-NonInteractive",
                "-File",
                str(root / "scripts/windows/Aktualizuj.ps1"),
                "-Instalator",
                path,
            ]
            result = subprocess.run(
                cmd,
                capture_output=True,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            if result.returncode:
                raise ValueError(
                    "Aktualizacja wymaga dwóch wydań podpisanych tym samym ważnym certyfikatem i nowszej wersji. Do przejścia z niepodpisanej bety użyj instalatora wydawcy."
                )

        comparison.run_job(
            self.w,
            self,
            "Aktualizacja",
            verify,
            lambda _: QMessageBox.information(
                self,
                "Aktualizacja",
                "Instalator zakończył pracę. Nową wersję otwórz z menu Start.",
            ),
        )

    def backup(self):
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Kopia projektów",
            "Wallfice-" + date.today().isoformat() + ".wallbackup",
            "Kopia Wallfice (*.wallbackup)",
        )
        if not path:
            return
        home = self.w.store.home

        def create(cancel, progress):
            db = Workspace(home)
            try:
                backup.create(db, path)
            finally:
                db.db.close()

        comparison.run_job(
            self.w,
            self,
            "Kopia zapasowa",
            create,
            lambda _: QMessageBox.information(
                self, "Wallfice", "Zapisano kopię projektów i dokumentów."
            ),
        )

    def restore_backup(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Wybierz kopię",
            "",
            "Kopia Wallfice (*.wallbackup);;Wszystkie pliki (*)",
        )
        if not path:
            return
        if (
            QMessageBox.question(
                self,
                "Przywróć kopię",
                "Przy następnym uruchomieniu otworzyć projekty z tej kopii? Bieżące dane będą dostępne w wyborze profilu.",
            )
            != QMessageBox.Yes
        ):
            return
        comparison.run_job(
            self.w,
            self,
            "Weryfikacja i przywracanie",
            lambda cancel, progress: backup.restore(default_home(), path),
            lambda _: QMessageBox.information(
                self,
                "Kopia sprawdzona",
                "Przywrócono projekty do osobnego profilu. Uruchom Wallfice ponownie.",
            ),
        )

    def profile(self):
        root = default_home()
        names = {"Podstawowy": "default"}
        for path in (root / "profiles").glob("*/workspace.sqlite"):
            names[
                "Kopia "
                + path.parent.name[:8]
                + " · "
                + str(date.fromtimestamp(path.stat().st_mtime))
            ] = path.parent.name
        name, ok = QInputDialog.getItem(
            self,
            "Profil przy następnym uruchomieniu",
            "Wybierz dane",
            list(names),
            editable=False,
        )
        if ok:
            backup.atomic_text(root / "active-profile.txt", names[name])
            QMessageBox.information(
                self,
                "Profil wybrany",
                "Uruchom aplikację ponownie, aby zmienić profil.",
            )

    def connections(self):
        Connections(self).exec()
        self.refresh()
        self.schedule()


class Connections(QDialog):
    def __init__(self, office):
        super().__init__(office.w)
        self.office = office
        self.store = office.w.store
        self.project = office.w.project
        self.setWindowTitle("Foldery i Gmail")
        self.resize(820, 470)
        self.layout_ = QVBoxLayout(self)
        self.layout_.addWidget(caption("Źródła projektu", "title"))
        self.layout_.addWidget(
            caption(
                "Wallfice sprawdza zaznaczone foldery wraz z podfolderami oraz pocztę co minutę, gdy program jest otwarty. Możesz zminimalizować okno."
            )
        )
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(
            ["Źródło", "Stan", "Ostatnia próba", "Ostatnia udana synchronizacja"]
        )
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.layout_.addWidget(self.table)
        self.note = caption("")
        self.layout_.addWidget(self.note)
        bar = QHBoxLayout()
        self.layout_.addLayout(bar)
        bar.addWidget(button("Dodaj folder", self.folder))
        bar.addWidget(button("Połącz z Google", self.google))
        bar.addWidget(button("Hasło aplikacji", self.gmail))
        self.kept=button("Zachowane szkice",self.show_kept)
        bar.addWidget(self.kept)
        self.retry=button("Ponów usuwanie",self.retry_delete)
        bar.addWidget(self.retry)
        bar.addStretch()
        bar = QHBoxLayout()
        self.layout_.addLayout(bar)
        self.freeze=button("Wstrzymaj synchronizację",self.pause)
        self.detach_btn=button("Odłącz konto",self.detach)
        self.remove_btn=button("Usuń lokalne kopie…",lambda:self.change_mail(True))
        for btn in (self.freeze,self.detach_btn,self.remove_btn):
            btn.setAutoDefault(False)
            bar.addWidget(btn)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.itemSelectionChanged.connect(self.update_buttons)
        bar.addStretch()
        bar.addWidget(button("Gotowe", self.accept))
        self.load()

    def load(self):
        rows = self.store.db.execute(
            "SELECT id,kind,address,paused,status,last_run FROM office_inputs WHERE project=? ORDER BY id", (self.project,)
        ).fetchall()
        self.table.clearSelection()
        self.kept.setVisible(bool(mail_retention.drafts(self.store,self.project)))
        self.retry.setVisible(bool(self.store.db.execute("SELECT 1 FROM mail_gc WHERE project=?",(self.project,)).fetchone()))
        rows.extend(dict(id=idx,address=address,kind='archive',paused=1,last_run='')
                    for idx,address in mail_retention.archives(self.store,self.project))
        self.accounts={row['id']:row for row in rows}
        self.table.setRowCount(len(rows))
        for i, s in enumerate(rows):
            for j, text in enumerate(
                (
                    s["address"],
                    (
                        "Odłączono · kopie lokalne" if s["kind"]=="archive" else "Wstrzymano"
                        if s["paused"]
                        else s["status"] or "Oczekuje na odczyt"
                    ),
                    s["last_run"][:19].replace("T", " "),
                    (
                        maildesk.last_success(self.store, self.project, s["id"])
                        if s["kind"] in ("gmail", "google")
                        else "—"
                    ),
                )
            ):
                item = QTableWidgetItem(text)
                item.setToolTip(text)
                item.setData(Qt.UserRole, s["id"])
                self.table.setItem(i, j, item)
        self.table.resizeColumnsToContents()
        for i in range(4):
            self.table.setColumnWidth(i, min(340, self.table.columnWidth(i)))
        issues = self.store.db.execute(
            """SELECT o.item,o.issue FROM office_origins o JOIN office_inputs i ON i.id=o.input WHERE i.project=? AND o.active AND o.issue<>'' ORDER BY i.id LIMIT 4""",
            (self.project,),
        ).fetchall()
        self.note.setText("  ·  ".join(f"{r['item']}: {r['issue']}" for r in issues))
        if rows:
            self.table.selectRow(0)

        self.update_buttons()

    def selected(self):
        items=self.table.selectedItems()
        return items[0].data(Qt.UserRole) if items else None

    def update_buttons(self):
        row=self.accounts.get(self.selected()) if hasattr(self,'accounts') else None
        kind=row['kind'] if row else None
        self.freeze.setEnabled(bool(row and kind!='archive'))
        self.freeze.setText('Wznów synchronizację' if row and row['paused'] and kind!='archive' else 'Wstrzymaj synchronizację')
        self.detach_btn.setText('Odłącz folder' if kind=='folder' else 'Odłącz konto')
        self.detach_btn.setEnabled(bool(row and kind!='archive'))
        self.remove_btn.setEnabled(kind in ('google','gmail','archive'))

    def show_kept(self):
        from PySide6.QtWidgets import QPlainTextEdit
        dlg=QDialog(self)
        dlg.setWindowTitle("Zachowane szkice · treść bez załączników")
        dlg.resize(590,410)
        box=QVBoxLayout(dlg)
        area=QPlainTextEdit()
        area.setReadOnly(True)
        area.setPlainText("\n\n──────────────\n\n".join(mail_retention.drafts(self.store,self.project)))
        box.addWidget(area)
        box.addWidget(button("Zamknij",dlg.accept))
        dlg.exec()
        dlg.deleteLater()

    def retry_delete(self):
        try:
            left=mail_retention.cleanup(self.store,self.project)
            self.load()
            self.note.setText("Pozostałe pliki do usunięcia · "+str(left))
        except Exception as exc:
            self.note.setText(str(exc))

    def change_mail(self,erase):
        idx=self.selected()
        if idx is None:return
        if self.office.job:
            self.office.job.stop.set()
            self.note.setText("Zatrzymywanie odczytu. Ponów po zakończeniu synchronizacji.")
            return
        lock=QLockFile(str(self.store.home/"office-sync.lock"))
        lock.setStaleLockTime(0)
        if not lock.tryLock(0):
            self.note.setText("Trwa odczyt poczty w innym oknie. Ponów za chwilę.")
            return
        try:
            scope=mail_retention.inspect(self.store,self.project,idx)
            n=len(scope.rows)-scope.protected
            text=f"{scope.address}\n"
            if erase:
                text+=("Odłączę konto i usunę " if not scope.detached else "Usunę ")
                text+=f"{n} lokalnych wiadomości wraz z ich indeksem i podpowiedziami. Do zwolnienia do {scope.bytes:,} B. "
                text+=f"Pozostaną kopie dodane ręcznie, używane przez projekt lub inne konta ({scope.protected}). "
                text+="Zachowam tekst ręcznych szkiców bez adresatów i załączników. Wyeksportowane pliki, osobne dokumenty, zapisy projektu i starsze kopie zapasowe pozostaną. Tej operacji nie można cofnąć."
            else:
                text+=f"Usunę zapisane dane logowania i zatrzymam pobieranie. Wiadomości w archiwum projektu ({len(scope.rows)}) pozostaną. Możesz je później usunąć osobno."
            text+="\nNie zmieniam niczego na serwerze. Zgodę na dostęp możesz cofnąć w Google."
            box=QMessageBox(QMessageBox.Warning,"Usuń lokalne kopie" if erase else "Odłącz konto","",parent=self)
            box.setTextFormat(Qt.PlainText)
            box.setText(text)
            cancel=box.addButton("Anuluj",QMessageBox.RejectRole)
            accept=box.addButton("Usuń kopie" if erase else "Odłącz konto",QMessageBox.DestructiveRole)
            box.setDefaultButton(cancel)
            box.setEscapeButton(cancel)
            box.exec()
            if box.clickedButton()!=accept:return
            if self.office.w.project!=self.project:raise ValueError("Projekt się zmienił. Wybierz konto ponownie.")
            pending=mail_retention.apply(self.store,scope,erase=erase)
            self.office.sessions.pop(idx,None)
            self.load()
            self.note.setText(f"Usunięto z indeksu. Do ponownego usunięcia z dysku · {pending}" if pending else
                              "Zaktualizowano archiwum projektu." if erase else "Odłączono konto. Kopie pozostały lokalnie.")
        except Exception as exc:
            self.note.setText(str(exc))
        finally:
            lock.unlock()

    def folder(self):
        from .first_run import choose_folder
        try:
            idx=choose_folder(self,self.store,self.project)
        except (ValueError,OSError) as exc:
            self.note.setText(str(exc))
            return
        if idx is not None:
            self.load()
            self.office.schedule(0)

    def google(self):
        from .mail_connect import connect
        if connect(self,self.office,self.project) is not None:
            self.load()

    def gmail(self):
        from .mail_connect import connect
        if connect(self,self.office,self.project,password=True) is not None:
            self.load()

    def pause(self):
        idx = self.selected()
        if idx is not None:
            if self.office.job:
                self.office.job.stop.set()
            with self.store.db:
                self.store.db.execute(
                    "UPDATE office_inputs SET paused=1-paused WHERE id=? AND project=?",
                    (idx, self.project),
                )
            self.load()

    def detach(self):
        idx = self.selected()
        if idx is None:
            return
        if self.accounts[idx]["kind"]!="folder":
            return self.change_mail(False)
        if self.office.job:
            self.office.job.stop.set()
            self.note.setText(
                "Zatrzymywanie odczytu. Kliknij Odłącz, gdy odczyt się zakończy."
            )
            return
        if (
            QMessageBox.question(
                self,
                "Odłącz źródło",
                "Zatrzymać odczyt i usunąć zapisane dane logowania tego połączenia? Dotychczasowe kopie pozostaną w archiwum projektu.",
            )
            != QMessageBox.Yes
        ):
            return
        with self.store.db:
            for table in (
                "work_api_state",
                "work_api_queue",
                "work_api_seen",
                "work_oauth",
            ):
                self.store.db.execute(f"DELETE FROM {table} WHERE input=?", (idx,))
            self.store.db.execute("DELETE FROM office_pending WHERE input=?", (idx,))
            self.store.db.execute("DELETE FROM office_mail_state WHERE input=?", (idx,))
            self.store.db.execute("DELETE FROM office_origins WHERE input=?", (idx,))
            self.store.db.execute(
                "DELETE FROM office_inputs WHERE id=? AND project=?",
                (idx, self.project),
            )
        self.office.sessions.pop(idx, None)
        self.load()
