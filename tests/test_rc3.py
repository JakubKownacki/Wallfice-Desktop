from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile
from io import BytesIO
from decimal import Decimal
from datetime import date,datetime,timedelta
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication,QPushButton,QMessageBox,QTableWidget
from wallfice.office import hub,quotes,cart,customer,preferences,events,automation,operator,decks
from wallfice.ui import resume
from wallfice.ui.window import Window
from wallfice.ui.word_paper import pdf_bytes
from wallfice.sheets.book import Book
import test_upgrade26 as base

def basket():
    return [dict(name='Paleta',unit='szt.',qty='10',pack='1',price=price,vendor=vendor,shipping=cost,threshold='0',rebate='0',minimum='0',code='PLN') for vendor,price,cost in [('Alfa','45','100'),('Beta','49','0')]]

class RC3(TestCase):
    setUpClass=classmethod(base.Upgrade26.setUpClass.__func__)
    setUp=base.Upgrade26.setUp
    tearDown=base.Upgrade26.tearDown
    scan=base.Upgrade26.scan
    deal=base.Upgrade26.deal

    def test_customer_files(self):
        s,p=self.store,self.p
        i,*_=self.deal()
        view=customer.scan(s,p,i)
        self.assertEqual(view.issues,[])
        with ZipFile(BytesIO(view.export())) as z:
            self.assertEqual(set(z.namelist()),{"Oferta.pdf","Oferta.docx","Prezentacja.pptx"})
        self.assertIn(b"X-Unsent: 1",view.export(True))
        self.assertRaises(ValueError,customer.scan,s,self.other,i)
        with s.db:
            s.db.execute("UPDATE editor_files SET revision=1 WHERE id=(SELECT client FROM deck_links WHERE sheet=?)",(i,))
        self.assertRaises(ValueError,customer.scan(s,p,i).export)
        with s.db:
            s.db.execute("UPDATE quote_exports SET mail=? WHERE sheet=?",(view.export(True)+b"\n",i))
        self.assertIn("Pliki zmieniły się po utworzeniu oferty.",customer.scan(s,p,i).issues)

    def test_new_price_manual_copy_and_archive(self):
        s,p=self.store,self.p
        i,*_=self.deal(True)
        self.scan("Ceny.txt","Paleta EUR – 50 zł netto za sztukę")
        plan=hub.preview(s,p,i,preserve=True)
        self.assertIn("Dodatek",plan["draft"])
        self.assertIn("750,00",plan["draft"])
        nxt,*_=hub.regenerate(s,p,plan,pdf_bytes)
        view=customer.scan(s,p,nxt)
        self.assertEqual(view.issues,[])
        self.assertIn("Dodatek",view.views["E-mail"])
        self.assertRaises(ValueError,customer.scan(s,p,i).export)

    def test_cart(self):
        groups=cart.calculate(basket())
        self.assertEqual([x["total"] for x in groups],[490,550])
        book=Book(cart.workbook(groups))
        self.assertEqual(book.value("Porównanie","D3"),550)
        items=basket()
        items[0].update(pack="4",minimum="13",threshold="16",rebate="10")
        self.assertEqual(cart.calculate(items)[1]["total"],748)
        self.assertEqual(Book(cart.workbook(cart.calculate(items))).value("Porównanie","D3"),748)
        self.assertRaises(ValueError,cart.calculate,items+[dict(items[0],name="Krzesło")])
        self.assertRaises(ValueError,cart.calculate,items+[items[0]])
        self.assertRaises(ValueError,cart.calculate,[dict(items[0],until="2000-01-01")])
        self.assertRaises(ValueError,cart.calculate,[items[0],dict(items[1],code="EUR")])
        self.assertRaises(ValueError,cart.calculate,[items[0],dict(items[1],unit="kg")])
        self.assertEqual(cart.calculate([items[0],dict(items[0],name="Krzesło")])[0]["total"],1396)

    def test_no_partial_amount(self):
        from types import SimpleNamespace
        for txt in ["1 687,50 PLN","1687,50 PLN","687,50 USD","687,50 PLN brutto","687,50 PLN\nCena zakupu 400"]:
            self.assertRaises(ValueError,quotes.validate_mail,txt,{"currency":"PLN"},SimpleNamespace(value=Decimal("687.50")))
        self.assertEqual(hub.client_name("Oferta na 10 sztuk dla firmy Delta z transportem za 100 zł i marżą 20%."),"Delta")

    def test_preference_expiry(self):
        s,p=self.store,self.p
        with s.db:c=hub.contact(s.db,p,"Delta")
        preferences.save(s,p,c,margin="19,5",delivery="0",currency="PLN",place="Brama 1",signoff="Biuro",until_day=date.today().isoformat())
        self.assertEqual(preferences.get(s,p,c)["margin"],"19.5")
        self.assertFalse(preferences.get(s,self.other,c))
        with s.db:s.db.execute("UPDATE contact_preferences SET until_day='2020-12-01'")
        self.assertFalse(preferences.get(s,p,c))
        self.assertTrue(preferences.get(s,p,c,True))
        preferences.forget(s,p,c)
        self.assertFalse(preferences.get(s,p,c,True))

    def test_fortnight(self):
        s,p=self.store,self.p
        q="Co drugi piątek o 17:00 przygotuj raport faktur"
        now=datetime(2026,12,12,11)
        operator.add(s,p,q,now)
        days=operator.weekly(q,now)[3]
        self.assertEqual(days[1]-days[0],timedelta(days=14))
        automation.run(s,p,now=datetime(2026,12,19,12))
        rec=s.db.execute("SELECT * FROM auto_rule WHERE project=?",(p,)).fetchone()
        self.assertEqual(rec["cadence"],"fortnight")
        self.assertEqual(rec["next_due"],days[1].isoformat())
        self.assertIsNone(operator.parse_rule("Zrób raport z zeszłego tygodnia"))

    def test_restore_positions(self):
        s,p=self.store,self.p
        i,d,f=self.deal()
        c=s.db.execute("SELECT client FROM deck_links WHERE sheet=?",(i,)).fetchone()[0]
        def desktop():
            w=Window(s,dashboard=True,tabbed=True,project=p)
            w.office.timer.stop()
            w.show()
            return w
        w=desktop()
        for kind,index in [('docx',d),('xlsx',i),('pdf',f),('pptx',c)]:
            w.office.simple.open_saved(kind,index)
            e=w.views.currentWidget()
            if kind=="docx":
                cursor=e.edit.textCursor()
                cursor.setPosition(6)
                e.edit.setTextCursor(cursor)
            if kind=="xlsx":e.focus_cell("Wycena","B5")
            if kind=="pptx":e.pages.setCurrentRow(2)
        original=resume.capture(w)
        self.assertEqual(len(original),4)
        w.close()
        w=desktop()
        resume.restore(w)
        self.assertEqual(resume.capture(w),original)
        resume.restore(w)
        self.assertEqual(len(resume.capture(w)),4)
        w.close()

    def test_ui_review_and_cart(self):
        from wallfice.ui import cart as orders,customer as review
        s,p=self.store,self.p
        i,*_=self.deal()
        w=Window(s,dashboard=True,tabbed=True,project=p)
        w.office.timer.stop()
        w.show()
        errors=[]
        def click():
            dialog=QApplication.activeModalWidget()
            try:
                def action(title):
                    return next(b for b in dialog.findChildren(QPushButton) if b.text()==title)
                if "Oczami" in dialog.windowTitle():
                    self.assertTrue(action("Zapisz komplet ZIP").isEnabled())
                else:
                    names=[b.text() for b in dialog.findChildren(QPushButton)]
                    self.assertFalse(any("Przykład" in name for name in names))
                    grid=dialog.findChild(QTableWidget)
                    for i in range(2):
                        action("Dodaj pozycję").click()
                        for j,text in [(0,str(i+1)),(1,'Produkt'),(3,'10'),(6,str(100+i))]:
                            grid.item(i,j).setText(text)
                    self.assertEqual(dialog.findChild(QTableWidget).rowCount(),2)
                    action("Prezentacja kosztów").click()
            except Exception as exc:errors.append(str(exc) or "Brak przycisku")
            finally:
                if dialog:dialog.reject()
        QTimer.singleShot(200,click)
        review.review(w,s,p,i)
        QTimer.singleShot(200,click)
        orders.orders(w)
        self.app.processEvents()
        self.assertFalse(errors,errors)
        self.assertEqual(getattr(w.views.currentWidget(),"kind",None),"pptx")
        w.close()


    def test_scoped_report_and_control(self):
        from wallfice.office import desk_commands as desk
        from wallfice.editors.files import DocumentDraft
        from docx import Document
        self.scan("A.txt","Spotkanie 15.07.2030\nKoszt 111 zł")
        self.scan("B.txt","Spotkanie 19.07.2030\nKoszt 999 zł")
        s,p=self.store,self.p
        with s.db:code=hub.contact(s.db,p,"Delta")
        src=next(x for x in s.sources(p) if x["name"]=="A.txt")
        hub.bind(s,p,code,src["id"])
        for q in ["Napisz raport dla firmy Delta bez ujawniania stawek","Napisz raport dla Delta"]:
            kind,i=desk.create(s,p,operator.request(q,"report"))
            doc=Document(BytesIO(DocumentDraft.open(s,p,kind,i).data))
            text=" ".join(x.text for x in doc.paragraphs)
            self.assertIn("15.07.2030",text)
            self.assertNotIn("19.07.2030",text)
            self.assertNotIn("111",text)
        self.assertRaises(ValueError,desk.create,s,p,operator.request("Napisz raport dla firmy Mango","report"))
        self.assertRaises(ValueError,desk.create,s,p,operator.request("Zrób prezentację na spotkanie z klientem","presentation"))

    def test_meeting_photo_and_notes(self):
        from PIL import Image
        f=BytesIO()
        Image.new("RGB",(400,400),"red").save(f,"PNG")
        raw=decks.from_sources("Warianty",[dict(name="Notatka",parts=[dict(text="Opis spotkania. Wybrano wariant Orion. Zadanie dla zespołu. Termin 15.05.2027",label="Ustalenia")])],"Atrament",0,("Orion",f.getvalue()))
        out=decks.load(raw)
        self.assertTrue(any(s.shape_type==13 for s in out.slides[1].shapes))
        self.assertIn("Orion",out.slides[2].notes_slide.notes_text_frame.text)
        self.assertEqual(out.slides[2].name,"Decyzja")

