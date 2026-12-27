"""Regression cases for learning from local materials. No network or AI download."""

from datetime import date, timedelta
from io import BytesIO
import random
import sqlite3
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from PySide6.QtWidgets import QApplication, QPushButton, QLineEdit, QComboBox, QWidget
from PySide6.QtTest import QTest
from docx import Document

from wallfice.office import education as ed, personal
from wallfice.office.edu_store import Deck, Library
from wallfice.ui.edu import Edu


class Material(unittest.TestCase):
    def test_science_and_history(self):
        cards = ed.make_cards(ed.DEMO + "\nBitwa pod Grunwaldem odbyła się w 1410 roku.")
        self.assertEqual(len(cards), 9)
        for card, value in zip((cards[0], cards[1], cards[-1]), ("100°C", "0°C", "1410")):
            self.assertEqual(card.main, value)
            self.assertNotIn(value, card.q)
            self.assertIn(value, card.source)
            choices = ed.options(card, cards, random.Random(1))
            self.assertIn(value, choices)
            self.assertEqual(len(set(choices)), 4)
        self.assertEqual(ed.make_cards("Gęstość wynosi 1000 kg/m³.")[0].a, "1000 kg/m³")

    def test_meanings_and_repeated_sentences(self):
        cards = ed.make_cards("zamek: budowla\nzamek: zapięcie\nzamek: zapięcie\npojazd: rower")
        self.assertEqual(len(cards), 3)
        self.assertNotIn("zapięcie", ed.options(cards[0], cards))

    def test_timeline_and_quantities(self):
        for raw in ("1410 – Grunwald\n966 – Chrzest Polski", "Grunwald: 1410\nChrzest Polski: 966"):
            self.assertEqual(ed.sequence(ed.make_cards(raw))[0], ["Chrzest Polski", "Grunwald"])
        self.assertEqual(ed.sequence(ed.make_cards("A: 120°C\nB: 20°C"))[0], ["20°C", "120°C"])
        self.assertTrue(ed.grade("100 stopni Celsjusza", "100°C")[0])

    def test_assessment(self):
        for prompt, expected in [
            ("WARSZAWA.", "Warszawa"),
            ("Warszwa", "Warszawa"),
            ("H₂O", "H₂O"),
            ("auto", "samochód"),
            ("100 °C", "100°C"),
            ("Lodz", "Łódź"),
            ("1/2", "0,5"),
            ("cześć", "hej | cześć"),
        ]:
            self.assertTrue(ed.grade(prompt, expected)[0], prompt)
        for prompt, expected in [
            ("", ""),
            ("90°C", "100°C"),
            ("-4", "4"),
            ("nie jest", "jest"),
            ("CO", "CO2"),
            ("rower", "rowek"),
            ("1/0", "0"),
        ]:
            self.assertFalse(ed.grade(prompt, expected)[0], prompt)

    def test_solution_and_sort(self):
        self.assertEqual(ed.math_steps("2x + 3 = 11")[1], "4")
        self.assertIn("Sprawdź", ed.math_steps("-2x - 3 = 11")[2])
        self.assertEqual(ed.math_steps("1,2 × 3")[1], "18 / 5")
        self.assertEqual(ed.math_steps("5 : 0")[1], "nieokreślone")
        self.assertIsNone(ed.math_steps("3 + 4 + abc"))
        self.assertEqual(ed.ordered(ed.make_cards("a: 12\nb: 2\nc: -4")), (["-4", "2", "12"], True))

    def test_consistent_legacy_exports(self):
        raw = "\n".join(f"Pytanie {i}: definicja {i}" for i in range(1, 181))
        for kind in ("Fiszki", "Notatki", "Sprawdzian"):
            self.assertIn("definicja 180", personal.study(raw, kind))
        self.assertIn("180. Pytanie 180", personal.study(raw, "Sprawdzian"))
        with self.assertRaises(ValueError):
            ed.make_cards("a" * (ed.MAX_TEXT + 1))

    def test_model_grounding(self):
        def generate(answer, quote):
            fake = SimpleNamespace(
                ask=lambda *a: {
                    "cards": [
                        dict(question="Ile stopni?", answer=answer, quote=quote, why="Odpowiedź w źródle.")
                    ]
                }
            )
            return ed.generate(fake, ed.DEMO, 1)

        source = ed.DEMO.splitlines()[0]
        self.assertEqual(generate(source, source)[0].main, "100°C")
        with self.assertRaises(ValueError):
            generate("120°C", source)
        with self.assertRaises(ValueError):
            generate("120°C", "Temperatura wynosi 120°C")
        fake = SimpleNamespace(ask=lambda *a: dict(correct=True, steps="...", exercise=""))
        answer = ed.tutor(fake, ed.make_cards(ed.DEMO)[0], "100°C", "Jak?")
        self.assertIn("1.", answer["steps"])
        self.assertTrue(answer["exercise"])


