from decimal import Decimal
from email import policy
from email.parser import BytesParser
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch,Mock
from docx import Document
from docx.enum.section import WD_SECTION,WD_ORIENT
from docx.shared import Cm
from openpyxl import load_workbook
from PIL import Image
from PySide6.QtWidgets import QApplication,QMessageBox
from PySide6.QtGui import QTextCursor
from pypdf import PdfReader
from wallfice.editors import pdf,pdf_extra,word
from wallfice.editors.files import DocumentDraft
from wallfice.office import catalog,desk_commands as desk,prices,quotes,scope,sync,versions
from wallfice.sheets.book import Book,blank_bytes,user_value
from wallfice.sheets.workspace import Draft
from wallfice.storage.workspace import Workspace
from wallfice.ui import daily,editor_ai,sheet_tools
from wallfice.ui.document_editor import WordEditor,PdfEditor
from wallfice.ui.word_paper import pdf_bytes


class Upgrade25(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])

    def setUp(self):
        self.temp=TemporaryDirectory()
        self.base=Path(self.temp.name)
        self.store=Workspace(self.base/"dane")
        self.p=self.store.new_project("Biuro")
        self.folder=self.base/"Dokumenty"
        self.folder.mkdir()
        self.input=catalog.subscribe(self.store.db,self.p,"folder",str(self.folder))

    def tearDown(self):
        self.store.db.close()
        self.temp.cleanup()

    def scan(self):
        source=self.store.db.execute("SELECT * FROM office_inputs WHERE id=?",(self.input,)).fetchone()
        while sync.folders(self.store,source,lambda:False,lambda msg:None):pass

    def add(self,name,value):
        f=self.folder/name
        f.parent.mkdir(exist_ok=True,parents=True)
        f.write_text(value,encoding="utf-8")
        self.scan()

    def test_quantity_space_and_scope(self):
        for sep in (" ","\u00a0","\u202f"):
            self.assertEqual(desk.plan("Kosztorys 1"+sep+"200 palet").quantity,1200)
        for q in ["1 20","1 2","0","10 lub 20","5-10","1,5"]:
            self.assertEqual(desk.plan("Kosztorys "+q+" palet").kind,"ambiguous",q)
        self.add("Alfa/P.txt","Paleta EUR – 45 zł netto za sztukę")
        self.add("Beta/P2.txt","Paleta EUR – 71 zł netto za sztukę")
        query=desk.plan("Zrób kosztorys 1 200 palet z folderu Alfa")
        kind,ident=desk.create(self.store,self.p,query)
        book=Draft.open(self.store,self.p,ident).book
        self.assertEqual(book.value("Materiały","E5"),54000)
        self.assertFalse(book.value("Materiały","A6"))
        _,ident=desk.create(self.store,self.p,desk.plan("Napisz raport z folderu Alfa"))
        data=DocumentDraft.open(self.store,self.p,"docx",ident).data
        content=Document(BytesIO(data)).element.xml
        self.assertIn("P.txt",content)
        self.assertNotIn("P2.txt",content)
        with self.assertRaises(ValueError):scope.members(self.store.db,self.p,"Brak")
        self.add("Beta/Alfa/z.txt","Usługa Z")
        with self.assertRaises(ValueError):scope.members(self.store.db,self.p,"Alfa")
        self.assertEqual(len(scope.members(self.store.db,self.p,"Beta/Alfa")),1)
        with self.assertRaises(ValueError):scope.members(self.store.db,self.store.new_project("Inny"),"Beta")

    def test_change_price_recalculate_and_recover_original(self):
        self.add("Cena.txt","Paleta EUR – 45 zł netto za sztukę")
        _,ident=desk.create(self.store,self.p,desk.plan("Wyceń 10 palet"))
        draft=Draft.open(self.store,self.p,ident)
        self.assertFalse(prices.review(self.store,self.p,draft.book))
        self.add("Cena.txt","Paleta EUR – 54,50 zł netto za sztukę")
        issues=prices.review(self.store,self.p,draft.book)
        self.assertEqual(len(issues),1)
        self.assertEqual(issues[0].replacement["price"],54.5)
        self.assertEqual(prices.stale_drafts(self.store.db,self.p)[0]["id"],draft.id)
        draft.book.set_cells(issues[0].edits())
        draft.save()
        self.assertEqual(draft.book.value("Materiały","E5"),545)
        self.assertFalse(prices.stale_drafts(self.store.db,self.p))
        ver=versions.history(self.store,self.p,"xlsx",ident)[0]
        copy=versions.copy_version(self.store,self.p,"xlsx",ident,ver["id"],"Kopia")
        self.assertNotEqual(copy.id,draft.id)
        self.assertEqual(copy.book.value("Materiały","E5"),450)
        self.assertEqual(Draft.open(self.store,self.p,ident).book.value("Materiały","E5"),545)

    def test_quote_package_consistency_and_stale_refusal(self):
        self.add("Alfa.txt","Paleta EUR – 45 zł netto za sztukę")
        self.add("Beta.txt","Paleta EUR – 47 zł netto za sztukę")
        prompt="Przygotuj ofertę na 1 200 palet, dolicz transport 400 zł i 20% marży"
        self.assertEqual(quotes.inputs(prompt),("20","400"))
        rows=quotes.candidates(self.store,self.p,desk.plan(prompt))
        self.assertEqual(len(rows),2)
        calc=quotes.calculate(rows[0],400,20)
        self.assertEqual(calc.value,68000)
        text=quotes.body(rows[0],calc)
        def create():return quotes.save(self.store,self.p,rows,0,calc,"Klient",None,text,pdf_bytes)
        sheet,doc,export=create()
        self.assertEqual(Draft.open(self.store,self.p,sheet).book.value("Wycena","B5"),68000)
        doc_data=DocumentDraft.open(self.store,self.p,"docx",doc).data
        self.assertIn("68 000,00",Document(BytesIO(doc_data)).element.xml)
        blob=self.store.db.execute("SELECT mail FROM quote_exports WHERE sheet=?",(sheet,)).fetchone()[0]
        message=BytesParser(policy=policy.default).parsebytes(blob)
        self.assertEqual(message["X-Unsent"],"1")
        self.assertIn("68 000,00",message.get_body().get_content())
        attachment=next(message.iter_attachments()).get_payload(decode=True)
        self.assertEqual(attachment,DocumentDraft.open(self.store,self.p,"pdf",export).data)
        self.assertEqual(len(PdfReader(BytesIO(attachment)).pages),1)
        self.add("Alfa.txt","Paleta EUR – 61,50 zł netto za sztukę")
        with self.assertRaises(ValueError):create()
        self.assertEqual(self.store.db.execute("SELECT COUNT(*) FROM quote_exports").fetchone()[0],1)

    def test_draft_retention_and_project_isolation(self):
        draft=DocumentDraft(self.store,self.p,"docx","Raport",word.blank())
        for i in range(14):
            doc=Document()
            doc.add_paragraph("Wersja "+str(i))
            draft.change(word.saved(doc))
        records=versions.history(self.store,self.p,"docx",draft.id)
        self.assertEqual(len(records),12)
        with self.assertRaises(ValueError):versions.snapshot(self.store,self.p+1,"docx",draft.id,records[0]["id"])
        copy=versions.copy_version(self.store,self.p,"docx",draft.id,records[0]["id"],"Raport")
        self.assertIn("Wersja 12",word.load(copy.data).paragraphs[0].text)
        self.assertIn("Wersja 13",word.load(draft.data).paragraphs[0].text)

    def test_mixed_pages_with_no_permanent_break_insertion(self):
        for count,num in [(30,3),(60,4)]:
            doc=Document()
            doc.add_heading("Oferta",0)
            doc.add_paragraph("Firma")
            sec=doc.add_section(WD_SECTION.NEW_PAGE)
            sec.orientation=WD_ORIENT.LANDSCAPE
            sec.page_width,sec.page_height=sec.page_height,sec.page_width
            for i in range(count):
                doc.add_paragraph("Pozycja numer "+str(i+1)+" · Cena, ilość i termin realizacji pokazane w ofercie klienta.")
            e=WordEditor(None,self.store,self.p,"docx",word.saved(doc),"Dokument")
            e.show()
            self.app.processEvents()
            self.assertEqual(e.edit.document().pageCount(),num)
            e.edit.insertPlainText("Nowa ")
            e.commit()
            self.assertEqual(e.edit.document().pageCount(),len(PdfReader(BytesIO(pdf_bytes(e.doc))).pages))
            self.assertEqual(len(e.doc.sections),2)
            self.assertNotIn('w:type="page"',e.doc.element.xml)
            e.close()

    def test_move_image_preserves_file(self):
        doc=Document()
        pic=BytesIO()
        Image.new("RGB",(45,24),"blue").save(pic,format="PNG")
        doc.add_picture(pic,width=Cm(2))
        doc.add_paragraph("Nowa lokalizacja")
        e=WordEditor(None,self.store,self.p,"docx",word.saved(doc),"Projekt")
        e.edit.setTextCursor(e.edit.picture(0)[0])
        target=QTextCursor(e.edit.document())
        target.movePosition(QTextCursor.End)
        e.edit.move_picture(target)
        moved=word.load(e.draft.data)
        self.assertEqual(len(moved.inline_shapes),1)
        self.assertIn("w:drawing",moved.paragraphs[-1]._p.xml)
        e.close()

    def test_spill_formula_and_error_audit(self):
        book=Book(blank_bytes())
        name=next(iter(book.sheets))
        values={"A1":"1","A2":"2","A3":"1","B1":"=SEKWENCJA(3;2;5;1)",
            "D1":"=FILTRUJ(A1:A3;A1:A3>1)","E1":"=X.WYSZUKAJ(2;A1:A2;B1:B2)",
            "F1":"=INDEKS(A1:B2;2;2)","G1":"=SORTUJ(UNIKATOWE(A1:A3);1;-1)",
            "H1":"=SUMA.ILOCZYNÓW(A1:A2;B1:B2)","I1":"=1/0","J1":"=PODAJ.POZYCJĘ(2;A1:A3;0)"}
        book.set_cells({(name,addr):user_value(v) for addr,v in values.items()})
        self.assertEqual([book.value(name,a) for a in ["B1","C3","D1","E1","F1","G1","G2","H1","J1"]],[5,10,2,7,7,2,1,19,2])
        self.assertEqual([i[1] for i in sheet_tools.findings(book)],["I1"])
        book.set_cells({(name,"C3"):user_value("42")})
        self.assertEqual(book.display(name,"B1"),"#SPILL!")
        self.assertEqual(book.value(name,"C3"),42)
        book.history()
        book.set_cells({(name,"A3"):user_value("3")})
        stream=BytesIO()
        book._write(stream)
        again=Book(stream.getvalue())
        self.assertEqual(again.value(name,"D2"),3)
        self.assertEqual(again.value(name,"C3"),10)

    def test_pdf_mask_and_convert(self):
        data=pdf.insert_text(pdf.blank(),0,"TAJNE",40,55,18)
        data=pdf.insert_text(data,0,"Oferta",40,105,18)
        first,second=pdf.text_objects(data,0)
        altered=pdf_extra.block(data,0,{first[0]:"Nowe",second[0]:"Tekst"})
        self.assertEqual({x[1] for x in pdf.text_objects(altered,0)},{"Nowe","Tekst"})
        self.assertIn("Oferta",word.load(pdf_extra.office_copy(data,"docx")).element.xml)
        masked=pdf_extra.redacted(data,{0:[first[2]]})
        self.assertFalse(pdf.text_objects(masked,0))
        page=PdfReader(BytesIO(masked)).pages[0]
        self.assertNotIn("/Annots",page)
        image=page.images[0].image
        self.assertEqual(image.getpixel((110,150)),(0,0,0))
        self.assertNotIn(b"TAJNE",masked)
        self.assertEqual(pdf.text_objects(data,0)[0][1],"TAJNE")
        e=PdfEditor(None,self.store,self.p,"pdf",data,"Test")
        e.close()

    def test_ocr_batch_cancel(self):
        data=pdf.change_pages(pdf.blank(),0,"append",pdf.blank())
        with patch.object(pdf,"scan_lines",return_value=[("Test",(0.1,0.2,0.15,0.04))]):
            new,total=pdf_extra.recognize(data)
            self.assertEqual(total,2)
            self.assertEqual(pdf.text_objects(new,1)[0][1],"Test")
            def cancel(i,n):
                if i:raise InterruptedError()
            with self.assertRaises(InterruptedError):pdf_extra.recognize(data,cancel)
            self.assertFalse(pdf.text_objects(data,0))

    def test_ics_and_local_ai_boundary(self):
        data=daily.calendar_file({"title":"Firma, spółka\n"+"Ł"*100,"day":"2027-01-04","id":9},7)
        self.assertIn(b"TRIGGER:-P7D",data)
        self.assertTrue(all(len(line)<=75 for line in data.split(b"\r\n")))
        model=Mock()
        model.ask.return_value={"text":" Wynik "}
        self.assertEqual(editor_ai.answer(model,"Pytanie","Zaznaczony tekst"),"Wynik")
        self.assertEqual(model.ask.call_args.args[1],{"polecenie":"Pytanie","fragment":"Zaznaczony tekst"})



    def test_annual_and_dashboard(self):
        from wallfice.office import annual
        from wallfice.ui.window import Window
        self.add("A.txt","Faktura VAT nr FV-01\nData wystawienia: 21.10.2026\nDo zapłaty: 100,00 PLN\n")
        self.add("B.txt","Faktura VAT nr FV-02\nData wystawienia: 03.11.2026\nDo zapłaty: 250,50 PLN\n")
        rows,issues,totals=annual.summary(self.store,self.p,2026,"")
        self.assertEqual(totals,{"PLN":Decimal("350.50")})
        data=annual.workbook(2026,"",rows,issues)
        self.assertEqual(len(load_workbook(BytesIO(data))["Podsumowanie"]._charts),1)
        self.add("C.txt","Faktura VAT nr FV-02\nData wystawienia: 03.11.2026\nDo zapłaty: 200,50 PLN\n")
        rows,issues,totals=annual.summary(self.store,self.p,2026,"")
        self.assertEqual(totals,{"PLN":100})
        self.assertGreaterEqual(len(issues),2)
        Draft.create(self.store,self.p,"Roczny",data)
        w=Window(self.store,dashboard=True,project=self.p)
        w.office.timer.stop()
        try:
            self.assertTrue(any("Powtórzone numery" in row[0] for row in w.office.simple.today.queue))
            self.assertEqual(versions.recent(self.store,self.p)[0]["title"],"Roczny")
        finally:w.close()

    def test_mail_sender_and_followup(self):
        from wallfice.office import inbox
        from email.message import EmailMessage
        from datetime import date
        for address in ("adam","ewa"):
            msg=EmailMessage()
            msg["From"]=address+"@example.invalid"
            msg["To"]="biuro@example.invalid"
            msg["Subject"]="Termin"
            msg.set_content("Proszę o odpowiedź.")
            (self.folder/(address+".eml")).write_bytes(msg.as_bytes())
        self.scan()
        self.assertEqual(inbox.senders(self.store,self.p),["adam@example.invalid","ewa@example.invalid"])
        items=inbox.messages(self.store,self.p,sender="ewa@example.invalid")
        self.assertEqual(len(items),1)
        sid=items[0][0]
        self.assertEqual(inbox.follow_up(self.store,self.p,sid,date.today()),inbox.follow_up(self.store,self.p,sid,date.today()))
        self.assertEqual(len([r for r in self.store.reminders(self.p) if r["source"]==sid]),1)


    def test_pivot_weighted_average_and_refresh(self):
        from wallfice.sheets import advanced as a
        b=Book(blank_bytes())
        s=next(iter(b.sheets))
        b.set_cells({(s,k):user_value(v) for k,v in {"A1":"Firma","B1":"Cena","A2":"Alfa","A3":"Beta","A4":"Beta","B2":"9","B3":"3","B4":"6"}.items()})
        data,tab=a.pivot(b,s,(1,1,4,2),1,2,"average")
        book=Book(data)
        self.assertEqual(book.value(tab,"B4"),6)
        self.assertEqual(book.value(tab,"B3"),4.5)
        book.set_cells({(s,"B2"):user_value("15")})
        again=Book(a.refresh_pivot(book,tab))
        self.assertEqual(again.value(tab,"B4"),8)


    def test_table_export_preserves_literal_formula_text(self):
        from wallfice.readers.pdf_tables import PdfTable
        table=PdfTable(1,1,[["Obiekt","Nazwa"],["001","=1+2"]])
        with patch("wallfice.readers.pdf_tables.read_tables",return_value=([table],{})):
            book=load_workbook(BytesIO(pdf_extra.office_copy(pdf.blank(),"xlsx")))
        self.assertEqual(book.active["B2"].data_type,"s")
        self.assertEqual(book.active["A2"].value,"001")

    def test_assistant_selection_and_undo(self):
        doc=Document()
        doc.add_paragraph("Prosimy o kontakt.")
        doc.add_paragraph("Dane prywatne")
        e=WordEditor(None,self.store,self.p,"docx",word.saved(doc),"Oferta")
        text,replace=editor_ai.selection(e,"docx")
        self.assertEqual(text,"Prosimy o kontakt.")
        replace("Zapraszamy do kontaktu.")
        self.assertEqual(word.load(e.draft.data).paragraphs[0].text,"Zapraszamy do kontaktu.")
        e.edit.undo()
        e.commit()
        self.assertEqual(word.load(e.draft.data).paragraphs[0].text,text)
        e.close()
