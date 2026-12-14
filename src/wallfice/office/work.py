from datetime import date, timedelta
from decimal import Decimal
import json
from email.utils import parseaddr
from pathlib import Path
import re
from . import actions
from .catalog import ASK

MONTHS = "stycznia lutego marca kwietnia maja czerwca lipca sierpnia września października listopada grudnia".split()


def money(value, unit="PLN"):
    return (
        f"{Decimal(str(value)):,.2f}".replace(",", " ").replace(".", ",")
        + " "
        + ("zł" if unit == "PLN" else unit)
    )


def day_text(value, today=None):
    today = today or date.today()
    try:
        day = date.fromisoformat(value[:10])
    except (ValueError, TypeError):
        return str(value or "Brak daty")
    label = {0: "Dziś, ", 1: "Jutro, ", -1: "Wczoraj, "}.get((day - today).days, "")
    return f"{label}{day.day} {MONTHS[day.month - 1]} {day.year}"


def waiting(store, p, today=None, days=3):
    today = today or date.today()
    seen = set()
    result = []
    rows = store.db.execute(
        """SELECT o.sid,o.sent,o.input,o.thread,s.meta,s.name FROM office_origins o JOIN sources s ON s.id=o.sid
       JOIN office_inputs i ON i.id=o.input WHERE i.project=? AND s.project=i.project AND i.kind IN ('gmail','google') AND o.active AND o.thread<>''
       ORDER BY CAST(substr(o.item,1,instr(o.item,'/')-1) AS INTEGER) DESC,CAST(substr(o.item,instr(o.item,'/')+1) AS INTEGER) DESC""",
        (p,),
    )
    for row in rows:
        k = row["input"], row["thread"]
        if k in seen:
            continue
        seen.add(k)
        if not row["sent"]:
            continue
        meta = json.loads(row["meta"])
        try:
            sent = date.fromisoformat(meta["date"][:10])
        except (ValueError, KeyError):
            continue
        age = (today - sent).days
        if age < days:
            continue
        src = store.source(row["sid"])
        for idx, part in enumerate(src["parts"]):
            if part["label"] != "Treść wiadomości":
                continue
            for line in part["text"].splitlines():
                if re.match(
                    r"^(>|On .+ wrote:|Od: |From: |W dniu )", line.strip(), re.I
                ):
                    break
                if len(line.strip()) >= 8 and ASK.search(line):
                    result.append(
                        actions.Entry(
                            src["id"],
                            idx,
                            row["name"],
                            part["label"],
                            line.strip(),
                            [meta.get("subject") or row["name"], sent.isoformat(), age],
                        )
                    )
                    break
            break
    return sorted(result, key=lambda r: -r.values[2])


def waiting_result(store, p, today=None):
    rows = waiting(store, p, today)
    return actions.Result(
        "waiting",
        "Czekam na odpowiedź",
        "Wysłane pytania, po których przez co najmniej trzy dni nie pojawiła się odpowiedź w wątku.",
        ["Temat", "Data pytania", "Dni oczekiwania"],
        rows,
    )


