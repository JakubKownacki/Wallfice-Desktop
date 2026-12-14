import os
import tempfile
from wallfice.readers.ocr import source_label
from pathlib import Path

from docx import Document
from docx.shared import Pt, Cm

from wallfice.domain.offers import FIELDS, LABELS, display


def export_word(path, title, rows, sources, unit=False, columns=None):
    doc = Document()
    doc.add_heading(title, 0)
    from wallfice.ai.analysis import NAMES
    from wallfice.domain.offers import ranking
    from .comparison import evidence

    doc.add_paragraph(
        ranking(rows) if columns else "Zestawienie ofert · wartości netto w PLN"
    )
    if columns and len(columns) > 5:
        from docx.enum.section import WD_ORIENT

        section = doc.sections[0]
        section.orientation = WD_ORIENT.LANDSCAPE
        section.page_width, section.page_height = (
            section.page_height,
            section.page_width,
        )
        if len(columns) > 8:
            section.page_width, section.page_height = Cm(42), Cm(29.7)
        section.left_margin = section.right_margin = Cm(1.4)
    fields = FIELDS if unit else FIELDS[:-1]
    headers = [*LABELS[: len(fields)], "Źródło ceny"]
    if columns:
        fields = columns
        headers = [NAMES[k] for k in fields]
    table = doc.add_table(rows=1, cols=len(headers))
    table.style = "Light Shading Accent 1"
    if columns:
        sec = doc.sections[0]
        width = sec.page_width - sec.left_margin - sec.right_margin
        weights = [
            {
                "cancel": 3.8,
                "supplier": 1.8,
                "key": 1.4,
                "annual": 1.5,
                "unit": 1.7,
            }.get(f, 1.15)
            for f in fields
        ]
        table.autofit = False
        for col, weight in zip(table.columns, weights):
            col.width = int(width * weight / sum(weights))
            col.cells[0].width = col.width
    for cell, name in zip(table.rows[0].cells, headers):
        cell.text = name
    for row in rows:
        src = sources[row["sid"]]
        label = source_label(src["parts"][row["idx"]])
        origin = (
            "Korekta ręczna"
            if "price" in row["locked"]
            else src["name"] + " · " + label
        )
        cells = table.add_row().cells
        for cell, txt in zip(cells, [*(display(row, f) for f in fields), origin]):
            cell.text = txt
    if columns:
        doc.add_heading("Źródła ustaleń", 1)
        for key, field, val, name, part, quote in evidence(rows, sources):
            p = doc.add_paragraph()
            p.add_run(f"{key} · {field} · {name} {part}").bold = True
            if quote:
                p.add_run("\n" + quote)
    doc.styles["Normal"].font.size = Pt(10)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        dir=path.parent, suffix=".docx", delete=False
    ) as t:
        tmp = t.name
    try:
        doc.save(tmp)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
