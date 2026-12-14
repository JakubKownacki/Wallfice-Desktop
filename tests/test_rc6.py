"""Regression cases for spreadsheet entry, local commands and document exports."""
from io import BytesIO
import unittest
from unittest.mock import patch
from PySide6.QtCore import Qt,QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QLineEdit,QApplication,QDialog
from docx import Document
from docx.enum.section import WD_SECTION_START
from openpyxl import Workbook,load_workbook
from openpyxl.worksheet.table import Table
from openpyxl.workbook.defined_name import DefinedName
from pptx.chart.data import ChartData
from pptx.enum.chart import XL_CHART_TYPE
from pptx.util import Pt
import pypdfium2 as pdfium
from wallfice.ui import (sheet_plus,sheet_commands,commands_local,pdf_compare,slide_show,
                         slide_layout,slides,word_paper)
from wallfice.ui.document_editor import PdfEditor
from wallfice.editors import pdf,pdf_extra,pdf_review
from wallfice.office import decks
from wallfice.sheets.book import Book,user_value,valid_addr
from wallfice.sheets.advanced import baked
import test_rc5 as base


class Professional(unittest.TestCase):
    setUpClass=classmethod(base.Studio.setUpClass.__func__)
    setUp=base.Studio.setUp
    tearDown=base.Studio.tearDown
    sheet=base.Studio.sheet
    deck=base.Studio.deck

    def test_formula_mouse_and_keyboard(self):
        e=self.sheet()
        e.activateWindow();QTest.qWait(70)
        e.edit({('Plan','E4'):user_value('10'),('Plan','B2'):user_value('12,50')})
        v=e.current()[0]
        def pos(addr):
            r,c=valid_addr(addr)
            return v.visualRect(v.model().index(r-1,c-1)).center()
        def click(addr):
            QTest.mouseClick(v.viewport(),Qt.LeftButton,pos=pos(addr))
            self.app.processEvents()
        click('F5');QTest.keyClicks(v,'=');click('E4')
        QTest.keyClicks(e.formula,'*');click('B2')
        self.assertEqual(e.formula.text(),'=E4*B2')
        QTest.keyClick(e.formula,Qt.Key_Return)
        self.assertEqual(e.book.value('Plan','F5'),125)
        click('F6');QTest.keyClicks(v,'=');QTest.keyClicks(e.formula,'SUMA(')
        QTest.mousePress(v.viewport(),Qt.LeftButton,pos=pos('A1'))
        QTest.mouseMove(v.viewport(),pos('A2'))
        QTest.mouseRelease(v.viewport(),Qt.LeftButton,pos=pos('A2'))
        self.assertEqual(e.formula.text(),'=SUMA(A1:A2')
        QTest.keyClicks(e.formula,')');QTest.keyClick(e.formula,Qt.Key_Return)
        self.assertEqual(e.book.value('Plan','F6'),8)
        click('D4');QTest.keyClicks(v,'=');click('B2')
        QTest.keyClick(e.formula,Qt.Key_Escape)
        self.assertIsNone(e.book.value('Plan','D4'))
        self.assertEqual(e.book.display('Plan','B2'),'12,5')

    def test_paste_values_recalculated_and_error(self):
        e=self.sheet()
        e.edit({('Plan','D1'):user_value('=SUBTOTAL(109,A1:A2)')})
        e.edit({('Plan','A1'):user_value('17')})
        e.focus_cell('Plan','D1');e.copy()
        e.focus_cell('Plan','E1');sheet_commands.paste_values(e)
        e.focus_cell('Plan','F1');sheet_plus.paste(e,'values')
        for a in ('E1','F1'):self.assertEqual(e.book.raw('Plan',a),('number',23))
        for bad in ('=1/0','=FOREIGN(4)'):
            e.edit({('Plan','D1'):user_value(bad)})
            e.focus_cell('Plan','D1');e.copy();e.focus_cell('Plan','E1')
            with self.assertRaises(ValueError):sheet_plus.paste(e,'values')
            self.assertEqual(e.book.value('Plan','E1'),23)

    def test_move_updates_references_and_undo(self):
        e=self.sheet()
        e.edit({('Plan','D2'):user_value('=$A$1')})
        e.focus_cell('Plan','A1');sheet_plus.cut(e)
        e.focus_cell('Plan','E4');e.paste()
        self.assertEqual(e.book.raw('Plan','D2')[1],'=$E$4')
        self.assertEqual(e.book.raw('Plan','C1')[1],'=E4+B1')
        self.assertTrue(e.book.appearance('Plan','E4')['bold'])
        self.assertIsNone(e.book.value('Plan','A1'))
        e.history(False)
        self.assertEqual(e.book.raw('Plan','D2')[1],'=$A$1')
        self.assertEqual(e.book.value('Plan','A1'),2)

    def test_local_dates_currency_percent_and_reopen(self):
        e=self.sheet()
        for i,value in enumerate(['1 234,56','10','12,50 zł','23%','13.12.2026','2026-12-15','00123',"'23%"],1):
            e.enter('Plan','K'+str(i),value)
        e.enter('Plan','L1','=SUMA(K1:K2)')
        e.enter('Plan','L2','=K6-K5')
        self.assertEqual(e.book.display('Plan','K3'),'12,50 zł')
        self.assertEqual(e.book.display('Plan','K4'),'23%')
        self.assertEqual(e.book.display('Plan','L1'),'1244,56')
        self.assertEqual(e.book.value('Plan','L2'),2)
        with self.assertRaises(ValueError):e.enter('Plan','K5','31.02.2026')
        ws=load_workbook(BytesIO(baked(e.book)))['Plan']
        self.assertEqual(ws['K5'].value.day,13)
        self.assertEqual(ws['K4'].value,0.23)
        self.assertEqual(ws['K7'].value,'00123')
        self.assertEqual(ws['K8'].value,'23%')

    def test_table_names_and_dense_and_sparse_refs(self):
        wb=Workbook();ws=wb.active;ws.title='Plan'
        ws.append(['Cena','Stawka']);ws.append([10,8]);ws.append([20,12])
        ws.add_table(Table(displayName='Koszt',ref='A1:B3'))
        ws.row_dimensions[3].hidden=True
        wb.defined_names.add(DefinedName('CenaBazowa',attr_text="'Plan'!$A$2"))
        data=BytesIO();wb.save(data);book=Book(data.getvalue())
        for expr,expected in [('SUMA(A:A)',30),('SUMA(2:2)',18),('SUMA(Koszt[Cena])',30),
              ('CenaBazowa*B3',120),('SUMY.CZĘŚCIOWE(109;A2:A3)',10),('LET(x;A2;x*2)',20),
              ('AGGREGATE(9,5,A2:A3)',10),('PRZESUNIĘCIE(A2;1;0)',20),('ADR.POŚR("B2")',8),
              ('TEKST(B2;"0,00")','8,00'),('SUMA(A2:A200004)',30)]:
            with self.subTest(expr=expr):
                book.set_cells({('Plan','G9'):user_value('='+expr)})
                self.assertEqual(book.value('Plan','G9'),expected)

    def test_commands_in_three_editors(self):
        sheet=self.sheet();deck=self.deck()
        reader=PdfEditor(self.parent,self.store,self.p,'pdf',pdf.blank(),'Plik')
        reader.show();self.app.processEvents()
        for e,word in ((deck,'Prelegent'),(reader,'Porównaj PDF'),(sheet,'Zapisz')):
            index=commands_local.commands(e)
            self.assertTrue(any(word in title for title in index),list(index)[:5])
            self.assertFalse(any('Microsoft' in t or 'Kontynuuj w ' in t for t in index))
        def trigger():
            dlg=QApplication.activeModalWidget()
            if isinstance(dlg,QDialog):
                field=dlg.findChild(QLineEdit)
                field.setText('porownaj pdf')
                QTest.keyClick(field,Qt.Key_Return)
                if dlg.isVisible():dlg.reject()
        with patch('wallfice.ui.pdf_compare.QFileDialog.getOpenFileName',return_value=('','')) as opened:
            QTimer.singleShot(50,trigger)
            commands_local.search(reader)
            opened.assert_called_once()

    def test_pdf_visual_difference(self):
        data=pdf.blank()
        other=pdf.insert_text(data,0,'Po zmianie',40,60,14)
        with pdfium.PdfDocument(data) as a,pdfium.PdfDocument(other) as b:
            self.assertIn('Identyczny',pdf_compare.pair([a,a],0)[1])
            self.assertIn('różnice',pdf_compare.pair([a,b],0)[1])

    def test_ocr_receives_only_masked_image(self):
        doc=pdf.insert_text(pdf.blank(),0,'Poufne',30,100,14)
        region=pdf_review.find_text(doc,'Poufne')[3]
        out=pdf_extra.redacted(doc,{0:region})
        with patch.object(pdf,'scan_lines',side_effect=ValueError('Pusta strona')) as scan:
            self.assertEqual(pdf_extra.masked_ocr(out),(out,0))
            scan.assert_called_once_with(out,0)
            with self.assertRaises(ValueError):pdf_extra.masked_ocr(doc)

    def test_rotated_pdf_insert(self):
        raw=pdf.blank()
        for _ in range(4):
            updated=pdf.insert_text(raw,0,'Ala',36,49,12)
            hit=pdf_review.find_text(updated,'Ala')
            self.assertTrue(hit)
            with pdfium.PdfDocument(updated) as doc:
                page=doc[0];l,b,r,t=hit[3][0]
                x,y=pdf.to_view(page,(l+r)/2,(b+t)/2)
                self.assertLess(abs(x-36),18);self.assertLess(abs(y-49),18)
                page.close()
            raw=pdf.change_pages(raw,0,'rotate')

    def test_section_flow_and_export(self):
        for kind,n in [(WD_SECTION_START.CONTINUOUS,1),(WD_SECTION_START.NEW_PAGE,2)]:
            doc=Document();doc.add_paragraph('ALFA');doc.add_section(kind);doc.add_paragraph('BETA')
            self.assertEqual(len(pdf.reader(word_paper.pdf_bytes(doc)).pages),n)

    def test_presenter_keeps_editing_position(self):
        e=self.deck()
        e.slide.notes_slide.notes_text_frame.text='Dla prowadzącego'
        slide_show.set_transition(e,True,True)
        loaded=decks.load(e.draft.data)
        self.assertTrue(all(slide_show.fade_in(s) for s in loaded.slides))
        show=slide_show.Show(e,False,True)
        self.assertEqual(show.script.toPlainText(),'Dla prowadzącego')
        show.step(1);self.assertEqual(show.index,1);self.assertEqual(e.index,0)
        show.dark();self.assertTrue(show.pane.black)
        show.step(1);self.assertFalse(show.pane.black)
        show.reject();show.deleteLater()
        slide_show.set_transition(e,False,True)
        self.assertFalse(slide_show.fade_in(e.slide))

    def test_native_group_and_ungroup(self):
        e=self.deck()
        with patch.object(slide_layout.QInputDialog,'getMultiLineText',return_value=('Plan\nTest\nWydanie',True)):
            slide_layout.diagram(e,'tree')
        self.assertTrue(hasattr(e.shape,'shapes'))
        before=len(e.slide.shapes)
        slide_layout.group(e,True)
        self.assertGreater(len(e.slide.shapes),before)
        slide_layout.group(e)
        self.assertEqual(len(e.slide.shapes),before)

    def test_group_and_charts_in_pdf(self):
        prs=decks.new()
        for kind in (XL_CHART_TYPE.PIE,XL_CHART_TYPE.COLUMN_CLUSTERED,XL_CHART_TYPE.BAR_CLUSTERED):
            sl=prs.slides.add_slide(prs.slide_layouts[6])
            chart=ChartData();chart.categories=['Azja','Europa'];chart.add_series('Cena',[12,14])
            sl.shapes.add_chart(kind,Pt(30),Pt(80),Pt(700),Pt(350),chart)
        group=prs.slides.add_slide(prs.slide_layouts[6]).shapes.add_group_shape()
        group.shapes.add_textbox(Pt(30),Pt(80),Pt(600),Pt(120)).text='W GRUPIE'
        out=pdf.reader(slides.pdf_copy(prs))
        for p in list(out.pages)[:3]:self.assertIn('Azja',p.extract_text())
        self.assertIn('W GRUPIE',' '.join(out.pages[3].extract_text().split()))

    def test_pins_are_scoped_and_persistent(self):
        from wallfice.ui.documents import Documents
        from wallfice.office import hub
        from wallfice.sheets.workspace import Draft
        hub.init(self.store.db)
        self.sheet();self.deck()
        first=Documents(self.parent,self.parent)
        self.assertEqual(first.list.topLevelItemCount(),2)
        first.kind.setCurrentText('PPTX');self.assertEqual(first.list.topLevelItemCount(),1)
        first.toggle();key=first.selected();first.close()
        again=Documents(self.parent,self.parent)
        self.assertIn(key,again.pins)
        again.q.setText('xlsx')
        self.assertEqual(again.list.topLevelItemCount(),1)
        self.parent.project=self.store.new_project('Inny')
        other=Documents(self.parent,self.parent)
        self.assertEqual(other.pins,set());self.assertEqual(other.list.topLevelItemCount(),0)
        again.close();other.close()

    def test_table_style_and_cell_override(self):
        from wallfice.editors.word_paragraph import table_edges,applied_edges,cell_border
        doc=Document();t=doc.add_table(rows=2,cols=2);t.style='Table Grid'
        defaults=table_edges(t)
        edges=lambda:applied_edges(defaults,t.cell(0,0)._tc,(0,0),(0,0),2,2)
        self.assertEqual(edges()['right'][0],'single')
        cell_border(t,(0,0,1,1),'inside','#124578',1.5,'dashed')
        self.assertEqual(edges()['right'],('dashed','#124578',1.5))
        self.assertEqual(edges()['bottom'][0],'dashed')
        self.assertEqual(edges()['top'][0],'nil')
        self.assertEqual(len(pdf.reader(word_paper.pdf_bytes(doc)).pages),1)