class Progress(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.lib = Library(self.db, 1)
        self.day = date.today()
        self.deck = self.lib.save(
            Deck(
                0,
                "Nauka",
                "Przyroda",
                "Woda",
                ed.DEMO,
                ed.make_cards(ed.DEMO),
                self.day + timedelta(days=4),
                2,
                "",
            )
        )

    def test_scope_and_calendar(self):
        other = Library(self.db, 2)
        d = self.deck
        self.lib.draft({"title": "Szkic"})
        self.lib.save_session(d.uid, {"step": 3})
        self.assertEqual(other.list(), [])
        self.assertFalse(other.draft())
        self.assertIsNone(other.session(d.uid))
        with self.assertRaises(ValueError):
            other.load(d.uid)
        again = Library(self.db, 1)
        self.assertEqual(again.session(d.uid)["step"], 3)
        self.assertEqual(again.load(d.uid), d)
        item = again.schedule(d, self.day, 2)
        self.assertEqual(
            self.db.execute("SELECT deck FROM edu_links WHERE item=?", (item,)).fetchone()[0], d.uid
        )
        self.db.execute("DELETE FROM dom_items WHERE id=?", (item,))
        self.assertFalse(self.db.execute("SELECT * FROM edu_links").fetchall())

    def test_quota_and_retry(self):
        lib, d = self.lib, self.deck
        self.assertEqual(len(lib.queue(d, "Na dziś")), 2)
        for card in d.cards[:2]:
            lib.score(d.uid, card, True, "Wpisywanie")
        self.assertEqual(lib.queue(d, "Na dziś"), [])
        self.assertEqual(len(lib.queue(d, "Do powtórki")), 6)
        lib.score(d.uid, d.cards[3], False, "Fiszki")
        self.assertEqual(lib.queue(d, "Błędy"), [3])
        self.assertEqual(lib.queue(d, "Na dziś"), [3])
        lib.score(d.uid, d.cards[3], True, "Fiszki")
        self.assertFalse(lib.queue(d, "Błędy"))
        tomorrow = self.day + timedelta(days=1)
        lib.score(d.uid, d.cards[0], True, "Wpisywanie", tomorrow)
        self.assertEqual(lib.attempts(d.uid, tomorrow)[1], 2)
        lib.remove(d.uid)
        self.assertEqual(lib.attempts(), ({}, 0))


class StudyWindow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.host = QWidget()
        self.host.project = 5
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        self.edu = Edu(SimpleNamespace(h=SimpleNamespace(w=self.host, db=db), windows={}))
        self.addCleanup(self.edu.close)
        self.edu.show()
        self.edu.resize(680, 555)
        self.edu.demo()
        self.edu.build()
        QTest.qWait(20)

    def click(self, name):
        QTest.qWait(20)
        button = next(w for w in self.edu.findChildren(QPushButton) if w.isVisible() and w.text() == name)
        button.click()
        QTest.qWait(10)

    def test_modes_and_timed_exam(self):
        e = self.edu
        for mode in ed.MODES:
            e.lib.save_session(e.deck.uid, None)
            e.begin(mode, "Całość", minutes=10)
            QTest.qWait(15)
            self.assertEqual(e.state["mode"], mode)
            self.assertEqual(e.scroll.horizontalScrollBar().maximum(), 0)
            if mode == ed.MODES[0]:
                self.click("Pokaż odpowiedź")
                self.click("Umiem")
            elif mode in ed.MODES[4:6]:
                for b in e.wrap_buttons:
                    b.click()
                self.click("Cofnij wybór")
                next(b for b in e.wrap_buttons if b.isEnabled()).click()
                self.click("Sprawdź")
            elif mode == ed.MODES[3]:
                self.click("Prawda")
            elif e.wrap_buttons:
                e.wrap_buttons[0].click()
            else:
                self.click("Nie wiem")
            if mode in ed.MODES[8:]:
                self.assertEqual(e.state["step"], 1)
                e.state["end"] = 1
                e.tick_exam()
                self.assertIsNone(e.lib.session(e.deck.uid))
                self.assertFalse(e.timer.isActive())
                self.assertGreaterEqual(len(e.state["errors"]), 7)
            else:
                self.click("Dalej")
                self.assertEqual(e.lib.session(e.deck.uid)["step"], 1)

    def test_resume_retry_and_map(self):
        e = self.edu
        self.click("Notatki i mapa")
        e.canvas.findChild(QComboBox).setCurrentIndex(1)
        QTest.qWait(15)
        self.assertEqual(e.scroll.horizontalScrollBar().maximum(), 0)
        e.begin("Wpisywanie", "Na dziś")
        self.click("Nie wiem")
        self.click("Dalej")
        e.home()
        self.click("Kontynuuj")
        self.assertEqual(e.state["step"], 1)
        e.canvas.findChild(QLineEdit).setText(e.card.main + ".")
        self.click("Sprawdź")
        self.click("Dalej")
        self.click("Powtórz błędy")
        self.assertEqual(e.state["ids"], [0])

    def test_feedback_resume_and_weakness(self):
        e = self.edu
        e.begin("Wpisywanie", "Na dziś")
        self.click("Nie wiem")
        e.home()
        self.click("Kontynuuj")
        self.assertTrue(e.scored)
        self.click("Dalej")
        self.assertEqual(e.lib.difficult(e.deck), [(e.deck.cards[0].q, 1, 1)])
        self.assertFalse(e.lib.session(e.deck.uid).get("feedback"))
        e.stats()

    def test_import_markdown_and_save(self):
        from pathlib import Path
        from threading import Event
        from tempfile import TemporaryDirectory
        from PySide6.QtWidgets import QTableWidget

        e = self.edu

        def sync_job(title, job, done):
            done(job(Event(), lambda _: None))

        with TemporaryDirectory() as temp, patch.object(e, "job", sync_job):
            p = Path(temp) / "Stolice.md"
            p.write_text("Francja: Paryż\nPolska: Warszawa", encoding="utf-8")
            e.import_files([p])
            e.build()
            self.assertEqual([x.main for x in e.deck.cards], ["Paryż", "Warszawa"])
            e.edit_cards()
            e.canvas.findChild(QTableWidget).item(0, 1).setText("Paryż | Paris")
            e.save_shortcut()
            self.assertTrue(ed.grade("Paris", e.lib.load(e.deck.uid).cards[0].a)[0])

    def test_full_docx(self):
        e = self.edu
        e.new(
            "\n".join(f"Zadanie {i}: wynik {i}" for i in range(1, 181)),
            prompt="Za 3 dni mam sprawdzian z biologii",
        )
        e.build()
        self.assertEqual(e.deck.subject, "Biologia")
        self.assertEqual(e.deck.exam, date.today() + timedelta(days=3))
        with patch("wallfice.ui.edu.save") as save:
            e.export("Test")
            paragraphs = [p.text for p in Document(BytesIO(save.call_args.args[-1])).paragraphs]
            self.assertIn("180.   Zadanie 180", paragraphs)
            self.assertEqual(paragraphs[-1], "180. wynik 180")
