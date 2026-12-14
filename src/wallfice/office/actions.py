"""Build actionable, source-linked results from the project's active inputs."""

from decimal import Decimal
import hashlib
import json
import re
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from wallfice.office.catalog import ACTIVE, fold
from wallfice.domain.offers import annual
from wallfice.readers.ocr import source_label
from wallfice.exporters.excel import workbook, formats, sheet, FIRST


@dataclass
class Entry:
    sid: int
    idx: int
    name: str
    label: str
    quote: str
    values: list
    original: "Entry | None" = None


@dataclass
class Result:
    kind: str
    title: str
    reason: str
    columns: list
    rows: list
    draft: str = ""
    filters: tuple | None = None

    @property
    def fingerprint(self):
        data = [
            self.kind,
            self.title,
            [(e.sid, e.idx, e.quote, e.values) for e in self.rows],
        ]
        return hashlib.sha256(
            json.dumps(data, ensure_ascii=False, default=str).encode()
        ).hexdigest()


def active_signals(store, p):
    return store.db.execute(
        f"""SELECT d.sid,s.name,d.signals FROM office_docs d JOIN sources s ON s.id=d.sid
        WHERE d.project=? AND {ACTIVE} AND d.signals<>'[]' ORDER BY d.sid DESC""",
        (p,),
    )


