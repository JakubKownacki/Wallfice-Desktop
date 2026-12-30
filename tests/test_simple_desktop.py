"""Small public workflows with a disposable profile and synthetic documents."""
from io import BytesIO
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch
from zipfile import ZipFile
from lxml import etree
from openpyxl import Workbook, load_workbook
from openpyxl.worksheet.datavalidation import DataValidation


class SimpleDesktop(unittest.TestCase):
    def test_find_beyond_shortlist(self):
        from PySide6.QtWidgets import QApplication, QWidget
        from wallfice.ui.tool_catalog import Catalog, ESSENTIALS
        app = QApplication.instance() or QApplication([])
        parent = QWidget()
        parent.run = Mock()
        catalog = Catalog(parent)
        catalog.category.setCurrentIndex(catalog.simple_index)
        self.assertEqual(set(catalog.visible_keys), ESSENTIALS)
        catalog.search.setText("czekam na odpowiedz")
        self.assertEqual(catalog.visible_keys, ["project_waiting"])
        catalog.search.clear()
        catalog.switch.click()
        self.assertEqual(len(catalog.visible_keys), 119)
        catalog.switch.click()
        catalog.buttons["cv"].click()
        parent.run.assert_called_once_with("cv")
        parent.close()

    def test_stale_module(self):
        from wallfice.__main__ import unexpected_image_math
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            runtime = root / "runtime"
            pil = runtime / "Lib/site-packages/PIL/__pycache__"
            pil.mkdir(parents=True)
            (pil / "_imagingmath.cp313-win_amd64.pyd").touch()
            self.assertFalse(unexpected_image_math(runtime))
            (root / "components.json").write_text("{}")
            self.assertTrue(unexpected_image_math(runtime))

    def test_modified_font_does_not_reach_qt(self):
        from wallfice.ui.design import icons
        with tempfile.TemporaryDirectory() as d, patch.object(icons, "RESOURCES", Path(d)), \
                patch.object(icons, "QFontDatabase") as database:
            (Path(d) / "DMSans_400Regular.ttf").write_bytes(b"synthetic")
            self.assertEqual(icons.family.__wrapped__(), "Segoe UI")
            database.addApplicationFontFromData.assert_not_called()

    def test_excel_edit_preserves_validation_and_calculation_order(self):
        from wallfice.sheets.book import Book, tag
        from wallfice.office.preservation import protect, validate
        wb = Workbook()
        wb.active["A1"] = "Przed"
        dv = DataValidation(type="whole", operator="greaterThan", formula1="0")
        wb.active.add_data_validation(dv)
        dv.add("B2")
        stream = BytesIO()
        wb.save(stream)
        data = BytesIO()
        with ZipFile(stream) as src, ZipFile(data, "w") as out:
            for name in src.namelist():
                raw = src.read(name)
                if name == "xl/workbook.xml":
                    doc = etree.fromstring(raw)
                    doc.remove(doc.find(tag("calcPr")))
                    etree.SubElement(doc, tag("extLst"))
                    raw = etree.tostring(doc)
                if name == "xl/worksheets/sheet1.xml":
                    raw = raw.replace(b'ref="A1:A1"', b'ref="A1:H12"')
                out.writestr(name, raw)
        with tempfile.TemporaryDirectory() as d:
            old, new = (Path(d)/n for n in ("old.xlsx", "new.xlsx"))
            old.write_bytes(data.getvalue())
            book = Book(old.read_bytes())
            book.set_cells({("Sheet", "A1"): ("text", "Po")})
            book.export(new)
            validate(new.read_bytes(), ".xlsx")
            protect(old, new.read_bytes())
            with ZipFile(new) as z:
                xml = etree.fromstring(z.read("xl/workbook.xml"))
                self.assertLess(xml.index(xml.find(tag("calcPr"))), xml.index(xml.find(tag("extLst"))))
                self.assertIn(b'A1:H12', z.read("xl/worksheets/sheet1.xml"))
            reopened = load_workbook(new)
            self.assertEqual(reopened.active["A1"].value, "Po")
            self.assertEqual(len(reopened.active.data_validations.dataValidation), 1)
            reopened.close()
            plain = BytesIO()
            Workbook().save(plain)
            from wallfice.office.preservation import losses
            self.assertIn("dataValidation", losses(old.read_bytes(), plain.getvalue()))
            with self.assertRaisesRegex(ValueError, "reguła wpisywania danych"):
                protect(old, plain.getvalue())
            self.assertEqual(old.read_bytes(), data.getvalue())
