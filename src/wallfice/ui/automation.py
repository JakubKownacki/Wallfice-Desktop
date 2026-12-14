"""Sales, cost sheets, approved rota changes and recurring reports in one project."""

from datetime import date, timedelta
from pathlib import Path
import shutil
import sqlite3

from PySide6.QtCore import QDate, Qt, QTime, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QAbstractItemView, QComboBox, QDateEdit, QDialog, QFileDialog, QHBoxLayout, QInputDialog,
    QLineEdit, QMessageBox, QTabWidget, QTableWidget, QTableWidgetItem, QTimeEdit, QVBoxLayout, QWidget,
)
from wallfice.office import automation as auto, roster
from .results import btn, label


def grid(headers, editable=False):
    table = QTableWidget(0, len(headers))
    table.setHorizontalHeaderLabels(headers)
    table.setSelectionBehavior(QAbstractItemView.SelectRows)
    if not editable:
        table.setEditTriggers(QAbstractItemView.NoEditTriggers)
    table.horizontalHeader().setStretchLastSection(True)
    return table


def fill(table, rows):
    table.setRowCount(len(rows))
    for i, values in enumerate(rows):
        for j, value in enumerate(values):
            table.setItem(i, j, QTableWidgetItem(str(value)))
    table.resizeColumnsToContents()
    for col in range(table.columnCount()):
        table.setColumnWidth(col, min(350, max(63, table.columnWidth(col))))


def append(table, values):
    row = table.rowCount()
    table.insertRow(row)
    for col, value in enumerate(values):
        table.setItem(row, col, QTableWidgetItem(value))
    table.setCurrentCell(row, 0)
    table.editItem(table.item(row, 0))


def cells(table):
    return [[table.item(i,j).text() if table.item(i,j) else "" for j in range(table.columnCount())]
            for i in range(table.rowCount())]


