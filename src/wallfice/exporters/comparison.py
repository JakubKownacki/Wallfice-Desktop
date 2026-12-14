"""Exports use the chosen columns, while hidden Excel inputs keep formulas editable."""

from wallfice.readers.ocr import source_label
from xlsxwriter.utility import xl_col_to_name
from wallfice.ai.analysis import NAMES
from wallfice.domain.offers import annual, per_seat, value_of, ranking

INPUTS = ("price", "period", "scope", "seats", "currency", "tax")


def evidence(rows, sources):
    for r in rows:
        for field, p in r.get("proofs", {}).items():
            src = sources.get(p["sid"])
            if src:
                yield [
                    r["key"],
                    NAMES[field],
                    str(p["value"]),
                    src["name"],
                    source_label(src["parts"][p["idx"]]),
                    p["quote"],
                ]
        for field in r["locked"]:
            yield [
                r["key"],
                NAMES.get(field, field),
                str(r.get(field, "")),
                "Wpis ręczny",
                "",
                "",
            ]


def comparison_sheet(book, fmts, name, rows, sources, columns):
    from .excel import sheet, FIRST

    keys = list(dict.fromkeys([*columns, *INPUTS]))
    has_scenario = any(r.get("scenario_seats") for r in rows)
    if has_scenario:
        keys.append("scenario_seats")
    titles = dict(NAMES, scenario_seats="Stanowiska w porównaniu")
    ws = sheet(
        book,
        fmts,
        "Oferty",
        "Porównanie ofert",
        name,
        [titles[k] for k in keys],
        [54 if k == "cancel" else 23 for k in keys],
        len(rows),
    )
    if len(keys) > len(columns):
        ws.set_column(len(columns), len(keys) - 1, 18, None, {"hidden": True})
    for i, r in enumerate(rows, FIRST):
        ref = {k: f"{xl_col_to_name(j)}{i + 1}" for j, k in enumerate(keys)}
        price, period, scope, seats = (ref[k] for k in INPUTS[:4])
        n = ref.get("scenario_seats", seats) if r.get("scenario_seats") else seats
        base = f'IF(ISNUMBER({price}),IF({period}="rok",{price},IF({period}="miesiąc",{price}*12,"")),"")'
        total = f'IF(ISNUMBER({base}),IF({scope}="pakiet",{base},IF(AND({scope}="stanowisko",ISNUMBER({n}),{n}>0),{base}*{n},"")),"")'
        ftotal = ref.get("annual", total)
        one = f'IF({scope}="stanowisko",{base},IF(AND(ISNUMBER({ftotal}),ISNUMBER({seats}),{seats}>0),{ftotal}/{seats},""))'
        fmt = fmts.get(value_of(r, "currency"))
        for j, k in enumerate(keys):
            if k in ("annual", "unit"):
                val = annual(r) if k == "annual" else per_seat(r)
                ws.write_formula(
                    i,
                    j,
                    "=" + (total if k == "annual" else one),
                    fmt,
                    float(val) if val is not None else "",
                )
            elif k == "price" and r["price"] is not None:
                ws.write_number(i, j, float(r["price"]), fmt)
            else:
                ws.write(i, j, value_of(r, k))
    lines = list(evidence(rows, sources))
    proofs = sheet(
        book,
        fmts,
        "Dowody",
        "Źródła ustaleń",
        ranking(rows),
        ["Oferta", "Pole", "Wartość", "Plik", "Fragment", "Cytat"],
        [18, 24, 32, 32, 25, 90],
        len(lines),
    )
    for i, line in enumerate(lines, FIRST):
        proofs.write_row(i, 0, line)