def describe(a, today=None):
    if not a.rows:
        return a.title, a.reason, "Zobacz wynik"
    r = a.rows[0]
    v = r.values
    if a.kind == "offers":
        changed = next(
            (
                x
                for x in a.rows
                if x.original
                and x.values[8] is not None
                and x.values[2] != ""
                and x.values[5] == "Korekta"
                and x.values[6] == "PLN"
            ),
            None,
        )
        if changed:
            v = changed.values
            diff = Decimal(str(v[2])) - Decimal(str(v[8]))

            reason = f"Oferta {v[0]} · {money(v[8])} → {money(v[2])}."
            old_period = changed.original.values[0] if changed.original.values else None
            if old_period != v[3] or not old_period:
                return (
                    f"Zmieniono warunki oferty {v[0]}",
                    reason + " Sprawdź okres podany w obu źródłach.",
                    "Porównaj wersje",
                )
            unit = {"miesiąc": "miesięcznie", "rok": "rocznie"}.get(
                old_period, old_period
            )
            if (
                diff
                and old_period == "miesiąc"
                and all(
                    "pakiet" in q.casefold()
                    for q in (changed.quote, changed.original.quote)
                )
            ):
                reason += f" Przy tym samym zakresie to {money(abs(diff) * 12)} {'mniej' if diff < 0 else 'więcej'} rocznie."
            if diff:
                return (
                    f"{v[0]} · {'taniej' if diff < 0 else 'drożej'} o {money(abs(diff))} {unit}",
                    reason,
                    "Porównaj wersje",
                )
        return f"Oferty do porównania · {len(a.rows)}", a.reason, "Porównaj ceny"
    if a.kind == "dates":
        return (
            f"{day_text(v[0], today)} · {v[1]}",
            f"{v[2]} · {r.quote}",
            "Zobacz terminy",
        )
    if a.kind == "reply":
        sender, address = parseaddr(v[0])
        return (
            f"{sender or address or 'Nadawca'} czeka na odpowiedź",
            r.quote,
            "Przygotuj odpowiedź",
        )
    if a.kind == "invoice":
        return (
            f"Faktury do zestawienia · {len(a.rows)}",
            f"{v[0]} · {money(v[1], v[2])}"
            + (f" · termin {day_text(v[4], today)}" if v[4] else ""),
            "Pokaż faktury",
        )
    if a.kind == "waiting":
        return (
            f"Brak odpowiedzi od {v[2]} dni",
            v[0] + " · " + r.quote,
            "Przygotuj ponaglenie",
        )
    return a.title, a.reason, "Sprawdź dane"


def key(a):
    if a.kind in ("waiting", "reply") and a.rows:
        return "slot:" + a.kind + ":" + str(a.rows[0].sid)
    return "slot:" + a.kind


def completion_key(a):
    return key(a) if a.kind == "waiting" else a.fingerprint


def state(store, p, a, action, until="", reason=""):
    if action not in ("done", "later", "wrong"):
        raise ValueError("Nieznany stan.")
    if action == "later":
        date.fromisoformat(until)
    with store.db:
        store.db.execute(
            "INSERT OR REPLACE INTO work_states VALUES(?,?,?,?,?)",
            (
                p,
                a.fingerprint if action == "later" else completion_key(a),
                action,
                until,
                reason,
            ),
        )


def visible(store, p, items, today):
    hidden = {
        r[0]
        for r in store.db.execute(
            "SELECT fingerprint FROM office_dismiss WHERE project=?", (p,)
        )
    }
    hidden.update(
        r[0]
        for r in store.db.execute(
            "SELECT fingerprint FROM work_states WHERE project=? AND (action<>'later' OR until_day>?)",
            (p, today.isoformat()),
        )
    )

    def rank(a):
        if (
            a.kind == "dates"
            and a.rows
            and a.rows[0].values[0] <= (today + timedelta(days=2)).isoformat()
        ):
            return 0
        if a.kind == "offers" and any(r.original for r in a.rows):
            return 1
        return {"waiting": 2, "reply": 3, "dates": 4, "invoice": 5, "check": 6}.get(
            a.kind, 7
        )

    return sorted(
        (
            a
            for a in items
            if a.fingerprint not in hidden
            and completion_key(a) not in hidden
            and key(a) not in hidden
        ),
        key=rank,
    )[:3]


def prev_month(day):
    return (day.replace(day=1) - timedelta(days=1)).strftime("%Y-%m")


def next_month(m):
    return (date.fromisoformat(m + "-01") + timedelta(days=32)).strftime("%Y-%m")


def add_report(store, p, name, topic, folder, today=None):
    folder = Path(folder).resolve()
    if not folder.is_dir():
        raise ValueError("Wybierz istniejący katalog raportów.")
    for row in store.db.execute(
        "SELECT address FROM office_inputs WHERE kind='folder'"
    ):
        if folder.is_relative_to(Path(row[0]).resolve()):
            raise ValueError(
                "Wybierz katalog poza obserwowanymi folderami, aby raport nie indeksował sam siebie."
            )
    with store.db:
        return store.db.execute(
            "INSERT INTO work_reports(project,name,topic,first_month,folder) VALUES(?,?,?,?,?)",
            (
                p,
                name.strip() or "Rejestr faktur",
                topic,
                prev_month(today or date.today()),
                str(folder),
            ),
        ).lastrowid


