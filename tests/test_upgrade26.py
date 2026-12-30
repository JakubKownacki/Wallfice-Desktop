from unittest import TestCase
from unittest.mock import patch,Mock
from pathlib import Path
from tempfile import TemporaryDirectory
from io import BytesIO
from decimal import Decimal
from datetime import date,timedelta
from PySide6.QtWidgets import QApplication,QDialog,QWidget
from wallfice.storage.workspace import Workspace
from wallfice.office import hub,catalog,desk_commands as desk,sync,quotes
from wallfice.ui.word_paper import pdf_bytes
from wallfice.sheets.workspace import Draft
from wallfice.editors.files import DocumentDraft

class Upgrade26(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])

    def setUp(self):
        self.temp=TemporaryDirectory()
        self.base=Path(self.temp.name)
        self.store=Workspace(self.base/"dane")
        self.p=self.store.new_project("Firma")
        self.other=self.store.new_project("Druga")
        self.folder=self.base/"Oferty"
        self.folder.mkdir()
        self.source=catalog.subscribe(self.store.db,self.p,"folder",str(self.folder))

    def tearDown(self):
        self.store.db.close()
        self.temp.cleanup()

    def scan(self,name,data):
        (self.folder/name).write_bytes(data if isinstance(data,bytes) else data.encode())
        cfg=self.store.db.execute("SELECT * FROM office_inputs WHERE id=?",(self.source,)).fetchone()
        while sync.folders(self.store,cfg,lambda:False,lambda _:None):pass

    def deal(self,custom=False):
        self.scan("Ceny.txt","Paleta EUR – 45 zł netto za sztukę")
        query="Przygotuj ofertę dla firmy Delta na 10 palet. Wybierz najtańszego dostawcę i dolicz transport 100 zł i 20% marży"
        rows=quotes.candidates(self.store,self.p,desk.plan(query))
        calc=quotes.calculate(rows[0],100,20)
        return quotes.save(self.store,self.p,rows,0,calc,hub.client_name(query),None,
                           quotes.body(rows[0],calc)+(" Dodatek" if custom else ""),pdf_bytes)

    def test_change_price_rebuild_pack_rollback(self):
        old,docid,pdfid=self.deal()
        self.scan("Ceny.txt","Paleta EUR – 50 zł netto za sztukę")
        self.assertEqual(len(hub.pending(self.store,self.p)),1)
        plan=hub.preview(self.store,self.p,old)
        self.assertEqual(plan["cost"].value,750)
        new,doc2,pdf2=hub.regenerate(self.store,self.p,plan,pdf_bytes)
        self.assertNotEqual(docid,doc2)
        self.assertNotEqual(pdfid,pdf2)
        self.assertEqual(Draft.open(self.store,self.p,old).book.value("Wycena","B5"),687.5)
        self.assertEqual(Draft.open(self.store,self.p,new).book.value("Wycena","B5"),750)
        self.assertFalse(hub.pending(self.store,self.p))
        self.assertEqual(hub.rollback(self.store,self.p,new),old)
        self.assertTrue(hub.pending(self.store,self.p))
        with self.assertRaises(ValueError):hub.rollback(self.store,self.other,new)

    def test_protect_manual_draft(self):
        old,*_=self.deal(True)
        self.scan("Ceny.txt","Paleta EUR – 60 zł netto za sztukę")
        with self.assertRaisesRegex(ValueError,"ręczne"):hub.preview(self.store,self.p,old)

    def test_client_source_isolation(self):
        self.deal()
        client=hub.contacts(self.store,self.p)[0]
        self.assertEqual(client["name"],"Delta")
        sid=self.store.sources(self.p)[0]["id"]
        hub.bind(self.store,self.p,client["code"],sid)
        hub.note(self.store,self.p,"Termin","Treść",client["code"])
        self.assertTrue({"Cena","Dokument","Notatka","Wycena"}.issubset({r[1] for r in hub.timeline(self.store,self.p,client)}))
        self.assertFalse(hub.contacts(self.store,self.other))
        with self.assertRaises(ValueError):hub.bind(self.store,self.other,client["code"],sid)



    def test_move_tabs_and_save(self):
        from wallfice.ui.window import Window
        from wallfice.editors.word import load
        w=Window(self.store,dashboard=True,tabbed=True,project=self.p)
        w.office.timer.stop()
        w.show()
        home=w.office.simple
        home.launch("docx")
        ident=w.views.currentWidget().draft.id
        w.views.currentWidget().edit.insertPlainText("Zachowana zmiana")
        home.launch("xlsx")
        self.app.processEvents()
        self.assertEqual(w.views.count(),4)
        w.views.move_editor(2,None)
        self.app.processEvents()
        self.assertEqual(len(w.satellites),1)
        w.satellites[0].tabs.move_editor(0,w.views)
        self.assertEqual(len(w.satellites),0)
        w.views.close_at(3)
        w.views.close_at(2)
        self.app.processEvents()
        self.assertIn("Zachowana zmiana",load(DocumentDraft.open(self.store,self.p,"docx",ident).data).paragraphs[0].text)
        self.assertTrue(w.close())

    def test_operator_and_permissions(self):
        from wallfice.office import operator as op
        prompt="Porównaj oferty i napisz raport oraz przygotuj ofertę na 100 palet"
        self.assertEqual(op.steps(prompt),["compare","report","bundle"])
        model=Mock()
        model.ask.return_value={"steps":["report","report","shell","delete","compare"]}
        self.assertEqual(op.steps(prompt,model),["report","compare"])
        self.assertRaises(ValueError,op.request,"Przygotuj coś","estimate")
        self.assertEqual(op.steps("Nie przygotowuj oferty",model),[])
        self.assertEqual(op.parse_rule("Powiadom mnie o wzroście kosztów o 15%"),("cost",15))
        self.assertEqual(op.parse_rule("Przy braku odpowiedzi przez 5 dni przygotuj ponaglenie"),("wait",5))

    def test_automation_idempotent_safe_undo(self):
        from wallfice.office import operator as op
        self.scan("rachunek.txt","Faktura VAT nr FV-01\nData wystawienia: 21.10.2026\nDo zapłaty: 100,00 PLN\n")
        rid=op.add(self.store,self.p,"Każdą nową fakturę zapisuj w folderze miesiąca")
        self.assertEqual(op.evaluate(self.store,self.p),1)
        self.assertEqual(op.evaluate(self.store,self.p),0)
        row=self.store.db.execute("SELECT * FROM hub_event WHERE project=?",(self.p,)).fetchone()
        f=op.outputs(self.store,self.p)/row["content"]
        self.assertIn("2026-10",str(f))
        old=f.read_bytes()
        f.write_text("Zmieniono")
        with self.assertRaises(ValueError):op.undo(self.store,self.p,row["id"])
        self.assertTrue(f.exists())
        f.write_bytes(old)
        op.undo(self.store,self.p,row["id"])
        self.assertFalse(f.exists())
        self.assertTrue((self.folder/"rachunek.txt").exists())
        self.assertEqual(op.evaluate(self.store,self.p),0)
        op.toggle(self.store,self.p,rid)
        self.assertEqual(op.evaluate(self.store,self.other),0)

    def test_studio(self):
        from wallfice.office import studio
        from pptx import Presentation
        from docx import Document
        body="# Zamówienie\n- Uzgodnić transport\n# Opiekun\nEwa"
        hub.note(self.store,self.p,"Test",body,kind="studio")
        self.assertEqual(len(studio.notes(self.store,self.p,"EWA")),1)
        self.assertEqual(studio.notes(self.store,self.other),[])
        f=studio.minutes(self.store,self.p,"Protokół",body)
        self.assertEqual(Document(BytesIO(DocumentDraft.open(self.store,self.p,"docx",f).data)).paragraphs[-1].text,"Ewa")
        deck=Presentation(BytesIO(studio.slides("Prezentacja",body)))
        self.assertEqual(len(deck.slides),3)
        self.assertIn("Ewa",[s.text for s in deck.slides[2].shapes])

    def test_scanner(self):
        from wallfice.office import studio
        from PIL import Image
        from pypdf import PdfReader
        import http.client
        buf=BytesIO()
        Image.new("RGB",(300,140),"red").save(buf,"PNG")
        server=studio.Scanner("127.0.0.1")
        try:
            def upload(key):
                import ssl
                self.assertTrue(server.url.startswith("https://"))
                context = ssl.create_default_context(cadata=server.server.public_certificate)
                c=http.client.HTTPSConnection(server.host,timeout=3,context=context)
                c.request("POST","/page",buf.getvalue(),{"Authorization":"Bearer "+key})
                response=c.getresponse()
                response.read()
                c.close()
                return response.status
            self.assertEqual(upload("bad"),403)
            self.assertEqual(upload(server.token),204)
            a=server.pages.get_nowait()
            b=studio.photo(a,90)
            server.until=0
            self.assertEqual(upload(server.token),403)
        finally:server.close()
        f=studio.scanned(self.store,self.p,"Skan",[a,b])
        pdf=PdfReader(BytesIO(DocumentDraft.open(self.store,self.p,"pdf",f).data))
        self.assertEqual(len(pdf.pages),2)
        self.assertGreater(pdf.pages[1].mediabox.height,pdf.pages[1].mediabox.width)
    def test_password_copy_and_integrity(self):
        from wallfice.office import guard,backup
        secret="długa fraza do backupu"
        guard.set_password(self.base,secret)
        self.assertTrue(guard.check(self.base,secret))
        self.assertFalse(guard.check(self.base,secret+"x"))
        self.scan("plan.txt","Poufny tekst.")
        path=self.base/"firma.wfs"
        guard.seal(self.store,path,secret)
        with self.assertRaises(ValueError):guard.restore(self.base,path,"bad")
        root=guard.restore(self.base,path,secret)
        self.assertEqual(root,backup.active_home(self.base))
        restored=Workspace(root)
        self.assertTrue(restored.sources(self.p))
        self.assertEqual(restored.db.execute("SELECT paused FROM office_inputs").fetchone()[0],1)
        restored.db.close()
        data=bytearray(path.read_bytes())
        data[-20]^=1
        path.write_bytes(data)
        with self.assertRaises(ValueError):guard.restore(self.base,path,secret)
        self.assertEqual(root,backup.active_home(self.base))

    def test_rights_and_network(self):
        from wallfice.office import guard,maildesk,assistant
        self.scan("notes.txt","Wycena palety")
        self.assertTrue(maildesk.pending(self.store,self.p))
        with self.store.db:
            self.store.db.execute("INSERT INTO hub_rights VALUES(?,?,0)",(self.p,self.source))
        self.assertIsNone(maildesk.pending(self.store,self.p))
        self.assertFalse(assistant.run(self.store,self.p,"Wycena",Mock()).rows)
        with patch.object(guard,"offline",True):
            guard._audit("socket.connect",(None,("127.0.0.1",1)))
            with self.assertRaises(PermissionError):guard._audit("socket.connect",(None,("192.168.1.1",1)))
            with self.assertRaises(PermissionError):guard._audit("socket.getaddrinfo",("example.com",1))

    def test_studio_and_settings_open(self):
        from wallfice.ui import studio,guard
        from wallfice.ui.window import Window
        from PySide6.QtCore import QTimer
        w=Window(self.store,dashboard=True,tabbed=True,project=self.p)
        w.office.timer.stop()
        w.show()
        for show in (lambda:studio.tools(w.office),lambda:guard.settings(w,w.office)):
            QTimer.singleShot(60,lambda:self.app.activeModalWidget().accept())
            show()
        w.close()
    def test_pdf_output(self):
        from wallfice.editors import pdf,pdf_publish
        from PIL import Image
        jpg=BytesIO()
        Image.new("RGB",(300,140),"red").save(jpg,"JPEG")
        data=pdf_publish.image(pdf.blank(),0,(10,10,360,240),jpg.getvalue())
        self.assertTrue(pdf.reader(data).pages[0].images)
        data=pdf_publish.text_field(data,0,(10,320,310,370),"Klient")
        self.assertIn("Klient",pdf.fields(data))
        result=pdf.set_field(data,"Klient","Test")
        self.assertEqual(pdf.fields(pdf_publish.compress(result))["Klient"],"Test")

    def test_digital_signature(self):
        from wallfice.editors import pdf,pdf_publish
        from cryptography import x509
        from cryptography.hazmat.primitives import hashes,serialization
        from cryptography.hazmat.primitives.asymmetric import rsa
        from cryptography.hazmat.primitives.serialization import pkcs12
        from datetime import datetime,timezone
        from pypdf import PdfReader
        import subprocess,shutil
        key=rsa.generate_private_key(public_exponent=65537,key_size=2048)
        name=x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME,"Test lokalny")])
        now=datetime.now(timezone.utc)
        cert=x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key()).serial_number(7).not_valid_before(now-timedelta(days=1)).not_valid_after(now+timedelta(days=1)).sign(key,hashes.SHA256())
        pfx=pkcs12.serialize_key_and_certificates(b"test",key,cert,None,serialization.BestAvailableEncryption(b"test"))
        out=pdf_publish.sign(pdf.blank(),pfx,"test")
        with self.assertRaises(ValueError):pdf.reader(out)
        sig=next(iter(PdfReader(BytesIO(out)).get_fields().values()))["/V"]
        a,b,c,d=sig["/ByteRange"]
        self.assertEqual(c+d,len(out))
        if shutil.which("openssl"):
            (self.base/"cms.der").write_bytes(sig["/Contents"].original_bytes if hasattr(sig["/Contents"],"original_bytes") else bytes(sig["/Contents"]))
            (self.base/"doc.bin").write_bytes(out[a:b]+out[c:])
            command=["openssl","cms","-verify","-binary","-inform","DER","-in","cms.der","-content","doc.bin","-noverify"]
            subprocess.run(command,cwd=self.base,capture_output=True,check=True)
            (self.base/"doc.bin").write_bytes(b"edited")
            self.assertNotEqual(subprocess.run(command,cwd=self.base,capture_output=True).returncode,0)

    def test_docx_wrap(self):
        from wallfice.ui.word_objects import place,set_dimensions
        from docx import Document
        from docx.oxml.ns import qn
        from PIL import Image
        img=BytesIO()
        Image.new("RGB",(100,90),"green").save(img,"PNG")
        doc=Document()
        doc.add_picture(img)
        el=doc.paragraphs[0]._p
        place(el,"square",2,3,"Magazyn")
        set_dimensions(el,500000,600000)
        data=BytesIO()
        doc.save(data)
        copy=Document(data)
        el=copy.paragraphs[0]._p
        self.assertEqual(next(el.iter(qn("wp:posOffset"))).text,"720000")
        self.assertEqual(next(el.iter(qn("wp:docPr"))).get("descr"),"Magazyn")
        place(el,"inline",0,0,"Plan")
        self.assertEqual(copy.inline_shapes[0].width,500000)
    def test_formulas_extra(self):
        from wallfice.sheets.book import Book,blank_bytes,user_value
        book=Book(blank_bytes())
        name=next(iter(book.sheets))
        book.set_cells({(name,"A"+str(i)):("number",i) for i in range(1,6)})
        cases=[("=MEDIANA(A1:A5)",3),("=ŚREDNIA.WARUNKÓW(A1:A5;A1:A5;\">2\")",4),
               ("=MAX.K(A1:A5;2)",4),("=VAR.P(A1:A5)",2),("=PERCENTILE.INC(A1:A5,0.25)",2),
               ("=DZIEŃ(NR.SER.OST.DN.MIES(DATA(2024;2;1);0))",29),
               ("=DNI.ROBOCZE(DATA(2026;12;7);DATA(2026;12;13))",5),
               ("=DAY(WORKDAY(DATE(2026,12,11),1))",14),("=PMT(0,10,200)",-20),
               ('=POŁĄCZ.TEKSTY(" / ";PRAWDA;"A";"B")',"A / B"),("=SUMSQ(A1:A5)",55),
               ('=PODSTAW("ala";"a";"e";2)',"ale"),("=PIERWIASTEK(81)",9),("=DAY(DATE(2026,1,1))",1)]
        for i,(formula,expected) in enumerate(cases,1):
            with self.subTest(formula=formula):
                addr="B"+str(i)
                book.set_cells({(name,addr):user_value(formula)})
                self.assertEqual(book.value(name,addr),expected)
        book.export(self.base/"test.xlsx")
        again=Book((self.base/"test.xlsx").read_bytes())
        for i,(formula,expected) in enumerate(cases,1):self.assertEqual(again.value(name,"B"+str(i)),expected)

    def test_transform_chart_and_scale(self):
        from wallfice.sheets import advanced as x
        from wallfice.sheets.book import Book,blank_bytes
        from openpyxl import load_workbook
        opt=dict(columns=["Nazwa","Cena"],match="abc",trim=True,distinct=True)
        rows=[["Cena","Nazwa","Ilość"],[1," abc ",2],[1,"abc",3],[2,"x",7]]
        self.assertEqual(x.transform(rows,opt),[["Nazwa","Cena"],["abc",1]])
        with self.assertRaises(ValueError):x.transform([["Brak"]],opt)
        book=Book(blank_bytes())
        for kind in ("bar","line","area","column","pie","ring"):
            raw,name=x.chart_report(book,"Wykres",["Nazwa","PLN"],[("A",1),("B",2)],kind)
            data=x.scale(Book(raw),name,(2,2,3,2),"colorScale")
            ws=load_workbook(BytesIO(data))[name]
            self.assertEqual(len(ws._charts),1)
            self.assertEqual(len(ws.conditional_formatting),1)
