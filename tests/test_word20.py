from contextlib import closing
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile
from types import SimpleNamespace
import re

from docx import Document
from docx.enum.section import WD_SECTION
from docx.oxml.ns import qn
from docx.shared import Cm
from openpyxl import Workbook
from PIL import Image
from pypdf import PdfReader
from PySide6.QtCore import Qt, QPointF
from PySide6.QtGui import QTextCursor, QColor
from PySide6.QtWidgets import QApplication, QInputDialog, QFileDialog, QTableWidgetSelectionRange

from wallfice.editors import word, word_features as features
from wallfice.editors.files import DocumentDraft
from wallfice.storage.workspace import Workspace
from wallfice.ui.document_editor import WordEditor
from wallfice.ui import word_commands as cmd, word_desktop, word_paper, word_spelling, word_table
from wallfice.ui.word_ink import Pad


class Word20(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])

    def setUp(self):
        self.temp=TemporaryDirectory()
        self.path=Path(self.temp.name)
        self.store=Workspace(self.path/"profil")
        self.project=self.store.new_project("Dokumenty")
        self.windows=[]

    def tearDown(self):
        for e in self.windows:
            e.close()
            e.deleteLater()
        self.store.db.close()
        self.temp.cleanup()

    def editor(self,doc=None,draft=None):
        data=word.saved(doc) if doc is not None else (None if draft else word.blank())
        e=WordEditor(None,self.store,self.project,"docx",data,"Pismo",draft=draft)
        self.windows.append(e)
        return e

    def select(self,e,a,b):
        cur=e.edit.textCursor()
        cur.setPosition(a)
        cur.setPosition(b,QTextCursor.KeepAnchor)
        e.edit.setTextCursor(cur)

    def test_empty_typing_and_ribbon_formatting(self):
        e=self.editor()
        e.edit.setPlainText("H2O w biurze")
        self.select(e,1,2)
        e.format_range("sub")
        e.format_range("highlight","#ffff00")
        e.commit()
        doc=word.load(e.draft.data)
        middle=next(r for r in doc.paragraphs[0].runs if r.text=="2")
        self.assertTrue(middle.font.subscript)
        self.assertIsNotNone(middle.font.highlight_color)
        self.assertAlmostEqual(doc.sections[0].page_width.cm,21,places=2)
        e.format_range("highlight",None)
        e.commit()
        doc=word.load(e.draft.data)
        self.assertIsNone(next(r for r in doc.paragraphs[0].runs if r.text=="2").font.highlight_color)
        e.use_style("Heading 2")
        self.assertEqual(word.load(e.draft.data).paragraphs[0].style.name,"Heading 2")
        e.edit.append("Nowy")
        e.commit()
        e.history(False)
        self.assertNotIn("Nowy",e.edit.toPlainText())

    def test_inline_objects_keep_location_media_and_relationships(self):
        e=self.editor()
        e.edit.setPlainText("😀A Z")
        self.select(e,3,3)
        cmd.inline(e,lambda d:features.hyperlink(d,"Strona","https://example.org"))
        with patch.object(QInputDialog,"getMultiLineText",return_value=("Źródło danych",True)):
            cmd.add_note(e)
        pic=self.path/"rys.png"
        Image.new("RGB",(22,18),"red").save(pic)
        with patch.object(QFileDialog,"getOpenFileName",return_value=(str(pic),"")):
            cmd.add_picture(e)
        cmd.type_text(e,"tekst")
        e.commit()
        d=word.load(e.draft.data)
        self.assertEqual(word.text(d.paragraphs[0]),"😀AStronatekst Z")
        nodes=[c.tag for c in d.paragraphs[0]._p]
        self.assertIn(qn("w:hyperlink"),nodes)
        self.assertEqual(len(d.inline_shapes),1)
        self.assertFalse(e.edit.isReadOnly())
        with ZipFile(BytesIO(e.draft.data)) as z:
            self.assertIn("Źródło danych",z.read("word/footnotes.xml").decode())
            self.assertIn("https://example.org",z.read("word/_rels/document.xml.rels").decode())
        pdf=PdfReader(BytesIO(word_paper.pdf_bytes(d)))
        self.assertIn("Źródło"," ".join(page.extract_text() for page in pdf.pages))

    def test_csv_excel_series_keeps_template_and_format(self):
        e=self.editor()
        e.edit.setPlainText("Dzień dobry, .")
        self.select(e,13,13)
        csv=self.path/"dane.csv"
        csv.write_text('Imię;Miasto\nŻaneta;Łódź\nMichał;Kraków',encoding="utf-8-sig")
        with patch.object(QFileDialog,"getOpenFileName",return_value=(str(csv),"")):
            cmd.select_recipients(e)
        with patch.object(QInputDialog,"getItem",return_value=("Imię",True)):
            cmd.add_merge_field(e)
        cmd.type_text(e," z ")
        with patch.object(QInputDialog,"getItem",return_value=("Miasto",True)):
            cmd.add_merge_field(e)
        d=word.load(e.draft.data)
        self.assertEqual(len(list(d.element.iter(qn("w:fldSimple")))),2)
        before=e.draft.data
        out=self.path/"listy.zip"
        with patch.object(QFileDialog,"getSaveFileName",return_value=(str(out),"")):
            cmd.merge_finish(e)
        self.assertEqual(before,e.draft.data)
        with ZipFile(out) as series:
            self.assertEqual(series.namelist(),["List-001.docx","List-002.docx"])
            self.assertEqual(Document(BytesIO(series.read("List-002.docx"))).paragraphs[0].text,"Dzień dobry, Michał z Kraków.")
        book=Workbook()
        book.active.append(["Imię","Miasto"])
        book.active.append(["Łukasz","Poznań"])
        xlsx=self.path/"lista.xlsx"
        book.save(xlsx)
        self.assertEqual(features.recipients(xlsx),[{"Imię":"Łukasz","Miasto":"Poznań"}])
        old=out.read_bytes()
        with self.assertRaises(ValueError):
            features.merge_archive(before,[{"Imię":"A"}],out)
        self.assertEqual(old,out.read_bytes())

    def test_toc_design_update_and_section_navigation(self):
        d=Document()
        d.add_heading("Wstęp",1)
        d.add_paragraph("Tekst")
        d.add_section(WD_SECTION.NEW_PAGE)
        d.add_heading("Oferta",2)
        features.contents_table(d,0)
        self.assertIn(' TOC ',d.element.xml)
        d.paragraphs[-1].text="Harmonogram"
        features.contents_table(d,0,True)
        features.design(d,"Nowoczesny")
        from lxml import etree
        xml=etree.tostring(d.element.body.find(qn("w:sdt")),encoding="unicode")
        self.assertIn("Harmonogram",xml)
        self.assertNotIn("Oferta",xml)
        self.assertEqual(d.styles["Normal"].font.name,"Arial")
        e=self.editor(d)
        e.refresh(len(e.paras)-1)
        self.assertEqual(e.section(e.doc),1)
        cmd.set_paper(e,"A5",(14.8,21))
        self.assertAlmostEqual(word.load(e.draft.data).sections[1].page_width.cm,14.8,places=2)

    def test_print_preview_pages_header_footer_and_orientation(self):
        d=word.load(word.blank())
        d.sections[0].header.paragraphs[0].text="Firma Alfa"
        word.page_number(d,0)
        d.paragraphs[0].text="Pierwsza strona"
        d.add_page_break()
        d.add_paragraph("Druga strona")
        e=self.editor(d)
        cmd.set_orientation(e,True)
        e.views.setCurrentIndex(1)
        pdf=PdfReader(BytesIO(e.preview.data))
        self.assertEqual(len(pdf.pages),2)
        for i,page in enumerate(pdf.pages,1):
            text=re.sub(r"\s+"," ",page.extract_text())
            self.assertIn("Firma Alfa",text)
            self.assertIn("Strona "+str(i),text)
            self.assertGreater(page.mediabox.width,page.mediabox.height)
        self.assertIn("Druga",pdf.pages[1].extract_text())
        e.preview.page.setValue(2)
        e.preview.zoom.setCurrentText("125%")
        self.assertFalse(e.preview.sheet.pixmap().isNull())

    def test_table_selection_merge_and_color(self):
        d=Document()
        tab=d.add_table(3,3)
        tab.cell(0,0).text="Cena"
        tab.cell(0,1).text="Netto"
        e=self.editor(d)
        e.views.setCurrentIndex(2)
        g=e.table_grid
        g.setRangeSelected(QTableWidgetSelectionRange(0,0,0,1),True)
        word_table.selected_operation(e,"merge")
        self.assertEqual(g.columnSpan(0,0),2)
        self.assertIn("Netto",word.load(e.draft.data).tables[0].cell(0,0).text)
        g.setCurrentCell(1,1)
        with patch("PySide6.QtWidgets.QColorDialog.getColor",return_value=QColor("#eef0aa")):
            word_table.selected_operation(e,"fill")
        self.assertEqual(g.item(1,1).background().color().name(),"#eef0aa")

    def test_desktop_save_and_recover_after_reopen_and_conflict(self):
        e=self.editor()
        self.addCleanup(patch.stopall)
        patch.object(word_desktop,"office_executable",return_value=Path("WINWORD.EXE")).start()
        launch=patch.object(word_desktop.subprocess,"Popen").start()
        word_desktop.edit_project(e)
        path=Path(launch.call_args.args[0][1])
        id_=e.draft.id
        e.close()
        external=Document(path)
        external.add_paragraph("Wersja z Worda")
        external.save(path)
        opened=self.editor(draft=DocumentDraft.open(self.store,self.project,"docx",id_))
        word_desktop.sync_project(opened)
        self.assertIn("Wersja z Worda",opened.edit.toPlainText())
        opened.edit.append("Moja zmiana")
        opened.commit()
        external.add_paragraph("Równolegle")
        external.save(path)
        word_desktop.sync_project(opened)
        rows=self.store.db.execute("SELECT id,data FROM editor_files WHERE project=? ORDER BY id",(self.project,)).fetchall()
        self.assertEqual(len(rows),2)
        self.assertIn("Moja zmiana",word.load(rows[0]["data"]).element.xml)
        self.assertIn("Równolegle",word.load(rows[1]["data"]).element.xml)

    def test_polish_spelling_and_ink(self):
        d=Document()
        p=d.add_paragraph()
        p.add_run("Biuro ").bold=True
        p.add_run("i biurro.")
        word_spelling.apply(d,{"biurro":"biuro"},False)
        self.assertEqual(p.text,"Biuro i biuro.")
        self.assertTrue(p.runs[0].bold)
        worker=word_spelling.Check(None,["biuro","biurro"])
        results=[]
        worker.ready.connect(lambda dictionary,issues:results.extend(issues))
        worker.run()
        self.assertEqual(results,["biurro"])
        pad=Pad(None)
        pad.strokes=[(QColor("blue"),4,[QPointF(5,6),QPointF(80,40)])]
        raw,w=pad.png()
        image=Image.open(BytesIO(raw))
        self.assertEqual(image.mode,"RGBA")
        self.assertLess(image.width,100)

    def test_command_search_equation_and_print_selection(self):
        from PySide6.QtPrintSupport import QPrinter
        from PySide6.QtGui import QPageRanges
        e=self.editor()
        e.edit.setPlainText("Wzór: ")
        self.select(e,6,6)
        cmd.inline(e,lambda d:features.equation("Ułamek","a+b","c"))
        cmd.type_text(e,".")
        e.commit()
        self.assertIn("m:den",word.load(e.draft.data).element.xml)
        self.assertFalse(e.edit.isReadOnly())
        e.command_search.completer().activated[str].emit("Pokaż lub ukryj znaki formatowania  ·  Narzędzia główne")
        from PySide6.QtGui import QTextOption
        self.assertTrue(e.edit.document().defaultTextOption().flags() & QTextOption.ShowTabsAndSpaces)
        d=Document()
        d.add_paragraph("Arkusz pierwszy")
        d.add_page_break()
        d.add_paragraph("Arkusz drugi")
        printer=QPrinter(QPrinter.HighResolution)
        printer.setOutputFormat(QPrinter.PdfFormat)
        dest=self.path/"druk.pdf"
        printer.setOutputFileName(str(dest))
        printer.setFullPage(True)
        ranges=QPageRanges()
        ranges.addPage(2)
        word_paper.paint(d,printer,ranges)
        result=PdfReader(dest)
        self.assertEqual(len(result.pages),1)
        self.assertIn("drugi",result.pages[0].extract_text())
