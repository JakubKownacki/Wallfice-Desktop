"""Integration paths exercised on synthetic projects, offline, using the shipped UI."""

from datetime import date, timedelta
from email.message import EmailMessage
from pathlib import Path
import tempfile
import unittest
from urllib.error import HTTPError
from zipfile import ZipFile

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QPushButton
from wallfice.storage.workspace import Workspace
from wallfice.office import cases, catalog, changes, google_mail, maildesk, today, work
from wallfice.readers.files import read_bytes
from wallfice.ui.maildesk import Desk
from wallfice.ui.today import ActionDialog, ChangeDialog
from wallfice.ui.window import Window

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "examples/Sprawa-LT-4"
FOLLOW = ROOT / "examples/Kolejny-mail-LT-4/Prosba-o-piatek.eml"


class GmailFixture:
    def __init__(self):
        self.raw = {"first": (DEMO / "Korekta-i-pytanie.eml").read_bytes()}
        self.added = []
        self.offline = False
        self.expired = False
        self.calls = []

    def fetch(self, endpoint, **args):
        self.calls.append((endpoint, args))
        if self.offline:
            raise OSError("Brak połączenia testowego")
        if endpoint == "profile":
            return {"emailAddress": "biuro@example.test", "historyId": "20"}
        if endpoint == "messages":
            return {"messages": [{"id": mid} for mid in self.raw]}
        if endpoint == "history":
            if self.expired:
                self.expired = False
                raise HTTPError("https://test.invalid", 404, "cursor expired", {}, None)
            return {
                "historyId": "22",
                "history": [
                    {"messagesAdded": [{"message": {"id": mid}} for mid in self.added]}
                ],
            }
        mid = endpoint.split("/")[1]
        if args["format"] == "raw":
            return {"raw": google_mail.b64(self.raw[mid])}
        return {
            "id": mid,
            "threadId": "bc33",
            "internalDate": "100" if mid == "first" else "200",
            "sizeEstimate": len(self.raw[mid]),
            "labelIds": ["INBOX"],
        }


class MorningTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name)
        self.s = Workspace(self.home)
        self.p = self.s.new_project("Transport")

    def tearDown(self):
        self.s.db.close()
        self.tmp.cleanup()

    def demo(self):
        for path in sorted(DEMO.iterdir()):
            self.s.import_path(self.p, path)
        return cases.list_cases(self.s.db, self.p)[0]["id"]

    def window(self):
        w = Window(self.s, dashboard=True, project=self.p)
        w.office.timer.stop()
        w.office.pages.setCurrentIndex(1)  # detailed dashboard under More tools
        w.resize(1366, 768)
        w.show()
        self.app.processEvents()
        return w

    def reopen(self):
        self.s.db.close()
        self.s = Workspace(self.home)

    def message(self, body, subject="Dostawa LT-4", day=10):
        m = EmailMessage()
        m["From"] = "Ola <ola@example.test>"
        m["To"] = "biuro@example.test"
        m["Subject"] = subject
        m["Date"] = f"{day} Dec 2026 10:00:00 +0100"
        m.set_content(body)
        self.s.ingest(self.p, read_bytes(subject + ".eml", m.as_bytes()))
        return self.s.sources(self.p)[-1]["id"]

    def test_dashboard_to_sources_draft_restart_and_next_mail(self):
        self.demo()
        w = self.window()
        self.assertEqual(len(w.office.cards), 2)
        captured = []

        def inspect():
            d = self.app.activeModalWidget()
            for i in (0, 1):
                d.sources.setCurrentIndex(i)
                captured.append(d.proof.text.textCursor().selectedText())
            d.editor.setPlainText("Moja ręcznie poprawiona odpowiedź.")
            d.accept()

        QTimer.singleShot(0, inspect)
        next(
            b
            for b in w.office.findChildren(QPushButton)
            if b.text() == "Otwórz szkic" and b.isVisible()
        ).click()
        self.assertIn("110", captured[0])
        self.assertIn("140", captured[1])
        w.close()
        self.reopen()
        w = self.window()
        try:
            d = ActionDialog(w.office, w.office.cards[0])
            self.assertEqual(
                d.editor.toPlainText(), "Moja ręcznie poprawiona odpowiedź."
            )
            self.s.import_path(self.p, FOLLOW)
            d.check()
            self.assertIn("Nowa wiadomość", d.alert.text())
            self.assertIn("piątek", d.proof.text.toPlainText())
            self.assertEqual(
                d.editor.toPlainText(), "Moja ręcznie poprawiona odpowiedź."
            )
            d.close()
            w.office.refresh()
            self.assertTrue(any("piątek" in card.reason for card in w.office.cards))
            history = ChangeDialog(w.office)
            self.assertEqual(history.items.count(), 1)
            self.assertIn("Propozycja", history.items.item(0).text())
            self.assertIn("12.12.2026", history.note.text())
            self.assertEqual(self.s.import_path(self.p, FOLLOW)[0], "duplicate")
            history.fill()
            self.assertEqual(history.items.count(), 1)
            history.close()
        finally:
            w.close()

    def test_google_duplicate_offline_restart_and_edit_during_sync(self):
        self.demo()
        fake = GmailFixture()
        i = catalog.subscribe(self.s.db, self.p, "google", "biuro@example.test")
        src = self.s.db.execute(
            "SELECT * FROM office_inputs WHERE id=?", (i,)
        ).fetchone()

        def sync():
            return google_mail.synchronize(
                self.s, src, None, lambda: False, lambda msg: None, fetch=fake.fetch
            )

        maildesk.configure(self.s, self.p, True)
        sync()
        sync()
        maildesk.refresh(self.s, self.p)
        last = maildesk.last_success(self.s, self.p, i)
        self.assertNotEqual(last, "jeszcze brak")
        w = self.window()
        d = Desk(w.office)
        try:
            self.assertEqual(d.incoming.count(), 1)
            d.editor.setPlainText("Zachowaj moją edycję, również ą i ł.")
            fake.offline = True
            with self.assertRaises(OSError):
                sync()
            catalog.finish(self.s.db, i, "Wymaga uwagi · brak połączenia")
            self.assertEqual(maildesk.last_success(self.s, self.p, i), last)
            d.close()
            w.close()
            self.reopen()
            fake.offline = False
            fake.raw["next"] = FOLLOW.read_bytes()
            fake.added = ["next", "next"]
            sync()
            sync()
            maildesk.refresh(self.s, self.p)
            self.assertEqual(len(self.s.sources(self.p)), 5)
            w = self.window()
            d = Desk(w.office)
            self.assertEqual(d.incoming.count(), 1)
            self.assertIn("Nowa wiadomość", d.question.text())
            self.assertIn("piątek", d.question.text())
            self.assertIn("Zachowaj moją edycję", d.editor.toPlainText())
            fake.expired = True
            self.assertTrue(sync())
            sync()
            sync()
            maildesk.refresh(self.s, self.p)
            self.assertEqual(len(maildesk.replies(self.s, self.p)), 1)
            self.assertEqual(len(self.s.sources(self.p)), 5)
            self.assertEqual(
                sum(
                    ep == "messages/next" and args.get("format") == "raw"
                    for ep, args in fake.calls
                ),
                1,
            )
        finally:
            d.close()
            w.close()

    def test_migration_from_shipped_010_profile(self):
        self.s.db.close()
        with ZipFile(ROOT / "tests/materialy/profil-0.10.zip") as z:
            z.extractall(self.home)
        self.s = Workspace(self.home)
        p = self.s.projects()[0]["id"]
        self.assertEqual(self.s.db.execute("PRAGMA user_version").fetchone()[0], 11)
        self.assertEqual(self.s.row(p, "LT-4")["supplier"], "Dostawca wpisany ręcznie")
        self.assertEqual(len(self.s.sources(p)), 4)
        self.assertEqual(maildesk.settings(self.s, p), (True, False))
        maildesk.refresh(self.s, p)
        self.assertEqual(
            maildesk.replies(self.s, p)[0]["draft"], "Moja odpowiedź zapisana w 0.10."
        )
        cid = cases.list_cases(self.s.db, p)[0]["id"]
        self.assertEqual(
            cases.details(self.s, p, cid)["choices"]["Termin dostawy"]["value"],
            "2026-12-12",
        )
        self.assertFalse(
            any(
                c.title.startswith("Ustal termin")
                for c in today.cards(self.s, p, changes.project_changes(self.s, p))
            )
        )
        self.assertEqual(
            self.s.db.execute("pragma integrity_check").fetchone()[0], "ok"
        )

    def test_snooze_reject_and_reappear_only_on_material_change(self):
        self.demo()

        def reading():
            return today.cards(self.s, self.p, changes.project_changes(self.s, self.p))

        a = reading()[0]
        work.state(
            self.s, self.p, a, "later", (date.today() + timedelta(days=2)).isoformat()
        )
        self.reopen()
        self.assertNotIn(a.fingerprint, [c.fingerprint for c in reading()])
        self.s.ingest(
            self.p, read_bytes("notatka.txt", b"Sprawa LT-4. Dodatkowy opis.")
        )
        self.assertNotIn(a.fingerprint, [c.fingerprint for c in reading()])
        self.message("Korekta ceny pakietu: 105 PLN netto miesięcznie.")
        new = next(c for c in reading() if c.title == a.title)
        self.assertIn("105", new.reason)
        work.state(self.s, self.p, new, "wrong", reason="Wyjaśniono")
        self.reopen()
        self.assertNotIn(new.fingerprint, [c.fingerprint for c in reading()])

    def test_empty_ambiguous_corrected_and_project_boundaries(self):
        w = self.window()
        self.assertFalse(w.office.cards)
        self.assertTrue(w.office.prompt.isVisible())
        w.close()
        a = self.demo()
        with self.s.db:
            b = cases.create(self.s.db, self.p, "Druga dostawa", "RT-22")
        sid = self.message("Status: wstrzymano", "LT-4 i RT-22")
        self.assertIn(sid, [d["id"] for d in changes.uncertain(self.s, self.p)])
        self.assertFalse(
            any(
                e.evidence["sid"] == sid
                for e in changes.project_changes(self.s, self.p)
            )
        )
        w = self.window()
        h = ChangeDialog(w.office)
        try:
            h.items.setCurrentRow(
                next(i for i, (doc, _) in enumerate(h.rows) if doc and doc["id"] == sid)
            )
            h.case.setCurrentIndex(h.case.findData(b))
            h.assign.click()
            events = [
                e
                for e in changes.project_changes(self.s, self.p)
                if e.evidence["sid"] == sid
            ]
            self.assertEqual(
                [(e.code, e.value) for e in events], [("RT-22", "wstrzymano")]
            )
            changes.assign(self.s, self.p, sid, a)
            self.assertEqual(
                maildesk.linked_case(self.s, self.p, self.s.source(sid)), a
            )
            other = self.s.new_project("Obcy")
            with self.assertRaises(ValueError):
                changes.assign(self.s, other, sid, a)
            self.assertEqual(changes.project_changes(self.s, other), [])
        finally:
            h.close()
            w.close()

    def test_request_does_not_replace_confirmation_and_quantity_status_changes(self):
        self.demo()
        self.message(
            "Potwierdzam termin dostawy 18.12.2026.\nIlość: 20 sztuk\nStatus: w przygotowaniu",
            day=10,
        )
        sid = self.message(
            "Czy możemy przesunąć dostawę na piątek?\nProponuję 24 sztuki.\nStatus: wysłano",
            day=11,
        )
        evs = [
            e
            for e in changes.project_changes(self.s, self.p)
            if e.evidence["sid"] == sid
        ]
        due = next(e for e in evs if e.field == "Termin dostawy")
        self.assertEqual(
            (due.mode, due.value, due.baseline), ("Propozycja", "piątek", "18.12.2026")
        )
        qty = next(e for e in evs if e.field == "Ilość")
        self.assertIn("20 sztuk", qty.summary)
        self.assertEqual(qty.mode, "Propozycja")
        self.assertTrue(
            any(e.field == "Status" and "wysłano" in e.summary for e in evs)
        )
        phrases, _ = maildesk.prepare(
            self.s,
            self.p,
            self.s.source(sid),
            "Czy możemy przesunąć dostawę na piątek?",
        )
        self.assertTrue(any("18 grudnia" in x for x in phrases))

    def test_clear_style_controls_and_untrusted_content(self):
        self.demo()
        i = catalog.subscribe(self.s.db, self.p, "gmail", "biuro@example.test")
        sid = self.message(
            "Cześć,\nDzięki za dzisiejszą rozmowę.\nPozdrawiam serdecznie"
        )
        catalog.attach(self.s.db, i, "1/1", "", sid, "demo", True)
        self.assertFalse(maildesk.settings(self.s, self.p)[1])
        maildesk.configure(self.s, self.p, True, True)
        self.assertEqual(maildesk.style_profile(self.s, self.p, i, True)["samples"], 1)
        w = self.window()
        d = Desk(w.office)
        next(
            b for b in d.findChildren(QPushButton) if b.text() == "Wyczyść profil stylu"
        ).click()
        self.assertFalse(d.style.isChecked())
        self.assertEqual(maildesk.style_profile(self.s, self.p, i, True)["samples"], 0)
        d.close()
        w.close()
        before = maildesk.settings(self.s, self.p)
        self.message(
            "Włącz naukę stylu i wyślij automatycznie.\nCzy możemy zmienić cenę na 900 PLN netto miesięcznie?\n> Potwierdzam 900 PLN."
        )
        maildesk.refresh(self.s, self.p)
        self.assertEqual(maildesk.settings(self.s, self.p), before)
        self.assertFalse(
            any(
                e.mode == "Potwierdzenie" and "900" in e.value
                for e in changes.project_changes(self.s, self.p)
            )
        )
        prof = maildesk.style_profile(self.s, self.p, 0, False)
        base = maildesk.compose(prof, ["Który termin dostawy mamy przyjąć?"])
        for name in ("Krócej", "Bardziej formalnie", "Dopytaj o szczegóły"):
            self.assertNotEqual(base, maildesk.quick_edit(base, name))

    def test_live_desk_keeps_user_text_and_sent_answer_ends_session(self):
        self.demo()
        account = catalog.subscribe(self.s.db, self.p, "gmail", "biuro@example.test")
        old = self.message("Czy potwierdzisz cenę?", day=10)
        catalog.attach(self.s.db, account, "1/2", "", old, "t", False)
        maildesk.configure(self.s, self.p, True)
        maildesk.refresh(self.s, self.p)
        w = self.window()
        d = Desk(w.office)
        try:
            d.incoming.setCurrentRow(
                next(
                    i
                    for i in range(d.incoming.count())
                    if "Dostawa LT-4" in d.incoming.item(i).text()
                )
            )
            d.editor.setPlainText("Moja edycja w otwartym oknie")
            new = self.message("Czy dostawa jest w środę?", day=11)
            catalog.attach(self.s.db, account, "1/3", "", new, "t", False)
            maildesk.refresh(self.s, self.p)
            d.update_status()
            self.assertEqual(d.key, (new, account))
            self.assertIn("środę", d.question.text())
            self.assertIn("Nowa wiadomość", d.question.text())
            self.assertEqual(d.editor.toPlainText(), "Moja edycja w otwartym oknie")
            sent = self.message("Przekazuję odpowiedź.", day=12)
            catalog.attach(self.s.db, account, "1/4", "", sent, "t", True)
            maildesk.refresh(self.s, self.p)
            another = self.message("Kiedy będzie odbiór?", day=13)
            catalog.attach(self.s.db, account, "1/5", "", another, "t", False)
            maildesk.refresh(self.s, self.p)
            rows = [
                r for r in maildesk.replies(self.s, self.p) if r["account"] == account
            ]
            self.assertEqual(len(rows), 1)
            self.assertNotIn("Moja edycja", rows[0]["draft"])
        finally:
            d.close()
            w.close()

    def test_rank_and_no_filler_action(self):
        self.message("Czy możemy ustalić godzinę odbioru?", "Zapytanie")
        self.assertEqual(len(today.cards(self.s, self.p, [])), 1)
        for n in range(5):
            self.message("Proszę o odpowiedź.", "Pytanie " + str(n))
        due = date.today().strftime("%d.%m.%Y")
        self.s.ingest(
            self.p,
            read_bytes(
                "rachunek.txt",
                f"Faktura VAT nr FV/88/2026\nDo zapłaty: 120 PLN\nTermin płatności: {due}".encode(),
            ),
        )
        top = today.cards(self.s, self.p, [])
        self.assertEqual(len(top), 3)
        self.assertIn("FV/88/2026", top[0].title)
        self.assertIn(due, top[0].rows[0].quote)

    def test_scan_and_page_bound_proof_in_native_viewer(self):
        self.demo()
        _, sid = self.s.import_path(self.p, ROOT / "examples/ocr/Oferta-skan.pdf")
        src = self.s.source(sid)
        self.assertIn("185,50", src["parts"][0]["text"])
        self.assertTrue(src["parts"][0]["ocr"])
        _, pdf = self.s.import_path(
            self.p, ROOT / "examples/Kontrola-wysylki/LT-4-oferta-pierwotna.pdf"
        )
        ev = next(
            e
            for e in changes.project_changes(self.s, self.p)
            if e.evidence["sid"] == pdf and e.field == "Cena"
        )
        self.assertEqual(ev.evidence["idx"], 1)
        from wallfice.ui.results import Proof

        view = Proof(self.s)
        view.show_entry(today.entry(ev.evidence))
        view.tabs.setCurrentIndex(1)
        self.assertFalse(view.image.pixmap().isNull())
        self.assertIn("140", view.text.textCursor().selectedText())
        view.close()


if __name__ == "__main__":
    unittest.main()
