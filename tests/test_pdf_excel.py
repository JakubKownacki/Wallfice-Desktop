import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import unittest
from datetime import date
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from pypdf import PdfWriter
from PySide6.QtCore import QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from wallfice.__main__ import open_workspace
from wallfice.domain.pdf_analysis import findings
from wallfice.exporters.excel import export_pdf, export_project, table_layout
from wallfice.readers.files import read_file
from wallfice.readers.pdf_tables import read_tables
from wallfice.ui.pdf_reader import PdfReaderDialog
from wallfice.ui.window import Window

PDF = Path(__file__).resolve().parents[1] / "examples" / "Pakiety_biurowe.pdf"
NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


def content(file, entry):
    with ZipFile(file) as z:
        return ET.fromstring(z.read(entry))


def cell(tree, pos):
    return tree.find(f".//{NS}c[@r='{pos}']")


def money_data(parts):
    return [(f.page, f.value, f.unit) for f in findings(parts) if f.kind == "Kwota"]


class PdfExcelTests(unittest.TestCase):
    def test_extract_real_values_and_table(self):
        src = read_file(PDF)
        self.assertIn((2, Decimal("250"), "PLN"), money_data(src["parts"]))
        dates = [f.value for f in findings(src["parts"]) if f.kind == "Data"]
        self.assertEqual(dates, [date(2027, 3, 31), date(2027, 1, 15)])
        ts, errs = read_tables(PDF, {1, 2})
        self.assertFalse(errs)
        self.assertEqual(ts[0].rows[2], ["Biuro", "0017", "79,50 PLN", "8"])
        self.assertEqual(len(ts), 1)

    def test_invalid_date_and_negative_money(self):
        result = findings([{"text": "Zwrot -1 234,50 EUR, data 31.02.2027"}])
        self.assertEqual(
            [(r.value, r.unit) for r in result], [(Decimal("-1234.50"), "EUR")]
        )
        self.assertEqual(
            table_layout([["12", "13"], ["20", "21"]])[0], ["Kolumna 1", "Kolumna 2"]
        )

    def test_pdf_excel_cells_and_filters(self):
        with TemporaryDirectory() as folder:
            out = Path(folder) / "pdf.xlsx"
            src = read_file(PDF)
            tables, errs = read_tables(PDF, {1, 2})
            tables[0].rows[1][0] = "=1+1"
            export_pdf(out, src, findings(src["parts"]), tables, errs)
            root = content(out, "xl/worksheets/sheet3.xml")
            self.assertEqual(cell(root, "A5").get("t"), "s")
            self.assertEqual(cell(root, "B5").get("t"), "s")
            self.assertEqual(cell(root, "C6").findtext(NS + "v"), "79.5")
            self.assertEqual(
                content(out, "xl/tables/table3.xml").find(NS + "autoFilter").get("ref"),
                "A4:D7",
            )
            self.assertIsNotNone(root.find(".//" + NS + "pane"))

    def test_project_excel_cached_formula_and_manual_edits(self):
        with TemporaryDirectory() as folder:
            store = open_workspace(Path(folder) / "data", include_examples=True)
            try:
                pid = store.projects()[0]["id"]
                store.edit(pid, store.rows(pid)[1]["key"], "price", "175")
                store.remind(pid, "Odnowienie", "2027-03-31")
                rows = store.rows(pid)
                out = Path(folder) / "projekt.xlsx"
                export_project(
                    out,
                    "Projekt",
                    rows,
                    {r["sid"]: store.source(r["sid"]) for r in rows},
                    True,
                    store.reminders(pid),
                )
                xml = content(out, "xl/worksheets/sheet1.xml")
                self.assertIn("C6*12", cell(xml, "F6").findtext(NS + "f"))
                self.assertEqual(float(cell(xml, "F6").findtext(NS + "v")), 2100)
                self.assertEqual(float(cell(xml, "G6").findtext(NS + "v")), 700)
                self.assertFalse(cell(xml, "F7").findtext(NS + "v"))
                self.assertEqual(
                    len(content(out, "xl/workbook.xml").find(NS + "sheets")), 2
                )
            finally:
                store.db.close()


class PdfDesktopTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_read_search_table_export(self):
        src = read_file(PDF)
        dlg = PdfReaderDialog(PDF, src)
        dlg.show()
        QTest.qWait(120)
        try:
            self.assertFalse(dlg.picture.pixmap().isNull())
            dlg.search.setText("wdrożenie")
            self.assertEqual(dlg.page, 2)
            self.assertTrue(dlg.text_view.textCursor().hasSelection())
            dlg.search.clear()
            dlg.page_box.setValue(1)
            dlg.tabs.setCurrentIndex(2)
            for _ in range(500):
                if dlg.tables is not None:
                    break
                QTest.qWait(10)
            self.assertEqual(dlg.table_grid.rowCount(), 3)
            with TemporaryDirectory() as folder:
                out = Path(folder) / "test.xlsx"
                with patch(
                    "wallfice.ui.pdf_reader.QFileDialog.getSaveFileName",
                    return_value=(str(out), ""),
                ):
                    dlg.export_button.click()
                self.assertTrue(out.exists())
        finally:
            dlg.reject()

    def test_scan_view_and_no_text(self):
        with TemporaryDirectory() as folder:
            p = Path(folder) / "scan.pdf"
            writer = PdfWriter()
            writer.add_blank_page(80, 100)
            writer.write(p)
            src = read_file(p)
            dlg = PdfReaderDialog(p, src)
            dlg.show()
            for _ in range(100):
                QTest.qWait(10)
                if not dlg.picture.pixmap().isNull():
                    break
            try:
                self.assertIn("Brak tekstu", dlg.text_view.toPlainText())
                self.assertFalse(dlg.picture.pixmap().isNull())
                self.assertEqual(dlg.facts, [])
            finally:
                dlg.reject()

    def test_export_from_unscanned_pdf_and_close_during_scan(self):
        src = read_file(PDF)
        with TemporaryDirectory() as folder:
            out = Path(folder) / "direct.xlsx"
            dlg = PdfReaderDialog(PDF, src)
            dlg.show()
            with patch(
                "wallfice.ui.pdf_reader.QFileDialog.getSaveFileName",
                return_value=(str(out), ""),
            ):
                dlg.export_button.click()
            for _ in range(400):
                if out.exists():
                    break
                QTest.qWait(15)
            self.assertTrue(out.exists())
            self.assertEqual(
                len(content(out, "xl/workbook.xml").find(NS + "sheets")), 3
            )
            dlg.reject()
        other = PdfReaderDialog(PDF, src)
        other.show()
        other.tabs.setCurrentIndex(2)
        other.reject()
        for _ in range(400):
            if not other.isVisible():
                break
            QTest.qWait(15)
        self.assertIsNone(other.worker)
        self.assertIsNone(other.doc)

    def test_main_window_entry_and_export(self):
        with TemporaryDirectory() as folder:
            store = open_workspace(Path(folder) / "data", include_examples=True)
            main = Window(store)
            main.show()
            try:
                main.grid.setCurrentIndex(main.grid_model.index(2, 1))
                state = {}

                def close():
                    dlg = self.app.activeModalWidget()
                    if isinstance(dlg, PdfReaderDialog):
                        state["page"] = dlg.page
                    if dlg:
                        dlg.reject()

                QTimer.singleShot(100, close)
                main.open_file.click()
                self.assertEqual(state.get("page"), 2)
                out = Path(folder) / "oferty.xlsx"
                with patch(
                    "wallfice.ui.window.QFileDialog.getSaveFileName",
                    return_value=(str(out), ""),
                ):
                    main.excel.click()
                self.assertTrue(out.exists())
            finally:
                main.close()
                store.db.close()
