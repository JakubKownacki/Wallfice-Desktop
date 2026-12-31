"""Task-oriented desktop for the common office workflows."""
import re
from html import escape
from pathlib import Path
from urllib.parse import urlencode

from PySide6.QtCore import QSize, QThread, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QFileDialog, QInputDialog, QGridLayout, QHBoxLayout,
                               QLineEdit, QListWidget, QMessageBox, QPlainTextEdit,
                               QScrollArea, QVBoxLayout, QWidget)
from wallfice.office import guidance, organizer
from wallfice.storage.workspace import Workspace
from .results import label, btn


class Work(QThread):
    def __init__(self, parent, home, action):
        super().__init__(parent)
        self.home, self.action = home, action
        self.result, self.error = None, ""

    def run(self):
        store = None
        try:
            store = Workspace(self.home)
            self.result = self.action(store, self.isInterruptionRequested)
        except Exception as exc:
            self.error = str(exc)
        finally:
            if store:
                store.db.close()


class WorkDialog(QDialog):
    def __init__(self, home):
        super().__init__(home)
        self.home = home
        self.project = home.office.w.project
        self.worker = None
        self.leaving = None

    def work(self, action, finished):
        if self.worker:
            return
        self.worker = worker = Work(self, self.home.office.w.store.home, action)
        self.controls.setEnabled(False)
        def done():
            self.worker = None
            self.controls.setEnabled(True)
            worker.deleteLater()
            if self.leaving is not None:
                self.done(self.leaving)
            elif worker.error:
                self.note.setText(worker.error)
            else:
                finished(worker.result)
        worker.finished.connect(done)
        worker.start()

    def done(self, result):
        if self.worker:
            self.leaving = result
            self.worker.requestInterruption()
        else:
            super().done(result)


def source_view(parent, store, project, sid, index):
    src = store.source(sid)
    if not src or src["project"] != project:
        return
    dialog = QDialog(parent)
    dialog.setWindowTitle(src["name"])
    dialog.resize(670, 490)
    layout = QVBoxLayout(dialog)
    parts = QComboBox()
    layout.addWidget(parts)
    read = QPlainTextEdit()
    read.setReadOnly(True)
    layout.addWidget(read)
    for part in src["parts"]:
        parts.addItem(part["label"])
    def show(i):
        if 0 <= i < len(src["parts"]):
            read.setPlainText(src["parts"][i]["text"])
    parts.currentIndexChanged.connect(show)
    parts.setCurrentIndex(index)
    show(parts.currentIndex())
    layout.addWidget(btn("Zamknij", dialog.accept))
    dialog.exec()