class AutomationDialog(QDialog):
    def __init__(self, office, tab=0, kind='cost', topic=''):
        super().__init__(office.w)
        self.office, self.store, self.p = (office, office.w.store, office.w.project)
        self.setWindowTitle('Automatyzacje')
        self.resize(990, 650)
        lay = QVBoxLayout(self)
        self.tabs = QTabWidget()
        lay.addWidget(self.tabs)
        self.note = label('')
        lay.addWidget(self.note)
        self.outputs_tab()
        self.team_tab()
        self.week_tab()
        self.rule_tab(kind, topic)
        lay.addWidget(btn('Zamknij', self.accept), 0, Qt.AlignRight)
        self.tabs.setCurrentIndex(tab)
        self.refresh_outputs()
        self.refresh_week()
        self.refresh_rules()
        office.sync_finished.connect(self.background_done)
        if not office.job:office.schedule(0)
        from PySide6.QtCore import QTimer
        self.progress_timer=QTimer(self)
        self.progress_timer.setInterval(120)
        self.progress_timer.timeout.connect(self.refresh_progress)
        self.progress_timer.start()

    def refresh_progress(self):
        job=self.office.job
        if not job:return
        if job.isRunning():
            self.note.setText("Aktualizuję zestawienia · "+self.office.state.text())
            # Bound the GUI wait and let the Python reporting thread finish its current write.
            job.wait(2)
        else:self.progress_timer.stop()

    def page(self, title):
        widget = QWidget()
        self.tabs.addTab(widget, title)
        return QVBoxLayout(widget)

    def line(self, layout, *items):
        bar = QHBoxLayout()
        for item in items:
            if isinstance(item, tuple):
                text, fn = item
                item = btn(text, lambda func=fn: self.act(func))
            bar.addWidget(item)
        bar.addStretch()
        layout.addLayout(bar)

    def act(self, fn):
        try:
            fn()
        except (ValueError,OSError,sqlite3.Error) as exc:
            self.note.setText(str(exc))

    def background_done(self):
        if self.note.text().startswith("Aktualizuję"):self.note.setText("Zestawienia zaktualizowane.")
        self.refresh_outputs()
        self.refresh_rules()
        if 'wymaga uwagi' in self.office.state.text().lower():
            self.note.setText(self.office.state.text())

    def outputs_tab(self):
        lay = self.page('Arkusze z poczty i plików')
        lay.addWidget(label('Mail o sprzedaży z tabelami CSV lub XLSX uruchamia raport z porównaniem miesięcy. Arkusz kosztów aktualizuje się po odczytaniu kolejnych faktur.'))
        self.files = grid(['Arkusz XLSX', 'Zakres i stan'])
        lay.addWidget(self.files)
        self.files.cellDoubleClicked.connect(lambda *_: self.act(self.internal_sheet))
        self.line(lay,("Utwórz arkusz kosztów",self.start_cost),("Edytuj w Wallfice",self.internal_sheet),
                  ("Zapisz kopię…",self.copy_file),("Rób tak zawsze",self.teach_selected))
        self.line(lay, ('Foldery i Gmail', self.office.connections), ('Sprawdź nowe dane', lambda: self.office.schedule(0)))

    def start_cost(self):
        auto.enable_cost(self.store, self.p)
        self.office.schedule(0)
        self.note.setText('Arkusz kosztów pojawi się po odczytaniu danych projektu.')

    def refresh_outputs(self):
        old = self.selected_output()
        self.outputs = list(self.store.db.execute('SELECT * FROM auto_output WHERE project=? ORDER BY rowid DESC', (self.p,)))
        fill(self.files, [(r['file'], r['note']) for r in self.outputs])
        if self.outputs:
            pos = next((i for i, r in enumerate(self.outputs) if old and r['file'] == old['file']), 0)
            self.files.selectRow(pos)

    def selected_output(self):
        i = self.files.currentRow()
        rows = getattr(self, 'outputs', [])
        return rows[i] if 0 <= i < len(rows) else None

    def current_file(self):
        r = self.selected_output()
        if not r:
            raise ValueError('Najpierw wybierz wygenerowany arkusz.')
        path = auto.output_dir(self.store, self.p) / Path(r['file']).name
        if not path.is_file():
            raise ValueError('Plik jest niedostępny. Odśwież dane lub wygeneruj go ponownie.')
        return path

    def internal_sheet(self):
        self.office.open_sheet(path=self.current_file())

    def open_file(self):
        if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.current_file()))):
            raise OSError('System nie otworzył arkusza. Możesz zapisać jego kopię.')

    def copy_file(self):
        src = self.current_file()
        path, _ = QFileDialog.getSaveFileName(self, 'Zapisz kopię arkusza', src.name, 'Arkusz (*.xlsx)')
        if path and Path(path).resolve() != src.resolve():
            shutil.copyfile(src, path)

    def teach_selected(self):
        row = self.selected_output()
        if not row or row['kind'] not in auto.TITLES:
            raise ValueError('Wybierz arkusz kosztów albo sprzedaży, aby powtarzać ten raport.')
        self.kind.setCurrentIndex(self.kind.findData(row['kind']))
        self.tabs.setCurrentIndex(3)

    def team_tab(self):
        lay = self.page('Zespół i godziny')
        lay.addWidget(label('Dostępność pracowników · dni od 1 (poniedziałek) do 7 (niedziela), np. 1-5 lub 1,3. Urlop wpisz jako RRRR-MM-DD. Gwiazdka oznacza dowolną rolę.'))
        self.staff = grid(['Pracownik', 'Dni', 'Od', 'Do', 'Limit h/tydz.', 'Role', 'Urlop od', 'Urlop do'], True)
        lay.addWidget(self.staff)
        self.line(lay, ('Dodaj osobę', lambda: append(self.staff, roster.EMPLOYEE)), ('Usuń osobę', lambda: self.remove(self.staff)))
        lay.addWidget(label('Godziny otwarcia i obsada każdej zmiany'))
        self.shifts = grid(['Dni', 'Od', 'Do', 'Rola', 'Liczba osób'], True)
        lay.addWidget(self.shifts)
        self.line(lay, ('Dodaj zmianę', lambda: append(self.shifts, roster.SHIFT)), ('Usuń zmianę', lambda: self.remove(self.shifts)), ('Zapisz zespół i zmiany', self.save_team))
        staff, shifts = roster.config(self.store, self.p)
        fill(self.staff, staff)
        fill(self.shifts, shifts or [roster.SHIFT])

    def remove(self, table):
        if table.currentRow() >= 0:
            table.removeRow(table.currentRow())

    def save_team(self):
        roster.configure(self.store, self.p, cells(self.staff), cells(self.shifts))
        self.refresh_week()
        self.note.setText('Zapisano dostępność i wymaganą obsadę.')

    def week_tab(self):
        lay = self.page('Grafik pracy')
        self.day = QDateEdit(QDate.currentDate())
        self.day.setCalendarPopup(True)
        self.day.setDisplayFormat('dd.MM.yyyy')
        self.line(lay,label("Tydzień obejmujący"),self.day,("Ułóż grafik",self.generate),
                  ("Zgłoś wolne",lambda:self.absence(True)),("Cofnij wolne",lambda:self.absence(False)))
        self.week_info = label('')
        lay.addWidget(self.week_info)
        self.plan = grid(['Data', 'Dzień', 'Od', 'Do', 'Rola', 'Obsada'])
        lay.addWidget(self.plan)
        self.plan.currentCellChanged.connect(self.update_choices)
        self.choices = QComboBox()
        self.line(lay, self.choices, ('Zatwierdź zastępstwo i zaktualizuj arkusz', self.approve), ('Zapisz grafik XLSX', self.export_week))
        self.day.dateChanged.connect(self.refresh_week)

    def monday(self):
        value = date.fromisoformat(self.day.date().toString('yyyy-MM-dd'))
        return value - timedelta(days=value.weekday())

    def refresh_week(self, *_):
        self.people, self.absent, self.slots = roster.load(self.store, self.p, self.monday())
        self.plan.blockSignals(True)
        old = self.plan.currentRow()
        fill(self.plan, [(s['date'], roster.DAYS[s['day']], s['start'], s['end'], s['role'], s['person'] or 'BRAK OBSADY') for s in self.slots])
        if self.slots:
            self.plan.selectRow(min(max(0, old), len(self.slots) - 1))
        self.plan.blockSignals(False)
        self.week_info.setText(f"Tydzień od {self.monday()} · luki w obsadzie: {sum(not s['person'] for s in self.slots)}."
                               if self.slots else "Wpisz pracowników i godziny w zakładce Zespół i godziny.")
        self.update_choices()

    def update_choices(self, *_):
        self.choices.clear()
        i = self.plan.currentRow()
        if 0 <= i < len(self.slots):
            s = self.slots[i]
            self.choices.addItems([n for n in roster.candidates(self.people, self.absent, self.slots, s) if n != s['person']])

    def generate(self):
        roster.generate(self.store, self.p, self.monday())
        self.export_week()

    def export_week(self):
        path = roster.export(self.store, self.p, self.monday())
        self.refresh_week()
        self.refresh_outputs()
        self.note.setText('Zapisano ' + path.name + ' w zakładce Arkusze z poczty i plików.')

    def absence(self, value):
        if not self.people:
            raise ValueError('Najpierw zapisz zespół.')
        i = self.plan.currentRow()
        selected = self.slots[i] if 0 <= i < len(self.slots) else None
        day = date.fromisoformat(selected['date']) if selected else self.monday()
        names = [p['name'] for p in self.people]
        idx = names.index(selected['person']) if selected and selected['person'] in names else 0
        name, ok = QInputDialog.getItem(self, 'Nieobecność', f'Pracownik · {day}', names, idx, False)
        if ok:
            roster.set_absence(self.store, self.p, name, day, value)
            self.refresh_week()
            self.note.setText('Zmieniono dostępność. Wybierz lukę w grafiku, żeby zobaczyć możliwe zastępstwa.')

    def approve(self):
        i = self.plan.currentRow()
        if i < 0 or not self.choices.currentText():
            raise ValueError('Brak dostępnego zastępstwa dla wybranej zmiany.')
        path = roster.replace(self.store, self.p, self.monday(), self.slots[i]['key'], self.choices.currentText())
        self.refresh_week()
        self.refresh_outputs()
        self.note.setText('Zatwierdzono zastępstwo. Zaktualizowany arkusz: ' + path.name)

    def rule_tab(self, kind, topic):
        lay = self.page('Rób tak zawsze')
        lay.addWidget(label('Powtórz ten sam raport za poprzedni dzień, tydzień od poniedziałku do niedzieli lub miesiąc. Po uruchomieniu Wallfice nadrobi zaległe terminy.'))
        self.rule_name = QLineEdit('Raport okresowy')
        self.kind = QComboBox()
        for k, title in auto.TITLES.items():
            self.kind.addItem(title, k)
        self.kind.setCurrentIndex(max(0, self.kind.findData(kind)))
        self.topic = QLineEdit(topic)
        self.topic.setPlaceholderText('Opcjonalny temat faktur')
        self.kind.currentIndexChanged.connect(lambda *_: self.topic.setEnabled(self.kind.currentData() == 'cost'))
        self.topic.setEnabled(kind == 'cost')
        self.line(lay, label('Nazwa'), self.rule_name, self.kind, self.topic)
        self.cadence = QComboBox()
        for k, title in (('week', 'Co tydzień'), ('fortnight', 'Co dwa tygodnie'), ('day', 'Codziennie'), ('month', 'Pierwszego dnia miesiąca')):
            self.cadence.addItem(title, k)
        self.weekday = QComboBox()
        self.weekday.addItems(['poniedziałek', 'wtorek', 'środa', 'czwartek', 'piątek', 'sobota', 'niedziela'])
        self.clock = QTimeEdit(QTime(8, 0))
        self.clock.setDisplayFormat('HH:mm')
        self.cadence.currentIndexChanged.connect(lambda *_: self.weekday.setEnabled(self.cadence.currentData() in ('week','fortnight')))
        self.line(lay, self.cadence, self.weekday, self.clock, ('Zapamiętaj raport', self.save_rule))
        self.rules = grid(['Nazwa', 'Rodzaj raportu', 'Następne wykonanie', 'Stan'])
        lay.addWidget(self.rules)
        self.line(lay, ('Wstrzymaj / wznów', self.toggle_rule))

    def save_rule(self):
        auto.add_rule(self.store,self.p,self.rule_name.text(),self.kind.currentData(),self.cadence.currentData(),
                      self.weekday.currentIndex(),self.clock.time().toString("HH:mm"),self.topic.text())
        self.refresh_rules()
        self.office.schedule(0)
        self.note.setText('Zapamiętano raport. Termin widać w tabeli.')

    def refresh_rules(self):
        self.rule_rows = list(self.store.db.execute('SELECT * FROM auto_rule WHERE project=? ORDER BY id', (self.p,)))
        fill(self.rules,[(r["name"],auto.TITLES[r["kind"]],r["next_due"][:16].replace("T"," "),
                          "Włączony" if r["enabled"] else "Wstrzymano") for r in self.rule_rows])
        if self.rule_rows and self.rules.currentRow() < 0:
            self.rules.selectRow(0)

    def toggle_rule(self):
        i = self.rules.currentRow()
        if i >= 0:
            rule=self.rule_rows[i]
            connected=self.store.db.execute("SELECT id FROM hub_rule WHERE project=? AND kind='weekly' AND config=?",(self.p,str(rule['id']))).fetchone()
            if connected:
                from wallfice.office.operator import toggle
                toggle(self.store,self.p,connected[0])
            else:
                with self.store.db:
                    self.store.db.execute("BEGIN IMMEDIATE")
                    if not rule['enabled'] and self.store.db.execute("SELECT 1 FROM auto_rule WHERE project=? AND kind=? AND cadence=? AND weekday=? AND clock=? AND topic=? AND enabled=1",
                        (self.p,rule["kind"],rule["cadence"],rule["weekday"],rule["clock"],rule["topic"])).fetchone():
                        raise ValueError("Ten harmonogram już działa.")
                    self.store.db.execute('UPDATE auto_rule SET enabled=1-enabled WHERE id=? AND project=?', (rule['id'], self.p))
            self.refresh_rules()
            self.office.schedule(0)
