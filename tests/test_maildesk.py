import hashlib, hmac, json
from datetime import date, datetime, timedelta, timezone
from email.message import EmailMessage
from email.utils import format_datetime
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from PySide6.QtWidgets import QApplication
from wallfice.storage.workspace import Workspace
from wallfice.office import (
    bridge,
    catalog,
    cases,
    preflight,
    maildesk as desk,
    goals,
    backup,
)
from wallfice.readers.files import read_bytes, read_file
from wallfice.ui.window import Window
from wallfice.ui.maildesk import Desk

EX = Path(__file__).resolve().parents[1] / "examples"


class Model:
    def ask(self, prompt, data, schema, budget):
        if "fragmenty" in data:
            part = data["fragmenty"][0]
            return {
                "items": [
                    {
                        "kind": "informacja",
                        "quote": part["text"][:24],
                        "part": part["part"],
                    },
                    {
                        "kind": "ustalenie",
                        "quote": "Zmyślony cytat",
                        "part": part["part"],
                    },
                ]
            }
        if "szkic" in data:
            return {"zgodny": True}
        return {"body": " ".join(data["zatwierdzone"])}


class NewOffice(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.home = Path(self.tmp.name) / "db"
        self.s = Workspace(self.home)
        self.addCleanup(self.s.db.close)
        self.p = self.s.new_project("Biuro")
        for f in sorted((EX / "Sprawa-LT-4").iterdir()):
            self.s.import_path(self.p, f)
        self.c = cases.list_cases(self.s.db, self.p)[0]["id"]
        self.a = catalog.subscribe(self.s.db, self.p, "google", "biuro@example.test")
        self.base = datetime.now(timezone.utc).replace(microsecond=0)
        self.seq = 0

    def mail(
        self,
        text,
        sent=False,
        thread="aaa",
        sender="ola@example.test",
        attach=None,
        account=None,
        when=None,
        subject="Oferta LT-4",
        bulk=False,
    ):
        self.seq += 1
        m = EmailMessage()
        m["Subject"] = subject
        m["From"] = "biuro@example.test" if sent else sender
        m["To"] = sender if sent else "biuro@example.test"
        m["Date"] = format_datetime(when or self.base + timedelta(seconds=self.seq))
        if bulk:
            m["List-Unsubscribe"] = "<https://example.test/exit>"
        m.set_content(text)
        if attach:
            m.add_attachment(
                attach.encode(),
                maintype="application",
                subtype="octet-stream",
                filename="dokument.txt",
            )
        doc = read_bytes(subject + ".eml", m.as_bytes())
        self.s.ingest(self.p, doc, managed=True)
        sid = self.s.db.execute(
            "SELECT id FROM sources WHERE hash=? AND project=?", (doc["hash"], self.p)
        ).fetchone()[0]
        catalog.attach(
            self.s.db,
            account or self.a,
            f"{self.seq}/a{self.seq}",
            "api",
            sid,
            thread,
            sent,
        )
        return sid

    def goal(self):
        id = goals.create(
            self.s,
            self.p,
            self.c,
            "Potwierdzenie i WZ",
            "ola@example.test",
            "2027-01-15",
            "110",
            "PLN",
            "WZ",
        )
        return self.s.db.execute(
            "SELECT * FROM follow_goals WHERE id=?", (id,)
        ).fetchone()

    def test_compare_two_pdf_versions_and_missing_attachment(self):
        text = "Potwierdzam cenę 110 zł netto miesięcznie."
        old, new = [
            read_file(EX / "Kontrola-wysylki" / n)
            for n in ("LT-4-oferta-pierwotna.pdf", "LT-4-oferta-po-korekcie.pdf")
        ]
        a = preflight.review(self.s, self.p, self.c, text, [old])
        self.assertEqual(a["summary"], "Wykryto różnice")
        self.assertTrue(
            any(
                "Strona 2" == f["label"] and "140" in f["quote"]
                for i in a["issues"]
                for f in i["sources"]
            )
        )
        self.assertEqual(
            preflight.review(self.s, self.p, self.c, text, [new])["issues"], []
        )
        self.assertTrue(
            preflight.review(self.s, self.p, self.c, "W załączeniu oferta.")["issues"]
        )
        self.assertTrue(
            preflight.review(self.s, self.p, self.c, text, [new], ["nieczytelny.pdf"])[
                "issues"
            ]
        )

    def test_preflight_uncertain_deadlines_tax_and_project_scope(self):
        r = preflight.review(self.s, self.p, self.c, "Termin dostawy: 12.12.2026")
        self.assertEqual(r["issues"][0]["level"], "uwaga")
        self.assertEqual(len(r["issues"][0]["sources"]), 3)
        f = next(
            f
            for f in cases.details(self.s, self.p, self.c)["fields"]["Termin dostawy"]
            if f["value"] == "2026-12-15"
        )
        cases.decide(self.s, self.p, self.c, "Termin dostawy", f)
        self.assertEqual(
            preflight.review(self.s, self.p, self.c, "Termin dostawy: 12.12.2026")[
                "issues"
            ][0]["level"],
            "różnica",
        )
        self.assertEqual(
            preflight.review(self.s, self.p, self.c, "Cena 110 zł brutto miesięcznie.")[
                "issues"
            ][0]["level"],
            "uwaga",
        )
        with self.assertRaises(ValueError):
            preflight.review(self.s, self.s.new_project("Inny"), self.c, "")

    def test_followup_partial_completion_and_incorrect_sender(self):
        g = self.goal()
        self.mail("Czy potwierdzasz cenę 110 zł?", sent=True)
        self.mail("Tak, potwierdzam cenę.")
        s = goals.evaluate(self.s, self.p, g)
        self.assertTrue(s["price"])
        self.assertEqual(s["missing"], ["dokument WZ"])
        self.mail(
            "Przesyłam WZ.",
            sender="inna@example.test",
            attach="WZ nr 2/2027\nZamówienie LT-4",
        )
        self.assertFalse(goals.evaluate(self.s, self.p, g)["complete"])
        self.mail("Przesyłam dokument.", attach="WZ nr 4/2027\nZamówienie IN-555")
        self.assertFalse(goals.evaluate(self.s, self.p, g)["complete"])
        self.mail("Przesyłam dokument.", attach="WZ nr 2/2027\nZamówienie LT-4")
        self.assertTrue(goals.evaluate(self.s, self.p, g)["complete"])
        self.mail("Jednak nie potwierdzam ceny 110 zł.")
        self.assertFalse(goals.evaluate(self.s, self.p, g)["price"])

    def test_followup_requires_new_affirmative_evidence(self):
        self.mail("Potwierdzam cenę 110 zł.", attach="WZ nr 1/2027\nZamówienie LT-4")
        g = self.goal()
        self.mail("Potwierdzam cenę 110 zł.", when=self.base - timedelta(days=6))
        self.mail("Czy potwierdzamy cenę 110 zł?")
        self.mail("Dziękuję.\n> Potwierdzam cenę 110 zł.")
        self.mail("Jeśli dostawa się uda, potwierdzam cenę 110 zł.")
        self.assertEqual(len(goals.evaluate(self.s, self.p, g)["missing"]), 2)
        parsed = goals.parse(
            "Do piątku dostawca ma potwierdzić 110 zł i przesłać WZ", date(2026, 12, 9)
        )
        self.assertEqual(
            (parsed["amount"], parsed["document"], parsed["due"]),
            ("110", "WZ", date(2026, 12, 11)),
        )

    def test_style_is_account_scoped_and_quotes_are_excluded(self):
        self.mail(
            "Cześć,\n\nDzięki za dokumenty.\n\nPozdrawiam serdecznie\n\n> Z poważaniem",
            True,
        )
        a2 = catalog.subscribe(self.s.db, self.p, "gmail", "inna@example.test")
        self.assertEqual(
            desk.style_profile(self.s, self.p, self.a, True)["start"], "Cześć"
        )
        self.assertEqual(
            desk.style_profile(self.s, self.p, self.a, True)["end"],
            "Pozdrawiam serdecznie",
        )
        self.assertEqual(desk.style_profile(self.s, self.p, a2, True)["samples"], 0)
        self.assertEqual(
            desk.style_profile(self.s, self.p, self.a, False)["samples"], 0
        )

    def test_auto_drafts_edits_survive_and_answered_thread_closes(self):
        s, p = self.s, self.p
        desk.configure(s, p, True)
        sid = self.mail("Czy potwierdzisz cenę oferty LT-4?")
        self.mail("Czy potwierdzisz rejestrację?", thread="bulk", bulk=True)
        desk.refresh(s, p)
        row = next(r for r in desk.replies(s, p) if r["sid"] == sid)
        self.assertIn("110,00 zł", row["draft"])
        self.assertTrue(json.loads(row["evidence"]))
        desk.save_edit(s, p, sid, self.a, "Dzień dobry,\n\nWłasny tekst.")
        desk.refresh(s, p, Model())
        self.assertIn(
            "Własny tekst",
            next(r for r in desk.replies(s, p) if r["sid"] == sid)["draft"],
        )
        self.mail("Wysłałem odpowiedź.", True)
        self.assertNotIn(sid, [r["sid"] for r in desk.replies(s, p)])
        desk.configure(s, p, False)
        self.assertEqual(desk.replies(s, p), [])

    def test_local_model_index_resumes_and_rejects_unverifiable_quotes(self):
        self.s.ingest(
            self.p, read_bytes("długi.txt", ("Długi dokument. " * 700).encode())
        )
        desk.configure(self.s, self.p, True)
        model = Model()
        self.assertTrue(desk.analyze_next(self.s, self.p, model))
        s2 = Workspace(self.home)
        try:
            while desk.analyze_next(s2, self.p, model):
                pass
            self.assertEqual(tuple(desk.progress(s2, self.p)), (5, 5))
            self.assertFalse(
                any(
                    "Zmyślony" in r[0]
                    for r in s2.db.execute("SELECT items FROM desk_notes")
                )
            )
            count = s2.db.execute("SELECT COUNT(*) FROM desk_notes").fetchone()[0]
            self.assertGreater(count, 5)
            self.assertFalse(desk.analyze_next(s2, self.p, model))
        finally:
            s2.db.close()

    def test_hallucinated_amount_and_promise_are_rejected(self):
        profile = {
            "start": "Dzień dobry",
            "end": "Pozdrawiam",
            "short": True,
            "samples": 2,
        }
        for msg in ("Cena wynosi 999 zł.", "Wyślę dokument jeszcze dzisiaj."):

            class Bad:
                def ask(self, *args):
                    return {"body": msg, "zgodny": True}

            got, mode = desk.polish(
                Bad(), profile, ["Cena wynosi 110 zł."], "Ile wynosi cena?"
            )
            self.assertEqual(mode, "Reguły po sprawdzeniu AI")
            self.assertNotIn(msg, got)
            self.assertIn("110 zł", got)

    def test_bridge_pairing_scope_revocation_and_backup(self):
        token = bridge.pair(self.s, self.p)
        server = bridge.Service(self.home, 0)
        self.addCleanup(server.close)
        url = f"http://127.0.0.1:{server.http.server_port}"

        def send(
            path,
            payload,
            token_=token,
            origin="chrome-extension://" + bridge.EXTENSION_ID,
        ):
            with urlopen(
                Request(
                    url + path,
                    data=json.dumps(payload).encode(),
                    headers={"Authorization": "Bearer " + token_, "Origin": origin},
                ),
                timeout=10,
            ) as r:
                return json.load(r)

        secret = hashlib.sha256(token.encode()).digest()
        nonce = "d" * 64
        proof = send(
            "/hello", {"nonce": nonce, "id": hashlib.sha256(secret).hexdigest()}
        )["proof"]
        self.assertEqual(proof, hmac.new(secret, nonce.encode(), "sha256").hexdigest())
        self.assertEqual(send("/v1", {"op": "cases"})["project"], "Biuro")
        other = self.s.new_project("Tajny")
        with self.s.db:
            wrong = cases.create(self.s.db, other, "Sprawa XY-8", "XY-8")
        with self.assertRaises(HTTPError):
            send("/v1", {"op": "review", "case": wrong})
        with self.assertRaises(HTTPError):
            send("/v1", {"op": "cases"}, origin="https://mail.google.com")
        dest = Path(self.tmp.name) / "copy.wallbackup"
        backup.create(self.s, dest)
        restored = Workspace(backup.restore(self.home, dest))
        try:
            self.assertFalse(
                restored.db.execute("SELECT * FROM desk_bridge").fetchone()
            )
        finally:
            restored.db.close()
        bridge.unpair(self.s, self.p)
        with self.assertRaises(HTTPError):
            send("/v1", {"op": "cases"})

    def test_desktop_inbox_editor_and_goal_controls(self):
        app = QApplication.instance() or QApplication([])
        desk.configure(self.s, self.p, True)
        desk.refresh(self.s, self.p)
        w = Window(self.s, dashboard=True, project=self.p)
        w.office.timer.stop()
        try:
            d = Desk(w.office)
            d.show()
            app.processEvents()
            self.assertTrue(d.poll.isActive())
            self.assertEqual(d.tabs.count(), 5)
            self.assertGreater(d.incoming.count(), 0)
            d.editor.setPlainText("Moja odpowiedź.")
            d.save()
            self.assertEqual(d.editor.toPlainText(), "Moja odpowiedź.")
            d.check_reply()
            self.assertEqual(d.text.toPlainText(), "Moja odpowiedź.")
            d.close()
            self.assertFalse(d.poll.isActive())
        finally:
            w.close()
            app.processEvents()

    def test_address_answer_and_conflicting_deadline_citations(self):
        self.s.ingest(
            self.p,
            read_bytes(
                "odbior.txt",
                "Zamówienie LT-4\nAdres odbioru: ul. Portowa 8, Gdynia".encode(),
            ),
        )
        sid = self.mail("Gdzie jest adres odbioru zamówienia LT-4?")
        phrases, sources = desk.prepare(
            self.s, self.p, self.s.source(sid), "Gdzie jest adres odbioru?"
        )
        self.assertIn("ul. Portowa 8", phrases[0])
        self.assertEqual(len(sources), 1)
        sid = self.mail("Czy potwierdzisz termin dostawy?")
        phrases, sources = desk.prepare(
            self.s, self.p, self.s.source(sid), "Czy potwierdzisz termin dostawy?"
        )
        self.assertIn("potwierdzonego terminu", phrases[0])
        self.assertEqual(len({s["value"] for s in sources}), 2)

    def test_personal_style_uses_recipient_after_three_sent_samples(self):
        for i in range(3):
            self.mail(
                f"Cześć,\n\nDzięki za dokument numer {i}.\n\nPozdrawiam serdecznie",
                sent=True,
                thread=f"b{i}",
            )
        for i in range(5):
            self.mail(
                f"Dzień dobry,\n\nDziękujemy za dokument {i}.\n\nZ poważaniem",
                sent=True,
                thread=f"c{i}",
                sender="inna@example.test",
            )
        profile = desk.style_profile(self.s, self.p, self.a, True, "ola@example.test")
        self.assertTrue(profile["dla_rozmowcy"])
        self.assertEqual(profile["samples"], 3)
        self.assertEqual(profile["start"], "Cześć")
        self.assertEqual(profile["typowe_zwroty"], ["Dziękuję"])