def generate_reports(store, p, today=None, stop=lambda: False):
    from wallfice.exporters.excel import workbook, formats, sheet, FIRST

    latest = prev_month(today or date.today())
    files = []
    templates = store.db.execute(
        "SELECT * FROM work_reports WHERE project=? AND enabled=1", (p,)
    ).fetchall()
    if not templates:
        return files
    items = actions.actions(store, p, today)
    base = next(
        (a for a in items if a.kind == "invoice"),
        actions.Result(
            "invoice",
            "",
            "",
            ["Numer", "Kwota", "Waluta", "Data wystawienia", "Termin płatności"],
            [],
        ),
    )
    for template in templates:
        month = template["first_month"]
        r = template["id"]
        while month <= latest and not stop():
            run = store.db.execute(
                "SELECT path,ids FROM work_runs WHERE report=? AND month=?", (r, month)
            ).fetchone()
            result = actions.invoice_query(
                store,
                p,
                "",
                base,
                today or date.today(),
                filters=(month, template["topic"]),
            )
            ids = [f"{x.sid}.{x.idx}" for x in result.rows]
            blanks = [x for x in base.rows if not x.values[3]]
            uncertain = [e for a in items if a.kind == "check" for e in a.rows] + blanks
            signature = json.dumps(
                [
                    ids,
                    [(e.sid, e.idx, e.quote) for e in uncertain],
                    [(e.values, e.quote) for e in result.rows],
                ],
                ensure_ascii=False,
            )
            if run and run["ids"] == signature and Path(run["path"]).is_file():
                month = next_month(month)
                continue
            previous = set(json.loads(run["ids"])[0]) if run else set()
            name = re.sub(r"[^\w -]", "_", template["name"])[:56]
            output = Path(template["folder"]) / f"Wallfice-{p}-{r}-{month}-{name}.xlsx"
            if output.exists() and not run:
                raise ValueError(
                    "Plik o nazwie raportu już istnieje. Wybierz inny katalog."
                )
            if not run:
                with store.db:
                    store.db.execute(
                        "INSERT INTO work_runs VALUES(?,?,?,?)",
                        (r, month, str(output), "[[],[]]"),
                    )
            with workbook(output) as book:
                fm = formats(book)
                cols = [*result.columns, "Plik", "Fragment", "Cytat", "Nowa pozycja"]
                ws = sheet(
                    book,
                    fm,
                    "Faktury",
                    template["name"],
                    f"{month} · Nowe pozycje: {len(set(ids) - previous)}. "
                    + result.reason,
                    cols,
                    [23] * len(cols),
                    len(ids),
                )
                for i, (ident, row) in enumerate(zip(ids, result.rows), FIRST):
                    ws.write_row(
                        i,
                        0,
                        [
                            *row.values,
                            row.name,
                            row.label,
                            row.quote,
                            "Tak" if ident not in previous else "",
                        ],
                    )
                check = sheet(
                    book,
                    fm,
                    "Do sprawdzenia",
                    "Pozycje do sprawdzenia",
                    "Źródła projektu z brakiem daty lub niejednoznacznym odczytem; okres i temat wymagają ustalenia.",
                    ["Dokument", "Fragment", "Cytat"],
                    [38, 23, 80],
                    len(uncertain),
                )
                for i, row in enumerate(uncertain, FIRST):
                    check.write_row(i, 0, [row.name, row.label, row.quote])
            with store.db:
                store.db.execute(
                    "INSERT OR REPLACE INTO work_runs VALUES(?,?,?,?)",
                    (r, month, str(output), signature),
                )
            files.append(output)
            month = next_month(month)
    return files
