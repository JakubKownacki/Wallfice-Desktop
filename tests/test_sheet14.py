"""Round-trip checks for the native spreadsheet, estimate sources and actual desktop controls."""

from email.message import EmailMessage
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from openpyxl import Workbook, load_workbook
import xlsxwriter
from wallfice.sheets.book import Book, BLANK, blank_bytes, user_value
from wallfice.sheets.workspace import Draft, edit_command, estimate_draft
from wallfice.sheets.estimate import gather, make_estimate
from wallfice.storage.workspace import Workspace

ROOT = Path(__file__).resolve().parents[1]
OFFER = ROOT / 'examples/Kosztorys-0.14/Oferta-remontu-biura.csv'
QUESTION = 'Zrób mi kosztorys remontu biura z ofert w tym projekcie. Oddziel materiały od robocizny.'


class EditorTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.base = Path(self.temp.name)
        self.store = Workspace(self.base / 'profil')
        self.p = self.store.new_project('Biuro')

    def tearDown(self):
        self.store.db.close()
        self.temp.cleanup()

    def test_cost_sources_missing_and_edit_roundtrip(self):
        self.store.import_path(self.p, OFFER)
        draft, _ = estimate_draft(self.store, self.p, QUESTION)
        b = draft.book
        self.assertEqual(b.value('Podsumowanie', 'F5'), 1645)
        self.assertEqual(b.raw('Robocizna', 'J5')[1], OFFER.name)
        self.assertIn('wiersz', b.raw('Robocizna', 'K5')[1])
        self.assertEqual(b.value('Materiały', 'I6'), 'Do uzupełnienia')
        self.assertEqual(b.value('Materiały', 'E6'), '')
        b.set_cells(edit_command(b, 'Podsumowanie', 'zmień ilość malowania na 50 m²'))
        self.assertEqual(b.value('Robocizna', 'E5'), 1750)
        self.assertEqual(b.value('Podsumowanie', 'F5'), 1995)
        b.history()
        self.assertEqual(b.value('Robocizna', 'E5'), 1400)
        b.history(True)
        out = self.base / 'gotowy.xlsx'
        b.export(out)
        external = load_workbook(out, data_only=True)
        self.assertEqual(external['Podsumowanie']['F5'].value, 1995)
        external.close()
        again = Book(out.read_bytes())
        again.set_cells({('Robocizna', 'B5'): user_value('60')})
        self.assertEqual(again.value('Robocizna', 'E5'), 2100)
        self.assertTrue(again.raw('Robocizna', 'E5')[1].startswith('=IF'))

    def test_project_scope_mail_attachment_dedup_and_alternatives(self):
        self.store.import_path(self.p, OFFER)
        msg = EmailMessage()
        msg['Subject'] = 'Oferta remontu biura'
        msg.set_content('Przesyłam załącznik.')
        msg.add_attachment(OFFER.read_bytes(), maintype='application', subtype='octet-stream', filename=OFFER.name)
        path = self.base / 'oferta.eml'
        path.write_bytes(msg.as_bytes())
        self.store.import_path(self.p, path)
        self.assertEqual(len(gather(self.store, self.p, QUESTION)), 3)
        new = self.base / 'Nowa-oferta-remontu-biura.csv'
        new.write_bytes(OFFER.read_bytes().replace(b';35;', b';45;'))
        self.store.import_path(self.p, new)
        rows = gather(self.store, self.p, QUESTION)
        self.assertEqual(len(rows), 6)
        self.assertTrue(all((r['include'] == 'Wybierz' for r in rows)))
        b = Book(make_estimate(rows))
        self.assertEqual(b.value('Podsumowanie', 'F5'), 0)
        b.set_cells({('Robocizna', 'H5'): user_value('Tak')})
        self.assertEqual(b.value('Podsumowanie', 'F5'), 1400)
        self.assertFalse(gather(self.store, self.store.new_project('Inny'), QUESTION))

    def test_plain_offer_quantity_and_multiple_currency_groups(self):
        f = self.base / 'Oferta-remontu-biura.txt'
        f.write_text('Robocizna\nMalowanie recepcji: 40 m² × 35 zł/m² netto\nMontaż lamp: 2 szt. × 80 EUR/szt. brutto\nMateriały\nFarba: 10 l · do wyceny\n', encoding='utf-8')
        self.store.import_path(self.p, f)
        rows = gather(self.store, self.p, QUESTION)
        self.assertEqual([(x['qty'], x['price']) for x in rows], [(40, 35), (2, 80), (10, None)])
        b = Book(make_estimate(rows))
        self.assertEqual({(b.value("Podsumowanie","A"+str(i)),b.value("Podsumowanie","F"+str(i))) for i in [5,6]},
                         {("EUR",160),("PLN",1400)})

    def test_manual_positions_extend_totals_and_add_currency(self):
        from wallfice.sheets.estimate import add_position
        b = Book(make_estimate([]))
        for i in range(23):
            edit, row = add_position(b, 'Materiały', f'Farba {i}', '2', 'l', '10,50', 'EUR', 'netto')
            b.set_cells(edit)
        self.assertGreater(row, 24)
        self.assertEqual(b.value('Podsumowanie', 'F6'), 483)
        b.history()
        self.assertEqual(b.value('Podsumowanie', 'F6'), 462)

    def test_formula_crosssheet_errors_local_names_and_export_new_tab(self):
        b = Book(blank_bytes())
        first = 'Arkusz 1'
        b.add_sheet('Łódź')
        b.set_cells({(first,"A1"):user_value("20,5"),(first,"A2"):user_value("4"),
                     ("Łódź","C1"):user_value("=SUMA('Arkusz 1'!$A$1:A2)*2"),
                     ("Łódź","C2"):user_value('=JEŻELI(C1>10;ZAOKR(C1/3;2);0)'),
                     ("Łódź","D2"):user_value("=1/0"),("Łódź","B5"):user_value("=B6"),
                     ("Łódź","B6"):user_value("=B5")})
        self.assertEqual(b.display('Łódź', 'C1'), '49')
        self.assertEqual(b.display('Łódź', 'C2'), '16,33')
        self.assertEqual(b.display("Łódź","D2"),"#DIV/0!")
        self.assertEqual(b.display("Łódź","B5"),"#CYCLE!")
        out = self.base / 'formuly.xlsx'
        b.export(out)
        wb = load_workbook(out, data_only=True)
        self.assertEqual(wb['Łódź']['C1'].value, 49)
        wb.close()
        b.history()
        b.history()
        self.assertNotIn('Łódź', b.sheets)
        b.history(True)
        self.assertIn('Łódź', b.sheets)

    def test_original_chart_table_and_unknown_formula_survive_cell_edit(self):
        path = self.base / 'raport.xlsx'
        with xlsxwriter.Workbook(path) as wb:
            ws = wb.add_worksheet('Dane')
            ws.add_table('A1:B3', {'columns': [{'header': 'Miesiąc'}, {'header': 'Wynik'}]})
            ws.write_row('A2', ['Maj', 123])
            ws.write_formula('B3', '=AVERAGEA(B2,177)', None, 150)
            chart = wb.add_chart({'type': 'column'})
            chart.add_series({'values': '=Dane!$B$2:$B$3'})
            ws.insert_chart('E1', chart)
        before = path.read_bytes()
        b = Book(before)
        self.assertTrue(b.extended)
        self.assertIn('zapisane', b.display('Dane', 'B3'))
        with self.assertRaises(ValueError):
            b.set_cells({('Dane', 'B1'): user_value('X')})
        b.set_cells({('Dane', 'B2'): user_value('321')})
        target = self.base / 'kopia.xlsx'
        b.export(target)
        self.assertEqual(path.read_bytes(), before)
        with ZipFile(path) as a, ZipFile(target) as z:
            self.assertEqual(z.testzip(), None)
            for name in a.namelist():
                if name.startswith(('xl/charts/', 'xl/tables/', 'xl/drawings/')):
                    self.assertEqual(a.read(name), z.read(name))
        wb = load_workbook(target)
        self.assertEqual(wb['Dane']['B3'].value, '=AVERAGEA(B2,177)')
        self.assertEqual(wb['Dane']['B2'].value, 321)
        wb.close()

    def test_draft_recovery_parallel_edits_and_archive(self):
        from wallfice.office import backup
        draft = Draft.create(self.store, self.p, 'Próba', blank_bytes())
        other = Draft.open(self.store, self.p, draft.id)
        draft.book.add_sheet('Nowa')
        draft.book.set_cells({('Nowa', 'C5'): user_value('117')})
        draft.save()
        other.book.set_cells({('Arkusz 1', 'A1'): user_value('10')})
        other.save()
        self.assertNotEqual(draft.id, other.id)
        path = self.base / 'backup.zip'
        backup.create(self.store, path)
        restored = Workspace(backup.restore(self.base / 'odtworzone', path))
        try:
            self.assertEqual(Draft.open(restored, self.p, draft.id).book.value('Nowa', 'C5'), 117)
            self.assertEqual(Draft.open(restored, self.p, other.id).book.value('Arkusz 1', 'A1'), 10)
            with self.assertRaises(ValueError):
                Draft.open(restored, self.p + 1, draft.id)
        finally:
            restored.db.close()

    def test_desktop_command_edit_copy_undo_download_and_reopen(self):
        from PySide6.QtCore import QEvent, QItemSelection, QItemSelectionModel, QTimer, Qt
        from PySide6.QtGui import QKeyEvent
        from PySide6.QtTest import QTest
        from PySide6.QtWidgets import QApplication, QFileDialog, QPushButton
        from wallfice.ui.window import Window
        from wallfice.ui.sheet_editor import SheetEditor
        app = QApplication.instance() or QApplication([])
        self.store.import_path(self.p, OFFER)
        window = Window(self.store, dashboard=True, project=self.p)
        window.show()
        window.office.timer.stop()
        errors = []
        target = self.base / 'Kosztorys test.xlsx'
        def key(widget, keycode, mod=Qt.NoModifier, text=''):
            for typ in (QEvent.KeyPress, QEvent.KeyRelease):
                QApplication.sendEvent(widget, QKeyEvent(typ, keycode, mod, text))
        def check():
            dlg = app.activeModalWidget()
            try:
                self.assertIsInstance(dlg, SheetEditor)
                dlg.prompt.setText('zmień ilość malowania na 50')
                QTest.keyClick(dlg.prompt, Qt.Key_Return)
                view, name, _ = dlg.current()
                self.assertEqual(name, 'Robocizna')
                self.assertEqual(dlg.book.value(name, 'E5'), 1750)
                view.selectionModel().select(QItemSelection(view.model().index(4, 0), view.model().index(4, 4)), QItemSelectionModel.ClearAndSelect)
                key(view, Qt.Key_C, Qt.ControlModifier)
                dlg.focus_cell(name, 'A8')
                key(view, Qt.Key_V, Qt.ControlModifier)
                self.assertIn('B8', dlg.book.raw(name, 'E8')[1])
                self.assertEqual(dlg.book.value(name, 'E8'), 1750)
                key(view, Qt.Key_Z, Qt.ControlModifier)
                self.assertEqual(dlg.book.raw(name, 'A8'), BLANK)
                dlg.focus_cell(name, 'D5')
                dlg.formula.setFocus()
                dlg.formula.selectAll()
                key(dlg.formula, Qt.Key_3, text='3')
                key(dlg.formula, Qt.Key_6, text='6')
                with patch.object(QFileDialog, 'getSaveFileName', return_value=(str(target), '')):
                    next((b for b in dlg.findChildren(QPushButton) if b.text() == 'Zapisz jako…')).click()
                self.assertTrue(target.is_file(), dlg.status.text())
                self.assertEqual(Book(target.read_bytes()).value(name, 'E5'), 1800)
                draft = Draft.open(self.store, self.p, dlg.draft.id)
                self.assertEqual(draft.book.value(name, 'E5'), 1800)
                with patch.object(QFileDialog, 'getOpenFileName', return_value=(str(target), '')):
                    dlg.open_file()
                self.assertEqual(dlg.book.value(name, 'E5'), 1800)
            except Exception as exc:
                errors.append(exc)
            dlg.accept()
        QTimer.singleShot(0, check)
        try:
            window.office.prompt.setText(QUESTION)
            window.office.execute()
            if errors:
                raise errors[0]
        finally:
            window.close()
            app.processEvents()