def actions(store, p, today=None):
    today = today or date.today()
    buckets = {k: [] for k in ("invoice", "renew", "reply", "offer", "check")}
    latest = {}
    for r in store.db.execute(
        """SELECT o.sid,o.input,o.thread,o.sent FROM office_origins o JOIN office_inputs i ON i.id=o.input
        WHERE i.project=? AND o.active AND o.thread<>'' ORDER BY CASE WHEN i.kind='google' THEN CAST(substr(o.item,1,instr(o.item,'/')-1) AS INTEGER) ELSE CAST(substr(o.item,instr(o.item,'/')+1) AS INTEGER) END DESC, o.sid DESC""",
        (p,),
    ):
        latest.setdefault((r["input"], r["thread"]), (r["sid"], r["sent"]))
    mail_ids = {
        r[0]
        for r in store.db.execute(
            """SELECT DISTINCT o.sid FROM office_origins o JOIN office_inputs i ON i.id=o.input
          WHERE i.project=? AND i.kind IN ('gmail','google') AND o.active""",
            (p,),
        )
    }
    needs_reply = {sid for sid, sent in latest.values() if not sent}
    for record in active_signals(store, p):
        for sig in json.loads(record["signals"]):
            if sig["kind"] in ("offer", "renew"):
                from wallfice.domain.language import modality

                if modality(sig["quote"]) == "Propozycja":
                    continue
            if (
                sig["kind"] == "reply"
                and record["sid"] in mail_ids
                and record["sid"] not in needs_reply
            ):
                continue
            sig.update(sid=record["sid"], name=record["name"])
            buckets[sig["kind"]].append(sig)

    def entry(s, values, idx=None, quote=None):
        label = s.get("due_label") if idx is not None else s["label"]
        return Entry(
            s["sid"],
            s["idx"] if idx is None else idx,
            s["name"],
            label or s["label"],
            quote or s["quote"],
            values,
        )

    decisions = store.db.execute(
        """SELECT z.*,c.code FROM work_decisions z JOIN work_cases c ON c.id=z.case_id
            WHERE c.project=? AND NOT EXISTS (SELECT 1 FROM work_decisions n WHERE n.case_id=z.case_id
            AND n.field=z.field AND n.id>z.id) ORDER BY z.id DESC""",
        (p,),
    ).fetchall()
    picked_prices = {}
    picked_dates = {}
    from .cases import timeline

    for decision in decisions:
        linked = {doc["id"] for doc in timeline(store, p, decision["case_id"])}
        if decision["sid"] not in linked:
            continue
        field = decision["field"].casefold()
        for signal in buckets["offer"]:
            if (
                signal["sid"] == decision["sid"]
                and signal["quote"] == decision["quote"]
                and field == "cena " + signal["key"].casefold()
            ):
                picked_prices.setdefault(signal["key"], signal)
        if any(
            s["sid"] == decision["sid"]
            and s["quote"] == decision["quote"]
            and s["key"].casefold() == field
            for s in buckets["renew"]
        ):
            for sid in linked:
                picked_dates.setdefault(
                    (sid, field), (decision["sid"], decision["quote"])
                )
    results = []
    unique = {}
    for s in buckets["invoice"]:
        unique.setdefault((s["origin"], s["key"]), s)
    invoices = list(unique.values())
    if invoices:
        rows = [
            entry(
                s, [s["key"], float(s["amount"]), s["currency"], s["issued"], s["due"]]
            )
            for s in invoices
        ]
        results.append(
            Result(
                "invoice",
                "Utwórz rejestr faktur",
                f"Pozycje z kwotą do zapłaty lub brutto: {len(rows)}.",
                ["Numer", "Kwota", "Waluta", "Data wystawienia", "Termin płatności"],
                rows,
            )
        )
    deadlines = []
    for s in invoices:
        if (
            not s["paid"]
            and s["due"]
            and today - timedelta(days=30)
            <= date.fromisoformat(s["due"])
            <= today + timedelta(days=45)
        ):
            idx, q = s["due_evidence"]
            deadlines.append(entry(s, [s["due"], "Sprawdź płatność", s["key"]], idx, q))
    for s in buckets["renew"]:
        selected = picked_dates.get((s["sid"], s["key"].casefold()))
        if selected and selected != (s["sid"], s["quote"]):
            continue
        if (
            today - timedelta(days=7)
            <= date.fromisoformat(s["date"])
            <= today + timedelta(days=90)
        ):
            deadlines.append(entry(s, [s["date"], s["key"], s["name"]]))
    if deadlines:
        deadlines.sort(key=lambda e: e.values[0])
        results.insert(
            0,
            Result(
                "dates",
                "Przygotuj listę terminów",
                f"Najwcześniejszy termin: {deadlines[0].values[0]}. Daty i ich znaczenie sprawdzisz w źródłach.",
                ["Data", "Sprawa", "Dotyczy"],
                deadlines,
            ),
        )
    offers = {}
    originals = {}
    for s in buckets["offer"]:
        if not s["correction"]:
            originals.setdefault(s["key"], []).append(s)
        old = offers.get(s["key"])
        rank = (s["correction"], s.get("date", ""), s["sid"])
        if old is None or rank > old[0]:
            offers[s["key"]] = (rank, s)
    if offers:
        rows = []
        for key, (_, s) in sorted(offers.items()):
            selected = picked_prices.get(key)
            if selected:
                s = selected
            v = dict(s)
            previous = originals.get(key, [])
            first = (
                previous[0]
                if s["correction"]
                and len({(x["price"], x["period"], x["supplier"]) for x in previous})
                == 1
                else None
            )
            if first and v["supplier"] == key:
                v["supplier"] = first["supplier"]
            saved = store.row(p, key)
            manual = False
            if saved:
                for k in saved.get("locked", []):
                    v[k] = saved[k]
                    manual = True
            rows.append(
                entry(
                    s,
                    [
                        key,
                        v["supplier"],
                        float(v["price"]) if v["price"] is not None else "",
                        v["period"],
                        float(annual(v)) if annual(v) is not None else "",
                        (
                            "Zmiana ręczna"
                            if manual or selected
                            else "Korekta" if s["correction"] else "Oferta"
                        ),
                        v.get("currency", "PLN"),
                        v.get("tax", "netto"),
                        float(first["price"]) if first else None,
                    ],
                )
            )
            if first:
                rows[-1].original = entry(first, [first["period"]])
        corrected = sum(s["correction"] for _, s in offers.values())
        results.append(
            Result(
                "offers",
                "Porównaj aktualne ceny ofert",
                f"Oferty: {len(rows)}. Uwzględnione korekty: {corrected}.",
                [
                    "Oferta",
                    "Dostawca",
                    "Cena",
                    "Okres",
                    "Rocznie",
                    "Podstawa",
                    "Waluta",
                    "VAT",
                    "Pierwotna cena netto PLN",
                ],
                rows,
            )
        )
    replies = []
    for s in sorted(
        buckets["reply"], key=lambda x: (x.get("date", ""), x["sid"]), reverse=True
    ):
        if s.get("date") and s["date"][:10] < (today - timedelta(days=45)).isoformat():
            continue
        row = entry(s, [s["sender"], s["key"]])
        inquiry = s["quote"]
        if re.search(r"termin|kiedy|dostaw", inquiry, re.I):
            body = "Proponowany termin to [uzupełnij datę]. Proszę o informację, czy ten termin Państwu odpowiada."
        elif re.search(r"cen[ęay]|koszt|wycen", inquiry, re.I):
            body = "Wycena wynosi [uzupełnij kwotę i walutę] i obejmuje [uzupełnij zakres]."
        elif re.search(r"potwierdz", inquiry, re.I):
            body = (
                "W odpowiedzi na prośbę o potwierdzenie: [wpisz decyzję i szczegóły]."
            )
        else:
            body = (
                "W odpowiedzi na pytanie dotyczące sprawy „"
                + s["key"]
                + "”: [uzupełnij odpowiedź]."
            )
        replies.append(
            Result(
                "reply",
                "Przygotuj odpowiedź: " + s["key"],
                inquiry,
                ["Nadawca", "Temat"],
                [row],
                "Dzień dobry,\n\n" + body + "\n\nPozdrawiam",
            )
        )
    if replies:
        results.insert(1 if deadlines else 0, replies[0])
    if buckets["check"]:
        data = [entry(s, [s["key"], s["why"]]) for s in buckets["check"]]
        results.append(
            Result(
                "check",
                "Sprawdź brakujące dane",
                f"Pozycje do sprawdzenia przed użyciem w zestawieniu: {len(data)}.",
                ["Dokument", "Do sprawdzenia"],
                data,
            )
        )
    results.extend(replies[1:])
    return results


