from unittest import TestCase
from datetime import datetime
from io import BytesIO
from zipfile import ZipFile
from decimal import Decimal
import test_upgrade26 as base
from wallfice.office import operator as op, desk_commands as desk, hub, quotes, studio
from wallfice.editors.files import DocumentDraft

class Release(TestCase):
    setUpClass=classmethod(base.Upgrade26.setUpClass.__func__)
    setUp=base.Upgrade26.setUp
    tearDown=base.Upgrade26.tearDown
    scan=base.Upgrade26.scan
    deal=base.Upgrade26.deal

    def test_planner(self):
        for phrase,keys in (("Napisz raport i zrób prezentację na spotkanie",["report","presentation"]),
                            ("Nie wysyłaj nic, tylko przygotuj kosztorys 10 palet",["estimate"]),
                            ("Nie przygotowuj kosztorysu 10 palet",[]),
                            ("Zrób raport, ale nie pokazuj cen.",["report"])):
            self.assertEqual(op.steps(phrase),keys)
        self.scan("123,45 zł.txt","Termin dostawy 12.02.2027\n123,45 zł")
        kind,i=desk.create(self.store,self.p,op.request(phrase,"report"))
        with ZipFile(BytesIO(DocumentDraft.open(self.store,self.p,kind,i).data)) as z:
            self.assertNotIn(b"123,45",b"".join(z.read(n) for n in z.namelist()))
            self.assertIn(b"12.02.2027",z.read("word/document.xml"))

    def test_clock(self):
        phrase="W każdy piątek o 17:00 przygotuj raport tygodniowy faktur."
        now=datetime(2026,12,12,11,45)
        self.assertEqual([x.isoformat() for x in op.weekly(phrase,now)[3]],["2026-12-18T17:00:00","2026-12-25T17:00:00","2027-01-01T17:00:00"])
        i=op.add(self.store,self.p,phrase,now)
        self.assertRaises(ValueError,op.add,self.store,self.p,phrase)
        op.toggle(self.store,self.p,i)
        op.add(self.store,self.p,phrase)
        self.assertRaises(ValueError,op.toggle,self.store,self.p,i)
        self.assertEqual(self.store.db.execute("SELECT COUNT(*) FROM auto_rule WHERE enabled=1").fetchone()[0],1)


    def test_calendar(self):
        from wallfice.office import events
        from wallfice.ui.daily import calendar_file
        text="Treść spotkania " * 1200+"12 lutego odpada, przyjedziemy 15 lutego"
        self.assertEqual("".join(events.sections(text)),text)
        q=list(events.excerpts(text))[-1]
        dates=events.dates(q,2027)
        self.assertEqual([d.day for d in dates],[12,15])
        i=events.apply(self.store,self.p,"Termin dostawy",dates[0].isoformat())
        first=calendar_file(self.store.reminders(self.p)[0],2)
        for _ in range(2):
            events.apply(self.store,self.p,"Termin dostawy",dates[1].isoformat(),q,i,dates[0].isoformat())
        rows=self.store.reminders(self.p)
        self.assertEqual(len(rows),1)
        self.assertEqual(len(events.history(self.store,self.p,i)),2)
        self.assertEqual(rows[0]["day"],"2027-02-15")
        self.assertEqual(next(x for x in first.splitlines() if b"UID:" in x),
                         next(x for x in calendar_file(rows[0],2).splitlines() if b"UID:" in x))
        self.assertRaises(ValueError,events.apply,self.store,self.other,"Termin","2027-02-18",q,i,"2027-02-15")

    def test_rights(self):
        from wallfice.office import guard
        self.scan("Nova.txt","Paleta EUR – 45 zł netto za sztukę")
        sid=self.store.sources(self.p)[0]["id"]
        self.assertTrue(guard.allows(self.store,self.p,sid))
        self.assertFalse(guard.allows(self.store,self.other,sid))
        with self.store.db:self.store.db.execute("INSERT INTO hub_rights VALUES(?,?,0)",(self.p,self.source))
        self.assertFalse(guard.allows(self.store,self.p,sid))
        self.assertTrue(list(desk.sources(self.store,self.p,lambda:False)))
        with self.store.db:self.store.db.execute("INSERT INTO output_rights VALUES(?,?,0)",(self.p,self.source))
        self.assertFalse(list(desk.sources(self.store,self.p,lambda:False)))


    def test_fixed_and_decks(self):
        from docx import Document
        from wallfice.office import decks
        from wallfice.editors.word import saved
        from wallfice.sheets.workspace import Draft
        old,docid,pdfid=self.deal()
        draft=DocumentDraft.open(self.store,self.p,"docx",docid)
        doc=Document(BytesIO(draft.data))
        for par in doc.paragraphs:
            if par.text.startswith("Miejsce dostawy"):par.text="Miejsce dostawy · Brama 3"
        draft.change(saved(doc))
        self.scan("Ceny.txt","Paleta EUR – 50 zł netto za sztukę")
        plan=hub.preview(self.store,self.p,old)
        self.assertEqual(plan["cost"].value,750)
        self.assertEqual(plan["place"],"Brama 3")
        self.assertEqual(plan["fixed"].margin,Decimal("12.73"))
        sheet,docid,pdfid=hub.regenerate(self.store,self.p,plan,base.pdf_bytes,True)
        book=Draft.open(self.store,self.p,sheet).book
        self.assertEqual(book.value("Wycena","B6"),87.50)
        link=self.store.db.execute("SELECT * FROM deck_links WHERE sheet=?",(sheet,)).fetchone()
        def get(key):return DocumentDraft.open(self.store,self.p,"pptx",link[key]).data
        pub=get("client")
        self.assertTrue(any(x.has_chart for slide in decks.load(get("internal")).slides for x in slide.shapes))
        with ZipFile(BytesIO(pub)) as z:
            xml=b"".join(z.read(n) for n in z.namelist())
            self.assertIn(b"Brama 3",xml)
            self.assertNotIn(b"Ceny.txt",xml)
            self.assertNotRegex(xml,rb"(?<![0-9])87,50")
            self.assertNotIn(b"12,73",xml)
            self.assertNotIn(b"50,00 PLN",xml)
            self.assertIn(b"687,50",xml)


    def test_slides(self):
        from wallfice.office import decks,versions
        from wallfice.ui.window import Window
        from wallfice.ui.slides import pdf_copy
        from PIL import Image
        from pypdf import PdfReader
        photo=BytesIO()
        Image.new("RGB",(640,440),"#347f75").save(photo,"PNG")
        prs=decks.new()
        for mode in range(12):
            decks.add(prs,mode,"Podsumowanie dostaw",["Łódź | 125 sztuk","Warszawa | 160 sztuk"],
                points=[("Łódź",125),("Warszawa",160)],image=photo.getvalue())
        data=decks.dump(prs)
        initial=decks.load(data)
        self.assertEqual(len(initial.slides),12)
        self.assertEqual(len(PdfReader(BytesIO(pdf_copy(initial))).pages),12)
        ident=DocumentDraft(self.store,self.p,"pptx","Podsumowanie",data).id
        w=Window(self.store,dashboard=True,tabbed=True,project=self.p)
        w.office.timer.stop()
        w.show()
        w.office.simple.open_saved("pptx",ident)
        self.app.processEvents()
        e=w.views.currentWidget()
        self.assertEqual(e.kind,"pptx")
        e.pages.setCurrentRow(2)
        e.select(0)
        e.replace("Żółć i łąki pod Łodzią")
        self.app.processEvents()
        e.move(1)
        e.undo()
        self.assertTrue(w.close())
        raw=DocumentDraft.open(self.store,self.p,"pptx",ident).data
        self.assertIn("Żółć i łąki pod Łodzią",list(versions.text_lines("pptx",raw)))
        after=decks.load(raw)
        self.assertEqual(initial.slides[2].shapes[-1].image.blob,after.slides[2].shapes[-1].image.blob)
        self.assertEqual(initial.slides[1].shapes[0].text,after.slides[1].shapes[0].text)

    def test_two_outputs(self):
        self.scan("Firma.txt","Paleta EUR – 45 zł netto za sztukę\nTermin dostawy: 12.02.2027")
        prompt="Napisz raport i zrób prezentację na spotkanie"
        kinds=[desk.create(self.store,self.p,op.request(prompt,key))[0] for key in op.steps(prompt)]
        self.assertEqual(kinds,["docx","pptx"])


    def test_long_docx_image(self):
        from docx import Document
        from docx.shared import Cm
        from PySide6.QtGui import QTextCursor
        from PIL import Image
        from wallfice.ui.document_editor import WordEditor
        from wallfice.editors import word
        doc=Document()
        photo=BytesIO()
        Image.new("RGB",(200,100),"#11917A").save(photo,"PNG")
        doc.add_picture(photo,width=Cm(4))
        doc.sections[0].footer.paragraphs[0].text="Stopka firmy"
        for i in range(40):
            if i==20:doc.add_section()
            elif i:doc.add_page_break()
            if i in (0,15,37):doc.add_table(rows=1,cols=1).cell(0,0).text="Dane "+str(i)
            doc.add_paragraph("Arkusz nr "+str(i+1))
        e=WordEditor(None,self.store,self.p,"docx",word.saved(doc),"Długi")
        try:
            e.edit.setTextCursor(e.edit.picture(0)[0])
            e.edit.set_picture_size(Cm(8),Cm(4))
            cursor=QTextCursor(e.edit.document())
            cursor.movePosition(QTextCursor.End)
            cursor.insertText(" · zatwierdzono")
            e.commit()
            result=Document(BytesIO(e.draft.data))
            self.assertIn("Arkusz nr 40 · zatwierdzono",result.paragraphs[-1].text)
            self.assertEqual(len(result.tables),3)
            self.assertEqual(len(result.sections),2)
            self.assertEqual(result.sections[0].footer.paragraphs[0].text,"Stopka firmy")
            self.assertEqual(result.inline_shapes[0].width,Cm(8))
            from pypdf import PdfReader
            self.assertEqual(len(PdfReader(BytesIO(base.pdf_bytes(result))).pages),40)
        finally:e.close()

    def test_redact_30(self):
        from pypdf import PdfReader,PdfWriter
        from wallfice.editors import pdf,pdf_extra
        writer=PdfWriter()
        raw=pdf.insert_text(pdf.blank(),0,"TAJNE",25,30,13)
        page=PdfReader(BytesIO(raw)).pages[0]
        for _ in range(30):
            page.mediabox.upper_right=(220,180)
            writer.add_page(page)
        writer.add_attachment("TAJNE.txt",b"TAJNE")
        writer.add_metadata({"/Title":"TAJNE"})
        buf=BytesIO()
        writer.write(buf)
        original=buf.getvalue()
        masked=pdf_extra.redacted(original,{i:[(0,0,220,180)] for i in range(30)})
        result=PdfReader(BytesIO(masked))
        self.assertEqual(len(result.pages),30)
        self.assertFalse(result.attachments)
        self.assertNotIn(b"TAJNE",masked)
        self.assertTrue(PdfReader(BytesIO(original)).attachments)
        self.assertFalse(any(page.extract_text() for page in result.pages))

    def test_chart_cache(self):
        import xlsxwriter
        from lxml import etree
        from wallfice.sheets.book import Book,user_value
        data=BytesIO()
        with xlsxwriter.Workbook(data) as wb:
            src=wb.add_worksheet("Cennik")
            src.write("A1",45)
            out=wb.add_worksheet("Wynik")
            out.write_formula("A1","=Cennik!A1*10",None,450)
            out.write_formula("B1","=AVERAGEA(A1,1)",None,225.5)
            chart=wb.add_chart({"type":"column"})
            chart.add_series({"values":"=Wynik!$A$1:$A$1"})
            out.insert_chart("E1",chart)
            out.autofilter("A1:B2")
        book=Book(data.getvalue())
        book.set_cells({("Cennik","A1"):user_value("50")})
        self.assertNotIn("225",book.display("Wynik","B1"))
        self.assertEqual(book.value("Wynik","A1"),500)
        output=BytesIO()
        book._write(output)
        with ZipFile(output) as package:
            root=etree.fromstring(package.read("xl/charts/chart1.xml"))
            self.assertEqual(float(root.find(".//{*}numCache/{*}pt/{*}v").text),500)
            xml=package.read("xl/worksheets/sheet2.xml")
            self.assertIn(b"AVERAGEA",xml)
            self.assertIn(b"autoFilter",xml)

    def test_model_provenance(self):
        from wallfice.office import guard
        self.scan("Nova.txt","Paleta EUR – 45 zł netto za sztukę\nTermin dostawy: 12.02.2027")
        prompt="Zrób prezentację na spotkanie z klientem"
        kind,i=desk.create(self.store,self.p,op.request(prompt,"presentation"))
        guard.check_draft(self.store,self.p,kind,i)
        with self.store.db:self.store.db.execute("INSERT INTO hub_rights VALUES(?,?,0)",(self.p,self.source))
        self.assertRaises(ValueError,guard.check_draft,self.store,self.p,kind,i)


    def test_interrupted_transaction(self):
        import subprocess,sys,os
        old=self.deal()[0]
        self.scan("Ceny.txt","Paleta EUR – 50 zł netto za sztukę")
        child="""from pathlib import Path
import sys,os
from wallfice.storage.workspace import Workspace
from wallfice.office import hub
from wallfice.ui.word_paper import pdf_bytes
from PySide6.QtWidgets import QApplication
app=QApplication([])
s=Workspace(Path(sys.argv[1]))
p,i=map(int,sys.argv[2:])
plan=hub.preview(s,p,i)
def trace(sql):
    if sql.startswith('INSERT INTO editor_files'):os._exit(79)
s.db.set_trace_callback(trace)
hub.regenerate(s,p,plan,pdf_bytes)
"""
        rc=subprocess.run([sys.executable,"-c",child,str(self.store.home),str(self.p),str(old)],
                           env=dict(os.environ,WALLFICE_HOME=str(self.store.home)),timeout=30)
        self.assertEqual(rc.returncode,79)
        from wallfice.storage.workspace import Workspace
        home=self.store.home
        self.store.db.close()
        self.store=Workspace(home)
        self.assertEqual(self.store.db.execute("SELECT COUNT(*) FROM sheet_drafts").fetchone()[0],1)
        plan=hub.preview(self.store,self.p,old)
        hub.regenerate(self.store,self.p,plan,base.pdf_bytes)
        self.assertRaises(ValueError,hub.regenerate,self.store,self.p,plan,base.pdf_bytes)
        self.assertEqual(self.store.db.execute("SELECT COUNT(*) FROM hub_deal WHERE active=1").fetchone()[0],1)

    def test_outline(self):
        from wallfice.office.decks import outline
        from unittest.mock import Mock
        model=Mock()
        model.ask.return_value={"items":[{"role":"steps","number":1},{"role":"steps","number":101},
            {"role":"send","number":3},{"number":1,"role":"shell"}]}
        text="Zamówiono materiał.\nOpcja druga.\nWyślij dokumenty.\nTermin dostawy 12.02.2027"
        scripted=outline(text,model)
        self.assertIn("Zamówiono materiał",scripted)
        self.assertNotIn("Wyślij",scripted)
        self.assertIn("12.02.2027",scripted)
        self.assertIn("12.02.2027",outline(text))
        model.ask.return_value={"steps":["bundle","calendar","report","delete"]}
        self.assertEqual(op.steps("Zrób raport",model),["report"])

    def test_amount_and_conflict(self):
        from wallfice.sheets.workspace import Draft
        from unittest.mock import patch
        self.scan("Oferta-Alfa.txt","Paleta EUR – 45 zł netto za sztukę\nTermin dostawy: 12.02.2027")
        prompt="Nie wysyłaj nic, tylko przygotuj kosztorys 10 palet."
        with patch("smtplib.SMTP",side_effect=AssertionError("Nie wolno wysyłać")):
            kind,i=desk.create(self.store,self.p,op.request(prompt,"estimate"))
        self.assertEqual(Draft.open(self.store,self.p,i).book.value("Materiały","E5"),450)
        self.assertEqual(self.store.db.execute("SELECT count(*) FROM quote_exports").fetchone()[0],0)
        self.assertEqual(self.store.reminders(self.p)[0]["day"],"2027-02-12")
        q="Przygotuj wycenę dla firmy Delta na 10 palet EUR z transportem za 100 zł i marżą 20%."
        self.assertEqual(quotes.inputs(q),("20","100"))
        self.assertEqual(hub.client_name(q),"Delta")
        row=quotes.candidates(self.store,self.p,desk.plan(q))[0]
        self.assertEqual(quotes.calculate(row,100,20).value,Decimal("687.50"))
        with patch.object(desk,"estimate_rows",return_value=[row,dict(row,currency="EUR",basis="brutto")]):
            self.assertRaisesRegex(ValueError,"VAT",quotes.candidates,self.store,self.p,desk.plan(q))


    def test_isolated_assets_and_tabs(self):
        from wallfice.office import decks
        from wallfice.ui.window import Window
        from PIL import Image
        raw=BytesIO()
        Image.new("RGB",(800,450),"#248A9A").save(raw,"PNG")
        key=decks.approve_image(self.store,self.other,"PALETA-EUR",raw.getvalue())
        self.assertEqual(len(decks.assets(self.store,self.other,"paleta-eur")),1)
        self.assertEqual(decks.assets(self.store,self.p),[])
        self.assertRaises(ValueError,decks.asset,self.store,self.p,"PALETA-EUR",key)
        deck=decks.slides("Nova","FIRMA-TAJNE-17")
        path=self.base/"Test.pptx"
        path.write_bytes(deck)
        w=Window(self.store,dashboard=True,tabbed=True,project=self.p)
        w.office.timer.stop()
        w.show()
        w.office.simple.open_path(path)
        self.app.processEvents()
        e=w.views.currentWidget()
        e.select(next(i for i,s in enumerate(e.slide.shapes) if s.name=="Tytuł"))
        e.replace("Firma Nova")
        e.save_file()
        self.assertNotEqual(path.read_bytes(),deck)
        self.assertEqual(path.read_bytes(),e.draft.data)
        w.side.content.setPlainText("FIRMA-TAJNE-17")
        w.project=self.other
        w.refresh()
        self.assertEqual(w.side.content.toPlainText(),"")
        self.assertEqual(w.views.count(),2)
        self.assertTrue(w.close())


    def test_import_pptx(self):
        from wallfice.office import decks
        from wallfice.readers.files import read_bytes
        prs=decks.new()
        decks.add(prs,0,"Firma Nova",["Dostawy"])
        decks.add(prs,6,"Porównanie",["Podsumowanie"],points=[("Luty",37),("Marzec",40)])
        prs.slides[1].notes_slide.notes_text_frame.text="TAJNA NOTATKA"
        src=read_bytes("dane.pptx",decks.dump(prs))
        self.assertEqual(len(src["parts"]),2)
        self.assertIn("Firma Nova",src["parts"][0]["text"])
        self.assertIn("37",src["parts"][1]["text"])
        self.assertNotIn("TAJNA NOTATKA",str(src["parts"]))

    def test_local_policy(self):
        from wallfice.office import guard
        from wallfice.ui.guard import startup
        from wallfice.office import assistant
        from unittest.mock import Mock
        import socket
        from contextlib import contextmanager
        before=guard.offline
        home=self.base/"fresh"
        try:
            self.assertTrue(startup(home))
            self.assertTrue(guard.offline)
            with self.assertRaises(PermissionError):socket.getaddrinfo("wallfice.invalid",443)
            self.scan("Nova.txt","Paleta EUR – 45 zł netto za sztukę\nTermin dostawy: 12.02.2027")
            model=Mock()
            @contextmanager
            def revoke():
                with self.store.db:
                    self.store.db.execute("INSERT INTO hub_rights VALUES(?,?,0)",(self.p,self.source))
                yield model
            answer=assistant.run(self.store,self.p,"Paleta",revoke)
            self.assertEqual(answer.rows,[])
            model.ask.assert_not_called()
        finally:guard.network(home,before)

