"""Integration examples for mail → Excel, living expenses, shifts and recurring work."""

from datetime import date, datetime
from email.message import EmailMessage
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from openpyxl import Workbook, load_workbook

from wallfice.office import automation as auto, catalog, roster, sync
from wallfice.readers.files import read_bytes
from wallfice.storage.workspace import Workspace


def send(name, files):
    msg = EmailMessage()
    msg['From'], msg['To'] = ('raporty@example.test', 'biuro@example.test')
    msg['Subject'], msg['Date'] = (name, 'Mon, 7 Dec 2026 10:00:00 +0100')
    msg.set_content('W załączeniu sprzedaż ze sklepów.')
    for label, content in files:
        msg.add_attachment(content, maintype='application', subtype='octet-stream', filename=label)
    return msg.as_bytes()


def invoice(ref, day, value):
    return f'Faktura VAT nr {ref}\nData wystawienia: {day}\nDo zapłaty: {value} PLN\n'.encode()


class Automations(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.base = Path(self.temp.name)
        self.store = Workspace(self.base / 'profil')
        self.p = self.store.new_project('Biuro')
        self.input = self.base / 'zrodla'
        self.input.mkdir()
        catalog.subscribe(self.store.db, self.p, 'folder', str(self.input))
        self.now = datetime(2026, 12, 7, 9)

    def tearDown(self):
        self.store.db.close()
        self.temp.cleanup()

    def update(self):
        src = self.store.db.execute('SELECT * FROM office_inputs').fetchone()
        while sync.folders(self.store, src, lambda: False, lambda _: None):
            pass
        auto.run(self.store, self.p, self.now)

    def output(self, kind, slot='live'):
        r = self.store.db.execute('SELECT * FROM auto_output WHERE project=? AND kind=? AND slot=?', (self.p, kind, slot)).fetchone()
        self.assertIsNotNone(r)
        return auto.output_dir(self.store, self.p) / r['file']

    def test_sales_three_attachments_prior_month_and_repeat(self):
        header = 'Data;Kwota brutto;Waluta;ID transakcji\n'
        csv = lambda *rows: (header + '\n'.join(rows)).encode()
        (self.input / 'pazdziernik.eml').write_bytes(send('Sprzedaż za październik', [('a.csv', csv('2026-10-12;100;PLN;S001'))]))
        book = Workbook()
        ws = book.active
        ws.append(['Data', 'Kwota brutto', 'Waluta', 'ID transakcji'])
        ws.append([datetime(2026, 11, 15), 70, 'PLN', 'S004'])
        data = BytesIO()
        book.save(data)
        first = csv('2026-11-02;50,50;PLN;S002')
        (self.input/"listopad.eml").write_bytes(send("Wysyłam sprzedaż za listopad",[
            ("lodz.csv",first),("gdansk.csv",csv("2026-11-03;39,50;PLN;S003")),("poznan.xlsx",data.getvalue())]))
        self.update()
        path = self.output('sales')
        mtime = path.stat().st_mtime_ns
        book = load_workbook(path, data_only=True)
        try:
            self.assertEqual(book['Podsumowanie']['D6'].value, 160)
            self.assertEqual(book['Podsumowanie']['E6'].value, 100)
            self.assertEqual(book['Podsumowanie']['F6'].value, 60)
            self.assertEqual(book['Podsumowanie']['G6'].value, 0.6)
            self.assertEqual(book['Dane'].max_row, 8)
            self.assertIn('wiersz', book['Dane']['H8'].value)
        finally:
            book.close()
        self.update()
        self.assertEqual(path.stat().st_mtime_ns, mtime)
        (self.input / 'duplikat.eml').write_bytes(send('Jeszcze raz sprzedaż listopad', [('kopia.csv', first)]))
        self.update()
        book = load_workbook(path, data_only=True)
        self.assertEqual(book['Podsumowanie']['D6'].value, 160)
        book.close()

    def test_partial_sales_ambiguous_values_and_different_currencies(self):
        text = 'Data;Sprzedaż;Waluta;ID transakcji\n2026-11-02;20;EUR;1\n2026-11-02;30;PLN;2\n2026-11-02;6;PLN;2\n2026-11-05;?;EUR;3'
        (self.input / 'mail.eml').write_bytes(send('Sprzedaż', [('raport.csv', text.encode())]))
        self.update()
        book = load_workbook(self.output('sales'), data_only=True)
        self.assertEqual(book['Podsumowanie']['B5'].value, 'EUR')
        self.assertEqual(book['Podsumowanie']['D5'].value, 20)
        self.assertEqual(book['Podsumowanie']['E5'].value, 'Brak danych')
        self.assertEqual(book['Do sprawdzenia'].max_row, 7)
        book.close()

    def test_prompt_month_tabs_formulas_chart_and_new_invoice_preserving_edit(self):
        self.assertTrue(auto.cost_command('Zrób mi arkusz kosztów z tych faktur, podziel na miesiące i dodaj wykres'))
        auto.enable_cost(self.store, self.p)
        (self.input / 'A.txt').write_bytes(invoice('FV-01', '21.10.2026', '100,00'))
        self.update()
        path = self.output('cost')
        (self.input / 'B.txt').write_bytes(invoice('FV-02', '03.11.2026', '250,50'))
        self.update()
        self.assertEqual(path, self.output('cost'))
        book = load_workbook(path, data_only=False)
        self.assertTrue({'2026-10', '2026-11'}.issubset(book.sheetnames))
        self.assertEqual(book['2026-11']['D5'].value, 250.5)
        self.assertEqual(book['2026-11']['G5'].value, 'B.txt')
        self.assertTrue(book['Podsumowanie']['D6'].value.startswith('=SUMIFS'))
        self.assertTrue(book['Dane'].tables)
        book.close()
        with ZipFile(path) as z:
            self.assertIn('xl/charts/chart1.xml', z.namelist())
        path.write_bytes(b'manual edits')
        (self.input / 'C.txt').write_bytes(invoice('FV-03', '04.11.2026', '2,50'))
        self.update()
        self.assertNotEqual(path, self.output('cost'))
        self.assertEqual(path.read_bytes(), b'manual edits')

    def test_monday_teaching_restart_backlog_scope_and_idempotence(self):
        for name, day in (('01', '29.11.2026'), ('02', '30.11.2026'), ('03', '06.12.2026'), ('04', '07.12.2026')):
            self.store.ingest(self.p, read_bytes(name + '.txt', invoice('FV-' + name, day, '10,00')))
        rid = auto.add_rule(self.store, self.p, 'Mój tydzień', 'cost', 'week', 0, '08:00', now=datetime(2026, 12, 6, 12))
        self.store.db.close()
        self.store = Workspace(self.base / 'profil')
        auto.run(self.store, self.p, datetime(2026, 12, 14, 9))
        path = self.output('rule', f'{rid}-2026-11-30')
        book = load_workbook(path, data_only=True)
        self.assertEqual({book['Dane'][f'C{r}'].value for r in (5, 6)}, {'FV-02', 'FV-03'})
        self.assertEqual(book['Dane'].max_row, 6)
        book.close()
        later = self.output('rule', f'{rid}-2026-12-07')
        stamp = later.stat().st_mtime_ns
        auto.run(self.store, self.p, datetime(2026, 12, 14, 10))
        self.assertEqual(later.stat().st_mtime_ns, stamp)
        other = self.store.new_project('Osobny')
        auto.run(self.store, other, self.now)
        self.assertFalse(self.store.db.execute('SELECT 1 FROM auto_output WHERE project=?', (other,)).fetchone())

    def test_schedule_absence_candidates_approval_excel_and_limits(self):
        mon = date(2026, 12, 7)
        staff=[["Anna","1","08:00","16:00","8","kasa","",""],["Beata","1","08:00","16:00","8","kasa","",""],
               ["Celina","1","08:00","16:00","8","kasa",str(mon),str(mon)],["Damian","1","08:00","16:00","8","magazyn","",""]]
        roster.configure(self.store, self.p, staff, [['1', '08:00', '16:00', 'kasa', '1']])
        slots = roster.generate(self.store, self.p, mon)
        self.assertEqual(slots[0]['person'], 'Anna')
        original = roster.export(self.store, self.p, mon)
        stamp = original.stat().st_mtime_ns
        roster.set_absence(self.store, self.p, 'Anna', mon)
        people, absent, slots = roster.load(self.store, self.p, mon)
        self.assertFalse(slots[0]['person'])
        self.assertEqual(roster.candidates(people, absent, slots, slots[0]), ['Beata'])
        self.assertEqual(original.stat().st_mtime_ns, stamp)
        with self.assertRaises(ValueError):
            roster.replace(self.store, self.p, mon, slots[0]['key'], 'Celina')
        self.assertEqual(roster.replace(self.store, self.p, mon, slots[0]['key'], 'Beata'), original)
        book = load_workbook(original, data_only=True)
        self.assertEqual(book['Grafik']['F5'].value, 'Beata')
        book.close()
        roster.configure(self.store, self.p, staff, [['1', '08:00', '16:00', 'kasa', '2']])
        self.assertEqual(sum((not s['person'] for s in roster.generate(self.store, self.p, mon))), 1)

    def test_backup_carries_generated_workbooks(self):
        from wallfice.office import backup
        auto.enable_cost(self.store, self.p)
        (self.input / 'A.txt').write_bytes(invoice('FV-01', '21.10.2026', '100,00'))
        self.update()
        original = self.output('cost')
        archive = self.base / 'kopia.zip'
        backup.create(self.store, archive)
        restored = backup.restore(self.base / 'odzyskane', archive)
        self.assertEqual(original.read_bytes(), (restored / original.relative_to(self.store.home)).read_bytes())

    def test_desktop_prompt_workbook_and_rule(self):
        from PySide6.QtCore import QTimer
        from PySide6.QtTest import QTest
        from PySide6.QtWidgets import QApplication, QPushButton
        from wallfice.ui.window import Window
        from wallfice.ui.automation import AutomationDialog
        from time import monotonic
        app = QApplication.instance() or QApplication([])
        window = Window(self.store, dashboard=True, project=self.p)
        window.show()
        (self.input / 'A.txt').write_bytes(invoice('FV-12', '05.12.2026', '99,99'))
        errors = []
        def check():
            dlg = app.activeModalWidget()
            try:
                self.assertIsInstance(dlg, AutomationDialog)
                end = monotonic() + 10
                while not dlg.outputs and monotonic() < end:
                    QTest.qWait(20)
                self.assertEqual(dlg.outputs[0]['kind'], 'cost')
                def press(title):
                    next((b for b in dlg.findChildren(QPushButton) if b.text() == title)).click()
                press('Rób tak zawsze')
                self.assertEqual(dlg.tabs.currentIndex(), 3)
                press('Zapamiętaj raport')
                self.assertEqual(dlg.rules.rowCount(), 1)
            except Exception as exc:
                errors.append(exc)
            dlg.accept()
        QTimer.singleShot(0, check)
        try:
            window.office.prompt.setText('Zrób arkusz kosztów z faktur i wykres')
            window.office.execute()
            if errors:
                raise errors[0]
        finally:
            window.close()
            until = monotonic() + 5
            while window.office.job and monotonic() < until:
                QTest.qWait(20)
            app.processEvents()
