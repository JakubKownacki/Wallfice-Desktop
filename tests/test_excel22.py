from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from PIL import Image
from openpyxl import Workbook,load_workbook
from openpyxl.drawing.image import Image as XLImage
from openpyxl.drawing.spreadsheet_drawing import TwoCellAnchor,AnchorMarker
from pypdf import PdfReader
from PySide6.QtCore import QPoint,Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication,QFileDialog,QLineEdit,QMessageBox,QPushButton,QWidget

from wallfice.sheets import advanced,native_table,cell_layout
from wallfice.sheets.book import Book,user_value
from wallfice.sheets.workspace import Draft
from wallfice.storage.workspace import Workspace
from wallfice.ui import sheet_save,sheet_objects,sheet_ribbon,sheet_freeze,sheet_print,sheet_commands
from wallfice.ui.sheet_editor import SheetEditor

def raw(wb):
    stream=BytesIO();wb.save(stream);return stream.getvalue()

class Workbook22(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])

    def setUp(self):
        self.temp=TemporaryDirectory();self.path=Path(self.temp.name)
        self.store=Workspace(self.path/'projekt')
        self.p=self.store.new_project('Próba')
        self.parent=QWidget()
        self.parent.store,self.parent.project=self.store,self.p
        self.windows=[]

    def editor(self,wb=None):
        data=raw(wb or Workbook())
        draft=Draft.create(self.store,self.p,'Test',data)
        e=SheetEditor(SimpleNamespace(w=self.parent),draft)
        self.windows.append(e)
        e.show();e.activateWindow();self.app.processEvents()
        return e

    def tearDown(self):
        for e in self.windows:e.close()
        self.parent.close();self.store.db.close();self.temp.cleanup()

    def test_existing_book_opens_active_sheet_and_live_edit_saves_in_place(self):
        wb=Workbook()
        wb.active.title='Początek'
        wb.create_sheet('Ukryty').sheet_state='hidden'
        tab=wb.create_sheet('Zestawienie');wb.active=2
        tab['AB800']='Poprzednia treść'
        tab.sheet_view.selection[0].activeCell=tab.sheet_view.selection[0].sqref='AB800'
        path=self.path/'Faktury.xlsx';wb.save(path)
        e=self.editor()
        with patch.object(QFileDialog,'getOpenFileName',return_value=(str(path),'')):e.open_file()
        self.assertEqual(e.current()[1:],('Zestawienie','AB800'))
        self.assertEqual(e.tabs.count(),2)
        view=e.current()[0];view.setFocus()
        view.edit(view.currentIndex());self.app.processEvents()
        live=self.app.focusWidget()
        self.assertIsInstance(live,QLineEdit)
        live.selectAll();QTest.keyClicks(live,'nowa wartosc')
        with patch.object(QFileDialog,'getSaveFileName',side_effect=AssertionError('unexpected Save As')):
            QTest.keyClick(live,Qt.Key_S,Qt.ControlModifier);self.app.processEvents()
        self.assertEqual(load_workbook(path).active['AB800'].value,'nowa wartosc')
        self.assertEqual(load_workbook(path)['Ukryty'].sheet_state,'hidden')
        e.focus_cell('Początek','C8');e.formula.setFocus();QTest.keyClicks(e.formula,'=2+5')
        e.save_button.click()
        book=load_workbook(path)
        self.assertEqual(book.active.title,'Początek')
        self.assertEqual(book.active.sheet_view.selection[0].activeCell,'C8')
        self.assertEqual(load_workbook(path,data_only=True).active['C8'].value,7)
        e.focus_cell('Zestawienie','A1')
        QTest.keyClick(e.current()[0],Qt.Key_End,Qt.ControlModifier)
        self.assertEqual(e.current()[2],'AB800')

    def test_new_save_as_cancel_conflict_and_reopen_profile(self):
        e=self.editor();name=e.current()[1];path=self.path/'Budżet.xlsx';other=self.path/'Wariant.xlsx'
        e.edit({(name,'A1'):('number',8)})
        with patch.object(QFileDialog,'getSaveFileName',return_value=('','')):
            self.assertFalse(e.save_file())
        self.assertIsNone(sheet_save.target(e.draft))
        with patch.object(QFileDialog,'getSaveFileName',return_value=(str(path),'') ) as dialog:
            e.save_button.click();e.edit({(name,'A1'):('number',9)});e.save_button.click()
            self.assertEqual(dialog.call_count,1)
        self.assertEqual(load_workbook(path).active['A1'].value,9)
        wb=Workbook();wb.active['A1']='Inna wersja';wb.save(path)
        with patch.object(QMessageBox,'information'),patch.object(QFileDialog,'getSaveFileName',return_value=('','')):
            e.save_file()
        self.assertEqual(load_workbook(path).active['A1'].value,'Inna wersja')
        with patch.object(QFileDialog,'getSaveFileName',return_value=(str(other),'')):e.download()
        draft=Draft.open(self.store,self.p,e.draft.id)
        self.assertEqual(Path(sheet_save.target(draft)['path']),other)

    def test_pictures_mouse_resize_charts_and_original_media_roundtrip(self):
        image=self.path/'zdjecie.png';Image.new('RGB',(140,70),'#6b821f').save(image)
        w=Workbook();s=w.active
        for line in [('Produkt','Sztuki'),('Mąka',12),('Cukier',9)]:s.append(line)
        pic=XLImage(BytesIO(image.read_bytes()));pic.anchor=TwoCellAnchor(_from=AnchorMarker(col=3,row=3),to=AnchorMarker(col=5,row=7))
        s.add_image(pic)
        orig=raw(w);e=self.editor(load_workbook(BytesIO(orig)));v=e.current()[0]
        geo=v.geometry_for(v.items[0]);QTest.mouseClick(v.viewport(),Qt.LeftButton,pos=geo.center().toPoint())
        p=geo.bottomRight().toPoint()
        QTest.mousePress(v.viewport(),Qt.LeftButton,pos=p)
        QTest.mouseMove(v.viewport(),p+QPoint(36,15))
        QTest.mouseRelease(v.viewport(),Qt.LeftButton,pos=p+QPoint(36,15))
        v=e.current()[0]
        self.assertGreater(v.geometry_for(v.items[0]).width(),geo.width()+20)
        e.focus_cell(s.title,'G9')
        with patch.object(QFileDialog,'getOpenFileName',return_value=(str(image),'')):sheet_objects.insert(e,'image')
        for k in ('column','line','pie'):
            sheet_ribbon.select(e.current()[0],(1,1,3,2));sheet_objects.insert(e,k)
        v=e.current()[0]
        for obj in v.items:
            self.assertFalse(v.object_image(obj,v.geometry_for(obj)).isNull())
        out=self.path/'Obiekty.xlsx'
        with patch.object(QFileDialog,'getSaveFileName',return_value=(str(out),'')):e.save_file()
        reopened=load_workbook(out).active
        self.assertEqual((len(reopened._images),len(reopened._charts)),(2,3))
        self.assertEqual(sum(isinstance(p.anchor,TwoCellAnchor) for p in reopened._images),1)
        with ZipFile(out) as z,ZipFile(BytesIO(orig)) as old:
            self.assertEqual(z.read('xl/media/image1.png'),old.read('xl/media/image1.png'))
        self.assertEqual(len(Book(out.read_bytes()).sheets[s.title].drawings),5)

    def test_ribbon_border_wrap_merge_values_and_table(self):
        e=self.editor();v,name,_=e.current()
        for text in ('Obramowania','Zawijaj tekst','Warunkowe…','Scal','Wklej','Obrazy…','Zablokuj okienka'):
            b=next(w for w in e.ribbon.findChildren(QPushButton) if w.accessibleName()==text)
            self.assertFalse(b.icon().isNull())
        e.edit({(name,'A1'):('text','Towar'),(name,'B1'):('text','Kwota'),(name,'A2'):('text','A'),(name,'B2'):('number',1.375)})
        sheet_ribbon.select(v,(1,1,2,2))
        e.ribbon.format('border',('outside','dashed','#804010'))
        e.ribbon.format('wrap',True)
        e.ribbon.apply_package(native_table.insert)
        e.focus_cell(name,'D7');e.edit({(name,'D7'):('formula','=B2*2')})
        e.copy();e.focus_cell(name,'E7');sheet_commands.paste_values(e)
        self.assertEqual(e.book.raw(name,'E7'),('number',2.75))
        sheet_ribbon.select(e.current()[0],(4,4,4,6));sheet_commands.merge(e)
        doc=load_workbook(BytesIO(advanced.baked(e.book))).active
        self.assertIn('D4:F4',str(doc.merged_cells))
        self.assertEqual(list(doc.tables),['Tabela1'])
        self.assertIsNone(doc['A1'].border.right.style)
        self.assertEqual(doc['B2'].border.right.style,'dashed')
        self.assertTrue(doc['B2'].alignment.wrap_text)
        self.assertTrue(doc['D4'].alignment.horizontal=='center')
        sheet_commands.merge(e,True)
        self.assertFalse(e.book.sheets[name].merges)
        e.history(False)
        self.assertTrue(e.book.sheets[name].merges)

    def test_freeze_scroll_orientation_and_multipage_pdf(self):
        wb=Workbook();tab=wb.active
        for i in range(120):tab.append(['Wiersz '+str(i),i])
        e=self.editor(wb);e.focus_cell(tab.title,'B3');sheet_freeze.set_freeze(e,'cell')
        v=e.current()[0];self.assertEqual(len(v.pinned),3)
        v.verticalScrollBar().setValue(650);self.app.processEvents()
        corner=v.pinned[-1][0]
        self.assertEqual(corner.indexAt(QPoint(2,2)).data(),'Wiersz 0')
        self.assertGreater(v.indexAt(QPoint(2,2)).row(),4)
        sheet_print.set_paper(e,'orientation','landscape')
        out=self.path/'wydruk.pdf'
        with patch.object(QFileDialog,'getSaveFileName',return_value=(str(out),'')):sheet_print.pdf(e)
        pages=PdfReader(out).pages
        self.assertGreater(len(pages),1)
        self.assertGreater(pages[0].mediabox.width,pages[0].mediabox.height)
        self.assertIn('119',''.join(p.extract_text() or '' for p in pages))
        self.assertEqual(load_workbook(BytesIO(advanced.baked(e.book))).active.freeze_panes,'B3')
        sheet_freeze.set_freeze(e,'none')
        self.assertFalse(e.current()[0].pinned)

    def test_new_polish_formulas_and_lookup_cross_sheet(self):
        wb=Workbook();ws=wb.active;ws.title='Dane'
        ws.append(['A',2]);ws.append(['B',3]);ws.append(['C',6])
        w=wb.create_sheet('Wyniki')
        b=Book(raw(wb))
        expected={'=WYSZUKAJ.PIONOWO("b";Dane!A1:B3;2;FAŁSZ)':3,
                  '=LICZ.WARUNKI(Dane!B1:B3;">2";Dane!B1:B3;"<6")':1,
                  '=ŚREDNIA.JEŻELI(Dane!B1:B3;">2")':4.5,'=MEDIANA(Dane!B1:B3)':3,
                  '=ZAOKR.GÓRA(2,32;1)':2.4,'=PRAWY("abc";2)':'bc'}
        for i,(formula,val) in enumerate(expected.items(),1):
            addr='A'+str(i);b.set_cells({(w.title,addr):user_value(formula)})
            self.assertEqual(str(b.value(w.title,addr)),str(val))

    def test_tab_rename_hidden_macro_and_chart_parts_survive_save(self):
        from wallfice.sheets import tabs
        from wallfice.sheets.book import parse,CONTENT,PACKAGE,REL
        from lxml import etree as xml
        w=Workbook();w.active.title="Stare dane";w.active['B2']=24
        out=w.create_sheet("Wynik");out['A1']="='Stare dane'!B2";out['B1']='="Stare dane!B2"'
        parts=advanced.parts_of(raw(w))
        ct=parse(parts['[Content_Types].xml'])
        next(n for n in ct if n.get('PartName')=='/xl/workbook.xml').set('ContentType','application/vnd.ms-excel.sheet.macroEnabled.main+xml')
        parts['[Content_Types].xml']=ct
        advanced.override(parts,'xl/vbaProject.bin','application/vnd.ms-office.vbaProject')
        advanced.relationship(parts,'xl/workbook.xml','xl/vbaProject.bin','vbaProject')
        parts['xl/vbaProject.bin']=b'opaque test fixture'
        b=Book(advanced.packed(parts))
        b.replace_package(tabs.operation(b,'Stare dane','rename',"O'Brien"))
        self.assertEqual(b.value('Wynik','A1'),24)
        self.assertEqual(b.raw('Wynik','A1')[1],"='O''Brien'!B2")
        self.assertEqual(b.raw('Wynik','B1')[1],'="Stare dane!B2"')
        b.replace_package(tabs.operation(b,"O'Brien",'hide'))
        self.assertFalse(b.sheets["O'Brien"].visible)
        b.replace_package(tabs.operation(b,"O'Brien",'show'))
        self.assertTrue(b.sheets["O'Brien"].visible)
        e=self.editor()
        e.switch(Draft.create(self.store,self.p,'Makra',advanced.baked(b)))
        dest=self.path/'Projekt.xlsm'
        with patch.object(QFileDialog,'getSaveFileName',return_value=(str(dest),'')):e.save_file()
        with ZipFile(dest) as z:self.assertEqual(z.read('xl/vbaProject.bin'),b'opaque test fixture')
        self.assertTrue(Book(dest.read_bytes()).macro)

    def test_native_excel_exchange_changes_and_parallel_edits(self):
        from wallfice.ui import excel_desktop as desktop
        e=self.editor()
        with patch.object(desktop,'executable',return_value=Path('EXCEL.EXE')),patch.object(desktop.subprocess,'Popen') as launch:
            desktop.edit_project(e)
        path=Path(launch.call_args.args[0][1])
        external=load_workbook(path);external.active['C5']='Excel';external.save(path)
        e.switch(Draft.open(self.store,self.p,e.draft.id))
        desktop.sync_project(e)
        self.assertEqual(e.book.raw(e.current()[1],'C5')[1],'Excel')
        e.edit({(e.current()[1],'C5'):('text','Lokalnie')})
        external.active['C5']='Równolegle';external.save(path)
        desktop.sync_project(e)
        self.assertEqual(e.book.raw(e.current()[1],'C5')[1],'Lokalnie')
        second=self.store.db.execute('SELECT draft FROM sheet_working_files WHERE project=?',(self.p,)).fetchone()[0]
        self.assertNotEqual(second,e.draft.id)
        copy=Draft.open(self.store,self.p,second)
        self.assertEqual(copy.book.raw(e.current()[1],'C5')[1],'Równolegle')
