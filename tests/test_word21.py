from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from PIL import Image
from docx import Document
from docx.enum.text import WD_BREAK
from docx.oxml.ns import qn
from docx.shared import Cm
from PySide6.QtCore import Qt
from PySide6.QtGui import QTextCursor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication,QPushButton,QToolButton,QFileDialog,QMessageBox

from wallfice.editors import word
from wallfice.editors.files import DocumentDraft
from wallfice.storage.workspace import Workspace
from wallfice.ui.document_editor import WordEditor
from wallfice.ui import word_paragraph_ui as para
from wallfice.editors.word_paragraph import list_labels
from wallfice.ui.word_canvas import OBJECT


class Word21(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])

    def setUp(self):
        self.home=TemporaryDirectory()
        self.path=Path(self.home.name)
        self.store=Workspace(self.path/"profil")
        self.project=self.store.new_project("Próby")
        self.windows=[]

    def editor(self,doc=None,draft=None):
        data=word.saved(doc) if doc else (None if draft else word.blank())
        e=WordEditor(None,self.store,self.project,"docx",data,"Dokument",draft=draft)
        self.windows.append(e)
        e.resize(1230,740)
        e.show()
        e.activateWindow()
        self.app.processEvents()
        return e

    def tearDown(self):
        for e in self.windows:
            e.close()
            e.deleteLater()
        self.store.db.close()
        self.home.cleanup()

    def save_button(self,e):
        return next(b for b in e.findChildren(QPushButton) if b.text()=="Zapisz")

    def main_tool(self,e,title):
        return next(b for b in e.ribbon.findChildren(QToolButton) if b.accessibleName()==title)

    def test_edit_across_400_paragraphs_and_table_then_reopen(self):
        doc=Document()
        for i in range(400):
            if i%80==0:
                doc.add_heading(f"Sekcja {i//80+1}",1)
            if i==200:
                table=doc.add_table(2,2)
                table.cell(0,0).merge(table.cell(0,1)).text="Zestawienie"
                table.cell(1,1).text="Stan początkowy"
            doc.add_paragraph(f"Pozycja {i:03}. Treść zapisana w dokumencie.")
        e=self.editor(doc)
        self.assertTrue(e.navigation.isHidden())
        self.assertEqual(e.list.count(),5)
        self.assertGreater(e.edit.document().pageCount(),5)
        self.assertIn("Zestawienie",e.edit.toPlainText())
        c=e.edit.document().find("Stan początkowy")
        self.assertIsNotNone(c.currentTable())
        c.insertText("Weryfikacja zakończona")
        e.edit.setTextCursor(c)
        e.edit.setFocus()
        QTest.keyClick(e.edit,Qt.Key_End,Qt.ControlModifier)
        self.assertIn("399",e.edit.textCursor().block().text())
        e.edit.insertPlainText(" Ostatnia strona.")
        e.edit.moveCursor(QTextCursor.Start)
        e.edit.insertPlainText("Wstęp. ")
        path=self.path/"Cały dokument.docx"
        with patch.object(QFileDialog,"getSaveFileName",return_value=(str(path),"")):
            self.save_button(e).click()
        saved=Document(path)
        self.assertEqual(len(saved.paragraphs),405)
        self.assertTrue(saved.paragraphs[0].text.startswith("Wstęp."))
        self.assertIn("Ostatnia strona.",saved.paragraphs[-1].text)
        self.assertEqual(saved.tables[0].cell(1,1).text,"Weryfikacja zakończona")
        self.assertEqual(saved.tables[0].cell(0,0)._tc.grid_span,2)
        again=self.editor(saved)
        self.assertEqual(e.edit.document().pageCount(),again.edit.document().pageCount())

    def test_manual_breaks_and_multiple_pages_in_one_paragraph(self):
        d=Document()
        p=d.add_paragraph("Strona pierwsza")
        p.add_run().add_break(WD_BREAK.PAGE)
        p.add_run("Strona druga")
        d.add_page_break()
        d.add_paragraph("Strona trzecia")
        e=self.editor(d)
        self.assertEqual(e.edit.document().pageCount(),3)
        c=e.edit.document().find("druga")
        c.insertText("środkowa")
        e.edit.setTextCursor(c)
        e.commit()
        self.assertIn("Strona środkowa",word.text(e.paras[0]))
        self.assertEqual(len(e.paras),3)
        self.assertEqual(len(list(e.doc.element.iter(qn("w:br")))),2)

    def test_save_shortcut_existing_target_cancel_and_conflict(self):
        e=self.editor()
        e.edit.setPlainText("Pierwszy zapis")
        file=self.path/"Wycena.docx"
        with patch.object(QFileDialog,"getSaveFileName",return_value=("","")):
            self.save_button(e).click()
        self.assertFalse(file.exists())
        with patch.object(QFileDialog,"getSaveFileName",return_value=(str(file),"")) as picker:
            self.save_button(e).click()
            self.assertEqual(Document(file).paragraphs[0].text,"Pierwszy zapis")
            e.edit.setPlainText("Drugi zapis")
            e.commit()  # Ctrl+S must still write to disk after project autosave.
            e.edit.setFocus()
            QTest.keyClick(e.edit,Qt.Key_S,Qt.ControlModifier)
            self.assertEqual(picker.call_count,1)
        self.assertEqual(Document(file).paragraphs[0].text,"Drugi zapis")
        draft=DocumentDraft.open(self.store,self.project,"docx",e.draft.id)
        reopened=self.editor(draft=draft)
        reopened.edit.setPlainText("Po otwarciu")
        self.save_button(reopened).click()
        self.assertEqual(Document(file).paragraphs[0].text,"Po otwarciu")
        src=Document()
        src.add_paragraph("Zewnętrzna zmiana")
        src.save(file)
        reopened.edit.setPlainText("Moje dane")
        with patch.object(QMessageBox,"information"),patch.object(QFileDialog,"getSaveFileName",return_value=("","")):
            reopened.save_file()
        self.assertEqual(Document(file).paragraphs[0].text,"Zewnętrzna zmiana")

    def test_open_disk_then_save_as_and_save_again(self):
        d=Document()
        d.add_paragraph("Oryginał")
        old=self.path/"Pierwotna.docx"
        new=self.path/"Nowa.docx"
        d.save(old)
        e=self.editor()
        with patch.object(QFileDialog,"getOpenFileName",return_value=(str(old),"")):
            e.open_file()
        e.edit.setPlainText("Poprawiony")
        e.save_file()
        self.assertEqual(Document(old).paragraphs[0].text,"Poprawiony")
        with patch.object(QFileDialog,"getSaveFileName",return_value=(str(new),"")):
            e.export()
        e.edit.setPlainText("Osobna kopia")
        e.save_file()
        self.assertEqual(Document(old).paragraphs[0].text,"Poprawiony")
        self.assertEqual(Document(new).paragraphs[0].text,"Osobna kopia")

    def test_mouse_drag_picture_then_exact_size_and_undo(self):
        image=self.path/"obraz.png"
        Image.new("RGB",(200,100),"#d09242").save(image)
        d=Document()
        p=d.add_paragraph("Dwa zdjęcia")
        for _ in range(2):
            d.add_picture(str(image),width=Cm(4))
        e=self.editor(d)
        e.edit.setFocus()
        cur=e.edit.textCursor()
        cur.movePosition(QTextCursor.End)
        cur.movePosition(QTextCursor.PreviousCharacter,QTextCursor.KeepAnchor)
        e.edit.setTextCursor(cur)
        pic=e.edit.picture()
        rect=e.edit.picture_rect(pic)
        QTest.mouseClick(e.edit.viewport(),Qt.LeftButton,pos=rect.center().toPoint())
        self.assertEqual(e.ribbon.tabText(e.ribbon.currentIndex()),"Format obrazu")
        start=e.edit.picture_rect(e.edit.picture()).bottomRight().toPoint()
        from PySide6.QtCore import QPoint
        end=start+QPoint(40,20)
        QTest.mousePress(e.edit.viewport(),Qt.LeftButton,pos=start)
        QTest.mouseMove(e.edit.viewport(),end,delay=5)
        QTest.mouseRelease(e.edit.viewport(),Qt.LeftButton,pos=end)
        first,second=word.load(e.draft.data).inline_shapes
        self.assertAlmostEqual(first.width.cm,4,places=2)
        self.assertGreater(second.width.cm,4.7)
        self.assertAlmostEqual(second.width/second.height,2,places=2)
        e.picture_width.setValue(6)
        self.assertAlmostEqual(word.load(e.draft.data).inline_shapes[1].height.cm,3,places=2)
        e.picture_lock.setChecked(False)
        e.picture_height.setValue(4.5)
        file=self.path/"Zdjęcia.docx"
        with patch.object(QFileDialog,"getSaveFileName",return_value=(str(file),"")):
            e.save_file()
        shape=Document(file).inline_shapes[1]
        self.assertAlmostEqual(shape.width.cm,6,places=2)
        self.assertAlmostEqual(shape.height.cm,4.5,places=2)
        self.assertEqual(shape._inline.graphic.graphicData.pic.spPr.cx,shape.width)
        e.history(False)
        self.assertAlmostEqual(word.load(e.draft.data).inline_shapes[1].height.cm,3,places=2)
        with ZipFile(file) as z:
            self.assertEqual(z.read("word/media/image1.png"),image.read_bytes())

    def test_ribbon_icons_borders_shading_multilevel_roundtrip(self):
        d=Document()
        for v in ("Pierwszy","Drugi","Trzeci"):
            d.add_paragraph(v)
        e=self.editor(d)
        e.edit.selectAll()
        for title in ("Punktory","Numerowanie","Lista wielopoziomowa","Obramowania","Cieniowanie akapitu","Malarz formatów"):
            self.assertFalse(self.main_tool(e,title).icon().isNull())
        self.main_tool(e,"Obramowania").click()
        self.main_tool(e,"Cieniowanie akapitu").click()
        self.main_tool(e,"Lista wielopoziomowa").click()
        e.edit.setTextCursor(e.edit.document().find("Drugi"))
        self.main_tool(e,"Zwiększ wcięcie").click()
        doc=word.load(e.draft.data)
        self.assertEqual([x[3] for x in list_labels(doc,word.paragraphs(doc)).values()],["1.","1.1.","2."])
        for p in doc.paragraphs:
            self.assertIsNotNone(p._p.pPr.find(qn("w:pBdr")))
            self.assertEqual(p._p.pPr.find(qn("w:shd")).get(qn("w:fill")),"DFEBF7")
        e.views.setCurrentIndex(1)
        self.assertGreater(len(e.preview.data),1000)
        e.views.setCurrentIndex(0)
        e.edit.selectAll()
        self.main_tool(e,"Punktory").menu().actions()[2].trigger()
        doc=word.load(e.draft.data)
        self.assertTrue(all(x[3]=="▪" for x in list_labels(doc,doc.paragraphs).values()))

    def test_inline_and_find_after_break_within_one_run(self):
        from wallfice.ui import word_commands,word_tools
        from wallfice.editors.word_features import hyperlink
        from PySide6.QtWidgets import QInputDialog
        d=Document()
        run=d.add_paragraph().add_run("Początek 😀")
        run.add_break(WD_BREAK.PAGE)
        run.add_text("Następna karta")
        e=self.editor(d)
        with patch.object(QInputDialog,"getText",return_value=("karta",True)):
            word_tools.search(e,False)
        self.assertEqual(e.edit.textCursor().selectedText(),"karta")
        word_commands.inline(e,lambda doc:hyperlink(doc,"odsyłacz","https://example.com"))
        self.assertEqual(word.text(word.load(e.draft.data).paragraphs[0]),"Początek 😀\nNastępna odsyłacz")
        self.assertEqual(e.edit.document().pageCount(),2)
        word_commands.add_break(e,"page")
        e.edit.insertPlainText("Strona 3")
        e.commit()
        self.assertEqual(e.edit.document().pageCount(),3)
        self.assertTrue(word.text(word.load(e.draft.data).paragraphs[0]).endswith("odsyłacz\nStrona 3"))

    def test_new_table_keeps_caret_in_document_and_accepts_text(self):
        e=self.editor(Document())
        e.mutate(lambda d:d.add_table(2,2),last=True)
        self.assertEqual(e.views.currentIndex(),0)
        self.assertIsNotNone(e.edit.textCursor().currentTable())
        self.assertTrue(e.ribbon.isTabVisible(e.table_tab))
        e.edit.insertPlainText("Pierwsza komórka")
        e.commit()
        from wallfice.ui.word_table import selected_operation
        selected_operation(e,"style","Table Grid")
        tbl=word.load(e.draft.data).tables[0]
        self.assertEqual(tbl.cell(0,0).text,"Pierwsza komórka")
        self.assertEqual(tbl.style.name,"Table Grid")

    def test_borders_on_cells_from_main_editor(self):
        doc=Document()
        tbl=doc.add_table(2,2)
        tbl.cell(1,1).text="Kwota"
        e=self.editor(doc)
        e.edit.setTextCursor(e.edit.document().find("Kwota"))
        self.main_tool(e,"Obramowania").click()
        table=word.load(e.draft.data).tables[0]
        self.assertIsNotNone(table.cell(1,1)._tc.tcPr.find(qn("w:tcBorders")))
        self.assertIsNone(table.cell(0,0)._tc.tcPr.find(qn("w:tcBorders")))