class SortDialog(WorkDialog):
    def __init__(self, home):
        super().__init__(home)
        self.setWindowTitle("Uporządkuj pliki")
        self.resize(690, 540)
        self.store = home.office.w.store
        self.plan = []
        self.root = None
        layout = QVBoxLayout(self)
        self.controls = QWidget()
        layout.addWidget(self.controls)
        body = QVBoxLayout(self.controls)
        body.addWidget(label("Uporządkuj pliki", "title"))
        body.addWidget(label("Wybierz folder z luźnymi dokumentami. W folderze dodanym do projektu Wallfice uwzględni też treść odczytanych ofert, faktur i licencji. Pliki trafią do podfolderu „Uporządkowane”."))
        self.path = label("")
        body.addWidget(self.path)
        row = QHBoxLayout()
        body.addLayout(row)
        row.addWidget(btn("Wybierz folder…", self.choose))
        self.renew = btn("Odśwież podgląd", self.refresh)
        row.addWidget(self.renew)
        self.list = QListWidget()
        self.list.setAccessibleName("Proponowane przeniesienia")
        body.addWidget(self.list, 1)
        self.auto = QCheckBox("Układaj kolejne pliki automatycznie, gdy Wallfice jest otwarty")
        self.auto.clicked.connect(self.toggle)
        body.addWidget(self.auto)
        run = QHBoxLayout()
        body.addLayout(run)
        self.move = btn("Przenieś pokazane pliki", self.apply)
        self.move.setObjectName("primary")
        self.back = btn("Cofnij ostatnie przenoszenie", self.undo)
        run.addWidget(self.move)
        run.addWidget(self.back)
        self.note = label("")
        layout.addWidget(self.note)
        layout.addWidget(btn("Zamknij", self.reject))
        self.refresh()

    def choose(self):
        path = QFileDialog.getExistingDirectory(self, "Folder do porządkowania")
        if not path:
            return
        try:
            if path != self.root:
                organizer.configure(self.store, self.project, path)
            self.refresh()
        except (ValueError, OSError) as exc:
            self.note.setText(str(exc))

    def toggle(self, enabled):
        try:
            organizer.configure(self.store, self.project, self.root, enabled)
            self.note.setText("Automatyczne porządkowanie jest włączone." if enabled else "Automatyczne porządkowanie jest wstrzymane.")
            if enabled:
                self.home.office.schedule(2500)
        except (ValueError, OSError) as exc:
            self.auto.setChecked(not enabled)
            self.note.setText(str(exc))

    def refresh(self, message=""):
        setting = organizer.settings(self.store, self.project)
        self.root = setting[0] if setting else None
        self.path.setText(self.root or "Nie wybrano jeszcze folderu.")
        self.renew.setEnabled(bool(setting))
        self.auto.setEnabled(bool(setting))
        self.auto.setChecked(bool(setting and setting[1]))
        self.back.setEnabled(bool(setting and self.store.db.execute(
            "SELECT 1 FROM sort_moves WHERE project=? AND root=? AND state IN ('done','moving','undoing') LIMIT 1", (self.project, self.root)).fetchone()))
        self.list.clear()
        self.plan = []
        self.move.setEnabled(False)
        if not setting:
            self.note.setText("Zacznij od przycisku „Wybierz folder”.")
            return
        self.note.setText("Sprawdzam zawartość folderu…")
        def display(items):
            self.plan = items
            self.list.addItems([f"{i.name}   →   {organizer.OUTPUT}/{i.group}/" for i in items])
            self.move.setEnabled(bool(items))
            preview = f"Do przeniesienia: {len(items)} (do {organizer.MAX_BATCH} naraz)." if items else "Brak nowych plików do przeniesienia."
            self.note.setText((message + " " + preview).strip())
        self.work(lambda s, stop: organizer.preview(s, self.project, stop=stop), display)

    def complete(self, report, verb):
        self.home.office.schedule(500)
        text = f"{verb}: {report.count}."
        if report.errors:
            text += f" Pominięto: {report.errors}. {report.detail}"
        self.refresh(text)

    def apply(self):
        selected, root = list(self.plan), self.root
        self.note.setText("Przenoszę dokumenty…")
        self.work(lambda s, stop: organizer.apply(s, self.project, selected, stop=stop, expected_root=root),
                  lambda result: self.complete(result, "Przeniesiono"))

    def undo(self):
        self.note.setText("Przywracam pliki do poprzedniego miejsca…")
        root = self.root
        self.work(lambda s, stop: organizer.undo(s, self.project, expected_root=root, stop=stop), lambda result: self.complete(result, "Przywrócono"))


