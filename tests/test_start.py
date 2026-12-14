"""Sprawdza środowisko i materiały szkoleniowe. Testy korzystają z lokalnych plików."""

import sqlite3
import unittest
from email import policy
from email.parser import BytesParser
from io import BytesIO
from pathlib import Path

from docx import Document
from pypdf import PdfReader

SAMPLES = Path(__file__).resolve().parents[1] / "examples" / "offers"


class StartTests(unittest.TestCase):
    def test_pdf_pages(self):
        pdf = PdfReader(SAMPLES / "Oferta_B.pdf")
        self.assertEqual(len(pdf.pages), 2)
        self.assertIn("110,00 zł netto miesięcznie", pdf.pages[1].extract_text())

    def test_polish_mail(self):
        msg = BytesParser(policy=policy.default).parsebytes(
            (SAMPLES / "Korekta_A.eml").read_bytes()
        )
        self.assertIn("1 080,00 zł netto", msg.get_body().get_content())

    def test_editable_word_table(self):
        doc = Document(SAMPLES / "Wymagania.docx")
        self.assertEqual(doc.tables[0].cell(0, 1).text, "3")
        doc.tables[0].cell(0, 1).text = "4"
        stream = BytesIO()
        doc.save(stream)
        stream.seek(0)
        self.assertEqual(Document(stream).tables[0].cell(0, 1).text, "4")

    def test_sqlite_search(self):
        conn = sqlite3.connect(":memory:")
        try:
            conn.execute("CREATE VIRTUAL TABLE sources USING fts5(title)")
            conn.execute("INSERT INTO sources VALUES (?)", ("Oferta edytora",))
            rows = conn.execute(
                "SELECT title FROM sources WHERE sources MATCH ?", ("edytora",)
            ).fetchall()
            self.assertEqual(rows, [("Oferta edytora",)])
        finally:
            conn.close()