def suggestions(store, p, today=None):
    from . import work

    today = today or date.today()
    result = actions(store, p, today)
    wait = work.waiting_result(store, p, today)
    if wait.rows:
        result.append(wait)
    return work.visible(store, p, result, today)


def dismiss(store, p, result):
    with store.db:
        store.db.execute(
            "INSERT OR IGNORE INTO office_dismiss VALUES(?,?)", (p, result.fingerprint)
        )


STOP = set(
    "zrob stworz utworz napisz znajdz wyszukaj pokaz prosze przygotuj dokument tabelke tabele tabela zestawienie zestaw podsumuj podsumowanie wszystkie wszystkich wszystkie moje mnie prosze chce jakie jakie sa jest dotyczy dotyczace wykonaj oraz ktore mam dokumentach dokumenty pliki mailach plikach excel excela word worda raport wypisz mi dla do od na sie za jak czy liste kosztow wydatkow wydatki kwoty".split()
)


def terms(text):
    return list(
        dict.fromkeys(
            t[:5]
            for t in re.findall(r"[a-z0-9]+", fold(text))
            if len(t) >= 3 and t not in STOP
        )
    )[:18]


def retrieve(store, p, query, max_rows=24, allow_recent=False):
    words = terms(query)
    if not words and not allow_recent:
        return []
    words = words or [""]
    score = " + ".join(
        ["(instr(pg.search,?)>0 OR instr(lower(s.name),?)>0)"] * len(words)
    )
    args = [w for w in words for _ in range(2)]
    rows = store.db.execute(
        f"""SELECT pg.sid,pg.idx,pg.label,s.name,({score}) score FROM office_pages pg
      JOIN office_docs d ON d.sid=pg.sid JOIN sources s ON s.id=d.sid
      WHERE d.project=? AND {ACTIVE} AND pg.search<>'' AND score>0 ORDER BY score DESC,pg.sid DESC,pg.idx LIMIT ?""",
        (*args, p, max_rows),
    ).fetchall()
    result = []
    for r in rows:
        part = store.source(r["sid"])["parts"][r["idx"]]
        text = part["text"]
        pos = next(
            (m.start() for w in words if (m := re.search(re.escape(w), fold(text)))), 0
        )
        start = max(0, pos - 220)
        snippet = text[start : start + 780].strip()
        result.append(
            Entry(r["sid"], r["idx"], r["name"], source_label(part), snippet, [snippet])
        )
    return result


MONTHS = (
    "stycz",
    "lut",
    "mar",
    "kwie",
    "maj",
    "czer",
    "lip",
    "sier",
    "wrzes",
    "pazdz",
    "listop",
    "grud",
)


def invoice_query(store, p, prompt, base, today, filters=None):
    phrase = fold(prompt)
    month = next(
        (i for i, stem in enumerate(MONTHS, 1) if re.search(r"\b" + stem, phrase)), None
    )
    year_match = re.search(r"\b(20\d\d)\b", phrase)
    year = (
        int(year_match[1])
        if year_match
        else (today.year - int(month > today.month) if month else None)
    )
    if not month:
        if re.search(r"(?:poprzedni|zeszl|ubiegl)\w* miesiac", phrase):
            prior = today.replace(day=1) - timedelta(days=1)
            month, year = prior.month, prior.year
        elif re.search(r"(?:ten|tym|biezac\w*) miesiac", phrase):
            month, year = today.month, today.year
    skip = set(
        "faktu rejes koszt kwota kwoty kwote kwoci netto brutt walut wysta roczn miesi termi platn datam numer tabel dodan zalac kazde podat lacz podaj pozyc odnos pokaz zrodl przy sume summy suma ile wydal laczn popr z zeszl ubieg bieza poprz tym ten".split()
    )
    extra = [
        t
        for t in terms(prompt)
        if t not in skip
        and not any(t.startswith(s[: min(len(s), 4)]) for s in MONTHS)
        and not t.isdigit()
    ]
    if filters is not None:
        period, topic = filters
        year, month = (
            map(int, period.split("-"))
            if "-" in period
            else (int(period), None) if period else (None, None)
        )
        extra = terms(topic)
    else:
        topic = " ".join(
            next((w for w in re.findall(r"[\w-]+", prompt) if fold(w).startswith(t)), t)
            for t in extra
        )
    period = f"{year}-{month:02d}" if month else str(year or "")
    rows = []
    for row in base.rows:
        issued = row.values[3]
        if (month or year) and (
            not issued
            or (month and int(issued[5:7]) != month)
            or (year and int(issued[:4]) != year)
        ):
            continue
        if extra:
            doc = store.source(row.sid)
            derived = doc["parts"][row.idx].get("attachment_hash")
            data = fold(
                row.name
                + " "
                + " ".join(
                    x["text"]
                    for x in doc["parts"]
                    if x.get("attachment_hash") == derived
                )
            )
            if not all(t in data for t in extra):
                continue
        rows.append(row)
    title = "Rejestr faktur" + (
        f" · {year}-{month:02d}" if month else f" · {year}" if year else ""
    )
    totals = {}
    for row in rows:
        unit = row.values[2]
        totals[unit] = totals.get(unit, Decimal(0)) + Decimal(str(row.values[1]))
    reason = f"Filtry dat dotyczą daty wystawienia. Dopasowane pozycje: {len(rows)}."
    if totals and len({r.values[0] for r in rows}) == len(rows):
        reason += (
            " Suma: "
            + ", ".join(
                f"{n:.2f} {unit}".replace(".", ",")
                for unit, n in sorted(totals.items())
            )
            + "."
        )
    elif rows:
        reason += " Powtarzające się numery dokumentów wymagają sprawdzenia przed zsumowaniem."
    return Result("invoice", title, reason, base.columns, rows, filters=(period, topic))


