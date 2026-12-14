from datetime import date
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from docx import Document
from openpyxl import Workbook
from PySide6.QtWidgets import QApplication
from pypdf import PdfReader

from wallfice.editors import pdf
from wallfice.editors.files import DocumentDraft
from wallfice.office import catalog, desk_commands as desk, organizer, sync
from wallfice.readers.files import read_bytes
from wallfice.sheets.workspace import Draft
from wallfice.storage.workspace import Workspace
from wallfice.ui.window import Window


class ProjectDesk(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.temp = TemporaryDirectory()
        self.base = Path(self.temp.name)
        self.store = Workspace(self.base/"profil")
        self.p = self.store.new_project("Magazyn")
        self.folder = self.base/"Dane"
        self.folder.mkdir()
        self.input = catalog.subscribe(self.store.db,self.p,"folder",str(self.folder))

    def tearDown(self):
        self.store.db.close()
        self.temp.cleanup()

    def scan(self):
        source = self.store.db.execute("SELECT * FROM office_inputs WHERE id=?", (self.input,)).fetchone()
        while sync.folders(self.store, source, lambda:False, lambda _s:None):
            pass

    def add(self, name, data):
        data = data if isinstance(data,bytes) else data.encode()
        (self.folder/name).write_bytes(data)

    def do(self, prompt):
        kind, ident = desk.create(self.store,self.p,desk.plan(prompt))
        if kind == "docx":
            return Document(BytesIO(DocumentDraft.open(self.store,self.p,kind,ident).data))
        return Draft.open(self.store,self.p,ident).book

    def test_pallet_request_recalculates_each_offer_without_adding_alternatives(self):
        self.add("Alfa.txt", "Paleta EUR – 45 zł netto za sztukę")
        self.add("Beta.csv", "Produkt;Jednostka;Cena jedn. netto PLN\nPaleta EPAL;szt.;52,50\n")
        self.add("Pakiet.txt", "Pakiet 10 palet za 200 PLN brutto\nTransport: 18 zł za paletę")
        self.scan()
        book = self.do("Weź mi zrób kosztorys 10 palet")
        tab = "Materiały"
        self.assertEqual(book.active_sheet, tab)
        self.assertEqual(sorted(book.value(tab, "E"+str(r)) for r in (5,6)), [450,525])
        self.assertEqual([book.value(tab,"B"+str(r)) for r in (5,6)], [10,10])
        self.assertFalse(book.value(tab,"A7"))
        self.assertEqual(book.value("Podsumowanie","F5"), 0)
        self.assertEqual({book.value(tab,"J5"),book.value(tab,"J6")}, {"Alfa.txt","Beta.csv"})
        self.assertTrue(book.value(tab,"L5"))

    def test_source_disappears_or_changes_calendar_and_prices_follow(self):
        self.add("Warunki.txt", "Cena za paletę: 80 PLN netto\nOdnowienie subskrypcji: 18.06.2028")
        self.scan()
        b = self.do("wyceń 10 palet")
        self.assertEqual(b.value("Podsumowanie","F5"),800)
        self.assertEqual([r["day"] for r in self.store.reminders(self.p)],["2028-06-18"])
        self.add("Warunki.txt", "Cena za paletę: 85 PLN netto\nOdnowienie subskrypcji: 21.06.2028")
        self.scan()
        self.assertEqual([r["day"] for r in self.store.reminders(self.p)],["2028-06-21"])
        self.assertEqual(self.do("wyceń 10 palet").value("Materiały","E5"),850)
        (self.folder/"Warunki.txt").unlink()
        self.scan()
        self.assertEqual(self.store.reminders(self.p),[])
        with self.assertRaisesRegex(ValueError,"Brak potwierdzonej"):
            self.do("wyceń 10 palet")

    def test_calendar_from_registry_and_comparison_cover_multiple_named_rows(self):
        wb = Workbook()
        ws = wb.active
        ws.title = "Umowy"
        ws.append(["Subskrypcja","Cena netto PLN","Okres","Data odnowienia"])
        ws.append(["Chmura A",120,"miesiąc",date(2028,4,14)])
        ws.append(["Dysk B",630,"rok",date(2028,6,12)])
        data = BytesIO()
        wb.save(data)
        self.add("Rejestr.xlsx",data.getvalue())
        self.scan()
        entries = self.store.reminders(self.p)
        self.assertEqual([r["day"] for r in entries],["2028-04-14","2028-06-12"])
        self.assertIn("Chmura A",entries[0]["title"])
        self.assertEqual(entries[1]["part"], "Umowy, wiersz 3")
        book = self.do("Zrób mi w naszym exelu tabelę porównawczą")
        self.assertEqual(book.value("Porównanie","C2"),120)
        self.assertEqual(book.value("Porównanie","G3"),"rok")
        self.assertIn("Chmura A",book.value("Zestawienie cech","B1"))
        self.assertIn("Dysk B",book.value("Zestawienie cech","C1"))

    def test_report_all_sources_notes_project_scope_and_uncertain_dates(self):
        for i in range(28):
            self.add(f"Plik{i:02}.txt", f"Opis pozycji {i}\nUstalenie numer {i}")
        self.add("Licencja.txt","Licencja ważna do 18.06.2028\nCzy subskrypcja odnowi się 01.01.2028?\nSpotkanie: 05.05.2028")
        self.scan()
        other = self.store.new_project("Obcy")
        self.store.ingest(other, read_bytes("Poufne.txt",b"tylko drugi projekt"))
        text = "\n".join(p.text for p in self.do("weź mi napisz raport z wszystkiego").paragraphs)
        self.assertIn("Dokumenty objęte raportem: 29",text)
        self.assertIn("Plik00.txt",text)
        self.assertIn("Plik27.txt",text)
        self.assertIn("2028-05-05",text)
        self.assertNotIn("Poufne.txt",text)
        self.assertEqual(len(self.store.reminders(self.p)),3)

    def test_upgrade_fills_new_terms_without_recreating_old_dismissals(self):
        self.add("Daty.txt","Licencja ważna do 02.06.2028\nOdnowienie subskrypcji: 03.08.2028")
        self.scan()
        for row in self.store.reminders(self.p):
            self.store.remove_reminder(self.p,row["id"])
        with self.store.db:
            self.store.db.execute("DELETE FROM project_facts")
        self.do("napisz raport")
        self.do("napisz raport")
        self.assertEqual([r["day"] for r in self.store.reminders(self.p)],["2028-08-03"])

    def test_sorting_uses_content_and_is_reversible(self):
        self.add("Skan.txt","Odnowienie subskrypcji: 02.03.2028")
        self.scan()
        organizer.configure(self.store,self.p,self.folder)
        item, = organizer.preview(self.store,self.p)
        self.assertEqual(item.group,"Licencje i subskrypcje")
        self.assertEqual(organizer.apply(self.store,self.p).count,1)
        self.assertTrue((self.folder/organizer.OUTPUT/item.group/item.name).is_file())
        self.assertEqual(organizer.undo(self.store,self.p).count,1)
        self.assertTrue((self.folder/item.name).is_file())

    def test_home_enter_creates_draft_on_worker_and_opens_actual_sheet(self):
        from wallfice.ui.sheet_editor import SheetEditor
        self.add("Stawka.txt","Cena za paletę: 80 PLN netto")
        self.scan()
        w = Window(self.store,dashboard=True,project=self.p)
        w.office.timer.stop()
        w.show()
        opened = []
        def check(editor):
            opened.append(editor.book.value("Materiały","E5"))
            return 0
        try:
            with patch.object(SheetEditor,"exec",check):
                home = w.office.simple
                home.command.setText("zrób kosztorys 10 palet")
                home.command.returnPressed.emit()
            self.assertEqual(opened,[800])
        finally:
            w.close()

    def test_manual_price_literal_excel_text_and_unknown_intent(self):
        self.store.ingest(self.p,read_bytes("Wariant.txt","Firma ABC\nOferta A-42\nCena: 55 zł netto miesięcznie\nKolor: =1+1".encode()))
        self.store.edit(self.p,"A-42","price","62")
        b = self.do("zrób tabelę porównawczą")
        self.assertEqual(b.value("Porównanie","C2"),62)
        self.assertEqual(b.value("Porównanie","L2"),"price")
        self.assertEqual(b.raw("Parametry","D2"),("text","=1+1"))
        self.assertIsNone(desk.plan("nie poukładaj plików"))
        self.assertEqual(desk.plan("kosztorys 10 lub 20 palet").kind,"ambiguous")
        from unittest.mock import Mock
        model = Mock()
        model.ask.return_value = {"kind":"report","topic":"umowy"}
        self.assertEqual(desk.interpret("opracuj umowy", model),desk.Plan("report","umowy"))
        model.ask.return_value = {"kind":"report","topic":"obcy temat"}
        self.assertIsNone(desk.interpret("opracuj umowy",model))

    def test_report_topic_considers_separate_products_and_manual_amount(self):
        self.add("A.txt","Oferta A-42\\nCena: 55 zł netto miesięcznie\\nLicencja ważna do 12.05.2028")
        self.add("B.txt","Subskrypcja: Konto Premium")
        self.add("C.txt","Przepis na ciasto")
        self.scan()
        self.store.edit(self.p,"A-42","price","62")
        text = "\\n".join(p.text for p in self.do("napisz raport o licencjach i subskrypcjach").paragraphs)
        self.assertIn("Dokumenty objęte raportem: 2",text)
        self.assertIn("Ręczna korekta w tabeli projektu",text)
        self.assertIn("62 zł",text)
        self.assertNotIn("C.txt",text)

    def test_pdf_open_edit_and_save_back_to_real_file(self):
        from wallfice.ui.document_editor import PdfEditor, show
        self.add("Strony.pdf",pdf.blank())
        path = self.folder/"Strony.pdf"
        w = Window(self.store,dashboard=True,project=self.p)
        w.office.timer.stop()
        try:
            def edit(e):
                e.pages("rotate")
                e.save_file()
                return 0
            with patch.object(PdfEditor,"exec",edit):
                show(w.office,"pdf",path.read_bytes(),path.stem,source_path=path)
            self.assertEqual(PdfReader(path).pages[0].rotation,90)
        finally:
            w.close()
