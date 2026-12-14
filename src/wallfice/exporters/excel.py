"""Editable XLSX exports. Imported content is always literal text or typed data."""

import os
import re
from wallfice.readers.ocr import source_label
from contextlib import contextmanager
from datetime import date
from decimal import Decimal
from pathlib import Path
from tempfile import NamedTemporaryFile

from wallfice.domain.offers import annual
from wallfice.domain.pdf_analysis import CASH_RE, DATE_RE, NUMBER, number, parse_day


@contextmanager
def workbook(path, *, in_memory=False):
    import xlsxwriter

    path = Path(path)
    with NamedTemporaryFile(dir=path.parent, suffix=".xlsx", delete=False) as tmp:
        name = tmp.name
    try:
        with xlsxwriter.Workbook(
            name, {"in_memory": in_memory, "strings_to_formulas": False, "strings_to_urls": False}
        ) as book:
            book.set_properties({"title": path.stem, "author": "Wallfice"})
            yield book
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)


def formats(book):
    return {
        k: book.add_format(v)
        for k, v in {
            "title": {"bold": True, "font_size": 15, "font_color": "#193952"},
            "note": {"font_color": "#566B76", "font_size": 10},
            "date": {"num_format": "dd.mm.yyyy"},
            **{
                unit: {"num_format": f'#,##0.00 "{unit}"'}
                for unit in ("PLN", "EUR", "USD")
            },
        }.items()
    }


HEADER = 3
FIRST = HEADER + 1


def sheet(book, fmts, name, title, subtitle, headers, widths, count):
    if count + FIRST > 1048576 or len(headers) > 16384:
        raise ValueError("Dane przekraczają rozmiar pojedynczego arkusza Excel.")
    ws = book.add_worksheet(name)
    ws.hide_gridlines(2)
    ws.write_string(0, 0, title, fmts["title"])
    ws.write_string(1, 0, subtitle, fmts["note"])
    ws.set_row(0, 23)
    for i, w in enumerate(widths):
        ws.set_column(i, i, w)
    if count:
        ws.add_table(
            HEADER,
            0,
            HEADER + count,
            len(headers) - 1,
            {
                "columns": [{"header": h} for h in headers],
                "style": "Table Style Medium 2",
            },
        )
    else:
        ws.write_row(HEADER, 0, headers)
    ws.freeze_panes(FIRST, 0)
    return ws


def export_project(path, name, rows, sources, per_person, reminders, columns=None):
    with workbook(path) as book:
        fmts = formats(book)
        if columns:
            from .comparison import comparison_sheet

            comparison_sheet(book, fmts, name, rows, sources, columns)
        else:
            headers = [
                "Nr oferty",
                "Dostawca",
                "Cena netto",
                "Okres",
                "Stanowiska",
                "Koszt roczny",
            ]
            widths = [17, 27, 18, 16, 15, 20]
            if per_person:
                headers.append("Rocznie na osobę")
                widths.append(21)
            headers += ["Źródło ceny", "Fragment"]
            widths += [32, 29]
            ws = sheet(
                book,
                fmts,
                "Oferty",
                "Porównanie ofert",
                name + " · wartości netto w PLN",
                headers,
                widths,
                len(rows),
            )
            for i, row in enumerate(rows, FIRST):
                ws.write_row(i, 0, [row["key"], row["supplier"]])
                if row["price"] is not None:
                    ws.write_number(i, 2, float(row["price"]), fmts["PLN"])
                ws.write(i, 3, row["period"])
                ws.write(i, 4, row["seats"])
                n = i + 1
                total = annual(row)
                form = f'=IF(ISNUMBER(C{n}),IF(D{n}="rok",C{n},IF(D{n}="miesiąc",C{n}*12,"")),"")'
                ws.write_formula(
                    i, 5, form, fmts["PLN"], float(total) if total is not None else ""
                )
                if per_person:
                    per = (
                        total / row["seats"]
                        if total is not None and row["seats"]
                        else None
                    )
                    ws.write_formula(
                        i,
                        6,
                        f'=IF(AND(ISNUMBER(F{n}),ISNUMBER(E{n}),E{n}>0),F{n}/E{n},"")',
                        fmts["PLN"],
                        float(per) if per is not None else "",
                    )
                src = sources[row["sid"]]
                origin = "Wpis ręczny" if "price" in row["locked"] else src["name"]
                part = (
                    ""
                    if "price" in row["locked"]
                    else source_label(src["parts"][row["idx"]])
                )
                ws.write_row(i, len(headers) - 2, [origin, part])
        if reminders:
            cal = sheet(
                book,
                fmts,
                "Terminy",
                "Kalendarz projektu",
                name,
                ["Data", "Sprawa", "Fragment źródła"],
                [19, 62, 75],
                len(reminders),
            )
            for i, r in enumerate(reminders, FIRST):
                cal.write_datetime(i, 0, date.fromisoformat(r["day"]), fmts["date"])
                cal.write_row(i, 1, [r["title"], r["quote"] or "Wpis ręczny"])


