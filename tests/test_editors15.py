"""Regression cases for native editing, original package retention, and project drafts."""
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile
from openpyxl import load_workbook
from docx import Document
from docx.oxml.ns import qn
from pypdf import PdfWriter
from pypdf.generic import ArrayObject,DictionaryObject,NameObject,TextStringObject,RectangleObject
from wallfice.editors import pdf,word
from wallfice.editors.files import DocumentDraft
from wallfice.sheets import advanced as x
from wallfice.sheets.book import Book,blank_bytes
from wallfice.sheets.workspace import Draft,estimate_draft
from wallfice.storage.workspace import Workspace

ROOT=Path(__file__).resolve().parents[1]
OFFER=ROOT/"examples/Kosztorys-0.14/Oferta-remontu-biura.csv"


class Editors15(unittest.TestCase):
    def setUp(self):
        self.home=TemporaryDirectory()
        self.store=Workspace(Path(self.home.name))
        self.pid=self.store.new_project("Test edycji")
        self.addCleanup(self.home.cleanup)
        self.addCleanup(self.store.db.close)

    def sample(self):
        parts,path,sheet=x.new_tab(Book(blank_bytes()),"Cennik",[("Usługa","Koszt"),("Farba",10),("Praca",350),("Farba",20)])
        return Book(x.packed(parts)),sheet

    def test_pivot_and_chart_roundtrip(self):
        book,s=self.sample()
        data,name=x.pivot(book,s,(1,1,4,2),1,2)
        with BytesIO(data) as f:
            wb=load_workbook(f)
            pivot=wb[name]._pivots[0]
            self.assertEqual(pivot.cache.records.count,3)
            self.assertEqual(pivot.cache.cacheSource.worksheetSource.sheet,s)
            self.assertEqual(wb[name]["B2"].value,30)
            self.assertEqual(wb[name]["B4"].value,380)
            wb.close()
        data,chart=x.chart_report(Book(data),"Wykres",["Nazwa","PLN"],[("Praca",350),("Farba",30)])
        wb=load_workbook(BytesIO(data))
        self.assertEqual(len(wb[chart]._charts),1)
        self.assertEqual(len(wb[name]._pivots),1)
        self.assertEqual(wb[chart]["B2"].value,350)
        wb.close()

    def test_format_filter_sort_undo_and_save(self):
        book,s=self.sample()
        draft=Draft.create(self.store,self.pid,"Dane",book.data)
        b=draft.book
        b.set_cells({(s,"B2"):("number",12)})
        b.replace_package(x.sort_rows(b,s,(1,1,4,2),2,True))
        self.assertEqual(b.value(s,"B2"),350)
        b.history()
        self.assertEqual(b.value(s,"B2"),12)
        b.history()
        self.assertEqual(b.value(s,"B2"),10)
        b.history(True)
        b.history(True)
        b.replace_package(x.filter_rows(b,s,(1,1,4,2),1,"Farba"))
        self.assertEqual(b.sheets[s].hidden_rows,[2])
        b.replace_package(x.conditional(b,s,(2,2,4,2),19))
        b.replace_package(x.format_cells(b,s,(2,2,4,2),'#,##0.00 "PLN"'))
        self.assertEqual(b.display(s,"B2"),"350,00 PLN")
        draft.save()
        again=Draft.open(self.store,self.pid,draft.id)
        self.assertEqual(again.book.display(s,"B2"),"350,00 PLN")
        self.assertTrue(again.book.sheets[s].thresholds)
        w=load_workbook(BytesIO(x.baked(again.book)))
        self.assertEqual(w[s].auto_filter.ref,"A1:B4")
        self.assertEqual(len(w[s].conditional_formatting),1)
        w.close()

    def test_macro_container(self):
        b,s=self.sample()
        parts=x.parts_of(b.data)
        parts["xl/vbaProject.bin"]=b"sentinel-vba-project"
        parts["[Content_Types].xml"]=parts["[Content_Types].xml"].replace(b"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml",b"application/vnd.ms-excel.sheet.macroEnabled.main+xml")
        b=Book(x.packed(parts))
        self.assertTrue(b.macro)
        data,chart=x.chart_report(b,"Wykres",["Nazwa","Cena"],[("Cena",10)])
        self.assertEqual(x.parts_of(data)["xl/vbaProject.bin"],parts["xl/vbaProject.bin"])
        self.assertTrue(Book(data).macro)

    def test_docx_mixed_styles_and_tracked_changes(self):
        d=Document()
        p=d.add_paragraph()
        p.add_run("Stawka ").bold=True
        p.add_run("100 PLN").italic=True
        table=d.add_table(1,1)
        table.cell(0,0).text="Płatność"
        d.sections[0].header.paragraphs[0].text="Nagłówek"
        word.edit(d,0,"Stawka 125 PLN",True)
        saved=word.saved(d)
        for accept,expected in [(False,"Stawka 100 PLN"),(True,"Stawka 125 PLN")]:
            doc=word.load(saved)
            self.assertEqual(len(list(doc.element.iter(qn("w:ins")))),1)
            word.resolve(doc,0,accept)
            word.edit(doc,1,"Przelew")
            word.layout(doc,0,True,2.1,2)
            word.page_number(doc,0)
            again=Document(BytesIO(word.saved(doc)))
            self.assertEqual(again.paragraphs[0].text,expected)
            self.assertTrue(again.paragraphs[0].runs[0].bold)
            self.assertTrue(again.paragraphs[0].runs[-1].italic)
            self.assertEqual(again.tables[0].cell(0,0).text,"Przelew")
            self.assertEqual(again.sections[0].header.paragraphs[0].text,"Nagłówek")
            self.assertIn("PAGE",again.sections[0].footer._element.xml)

    def test_offer_from_edited_sheet(self):
        self.store.import_path(self.pid,OFFER)
        draft,_=estimate_draft(self.store,self.pid,"Kosztorys remontu biura")
        draft.book.set_cells({("Robocizna","B5"):("number",50)})
        doc=Document(BytesIO(word.offer(draft.book,"Biuro Alfa")))
        text=" ".join(p.text for p in doc.paragraphs)
        self.assertIn("1995,00 PLN netto",text)
        self.assertIn("Biuro Alfa",text)
        self.assertTrue(any("1750,00" in c.text for row in doc.tables[0].rows for c in row.cells))

    def test_pdf_text_page_annotation_merge(self):
        data=(ROOT/"examples/Pakiety_biurowe.pdf").read_bytes()
        idx,old,_=pdf.text_objects(data,0)[0]
        changed=pdf.replace_text(data,0,idx,"Nowa łąka")
        self.assertIn("Nowa łąka",[s for _,s,_ in pdf.text_objects(changed,0)])
        self.assertNotIn(old,[s for _,s,_ in pdf.text_objects(changed,0)])
        changed=pdf.annotate(changed,0,"Sprawdzić cenę")
        count=len(pdf.reader(changed).pages)
        changed=pdf.change_pages(changed,0,"append",pdf.blank())
        changed=pdf.change_pages(changed,0,"rotate")
        changed=pdf.change_pages(changed,0,"down")
        self.assertEqual(pdf.reader(changed).pages[1].rotation,90)
        self.assertEqual(pdf.reader(changed).pages[1]["/Annots"][0].get_object()["/Contents"],"Sprawdzić cenę")
        self.assertEqual(len(pdf.reader(pdf.change_pages(changed,count,"delete")).pages),count)

    def test_pdf_form(self):
        w=PdfWriter()
        p=w.add_blank_page(220,280)
        k=NameObject
        field=DictionaryObject({k("/FT"):k("/Tx"),k("/Subtype"):k("/Widget"),k("/Type"):k("/Annot"),k("/T"):TextStringObject("Imię"),
              k("/Rect"):RectangleObject((15,18,190,43)),k("/V"):TextStringObject("Jan"),k("/DA"):TextStringObject("/Helv 12 Tf 0 g")})
        font=w._add_object(DictionaryObject({k("/Type"):k("/Font"),k("/Subtype"):k("/Type1"),k("/BaseFont"):k("/Helvetica")}))
        ref=w._add_object(field)
        p[k("/Annots")]=ArrayObject([ref])
        form=DictionaryObject({k("/Fields"):ArrayObject([ref]),k("/DR"):DictionaryObject({k("/Font"):DictionaryObject({k("/Helv"):font})})})
        w.root_object[k("/AcroForm")]=w._add_object(form)
        data=pdf.set_field(pdf.saved(w),"Imię","Alicja")
        self.assertEqual(pdf.fields(data)["Imię"],"Alicja")

    def test_real_scan_corrected_search_layer(self):
        data=(ROOT/"examples/ocr/Oferta-skan.pdf").read_bytes()
        lines=pdf.scan_lines(data,0)
        self.assertTrue(lines)
        lines[0][0]="OFERTA POPRAWIONA"
        out=pdf.add_ocr(data,0,lines)
        self.assertIn(lines[0][0],[s for _,s,_ in pdf.text_objects(out,0)])

    def test_project_concurrent_document(self):
        a=DocumentDraft(self.store,self.pid,"pdf","PDF",pdf.blank())
        b=DocumentDraft.open(self.store,self.pid,"pdf",a.id)
        a.change(pdf.annotate(a.data,0,"A"))
        b.change(pdf.annotate(b.data,0,"B"))
        self.assertNotEqual(a.id,b.id)
        b.history()
        self.assertFalse(pdf.reader(b.data).pages[0].get("/Annots"))
        other=self.store.new_project("Inny")
        with self.assertRaises(ValueError):DocumentDraft.open(self.store,other,"pdf",a.id)

    def test_normal_editor_controls(self):
        from PySide6.QtWidgets import QApplication,QWidget
        from wallfice.ui.document_editor import WordEditor,PdfEditor
        app=QApplication.instance() or QApplication([])
        e=WordEditor(None,self.store,self.pid,"docx")
        e.edit.setPlainText("Przykładowa oferta")
        e.commit()
        self.assertEqual(Document(BytesIO(e.draft.data)).paragraphs[0].text,"Przykładowa oferta")
        e.history(False)
        self.assertEqual(e.edit.toPlainText(),"")
        e.history(True)
        e.tracking(True)
        e.edit.setPlainText("Zmieniona oferta")
        e.commit()
        self.assertIn("trackRevisions",word.load(e.draft.data).settings.element.xml)
        self.assertIn("w:del",word.load(e.draft.data).element.xml)
        e.close()
        p=PdfEditor(None,self.store,self.pid,"pdf")
        self.assertFalse(p.preview.pixmap().isNull())
        p.pages("rotate")
        self.assertEqual(p.doc.pages[0].rotation,90)
        p.close()

    def test_pivot_refresh_date_and_insert_pdf(self):
        book,s=self.sample()
        data,name=x.pivot(book,s,(1,1,4,2),1,2)
        b=Book(data)
        b.set_cells({(s,"B2"):("number",40),(name,"E9"):("text","Moja uwaga")})
        b=Book(x.refresh_pivot(b,name))
        self.assertEqual(b.value(name,"B2"),60)
        self.assertEqual(b.value(name,"B4"),410)
        self.assertEqual(b.value(name,"E9"),"Moja uwaga")
        b=Book(x.format_cells(b,s,(2,4,2,4),"yyyy-mm-dd"))
        b.set_cells({(s,"D2"):("text","2026-12-10")})
        self.assertEqual(b.display(s,"D2"),"2026-12-10")
        data=pdf.insert_text(pdf.blank(),0,"Oferta Łódź",24,36,14)
        self.assertIn("Oferta Łódź",[v for _,v,_ in pdf.text_objects(data,0)])

    def test_download_workflow_in_desktop(self):
        from PySide6.QtWidgets import QApplication,QFileDialog,QInputDialog,QWidget
        from wallfice.ui.document_editor import WordEditor,PdfEditor
        from wallfice.ui.sheet_editor import SheetEditor
        from wallfice.ui import sheet_tools
        from types import SimpleNamespace
        app=QApplication.instance() or QApplication([])
        parent=QWidget()
        parent.store,parent.project=self.store,self.pid
        office=SimpleNamespace(w=parent)
        self.store.import_path(self.pid,OFFER)
        draft,_=estimate_draft(self.store,self.pid,"Zrób mi kosztorys remontu biura")
        e=SheetEditor(office,draft)
        e.prompt.setText("Zmień ilość malowania na 50")
        e.command()
        with patch.object(sheet_tools,"show_chart") as shown:
            e.prompt.setText("Pokaż pięć najdroższych pozycji i dodaj wykres")
            e.command()
            shown.assert_called_once()
        folder=Path(self.home.name)
        with patch.object(QFileDialog,"getSaveFileName",return_value=(str(folder/"Kosztorys.xlsx"),"")):
            e.download()
        book=load_workbook(folder/"Kosztorys.xlsx",data_only=True)
        self.assertEqual(book["Najdroższe pozycje"]["B2"].value,1750)
        self.assertEqual(book["Podsumowanie"]["F5"].value,1995)
        self.assertEqual(len(book["Najdroższe pozycje"]._charts),1)
        def receive(dlg):
            dlg.views.setCurrentIndex(1)
            self.assertIn("Malowanie ścian",dlg.preview.toPlainText())
            with patch.object(QFileDialog,"getSaveFileName",return_value=(str(folder/"Oferta.docx"),"")):
                dlg.export()
            return 0
        with patch.object(QInputDialog,"getText",return_value=("Biuro Alfa",True)),patch.object(WordEditor,"exec",new=receive):
            e.prompt.setText("Z tego kosztorysu przygotuj ofertę dla klienta")
            e.command()
        self.assertTrue((folder/"Oferta.docx").is_file())
        p=PdfEditor(parent,self.store,self.pid,"pdf",(ROOT/"examples/Pakiety_biurowe.pdf").read_bytes(),"Dokument")
        with patch.object(QInputDialog,"getText",return_value=("Projekt Łódź",True)):
            p.replace()
        with patch.object(QFileDialog,"getSaveFileName",return_value=(str(folder/"Zmieniony.pdf"),"")):
            p.export()
        self.assertIn("Projekt Łódź",[v for _,v,_ in pdf.text_objects((folder/"Zmieniony.pdf").read_bytes(),0)])
        e.close()
        p.close()
        parent.close()

    def test_link_refresh_macro_and_preview(self):
        from PySide6.QtWidgets import QApplication,QFileDialog,QInputDialog,QWidget
        from wallfice.ui import sheet_tools
        from wallfice.ui.sheet_editor import SheetEditor
        from wallfice.editors.word_preview import content
        from types import SimpleNamespace
        from PIL import Image
        app=QApplication.instance() or QApplication([])
        parent=QWidget()
        parent.store,parent.project=self.store,self.pid
        draft=Draft.create(self.store,self.pid,"Połączenie",blank_bytes())
        e=SheetEditor(SimpleNamespace(w=parent),draft)
        csv=Path(self.home.name)/"dane.csv"
        csv.write_text("Typ;Ilość\nFarba;10\nPraca;11",encoding="utf-8")
        with patch.object(QFileDialog,"getOpenFileName",return_value=(str(csv),"")):
            sheet_tools.external(e)
        name=e.current()[1]
        csv.write_text("Typ;Ilość\nFarba;21",encoding="utf-8")
        sheet_tools.external(e,True)
        self.assertEqual(e.book.value(name,"B2"),21)
        self.assertEqual(e.book.raw(name,"B3")[0],"blank")
        sheet_tools.record(e)
        e.edit({(name,"B2"):("number",42)})
        with patch.object(QInputDialog,"getText",return_value=("Cena",True)):
            sheet_tools.record(e)
        e.history(False)
        with patch.object(sheet_tools,"choose",return_value="Cena"):
            sheet_tools.replay(e)
        self.assertEqual(e.book.value(name,"B2"),42)
        image=BytesIO()
        Image.new("RGB",(30,24),"green").save(image,format="PNG")
        image.seek(0)
        doc=Document()
        doc.add_heading("Oferta",0)
        doc.add_picture(image)
        doc.add_table(1,1).cell(0,0).text="Płatność"
        html=content(doc)
        for token in ("data:image/png;base64,","<table","<h1","Płatność"):
            self.assertIn(token,html)
        e.close()
        parent.close()