class HelpDialog(WorkDialog):
    def __init__(self, home, *, choose_source=False, parent=None, query="", exclude=None):
        super().__init__(home)
        if parent is not None:
            self.setParent(parent, self.windowFlags())
        self.choose_source = choose_source
        self.exclude = exclude
        self.selected_entry = None
        self.setWindowTitle("Szukaj w dokumentach" if choose_source else "Znajdź rozwiązanie")
        self.resize(650, 505)
        layout = QVBoxLayout(self)
        layout.addWidget(label("Znajdź fragment do odpowiedzi" if choose_source else "W czym pomóc?", "title"))
        self.controls = QWidget()
        row = QHBoxLayout(self.controls)
        row.setContentsMargins(0, 0, 0, 0)
        self.query = QLineEdit()
        self.query.setAccessibleName("Opisz zadanie")
        self.query.setPlaceholderText("Co chcesz zrobić?")
        row.addWidget(self.query, 1)
        row.addWidget(btn("Szukaj", self.search))
        self.query.returnPressed.connect(self.search)
        layout.addWidget(self.controls)
        self.note = label("Wpisz pytanie, aby znaleźć instrukcję lub fragment swoich dokumentów.")
        layout.addWidget(self.note)
        self.action = btn("", self.perform)
        self.action.hide()
        layout.addWidget(self.action)
        self.list = QListWidget()
        self.list.setAccessibleName("Znalezione fragmenty dokumentów")
        self.list.setWordWrap(True)
        self.list.itemDoubleClicked.connect(lambda _: self.read())
        layout.addWidget(self.list, 1)
        bar = QHBoxLayout()
        layout.addLayout(bar)
        self.open = btn("Czytaj zaznaczone źródło", self.read)
        self.open.setEnabled(False)
        bar.addWidget(self.open)
        if choose_source:
            self.insert = btn("Wstaw zaznaczony fragment", self.select_entry)
            self.insert.setEnabled(False)
            bar.addWidget(self.insert)
        else:
            bar.addWidget(btn("Szukaj w internecie…", self.web))
        bar.addWidget(btn("Zamknij", self.reject))
        self.entries = []
        self.task = None
        self.query.textEdited.connect(self.reset)
        self.query.setFocus()
        if query:
            self.query.setText(query)
            self.search()

    def select_entry(self):
        i = self.list.currentRow()
        if 0 <= i < len(self.entries):
            self.selected_entry = self.entries[i]
            self.accept()

    def reset(self):
        self.action.hide()
        if self.choose_source:
            self.insert.setEnabled(False)
        self.list.clear()
        self.open.setEnabled(False)
        self.entries = []
        self.task = None

    def search(self):
        text = self.query.text().strip()
        self.reset()
        if not text:
            self.note.setText("Najpierw wpisz pytanie.")
            return
        self.note.setText("Szukam w dokumentach projektu…")
        def display(entries):
            entries = [e for e in entries if e.sid != self.exclude]
            self.entries = entries
            self.task = None if self.choose_source else guidance.task_for(text)
            if not self.choose_source:
                self.action.setText(self.task[0] if self.task else "Poproś asystenta o pomoc w tym zadaniu")
                self.action.show()
            message = self.task[1] + "\n" if self.task else ""
            self.note.setText(message + (f"Znalezione dokumenty: {len(entries)}." if entries else
                                         "Brak pasujących fragmentów. Spróbuj podać nazwę pliku lub numer sprawy."))
            for entry in entries:
                self.list.addItem(f"{entry.name} · {entry.label}\n{entry.quote}")
            self.list.setCurrentRow(0)
            self.open.setEnabled(bool(entries))
            if self.choose_source:
                self.insert.setEnabled(bool(entries))
        self.work(lambda s, stop: guidance.find_material(s, self.project, text), display)

    def perform(self):
        if self.task:
            self.home.launch(self.task[2])
        elif not self.choose_source and self.query.text().strip():
            office = self.home.office
            office.prompt.setText(self.query.text().strip())
            self.accept()
            office.execute()

    def read(self):
        i = self.list.currentRow()
        if 0 <= i < len(self.entries):
            e = self.entries[i]
            source_view(self, self.home.office.w.store, self.project, e.sid, e.idx)

    def web(self):
        from wallfice.office import guard
        if guard.offline:return self.note.setText("Tryb offline. Zmień ustawienie w sekcji Prywatność.")
        query, ok = QInputDialog.getText(
            self, "Szukaj w internecie", "Zapytanie wysyłane do wyszukiwarki", text=self.query.text().strip())
        if ok and query.strip():
            if not QDesktopServices.openUrl(QUrl("https://www.google.com/search?" + urlencode({"q": query.strip()}))):
                self.note.setText("Nie udało się otworzyć domyślnej przeglądarki.")


class CommandProgress(WorkDialog):
    def __init__(self, home):
        super().__init__(home)
        self.setWindowTitle("Polecenie projektu")
        self.setMinimumWidth(420)
        layout = QVBoxLayout(self)
        self.controls = QWidget()
        layout.addWidget(self.controls)
        self.note = label("Przygotowuję wynik z dokumentów projektu…")
        layout.addWidget(self.note)
        layout.addWidget(btn("Zamknij", self.reject))
        self.output = None

    def complete(self, output):
        self.output = output
        self.accept()


