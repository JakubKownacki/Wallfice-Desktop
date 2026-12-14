from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from zipfile import ZipFile
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication,QInputDialog,QWidget
from PySide6.QtPrintSupport import QPrinter
from openpyxl import Workbook,load_workbook
from openpyxl.styles import Font
from pptx.util import Pt
from pptx.chart.data import CategoryChartData
from wallfice.editors import pdf,pdf_review
from wallfice.editors.files import DocumentDraft
from wallfice.office import decks,slide_actions
from wallfice.sheets import advanced
from wallfice.sheets.workspace import Draft
from wallfice.storage.workspace import Workspace
from wallfice.ui import slides,slide_studio as slide,sheet_plus as plus,sheet_ribbon,pdf_tools,pdf_studio
from wallfice.ui.document_editor import PdfEditor
from wallfice.ui.sheet_editor import SheetEditor

class Studio(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])
    def setUp(self):
        self.temp=TemporaryDirectory();self.base=Path(self.temp.name)
        self.store=Workspace(self.base/"dane");self.p=self.store.new_project("Dom")
        self.parent=QWidget();self.parent.store=self.store;self.parent.project=self.p
        self.office=SimpleNamespace(w=self.parent)
    def tearDown(self):
        for child in self.parent.findChildren(SheetEditor):child.timer.stop();child.desktop_timer.stop()
        self.parent.close();self.parent.deleteLater();self.app.processEvents()
        self.store.db.close();self.temp.cleanup()
    def sheet(self):
        b=Workbook();s=b.active;s.title='Plan'
        s.append([2,4,'=A1+B1']);s.append([6,8,'=A2+B2']);s['A1'].font=Font(bold=True)
        data=BytesIO();b.save(data)
        e=SheetEditor(self.office,Draft.create(self.store,self.p,"Plan",data.getvalue()))
        e.show();self.app.processEvents()
        return e
    def deck(self):
        prs=decks.new()
        decks.add(prs,5,'Urlop',['Koszt'],points=[('Pociąg',30),('Bus',10)])
        decks.add(prs,1,'Co zabrać',['Mapa','Bidon'])
        e=slides.Editor(self.office,DocumentDraft(self.store,self.p,'pptx','Plan',decks.dump(prs)))
        e.show();QTest.qWait(60);return e
    def test_slide_click_resize_multiselect_and_history(self):
        e=self.deck()
        idx=next(i for i,s in enumerate(e.slide.shapes) if s.name=='Tytuł')
        org,z=e.canvas.transform();r=slides.rect(e.slide.shapes[idx])
        rev=e.draft.revision
        QTest.mouseClick(e.canvas,Qt.LeftButton,pos=(org+r.center()*z).toPoint())
        self.assertEqual(e.selected,idx);self.assertEqual(rev,e.draft.revision)
        self.assertFalse(e.pages.item(0).icon().isNull())
        pt=(org+r.bottomRight()*z).toPoint()
        from PySide6.QtCore import QPoint
        QTest.mousePress(e.canvas,Qt.LeftButton,pos=pt)
        QTest.mouseMove(e.canvas,pt-QPoint(40,5))
        QTest.mouseRelease(e.canvas,Qt.LeftButton,pos=pt-QPoint(40,5))
        self.assertLess(e.shape.width.pt,r.width());self.assertEqual(e.selected,idx)
        slide.duplicate(e);e.multi.add(idx);slide.align(e,'left')
        self.assertEqual(e.shape.left,e.slide.shapes[idx].left)
        count=len(e.slide.shapes);e.erase();self.assertEqual(len(e.slide.shapes),count-2)
        e.undo();self.assertEqual(len(e.slide.shapes),count)
    def test_duplication_own_workbook_notes_and_chart(self):
        e=self.deck()
        with patch.object(QInputDialog,'getMultiLineText',return_value=('Sprawdź dojazd',True)):slide.notes(e)
        slide.duplicate(e,True)
        self.assertEqual(e.index,1)
        self.assertEqual(e.slide.notes_slide.notes_text_frame.text,'Sprawdź dojazd')
        idx=next(i for i,s in enumerate(e.slide.shapes) if s.has_chart);e.select(idx)
        with patch.object(QInputDialog,'getMultiLineText',return_value=('Transport | Plan | Realizacja\nKolej | 44 | 40\nBus | 12 | 9',True)):e.edit()
        with ZipFile(BytesIO(e.draft.data)) as z:
            self.assertEqual(len(z.namelist()),len(set(z.namelist())))
            self.assertEqual(len([s for s in z.namelist() if s.endswith('.xlsx')]),2)
        d=decks.load(e.draft.data)
        self.assertEqual(d.slides[0].shapes[idx].chart.series[0].values[0],30)
        self.assertEqual(d.slides[1].shapes[idx].chart.series[1].values[1],9)
        self.assertEqual(len(pdf.reader(slides.pdf_copy(d)).pages),3)
    def test_text_format_roundtrip_and_template_43(self):
        e=self.deck();e.select(next(i for i,s in enumerate(e.slide.shapes) if s.name=="Tytuł"))
        slide.format_selection(e,'italic');slide.format_selection(e,'color','012BAA')
        e.replace('Nowy plan')
        run=e.shape.text_frame.paragraphs[0].runs[0]
        self.assertTrue(run.font.italic);self.assertEqual(str(run.font.color.rgb),'012BAA')
        e.prs.slide_width=Pt(720);e.persist()
        with patch.object(QInputDialog,'getText',return_value=('Czerwiec',True)),patch.object(QInputDialog,'getMultiLineText',return_value=('Nocleg',True)):
            e.insert()
        self.assertEqual(e.index,1);self.assertEqual(len(e.prs.slides),3)
        self.assertTrue(any(x.has_text_frame and x.text=='Czerwiec' for x in e.slide.shapes))
    def test_pdf_reorder_reverse_copy_print(self):
        one=pdf.insert_text(pdf.blank(),0,'Cena 12',50,60,14)
        two=pdf.insert_text(pdf.blank(),0,'Cena 45',50,60,14)
        both=pdf.change_pages(one,0,'append',two)
        e=PdfEditor(self.parent,self.store,self.p,'pdf',both,'Plan')
        e.show();QTest.qWait(100)
        self.assertFalse(e.list.item(0).icon().isNull())
        e.find_text.setText('Cena');pdf_tools.find(e);pdf_tools.find(e,True)
        self.assertEqual(e.current_index,1);pdf_studio.copy_text(e)
        self.assertEqual(self.app.clipboard().text(),'Cena')
        e.pages('duplicate');e.pages('blank')
        e.list.move_entry(0,3)
        self.assertEqual(pdf_review.find_text(e.draft.data,'12')[0],3)
        self.assertEqual(pdf_review.find_text(e.draft.data,'45')[0],0)
        self.assertEqual(len(e.doc.pages),4)
        e.pages('rotate_left');self.assertEqual(e.doc.pages[3].rotation%360,270)
        dest=self.base/'test.pdf';printer=QPrinter();printer.setOutputFormat(QPrinter.PdfFormat)
        printer.setOutputFileName(str(dest));pdf_studio.print_pages(e.draft.data,printer,[0,3])
        self.assertEqual(len(pdf.reader(dest.read_bytes()).pages),2)
    def test_pdf_mark_styles_and_undo(self):
        data=pdf.insert_text(pdf.blank(),0,'Cena i cena',50,60,14)
        hit=pdf_review.find_text(data,'cena',reverse=True)
        self.assertGreater(hit[1],0)
        self.assertEqual(pdf_review.find_text(data,'cena',hit,reverse=True)[1],0)
        e=PdfEditor(self.parent,self.store,self.p,'pdf',data,'Ceny')
        e.find_text.setText('cena');pdf_tools.find(e);e.marker.setCurrentIndex(1);pdf_tools.mark(e)
        self.assertAlmostEqual(e.doc.pages[0]['/Annots'][0].get_object()['/C'][0],165/255)
        e.apply(pdf_review.ink(e.draft.data,0,[(30,40),(34,46)],'FF0000',8))
        a=e.doc.pages[0]['/Annots'][1].get_object()
        self.assertEqual(a['/C'],[1,0,0]);self.assertEqual(a['/BS']['/W'],8)
        e.pages('remove_mark');self.assertEqual(len(e.doc.pages[0]['/Annots']),1)
        e.history(False);self.assertEqual(len(e.doc.pages[0]['/Annots']),2)
    def test_paste_transpose_styles_formula_roundtrip(self):
        e=self.sheet();sheet_ribbon.select(e.current()[0],(1,1,2,3));e.copy()
        e.focus_cell('Plan','E1');plus.paste(e,'values',True)
        self.assertEqual(e.book.raw('Plan','F3'),('number',14))
        self.assertEqual(e.book.raw('Plan','E3'),('number',6))
        e.history(False);self.assertEqual(e.book.raw('Plan','F3')[0],'blank')
        e.focus_cell('Plan','E5');plus.paste(e,'formulas')
        self.assertEqual(e.book.raw('Plan','G6'),('formula','=E6+F6'))
        e.focus_cell('Plan','E5');plus.paste(e,'formats')
        s=load_workbook(BytesIO(advanced.baked(e.book)))['Plan']
        self.assertTrue(s['E5'].font.bold);self.assertEqual(s['G6'].value,'=E6+F6')
    def test_arithmetic_validation_and_skip(self):
        e=self.sheet()
        self.app.clipboard().setText("2\t0");e.focus_cell('Plan','A1')
        with self.assertRaises(ValueError):plus.paste(e,'values',operation='div')
        self.assertEqual(e.book.raw('Plan','A1')[1],2)
        self.app.clipboard().setText("2\t");plus.paste(e,skip=True,operation='mul')
        self.assertEqual(e.book.raw('Plan','A1')[1],4);self.assertEqual(e.book.raw('Plan','B1')[1],4)
        e.history(False);self.assertEqual(e.book.raw('Plan','A1')[1],2)
    def test_columns_preview_and_safe_unique(self):
        e=self.sheet();e.focus_cell('Plan','A5')
        self.app.clipboard().setText('001;Kraków\n002;Warszawa\n001;Kraków')
        plus.paste(e);plus.split(e,';')
        self.assertEqual(e.book.raw('Plan','A5'),('text','001'))
        plus.distinct(e,False);self.assertEqual(e.book.raw('Plan','E6')[1],'Warszawa')
        self.assertEqual(e.book.raw('Plan','D7')[0],'blank')
        self.assertEqual(list(plus.text_columns(['"A;B";C'],';')),[['A;B','C']])
        e.edit({('Plan','A5'):('text','test;test')});e.focus_cell('Plan','A5')
        with self.assertRaisesRegex(ValueError,'B5'):plus.split(e,';')
        self.assertEqual(e.book.raw('Plan','A5')[1],'test;test')
    def test_reference_lock_fill_and_jump_by_keys(self):
        e=self.sheet();v=e.current()[0]
        e.focus_cell('Plan','A1');v.setFocus();QTest.keyClick(v,Qt.Key_Right,Qt.ControlModifier)
        self.assertEqual(e.current()[2],'C1')
        QTest.keyClick(v,Qt.Key_Down,Qt.ControlModifier|Qt.ShiftModifier)
        self.assertEqual(sheet_ribbon.bounds(e),(1,3,2,3))
        sheet_ribbon.select(v,(1,4,2,4))
        line=e.formula;line.setFocus();line.setText('=C1+B1');line.setCursorPosition(3)
        QTest.keyClick(line,Qt.Key_F4);self.assertEqual(line.text(),'=$C$1+B1')
        QTest.keyClick(line,Qt.Key_Return,Qt.ControlModifier)
        self.assertEqual(e.book.raw('Plan','D2')[1],'=$C$1+B2')
        self.assertEqual(plus.cycle('="A1"',3)[0],'="A1"')
        e.history(False);self.assertEqual(e.book.raw('Plan','D1')[0],'blank')


    def test_slide_inline_text_copy_and_shapes(self):
        from PySide6.QtCore import QTimer
        from PySide6.QtWidgets import QPlainTextEdit
        e=self.deck();i=next(i for i,s in enumerate(e.slide.shapes) if s.name=='Tytuł')
        e.select(i)
        def edit():
            dlg=self.app.activeModalWidget()
            dlg.findChild(QPlainTextEdit).setPlainText('Wpis w miejscu')
            dlg.accept()
        QTimer.singleShot(30,edit);e.edit()
        self.assertEqual(e.shape.text,'Wpis w miejscu')
        slide.copy_selection(e);e.step(1);slide.paste_selection(e)
        self.assertEqual(e.shape.text,'Wpis w miejscu')
        e.step(-1);e.select(next(i for i,s in enumerate(e.slide.shapes) if s.has_chart))
        slide.copy_selection(e);e.step(1);slide.paste_selection(e)
        self.assertEqual(e.shape.chart.series[0].values[0],30)
        QTimer.singleShot(20,lambda:self.app.activeModalWidget().accept())
        slide.size_position(e);self.assertEqual(e.shape.chart.series[0].values[0],30)
        self.app.clipboard().clear()
    def test_pdf_click_to_insert_and_bookmarks(self):
        from pypdf import PdfWriter
        from PySide6.QtCore import QTimer
        from PySide6.QtWidgets import QLineEdit
        writer=PdfWriter();writer.add_blank_page(612,770);writer.add_blank_page(612,770)
        writer.add_outline_item('Drugi',1)
        e=PdfEditor(self.parent,self.store,self.p,'pdf',pdf.saved(writer),'Dwa')
        e.show();QTest.qWait(170)
        e.outline_box.activated.emit(1);self.assertEqual(e.current_index,1)
        e.place_text.setChecked(True)
        def put():
            dlg=self.app.activeModalWidget();dlg.findChild(QLineEdit).setText('Tu');dlg.accept()
        QTimer.singleShot(20,put);QTest.mouseClick(e.preview,Qt.LeftButton,pos=e.preview.rect().center())
        hit=pdf_review.find_text(e.draft.data,'Tu')
        self.assertEqual(hit[0],1);self.assertAlmostEqual(hit[3][0][0],306,delta=4)
    def test_formula_helper(self):
        from PySide6.QtWidgets import QCompleter
        e=self.sheet();e.formula.setFocus();e.formula.selectAll()
        QTest.keyClicks(e.formula,'=sum')
        comp=e.formula.findChild(QCompleter)
        self.assertGreater(comp.completionCount(),1)
        comp.activated[str].emit('SUMA')
        self.assertEqual(e.formula.text(),'=SUMA(')
        QTest.keyClicks(e.formula,'B1:B2)');e.commit_bar()
        self.assertEqual(e.book.value('Plan','A1'),12)


    def test_closed_clipboard_page_does_not_read_again(self):
        from PySide6.QtCore import QCoreApplication,QEvent
        from PySide6.QtWidgets import QCheckBox,QListWidget
        from wallfice.ui.dom_tools import clipboard_page
        home=SimpleNamespace()
        panel=clipboard_page(home)
        panel.findChild(QCheckBox).setChecked(True)
        self.app.clipboard().setText("Historia")
        self.assertEqual(panel.findChild(QListWidget).count(),1)
        panel.deleteLater();QCoreApplication.sendPostedEvents(None,QEvent.DeferredDelete)
        with patch("sys.excepthook") as hook:
            self.app.clipboard().setText("Kolejne okno")
            hook.assert_not_called()
        self.app.clipboard().clear()
