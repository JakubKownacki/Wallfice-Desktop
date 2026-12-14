"""Regression cases for workbook, document and preview fixes shipped in 0.15.1."""
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import unittest
from unittest.mock import patch

from docx import Document
from docx.enum.section import WD_SECTION
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from openpyxl import Workbook, load_workbook
from openpyxl.comments import Comment
from PIL import Image

from wallfice.editors import pdf, word
from wallfice.sheets import advanced
from wallfice.sheets.book import Book, parse
from wallfice.sheets.estimate import make_estimate
from wallfice.sheets.workspace import Draft
from wallfice.storage.workspace import Workspace


def xlsx(wb):
    stream = BytesIO()
    wb.save(stream)
    return stream.getvalue()


def estimate():
    lines = []
    for category, name, qty, unit, price in (("Robocizna", "Malowanie", 50, "m²", 35),
                                             ("Materiały", "Farba", 10, "l", 24.5)):
        lines.append(dict(category=category, name=name, qty=qty, unit=unit, price=price,
                          currency="PLN", basis="netto", include="Tak"))
    return make_estimate(lines)


def totals(book):
    ws = load_workbook(BytesIO(advanced.baked(book)), data_only=True)["Podsumowanie"]
    return {(r[0],r[1]): r[5] for r in list(ws.values)[4:] if r[0] and r[5]}