class Home(QScrollArea):
    def __init__(self, office):
        super().__init__()
        self.office = office
        self.setWidgetResizable(True)
        panel = QWidget()
        panel.setObjectName("simpleHome")
        self.setWidget(panel)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(24, 14, 24, 16)
        layout.setSpacing(8)
        top = QHBoxLayout()
        from PySide6.QtWidgets import QLabel
        heading = QLabel("Co chcesz zrobić?")
        heading.setObjectName("title")
        top.addWidget(heading, 1)
        larger = btn("Większy tekst", lambda: office.w.scale_text(10))
        top.addWidget(larger)
        layout.addLayout(top)
        commands = QHBoxLayout()
        layout.addLayout(commands)
        self.command = QLineEdit()
        self.command.setAccessibleName("Polecenie dla projektu")
        self.command.setPlaceholderText("Co chcesz zrobić?")
        self.command.setClearButtonEnabled(True)
        self.command.returnPressed.connect(self.submit)
        commands.addWidget(self.command, 1)
        run=btn("Wykonaj", self.submit)
        run.setObjectName("primary")
        commands.addWidget(run)
        from .operator import planner
        commands.addWidget(btn("Plan AI",lambda:planner(office,self.command.text())))
        commands.addWidget(btn("Lokalne AI…", self.ai_settings))
        from .daily import Today
        self.today=Today(self)
        layout.addWidget(self.today)
        layout.addWidget(label("Utwórz plik", "paneTitle"))
        docs = QGridLayout()
        layout.addLayout(docs)
        for col, (text, action) in enumerate((("Dokument DOCX","docx"), ("Arkusz XLSX","xlsx"), ("Dokument PDF","pdf"), ("Prezentacja","pptx"))):
            docs.addWidget(self.tile(text, action), 0, col)
        documents = QHBoxLayout()
        layout.addLayout(documents)
        documents.addWidget(btn("Otwórz plik z komputera…", self.open_existing))
        documents.addWidget(btn("Moje zapisane pliki", self.recent))
        documents.addWidget(btn("Przygotuj pakiet oferty…",self.offer_wizard))
        layout.addWidget(label("Praca z dokumentami i pocztą", "paneTitle"))
        tasks = QGridLayout()
        layout.addLayout(tasks)
        for index, (text, action) in enumerate((("Czytaj pocztę i odpowiedz","mail"),
                ("Uporządkuj pliki","sort"), ("Znajdź rozwiązanie","help"), ("Zrób kosztorys","estimate"))):
            tasks.addWidget(self.tile(text, action), index//2, index%2)
        self.summary = label("")
        layout.addWidget(self.summary)
        row = QHBoxLayout()
        layout.addLayout(row)
        row.addWidget(btn("Dodaj folder z dokumentami…", self.folder))
        row.addWidget(btn("Podłącz Gmail…", self.connect_mail))
        row.addWidget(btn("Kalendarz projektu", office.w.calendar_dialog))
        from .relationships import clients,reprice
        from .desktop import Activity
        self.activity_box=Activity(office.w)
        if not getattr(office.w,"tabbed",False):
            row.addWidget(btn("Kontrahenci", lambda:clients(office)))
            row.addWidget(btn("Aktualizuj oferty", lambda:reprice(office)))
        self.recent_box=QWidget()
        recents=QVBoxLayout(self.recent_box)
        recents.setContentsMargins(0,6,0,0)
        recents.addWidget(label("Ostatnio edytowane","paneTitle"))
        self.latest=QHBoxLayout()
        recents.addLayout(self.latest)
        layout.addWidget(self.recent_box)
        layout.addWidget(self.activity_box)
        layout.addStretch()
        layout.addWidget(btn("Więcej narzędzi", lambda: office.pages.setCurrentIndex(1)))

    def show_recent(self,rows):
        from .word_icons import glyph
        while self.latest.count():
            item=self.latest.takeAt(0)
            if item.widget():
                item.widget().hide()
                item.widget().deleteLater()
        from wallfice.office.hub import get
        self.activity_box.reload()
        self.recent_box.setVisible(bool(rows) and get(self.office.w.store,0,"recent","1")=="1")
        for row in rows:
            kind=row["kind"]
            title=row["title"].replace("&","&&")
            button=btn(kind.upper()+"   "+(title[:27]+"…" if len(title)>28 else title),
                       lambda k=kind,i=row["id"]:self.open_saved(k,i))
            button.setToolTip(row["title"]+" · wersja "+str(row["revision"]+1))
            button.setObjectName("recentEntry")
            button.setIcon(glyph("FileText",{"docx":"#23548a","xlsx":"#16694c","pdf":"#9d402b"}.get(kind,"#26394e")))
            self.latest.addWidget(button,1)
        for _ in range(3-len(rows)):self.latest.addStretch(1)

    def offer_wizard(self):
        command,ok=QInputDialog.getText(self,"Wycena i dokumenty","Ilość, przedmiot i opcjonalny folder",
            text="Przygotuj ofertę na 10 palet, dolicz transport i 20% marży")
        if ok and command.strip():
            from wallfice.office.desk_commands import plan
            from .quote import prepare_quote
            task=plan(command)
            if task and task.kind=="estimate":
                return prepare_quote(self.office,command,task)
            else:
                QMessageBox.information(self,"Oferta","Podaj jednoznaczną ilość i jednostkę.")

    def ai_settings(self):
        from .comparison import settings
        settings(self.office.w)

    def submit(self):
        prompt = self.command.text().strip()
        if prompt:
            self.office.prompt.setText(prompt)
            self.office.execute()

    def perform(self, request):
        from wallfice.office.desk_commands import create
        w = self.office.w
        p = w.project
        if request.kind == "calendar":
            w.calendar_dialog()
            return
        if request.kind == "organize":
            rule = organizer.settings(w.store, p)
            if not rule or request.topic == "auto":
                SortDialog(self).exec()
                return
            root = rule["root"]
            action = lambda store, stop: organizer.apply(store, p, expected_root=root, stop=stop)
        else:
            action = lambda store, stop: create(store, p, request, stop)
        progress = CommandProgress(self)
        progress.work(action, progress.complete)
        progress.exec()
        result = progress.output
        progress.deleteLater()
        if result is None or w.project != p:
            return
        if request.kind == "organize":
            self.office.schedule(0)
            QMessageBox.information(self, "Porządkowanie", f"Przeniesiono: {result.count}. Folder: {root}."
                                    + (f" Pominięto: {result.errors}. {result.detail}" if result.errors else "")
                                    + " Ostatnią operację możesz cofnąć w „Uporządkuj pliki”.")
        else:
            self.open_saved(*result)

    def connect_mail(self):
        from .mail_connect import connect
        if connect(self, self.office, self.office.w.project) is not None:
            self.office.refresh()

    def recent(self):
        from .documents import choose
        choose(self,self.office.w)

    def open_saved(self, kind, ident, *, created=False):
        w = self.office.w
        if getattr(w,'tabbed',False) and getattr(w,'dom',None) and not created and not getattr(w,'resuming',False):
            from .opening import Opening
            return Opening(w,kind=kind,ident=ident)
        try:
            if kind=="pptx":
                from .slides import open_deck
                return open_deck(self.office,ident=ident)
            if kind == "xlsx":
                from wallfice.sheets.workspace import Draft
                from .sheet_editor import SheetEditor
                dialog = SheetEditor(self.office, Draft.open(w.store,w.project,ident))
            else:
                from wallfice.editors.files import DocumentDraft
                from .document_editor import WordEditor, PdfEditor
                cls = WordEditor if kind == "docx" else PdfEditor
                draft = DocumentDraft.open(w.store,w.project,kind,ident)
                dialog = cls(self,w.store,w.project,kind,draft=draft)
            from .desktop import present
            present(self.office,dialog)
        except (ValueError,OSError) as exc:
            QMessageBox.warning(self, "Otwórz plik", str(exc))

    def tile(self, text, action):
        b = btn(text, lambda: self.launch(action))
        from .icons import icon
        shape, color = {"docx": ("file","#235a9f"), "xlsx": ("table","#21674e"), "pdf": ("file","#9b3d31"), "pptx": ("file","#623b89"),
                        "mail": ("mail","#27496d"), "sort": ("folder","#27496d"),
                        "help": ("search","#27496d"), "estimate": ("table","#27496d")}[action]
        from .design.icons import TONES, paper
        b.setIcon(paper(action) if action in TONES else icon(shape,color))
        b.setIconSize(QSize(26,26))
        b.setObjectName("homeTile")
        b.setProperty("action",action)
        b.setMinimumHeight(49)
        return b

    def open_existing(self):
        path, _ = QFileDialog.getOpenFileName(self, "Otwórz dokument", "", "Dokumenty (*.docx *.xlsx *.xlsm *.pdf *.pptx)")
        if path:
            self.open_path(path)

    def open_path(self,path,*,pdf_mode=None):
        w=self.office.w
        if getattr(w,'tabbed',False) and getattr(w,'dom',None):
            from .opening import Opening
            return Opening(w,path,pdf_mode)
        kind = Path(path).suffix.lower()[1:]
        if kind in ("xlsx","xlsm"):
            self.office.open_sheet(path=path)
        elif kind=="pptx":
            from .slides import open_deck
            try:open_deck(self.office,path)
            except Exception as exc:QMessageBox.warning(self,"Nie można otworzyć prezentacji",str(exc))
        elif kind in ("docx","pdf"):
            from .document_editor import show
            from wallfice.editors.files import read_file
            try:
                return show(self.office, kind, read_file(path), Path(path).stem, source_path=path, pdf_mode=pdf_mode)
            except (OSError, ValueError) as exc:
                QMessageBox.warning(self, "Otwórz plik", str(exc))

    def folder(self):
        from .first_run import choose_folder
        try:
            if choose_folder(self, self.office.w.store, self.office.w.project) is not None:
                self.office.refresh()
                self.office.schedule(0)
        except (OSError, ValueError) as exc:
            self.summary.setText(str(exc))

    def launch(self, action):
        from . import document_editor, sheet_editor
        if action == "docx":
            from wallfice.editors import word
            document_editor.show(self.office, "docx", word.blank(), "Nowy dokument")
        elif action == "pdf":
            PdfText(self).exec()
        elif action == "pptx":
            from .slides import open_deck
            try:open_deck(self.office)
            except Exception as exc:QMessageBox.warning(self,"Prezentacja",str(exc))
        elif action == "xlsx":
            sheet_editor.show(self.office, fresh=True)
        elif action == "mail":
            self.office.open_inbox()
        elif action == "sort":
            SortDialog(self).exec()
        elif action == "help":
            HelpDialog(self).exec()
        elif action == "schedule":
            self.office.open_automation(2)
        elif action == "estimate":
            sheet_editor.show(self.office, "Zrób kosztorys z ofert projektu", require_rows=False)


class PdfText(QDialog):
    def __init__(self, home):
        super().__init__(home)
        self.home = home
        self.setWindowTitle("Napisz PDF")
        self.resize(640, 490)
        layout = QVBoxLayout(self)
        layout.addWidget(label("Napisz PDF", "title"))
        layout.addWidget(label("Tytuł"))
        self.title = QLineEdit()
        self.title.setAccessibleName("Tytuł PDF")
        layout.addWidget(self.title)
        layout.addWidget(label("Treść"))
        self.body = QPlainTextEdit()
        self.body.setAccessibleName("Treść PDF")
        layout.addWidget(self.body, 1)
        layout.addWidget(btn("Dalej · podgląd i zapis PDF", self.continue_edit))
        self.body.setFocus()

    def reject(self):
        if (self.title.text().strip() or self.body.toPlainText().strip()) and QMessageBox.question(
                self, "Zamknąć bez zapisu?", "Pominąć wpisany tekst?", QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
            return
        super().reject()

    def continue_edit(self):
        from .document_editor import PdfEditor
        from .word_tools import render_pdf
        text = self.body.toPlainText()
        title = self.title.text().strip()
        if not (text.strip() or title):
            self.body.setFocus()
            return
        try:
            html = ("<h1>"+escape(title)+"</h1>" if title else "") + "".join(
                "<p>"+(escape(line) or "<br>")+"</p>" for line in text.splitlines())
            data = render_pdf(html)
            safe_title = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", title)[:100].strip(" .") or "Dokument PDF"
            w = self.home.office.w
            dialog = PdfEditor(self, w.store, w.project, "pdf", data, safe_title)
            self.accept()
            from .desktop import present
            present(self.home.office,dialog)
        except Exception as exc:
            QMessageBox.warning(self, "Dokument PDF", str(exc))
