import base64
from datetime import date
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile
from openpyxl import load_workbook
from PySide6.QtWidgets import QApplication, QPushButton
from wallfice.office import actions, backup, cases, catalog, google_mail, team, work
from wallfice.storage.workspace import Workspace
from wallfice.readers.files import read_bytes
from wallfice.ui.window import Window
from wallfice.ui.workflows import CaseView
from wallfice.ui.results import ResultDialog

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
TODAY = date(2026, 12, 9)


class Workflows(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.store = Workspace(self.root / "home")
        self.addCleanup(self.temp.cleanup)
        self.addCleanup(self.store.db.close)
        self.p = self.store.new_project("Zlecenia")
        for path in sorted((EXAMPLES / "Sprawa-LT-4").iterdir()):
            self.store.import_path(self.p, path)
        self.c = cases.list_cases(self.store.db, self.p)[0]["id"]

    def result(self, kind):
        return next(
            a for a in actions.actions(self.store, self.p, TODAY) if a.kind == kind
        )

    def test_case_checklist_decisions_and_dashboard(self):
        s, p, c = self.store, self.p, self.c
        info = cases.details(s, p, c)
        self.assertEqual(len(info["events"]), 4)
        self.assertEqual(info["missing"], ["WZ"])
        self.assertIn("potwierdzisz", info["question"])
        dates = info["fields"]["Termin dostawy"]
        self.assertEqual({f["value"] for f in dates}, {"2026-12-12", "2026-12-15"})
        chosen = next(f for f in dates if f["value"] == "2026-12-15")
        cases.decide(s, p, c, "Termin dostawy", chosen)
        self.assertEqual(
            [r.values[0] for r in self.result("dates").rows], ["2026-12-15"]
        )
        prices = info["fields"]["Cena LT-4"]
        lower = next(f for f in prices if "110" in f["value"])
        cases.decide(s, p, c, "Cena LT-4", lower)
        self.assertEqual(self.result("offers").rows[0].quote, lower["quote"])
        self.assertEqual(self.result("offers").rows[0].values[5], "Zmiana ręczna")
        s.import_path(p, EXAMPLES / "Uzupelnienie-LT-4" / "WZ.txt")
        info = cases.details(s, p, c)
        self.assertEqual(info["missing"], [])
        wz = info["found"]["WZ"]
        cases.link(s, p, c, wz["sid"], False)
        self.assertEqual(cases.details(s, p, c)["missing"], ["WZ"])
        self.assertTrue(info["audit"][0]["author"])
        self.assertIn("T", info["audit"][0]["stamp"])
        with self.assertRaises(ValueError):
            cases.details(s, s.new_project("Inny"), c)

    def test_migration_of_an_existing_project(self):
        with self.store.db:
            self.store.db.execute("DELETE FROM work_cases")
            self.store.db.execute("DELETE FROM work_case_index")
        catalog.backfill(self.store, self.p, lambda: False)
        self.assertEqual(cases.list_cases(self.store.db, self.p)[0]["code"], "LT-4")

    def test_card_actions_and_filters(self):
        s, p = self.store, self.p
        a = self.result("offers")
        self.assertIn("30,00 zł", work.describe(a)[0])
        self.assertEqual(work.describe(a)[2], "Porównaj wersje")
        work.state(s, p, a, "later", "2026-12-10")
        self.assertFalse(work.visible(s, p, [a], TODAY))
        self.assertEqual(work.visible(s, p, [a], date(2026, 12, 10)), [a])
        work.state(s, p, a, "wrong", reason="Inny temat")
        self.assertFalse(work.visible(s, p, [a], date(2026, 12, 10)))
        i = self.result("invoice")
        self.assertEqual(
            len(
                actions.invoice_query(s, p, "", i, TODAY, ("2026-11", "transport")).rows
            ),
            1,
        )
        self.assertFalse(
            actions.invoice_query(s, p, "", i, TODAY, ("2026-12", "transport")).rows
        )

    def test_monthly_reports_are_numeric_resume_and_idempotent(self):
        folder = self.root / "reports"
        folder.mkdir()
        work.add_report(self.store, self.p, "Transport", "transport", folder, TODAY)
        files = work.generate_reports(self.store, self.p, TODAY)
        self.assertEqual(len(files), 1)
        book = load_workbook(files[0], read_only=True)
        self.assertEqual(book.sheetnames, ["Faktury", "Do sprawdzenia"])
        self.assertEqual(book["Faktury"]["B5"].value, 1230.50)
        book.close()
        self.assertFalse(work.generate_reports(self.store, self.p, TODAY))
        self.assertEqual(
            len(work.generate_reports(self.store, self.p, date(2027, 2, 2))), 2
        )

    def test_backup_restore_leaves_existing_profile_and_erases_credentials(self):
        s = self.store
        catalog.subscribe(
            s.db, self.p, "gmail", "test@example.test", b"fake-test-token"
        )
        dest = self.root / "copy.wallbackup"
        backup.create(s, dest)
        restored = backup.restore(s.home, dest)
        self.assertEqual(backup.active_home(s.home), restored)
        with ZipFile(dest) as z:
            self.assertNotIn(b"fake-test-token", z.read("workspace.sqlite"))
        other = Workspace(restored)
        try:
            self.assertEqual(len(other.sources(self.p)), 4)
            self.assertEqual(
                tuple(
                    other.db.execute(
                        "SELECT secret,paused FROM office_inputs"
                    ).fetchone()
                ),
                (None, 1),
            )
            self.assertEqual(cases.details(other, self.p, self.c)["missing"], ["WZ"])
        finally:
            other.db.close()
        corrupt = self.root / "corrupt.zip"
        with ZipFile(dest) as a, ZipFile(corrupt, "w") as b:
            for n in a.namelist():
                b.writestr(n, b"x" if n.startswith("sources/") else a.read(n))
        with self.assertRaises(ValueError):
            backup.restore(s.home, corrupt)
        self.assertEqual(backup.active_home(s.home), restored)

    def test_selective_handoff_between_two_profiles(self):
        folder = self.root / "team"
        folder.mkdir()
        s = self.store
        team.configure(s, folder)
        fact = cases.details(s, self.p, self.c)["fields"]["Termin dostawy"][0]
        key = team.publish(
            s, self.p, self.c, "Anna", [(fact["sid"], fact["idx"], fact["quote"], True)]
        )
        other = Workspace(self.root / "anna")
        try:
            team.configure(other, folder)
            board = team.board(other)
            d = team.read(board, key)
            self.assertEqual(len(d["material"]), 1)
            self.assertTrue(team.material_path(board, key, d["material"][0]).exists())
            self.assertNotIn("ola@example.test", json.dumps(d))
            team.change(board, key, d["version"], "Anna", "Zakończona")
            self.assertEqual(team.read(team.board(s), key)["status"], "Zakończona")
            with self.assertRaises(ValueError):
                team.change(board, key, 1, "Anna", "W toku")
        finally:
            other.db.close()

    def test_gmail_initial_incremental_wait_and_arrival(self):
        s, p = self.store, self.p
        addr = "test@example.test"
        i = catalog.subscribe(s.db, p, "google", addr)
        src = s.db.execute("SELECT * FROM office_inputs WHERE id=?", (i,)).fetchone()
        history = []
        wire = {}
        from email.message import EmailMessage

        def add(mid, body, day, sent):
            m = EmailMessage()
            m["From"] = addr if sent else "ola@example.test"
            m["To"] = "odbiorca@example.test"
            m["Subject"] = "Zamówienie LT-4" if sent else "Potwierdzenie"
            m["Date"] = f"{day} Dec 2026 10:00:00 +0100"
            m.set_content(body)
            wire[mid] = (base64.urlsafe_b64encode(m.as_bytes()).decode(), day, sent)

        add("ff", "Czy potwierdzisz dostawę zamówienia LT-4?", 1, True)

        def fetch(endpoint, **args):
            if endpoint == "profile":
                return {"historyId": "1", "emailAddress": addr}
            if endpoint == "messages":
                return {"messages": [{"id": "ff"}]}
            if endpoint == "history":
                return {"history": history, "historyId": "2"}
            raw, day, sent = wire[endpoint.split("/")[-1]]
            if args["format"] == "raw":
                return {"raw": raw}
            return {
                "threadId": "ABC",
                "internalDate": str(day * 10000),
                "labelIds": ["SENT"] if sent else ["INBOX"],
                "sizeEstimate": 500,
            }

        run = lambda: google_mail.synchronize(
            s, src, None, lambda: False, lambda msg: None, fetch=fetch
        )
        self.assertTrue(run())
        self.assertEqual(len(work.waiting(s, p, TODAY)), 1)
        add("aa", "Potwierdzam dostawę.", 8, False)
        history.append({"messagesAdded": [{"message": {"id": "aa"}}]})
        run()
        self.assertFalse(work.waiting(s, p, TODAY))
        self.assertIn(
            "Potwierdzenie.eml", [d["name"] for d in cases.timeline(s, p, self.c)]
        )

    def test_normal_ui_controls_show_sources_and_draft(self):
        app = QApplication.instance() or QApplication([])
        w = Window(self.store, dashboard=True, project=self.p)
        w.office.timer.stop()
        try:
            a = self.result("offers")
            d = ResultDialog(w.office, a)
            self.assertIn("110", d.proof.text.toPlainText())
            d.before.click()
            self.assertIn("140", d.proof.text.toPlainText())
            self.assertTrue(d.proof.text.extraSelections())
            d.after.click()
            self.assertIn("110", d.proof.text.toPlainText())
            cv = CaseView(w.office, self.c)
            cv.tabs.setCurrentIndex(1)
            self.assertIn("WZ", cv.summary.text())
            with patch("wallfice.ui.workflows.draft") as capture:
                next(
                    b
                    for b in cv.findChildren(QPushButton)
                    if "Przygotuj prośbę" in b.text()
                ).click()
                self.assertIn("WZ", capture.call_args.args[-1])
            cv.close()
            d.close()
        finally:
            w.close()
            app.processEvents()

    def test_oauth_callback_checks_state_and_pkce(self):
        import hashlib
        from concurrent.futures import ThreadPoolExecutor
        from urllib.parse import parse_qs, urlsplit, urlencode
        from urllib.request import urlopen
        from urllib.error import HTTPError

        params = google_mail.client_params(
            {
                "installed": {
                    "client_id": "test.apps.googleusercontent.com",
                    "client_secret": "example",
                }
            }
        )
        observed = {}

        def fake_token(url, params=None, bearer=None):
            if url == google_mail.TOKEN:
                self.assertEqual(params["code"], "sample")
                self.assertEqual(
                    google_mail.b64(
                        hashlib.sha256(params["code_verifier"].encode()).digest()
                    ),
                    observed["challenge"],
                )
                return {
                    "access_token": "sample-access",
                    "refresh_token": "sample-refresh",
                }
            self.assertEqual(bearer, "sample-access")
            return {"emailAddress": "sample@example.test"}

        def simulate(redirect, state):
            with self.assertRaises(HTTPError) as err:
                urlopen(redirect + "?code=invalid&state=incorrect", timeout=8)
            self.assertEqual(err.exception.code, 400)
            with urlopen(
                redirect + "?" + urlencode({"state": state, "code": "sample"}),
                timeout=8,
            ) as response:
                self.assertEqual(response.status, 200)

        with ThreadPoolExecutor(max_workers=1) as pool:

            def open_browser(url):
                parts = urlsplit(url)
                self.assertEqual(parts.hostname, "accounts.google.com")
                args = parse_qs(parts.query)
                self.assertEqual(args["scope"], [google_mail.SCOPE])
                self.assertEqual(args["code_challenge_method"], ["S256"])
                observed["challenge"] = args["code_challenge"][0]
                observed["future"] = pool.submit(
                    simulate, args["redirect_uri"][0], args["state"][0]
                )
                return True

            with patch.object(google_mail, "request", side_effect=fake_token):
                addr, token = google_mail.authorize(
                    params, lambda: False, lambda msg: None, open_browser
                )
            observed["future"].result()
            self.assertEqual((addr, token), ("sample@example.test", "sample-refresh"))

    def test_unreliable_number_has_specific_source_line(self):
        doc = read_bytes(
            "skan.txt", "Faktura nr FV/77\nDo zapłaty: 125,50 PLN".encode()
        )
        doc["parts"][0].update(ocr="ok", confidence=85, uncertain_numbers=["125,50"])
        signals = catalog.records(doc)
        row = next(v for v in signals if v["kind"] == "check")
        self.assertIn("125,50", row["why"])
        self.assertIn("Do zapłaty", row["quote"])