class OfficeFixes(unittest.TestCase):
    def test_summary_currency_basis_undo_redo_and_copy(self):
        book = Book(estimate())
        book.set_cells({("Robocizna","F5"):("text","EUR"),("Robocizna","G5"):("text","brutto")})
        expected = {("PLN","netto"):245, ("EUR","brutto"):1750}
        self.assertEqual(totals(book), expected)
        doc = Document(BytesIO(word.offer(book,"Alfa")))
        self.assertIn("Razem: 1750,00 EUR brutto",[p.text for p in doc.paragraphs])
        book.history()
        self.assertEqual(totals(book), {("PLN","netto"):1995})
        book.history(True)
        self.assertEqual(totals(Book(advanced.baked(book))), expected)
        book.set_cells({("Robocizna","G5"):("text","netto")})
        self.assertEqual(totals(book),{("PLN","netto"):245,("EUR","netto"):1750})

    def test_unspecified_basis_and_mixed_case_agree_in_xlsx_and_docx(self):
        book = Book(estimate())
        book.set_cells({("Robocizna","F5"):("text","pln"),("Robocizna","G5"):("blank",None),
                        ("Materiały","G5"):("text","nieokreślona")})
        self.assertEqual(totals(book),{("PLN","nieokreślona"):1995})
        text = [p.text for p in Document(BytesIO(word.offer(book,"Alfa"))).paragraphs]
        self.assertEqual([p for p in text if p.startswith("Razem")], ["Razem: 1995,00 PLN nieokreślona"])

    def test_legacy_draft_and_export_keep_manual_notes(self):
        old = load_workbook(BytesIO(estimate()))
        old["Podsumowanie"]["A7"] = "Dopisek autora"
        old["Podsumowanie"]["C7"] = "=5+5"
        with TemporaryDirectory() as home:
            store = Workspace(Path(home))
            try:
                p = store.new_project("Remont")
                state = json.dumps({"edits":{"Robocizna":{"F5":["text","EUR"]}}})
                with store.db:
                    ident=store.db.execute("INSERT INTO sheet_drafts(project,title,original,state) VALUES(?,?,?,?)",
                                           (p,"Kosztorys",xlsx(old),state)).lastrowid
                book=Draft.open(store,p,ident).book
                self.assertEqual(totals(book),{("EUR","netto"):1750,("PLN","netto"):245})
                self.assertEqual(book.raw("Podsumowanie","C7"),("formula","=5+5"))
                old["Robocizna"]["F5"]="USD"
                self.assertEqual(totals(Book(xlsx(old))),{("USD","netto"):1750,("PLN","netto"):245})
            finally:
                store.db.close()

    def test_sort_moves_comments_vml_and_links_and_preserves_outside(self):
        wb=Workbook()
        sheet=wb.active
        for line in (("Nazwa","Cena","Uwagi"),("A",10,1),("B",30,2),("C",20,3)):
            sheet.append(line)
        for row in (2,3,4):
            cell=sheet[f"A{row}"]
            cell.comment=Comment("Termin "+cell.value,"Autor")
            cell.hyperlink="https://example.org/"+cell.value
        sheet["C2"].comment=Comment("Zostaje","Autor")
        sheet["C2"].hyperlink="#C1"
        original=xlsx(wb)
        b=Book(original)
        b.replace_package(advanced.sort_rows(b,sheet.title,(1,1,4,2),2,True))
        data=advanced.baked(b)
        check=load_workbook(BytesIO(data)).active
        for cell in (check["A2"],check["A3"],check["A4"]):
            self.assertEqual(cell.comment.text,"Termin "+cell.value)
            self.assertEqual(cell.hyperlink.target,"https://example.org/"+cell.value)
        self.assertEqual(check["C2"].comment.text,"Zostaje")
        self.assertEqual(check["C2"].hyperlink.target,"#C1")
        def anchors(content):
            parts=advanced.parts_of(content)
            vml=parse(next(data for name,data in parts.items() if name.endswith(".vml")))
            return [tuple(int(node.xpath("./*[local-name()=$k]",k=tag)[0].text) for tag in ("Row","Column"))
                    for node in vml.xpath("//*[local-name()='ClientData' and @ObjectType='Note']")]
        old=anchors(original)
        self.assertEqual(anchors(data),[({1:3,2:1,3:2}[i] if j==0 else i,j) for i,j in old])
        b.history()
        self.assertEqual(anchors(advanced.baked(b)),old)

    def test_partial_range_links(self):
        mapping={2:4,3:2,4:3}
        areas=advanced.relocated_links("A1:C3",(1,2,4,3),mapping)
        from openpyxl.utils import range_boundaries
        def cells(refs):
            result=set()
            for item in refs:
                left,top,right,last=range_boundaries(item)
                result.update((row,col) for row in range(top,last+1) for col in range(left,right+1))
            return result
        self.assertEqual(cells(areas),{(mapping.get(row,row) if col>=2 else row,col)
                                      for row,col in cells(["A1:C3"])})

    def test_filter_changes_save_reopen_and_clear_keep_manual_visibility(self):
        wb=Workbook()
        s=wb.active
        for v in ("Klient","A","B","A","C"):
            s.append([v])
        s.row_dimensions[3].hidden=True
        s.row_dimensions[9].hidden=True
        f=advanced.filter_rows(Book(xlsx(wb)),s.title,(1,1,5,1),1,"A")
        # Save using another spreadsheet library before reopening in Wallfice.
        restored=Book(xlsx(load_workbook(BytesIO(f))))
        self.assertEqual(restored.sheets[s.title].hidden_rows,[3,5,9])
        f=advanced.filter_rows(restored,s.title,(1,1,5,1),1,"B")
        self.assertEqual(Book(f).sheets[s.title].hidden_rows,[2,3,4,5,9])
        f=advanced.filter_rows(Book(f),s.title,(1,1,5,1),1,None)
        self.assertEqual(Book(f).sheets[s.title].hidden_rows,[3,9])

    def test_number_on_inherited_footer_copies_content_and_relationships(self):
        doc=Document()
        f=doc.sections[0].footer
        p=f.paragraphs[0]
        p.add_run("Biuro Alfa").bold=True
        stream=BytesIO()
        Image.new("RGB",(8,8),"green").save(stream,"PNG")
        stream.seek(0)
        p.add_run().add_picture(stream)
        link=OxmlElement("w:hyperlink")
        link.set(qn("r:id"), f.part.relate_to("https://example.org/alfa",RT.HYPERLINK,is_external=True))
        link.append(word.styled_run("Kontakt"))
        p._p.append(link)
        doc.add_section(WD_SECTION.NEW_PAGE)
        doc.add_section(WD_SECTION.NEW_PAGE)
        word.page_number(doc,2)
        d=Document(BytesIO(word.saved(doc)))
        self.assertTrue(d.sections[1].footer.is_linked_to_previous)
        for i in (0,2):
            footer=d.sections[i].footer
            self.assertEqual(footer.paragraphs[0].runs[0].text,"Biuro Alfa")
            self.assertTrue(footer.paragraphs[0].runs[0].bold)
            part=footer.part
            drawing=next(part.element.iter(qn("a:blip")))
            self.assertEqual(part.related_parts[drawing.get(qn("r:embed"))].blob,stream.getvalue())
            href=next(part.element.iter(qn("w:hyperlink")))
            self.assertEqual(part.rels[href.get(qn("r:id"))].target_ref,"https://example.org/alfa")
            self.assertEqual(len(list(part.element.iter(qn("w:fldSimple")))),int(i==2))

    def test_pdf_preview_changes_after_form_edit_and_reopen(self):
        from PySide6.QtWidgets import QApplication,QInputDialog
        from wallfice.ui.document_editor import PdfEditor
        from pypdf import PdfWriter
        from pypdf.generic import ArrayObject,DictionaryObject,NameObject,TextStringObject,RectangleObject
        k=NameObject
        writer=PdfWriter()
        page=writer.add_blank_page(220,280)
        widget=DictionaryObject({k("/FT"):k("/Tx"),k("/Subtype"):k("/Widget"),k("/Type"):k("/Annot"),k("/T"):TextStringObject("Klient"),
                                 k("/Rect"):RectangleObject((15,18,190,43)),k("/DA"):TextStringObject("/Helv 12 Tf 0 g")})
        font=writer._add_object(DictionaryObject({k("/Type"):k("/Font"),k("/Subtype"):k("/Type1"),k("/BaseFont"):k("/Helvetica")}))
        ref=writer._add_object(widget)
        page[k("/Annots")]=ArrayObject([ref])
        form=DictionaryObject({k("/Fields"):ArrayObject([ref]),k("/DR"):DictionaryObject({k("/Font"):DictionaryObject({k("/Helv"):font})})})
        writer.root_object[k("/AcroForm")]=writer._add_object(form)
        data=pdf.set_field(pdf.saved(writer),"Klient","Jan")
        app=QApplication.instance() or QApplication([])
        with TemporaryDirectory() as directory:
            store=Workspace(Path(directory))
            try:
                project=store.new_project("Test PDF")
                dlg=PdfEditor(None,store,project,"pdf",data,"Formularz")
                before=dlg.preview.pixmap().toImage()
                with patch.object(QInputDialog,"getItem",return_value=("Klient",True)),patch("wallfice.ui.document_editor.ask_text",return_value="Alicja Nowak"):
                    dlg.form()
                new=dlg.preview.pixmap().toImage()
                self.assertNotEqual(before,new)
                self.assertEqual(pdf.fields(dlg.draft.data)["Klient"],"Alicja Nowak")
                dlg.history(False)
                self.assertEqual(before,dlg.preview.pixmap().toImage())
                dlg.history(True)
                dlg.close()
                opened=PdfEditor(None,store,project,"pdf")
                self.assertEqual(new,opened.preview.pixmap().toImage())
                opened.close()
            finally:
                store.db.close()