def write_pdf_cell(ws, i, j, text, fmts):
    value = text.strip()
    if DATE_RE.fullmatch(value):
        d = parse_day(value)
        if d and d.year >= 1900:
            ws.write_datetime(i, j, d, fmts["date"])
            return
    money = CASH_RE.fullmatch(value)
    if money and len(money["number"]) < 17:
        unit = {"ZŁ": "PLN", "€": "EUR"}.get(
            money["unit"].upper(), money["unit"].upper()
        )
        ws.write_number(i, j, float(number(money["number"])), fmts[unit])
        return
    if (
        re.fullmatch(NUMBER, value)
        and not re.match(r"[+−-]?0\d", value)
        and len(re.sub(r"\D", "", value)) <= 15
    ):
        ws.write_number(i, j, float(number(value)))
        return
    ws.write_string(i, j, text)


def table_layout(rows):
    width = max(map(len, rows))
    raw = rows[0]
    # Only promote an unambiguous text header; otherwise preserve the complete first row.
    promote = (
        len(raw) == width
        and len({c.casefold() for c in raw}) == width
        and all(
            c
            and len(c) <= 200
            and re.search(r"[^\W\d_]", c)
            and not CASH_RE.fullmatch(c)
            and c[0] not in "=+-@"
            for c in raw
        )
    )
    return (
        (raw, rows[1:])
        if promote
        else ([f"Kolumna {n + 1}" for n in range(width)], rows)
    )


def export_pdf(path, src, found, tables, errors):
    with workbook(path) as book:
        fmts = formats(book)
        ws = sheet(
            book,
            fmts,
            "Odczyt",
            "Kwoty i daty",
            src["name"],
            ["Strona", "Rodzaj", "Wartość", "Waluta", "Tekst źródłowy"],
            [12, 17, 23, 12, 95],
            len(found),
        )
        for i, f in enumerate(found, FIRST):
            ws.write_row(i, 0, [f.page, f.kind])
            if isinstance(f.value, Decimal):
                ws.write_number(i, 2, float(f.value), fmts[f.unit])
            elif f.value.year >= 1900:
                ws.write_datetime(i, 2, f.value, fmts["date"])
            else:
                ws.write_string(i, 2, f.literal)
            ws.write_row(i, 3, [f.unit, f.quote])
        pages = sheet(
            book,
            fmts,
            "Strony",
            "Indeks stron",
            src["name"],
            ["Strona", "Znaki tekstu", "Tabele", "Odczyt"],
            [12, 20, 12, 59],
            len(src["parts"]),
        )
        from collections import Counter

        counts = Counter(t.page for t in tables)
        for i, part in enumerate(src["parts"], 1):
            note = (
                "Tabela wymaga sprawdzenia"
                if i in errors
                else "Tekst"
                if part["text"]
                else "Brak tekstu do analizy"
            )
            if part.get("ocr"):
                note = source_label(part) + (" · " + note if i in errors else "")
            pages.write_row(i + HEADER, 0, [i, len(part["text"]), counts[i], note])
        for table in tables:
            name = f"S{table.page} T{table.ordinal}"
            headers, body = table_layout(table.rows)
            widths = [
                max(
                    16,
                    min(
                        54,
                        4
                        + max(
                            (len(row[j]) for row in table.rows if j < len(row)),
                            default=0,
                        ),
                    ),
                )
                for j in range(len(headers))
            ]
            tab = sheet(
                book,
                fmts,
                name,
                f"Tabela {table.ordinal} · strona {table.page}",
                src["name"],
                headers,
                widths,
                len(body),
            )
            for i, row in enumerate(body, FIRST):
                for j, cell in enumerate(row):
                    write_pdf_cell(tab, i, j, cell, fmts)