def command(store, p, prompt, today=None):
    today = today or date.today()
    phrase = fold(prompt)
    catalog = actions(store, p, today)
    if re.search(r"faktur|wydatk", phrase) and not re.search(
        r"stresc|wyjasn|odpow|dlaczego|podsumuj tresc|napisz|szkic|mail|instrukcj|przetlumacz",
        phrase,
    ):
        base = next(
            (a for a in catalog if a.kind == "invoice"),
            Result(
                "invoice",
                "",
                "",
                ["Numer", "Kwota", "Waluta", "Data wystawienia", "Termin płatności"],
                [],
            ),
        )
        return invoice_query(store, p, prompt, base, today)
    for pattern, kind in (
        (
            r"^(?:pokaz|utworz|przygotuj|zrob|wypisz) (?:liste |zestawienie )?(?:terminow|terminy|odnowien|odnowienia)[.! ]*$",
            "dates",
        ),
        (
            r"^(?:porownaj|zestaw) (?:aktualne |wszystkie |te )?(?:ceny )?ofert[y]?(?: na rok)?[.! ]*$",
            "offers",
        ),
        (r"^(?:przygotuj|napisz) (?:szkic )?odpowiedzi?[.! ]*$", "reply"),
    ):
        if re.search(pattern, phrase):
            return next(
                (a for a in catalog if a.kind == kind),
                Result(kind, prompt, "Brak pasujących spraw.", [], []),
            )
    return None


def save_result(path, result, draft=None):
    path = Path(path)
    cols = [*result.columns, "Plik", "Fragment", "Cytat"]
    linked = any(r.original for r in result.rows)
    if linked:
        cols += ["Pierwotny dokument", "Pierwotny fragment", "Pierwotny cytat"]
    if path.suffix.lower() == ".xlsx":
        with workbook(path) as book:
            fmts = formats(book)
            ws = sheet(
                book,
                fmts,
                "Wynik",
                result.title,
                result.reason,
                cols,
                [24] * len(result.columns) + [36, 22, 78] * (2 if linked else 1),
                len(result.rows),
            )
            for i, r in enumerate(result.rows, FIRST):
                ws.write_row(
                    i,
                    0,
                    [*r.values, r.name, r.label, r.quote]
                    + (
                        [r.original.name, r.original.label, r.original.quote]
                        if r.original
                        else []
                    ),
                )
    else:
        import os, tempfile
        from docx import Document

        doc = Document()
        doc.add_heading(result.title, 0)
        if result.draft:
            doc.add_paragraph(draft if draft is not None else result.draft)
        else:
            doc.add_paragraph(result.reason)
        for r in result.rows:
            if not result.draft:
                doc.add_paragraph(
                    " · ".join(
                        f"{k}: {v}"
                        for k, v in zip(result.columns, r.values)
                        if v not in (None, "")
                    )
                )
            doc.add_paragraph(r.name + " · " + r.label + "\n" + r.quote, style="Quote")
            if r.original:
                doc.add_paragraph(
                    r.original.name
                    + " · "
                    + r.original.label
                    + "\n"
                    + r.original.quote,
                    style="Quote",
                )
        fd, tmp = tempfile.mkstemp(suffix=".docx", dir=path.parent)
        os.close(fd)
        try:
            doc.save(tmp)
            os.replace(tmp, path)
        finally:
            Path(tmp).unlink(missing_ok=True)
