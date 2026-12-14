from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from openpyxl import Workbook, load_workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.styles import Font
from PySide6.QtCore import QEvent, QPointF, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QApplication, QFileDialog, QWidget

from wallfice.sheets import appearance, advanced, grid_actions
from wallfice.sheets.book import Book, blank_bytes, user_value
from wallfice.sheets.insert import insert
from wallfice.sheets.workspace import Draft
from wallfice.storage.workspace import Workspace
from wallfice.ui import excel_desktop, sheet_ribbon
from wallfice.ui.sheet_editor import SheetEditor


class Sheet17(unittest.TestCase):
    def setUp(self):
        self.home = TemporaryDirectory()
        self.path = Path(self.home.name)
        self.store = Workspace(self.path/'profil')
        self.project = self.store.new_project('Biuro')
        self.app = QApplication.instance() or QApplication([])
        self.parent = QWidget()
        self.parent.store,self.parent.project = self.store,self.project
        self.draft = Draft.create(self.store,self.project,'Arkusz',blank_bytes())
        self.e = SheetEditor(SimpleNamespace(w=self.parent),self.draft)
        self.e.show()
        self.app.processEvents()
        self.name = self.e.current()[1]

    def tearDown(self):
        self.e.close()
        self.parent.close()
        self.store.db.close()
        self.home.cleanup()

    def edit(self,values):
        self.e.edit({(self.name,addr):user_value(v) for addr,v in values.items()})

    def test_format_clipboard_range_shortcuts_download_and_project_reopen(self):
        e = self.e
        self.edit({'B2':'12','C2':'=B2*2'})
        e.addr.setText('B2:C2')
        e.jump()
        for prop,value in [('family','Arial'),('size',14),('bold',True),('italic',True),('underline',True),
                           ('fill','#d0f0ca'),('ink','#165630'),('align','center'),('number','0.00'),('edges',True)]:
            e.ribbon.format(prop,value)
            self.assertEqual(sheet_ribbon.bounds(e),(2,2,2,3))
        self.assertIn('36',e.stats.text())
        view = e.current()[0]
        self.assertTrue(view.model().data(view.model().index(1,1),Qt.FontRole).bold())
        self.assertEqual(view.model().data(view.model().index(1,1),Qt.BackgroundRole).name(),'#d0f0ca')
        e.copy()
        e.focus_cell(self.name,'D8')
        e.paste()
        self.assertEqual(e.book.raw(self.name,'E8')[1],'=D8*2')
        self.assertTrue(e.book.appearance(self.name,'E8')['bold'])
        e.history(False)
        self.assertIsNone(e.book.value(self.name,'E8'))
        self.assertFalse(e.book.appearance(self.name,'E8')['bold'])
        e.history(True)
        out = self.path/'wynik.xlsx'
        with patch.object(QFileDialog,'getSaveFileName',return_value=(str(out),'')):
            e.download_button.click()
        ws = load_workbook(out).active
        cell = ws['E8']
        self.assertEqual((cell.font.name,cell.font.sz,cell.font.bold,cell.font.italic,cell.font.underline),
                         ('Arial',14,True,True,'single'))
        self.assertEqual((cell.fill.fgColor.rgb,cell.font.color.rgb,cell.border.top.style,cell.alignment.horizontal),
                         ('FFD0F0CA','FF165630','thin','center'))
        self.assertEqual((cell.number_format,cell.value),('0.00','=D8*2'))
        self.assertEqual(load_workbook(out,data_only=True).active['E8'].value,24)
        again = Draft.open(self.store,self.project,e.draft.id)
        self.assertEqual(again.book.appearance(self.name,'E8')['fill'],'#D0F0CA')

    def test_drag_fill_handle_autosum_stats_and_relative_formula(self):
        self.edit({'B2':'2','B3':'4','C2':'=B2*$B$2'})
        e = self.e
        view = e.current()[0]
        sheet_ribbon.select(view,(2,2,3,2))
        self.app.processEvents()
        handle = view.handle((2,2,3,2)).center()
        dest = view.visualRect(view.model().index(5,1)).center()
        for typ,p,button,held in [(QEvent.MouseButtonPress,handle,Qt.LeftButton,Qt.LeftButton),
                                  (QEvent.MouseMove,dest,Qt.NoButton,Qt.LeftButton),
                                  (QEvent.MouseButtonRelease,dest,Qt.LeftButton,Qt.NoButton)]:
            event = QMouseEvent(typ,QPointF(p),QPointF(view.viewport().mapToGlobal(p)),button,held,Qt.NoModifier)
            QApplication.sendEvent(view.viewport(),event)
        self.assertEqual([e.book.value(self.name,'B'+str(i)) for i in range(2,7)],[2,4,6,8,10])
        self.assertIn('30',e.stats.text())
        e.ribbon.sum()
        self.assertEqual(e.book.raw(self.name,'B7')[1],'=SUM(B2:B6)')
        sheet_ribbon.select(view,(2,3,6,3))
        e.ribbon.fill(True)
        self.assertEqual(e.book.raw(self.name,'C6')[1],'=B6*$B$2')
        self.assertEqual(e.book.value(self.name,'C6'),20)
        e.history(False)
        self.assertIsNone(e.book.value(self.name,'C6'))
        e.focus_cell(self.name,'B7')
        with self.assertRaises(ValueError):
            e.ribbon.sum()

    def test_resize_export_reopens_saved_column_and_row(self):
        e = self.e
        e.current()[0].horizontalHeader().save_size(2,225)
        e.current()[0].verticalHeader().save_size(3,52)
        out = self.path/'dimensions.xlsx'
        e.book.export(out)
        ws = load_workbook(out).active
        self.assertAlmostEqual(ws.column_dimensions['C'].width,30)
        self.assertAlmostEqual(ws.row_dimensions[4].height,39)
        self.assertEqual(e.current()[0].columnWidth(2),225)
        self.assertEqual(e.current()[0].rowHeight(3),52)
        e.history(False)
        self.assertEqual(e.current()[0].columnWidth(2),225)
        self.assertNotEqual(e.current()[0].rowHeight(3),52)

    def test_insert_updates_other_sheet_absolute_and_quoted_text(self):
        w = Workbook()
        tab = w.active
        tab.title = 'Moje dane'
        tab['B3'] = 7
        tab['B3'].font = Font(bold=True)
        tab['B4'] = 2
        tab.merge_cells('D2:E3')
        tab.freeze_panes = 'B4'
        other = w.create_sheet('Wynik')
        other['A1'] = '=SUM(\'Moje dane\'!$B$3:B4)'
        other['B1'] = '="B3"'
        b = BytesIO()
        w.save(b)
        book = Book(b.getvalue())
        book.replace_package(insert(book,'Moje dane','row',3))
        book.replace_package(insert(book,'Moje dane','col',2))
        ws = load_workbook(BytesIO(advanced.baked(book)))
        self.assertEqual(ws['Wynik']['A1'].value,"=SUM('Moje dane'!$C$4:C5)")
        self.assertEqual(ws['Wynik']['B1'].value,'="B3"')
        self.assertTrue(ws['Moje dane']['C4'].font.bold)
        self.assertEqual(ws['Moje dane']['C4'].value,7)
        self.assertIn('E2:F4',str(ws['Moje dane'].merged_cells))
        self.assertEqual(book.value('Wynik','A1'),9)
        book.history()
        book.history()
        self.assertEqual(book.raw('Moje dane','B3')[1],7)

    def test_chart_bytes_unchanged_and_protected_format_atomic(self):
        w = Workbook()
        tab = w.active
        tab['B2'] = 11
        chart = BarChart()
        chart.add_data(Reference(tab,min_col=2,min_row=2,max_row=2))
        tab.add_chart(chart,'D1')
        tab.merge_cells('B4:C4')
        stream = BytesIO()
        w.save(stream)
        data = stream.getvalue()
        book = Book(data)
        updated = appearance.format_range(book,tab.title,(2,2,2,2),'bold',True)
        with ZipFile(BytesIO(data)) as old,ZipFile(BytesIO(updated)) as new:
            for name in old.namelist():
                if name.startswith(('xl/charts/','xl/drawings/')):
                    self.assertEqual(old.read(name),new.read(name))
        with self.assertRaises(ValueError):
            appearance.format_range(book,tab.title,(4,2,4,3),'bold',True)
        self.assertEqual(book.data,data)
        with self.assertRaises(ValueError):
            insert(book,tab.title,'col',1)

    def test_formula_bar_localization_roundtrip(self):
        from wallfice.ui.sheet_editor import raw_text
        for stored in ['=SUM(1.5,2)', '=IF(A1=1,"x;y,z",ROUND(3.75,1))',
                       "=SUM('Dane;2026'!B2,4.2)",'=MIN(1.5)', '=SUM(A1,2)', '=3.5*2']:
            self.assertEqual(user_value(raw_text(('formula',stored))),('formula',stored))
        self.assertEqual(user_value('=1,5+2'),('formula','=1.5+2'))
        self.assertEqual(raw_text(('formula','=SUM(2,3)')),'=SUMA(2;3)')
        self.assertEqual(user_value('=IF(1,"a;b",2)'),('formula','=IF(1,"a;b",2)'))

    def test_polish_functions_search_and_sparse_navigation(self):
        self.edit({'A1':'Farba biała','A2':'Farba','B1':'13','B2':'20','C1':'=SUMA.JEŻELI(A1:A2;"far*";B1:B2)',
                   'C2':'=LICZ.JEŻELI(B1:B2;">15")','C3':'=JEŻELI.BŁĄD(1/0;12)',
                   'C4':'=ILOCZYN(B1:B2)','C5':'=ILE.NIEPUSTYCH(A1:A3)'})
        self.assertEqual([self.e.book.value(self.name,'C'+str(i)) for i in range(1,6)],[33,1,12,260,2])
        for before,after in [('A1','A2'),('A2','A1')]:
            self.assertEqual(grid_actions.next_match(self.e.book,self.name,before,'FARBA'),after)
        self.e.addr.setText('$AB$800:AC801')
        self.e.jump()
        self.assertEqual(sheet_ribbon.bounds(self.e),(800,28,801,29))

    def test_excel_exchange_conflicts_and_unavailable_program(self):
        e = self.e
        path = self.path/'Praca.xlsx'
        def launch():
            with patch.object(excel_desktop,'executable',return_value=Path('excel.exe')),patch.object(
                    QFileDialog,'getSaveFileName',return_value=(str(path),'')),patch.object(excel_desktop.subprocess,'Popen') as call:
                excel_desktop.open_copy(e)
                call.assert_called_once_with(['excel.exe',str(path)])
        launch()
        for new_value,conflict in [(17,False),(19,True)]:
            external = load_workbook(path)
            external.active['B5'] = new_value
            external.save(path)
            if conflict:
                self.edit({'C4':'moja zmiana'})
            previous = e.draft.id
            excel_desktop.read_back(e)
            self.assertEqual(e.book.value(self.name,'B5'),new_value)
            self.assertEqual(e.draft.id!=previous,conflict)
            if conflict:
                own = Draft.open(self.store,self.project,previous)
                self.assertEqual(own.book.value(self.name,'C4'),'moja zmiana')
        with patch.object(excel_desktop,'executable',side_effect=ValueError('Brak programu Excel')):
            self.assertFalse(e.perform(lambda:excel_desktop.open_copy(e)))
            self.assertIn('Brak programu Excel',e.status.text())
