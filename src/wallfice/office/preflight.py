"""Review a draft and only the material expressly associated with its case."""

from collections import defaultdict
from decimal import Decimal
import re
from . import cases
from .catalog import fold
import json
from wallfice.domain.language import authored, modality
from wallfice.domain.pdf_analysis import findings
from wallfice.readers.files import read_bytes


def citation(src, part, quote):
    return {
        "sid": src.get("id"),
        "name": src["name"],
        "label": part["label"],
        "quote": quote[:500],
    }


def body(doc):
    return next(
        (p["text"] for p in doc["parts"] if p["label"] == "Treść wiadomości"), ""
    )


def matching(db, project, text):
    return [
        c
        for c in cases.list_cases(db, project)
        if re.search(r"(?<![\w/-])" + re.escape(c["code"]) + r"(?![\w/-])", text, re.I)
    ]


def money_context(text):
    t = fold(text)
    tax = "netto" if "netto" in t else "brutto" if "brutto" in t else ""
    period = (
        "miesiąc"
        if re.search(r"miesi", t)
        else "rok" if re.search(r"roczn|za rok", t) else ""
    )
    return tax, period


def fields(parts):
    values = []
    for f in findings(parts):
        t = fold(f.quote)
        if f.kind == "Kwota":
            if re.search(r"faktur|do zaplaty|suma brutto|oplata za transport", t):
                continue
            if re.search(r"cen|ofert|pakiet|koszt|stawka|potwierdz|netto|brutto", t):
                values.append(("price", str(f.value), f.unit, f))
        elif re.search(r"dostaw|dostarcz|odbior", t):
            values.append(("delivery", f.value.isoformat(), "", f))
    return values


def reference(store, p, c):
    info = cases.details(store, p, c)
    facts = defaultdict(list)
    for doc in info["docs"]:
        indexed = store.db.execute(
            "SELECT signals FROM office_docs WHERE sid=? AND project=?", (doc["id"], p)
        ).fetchone()
        for sig in json.loads(indexed[0]) if indexed else []:
            part = doc["parts"][sig["idx"]]
            if modality(sig["quote"]) == "Propozycja" or (
                part["label"] == "Treść wiadomości"
                and sig["quote"] not in authored(part["text"])
            ):
                continue
            if sig["kind"] == "offer":
                if (
                    sig["key"].upper() != info["case"]["code"]
                    and len([n for n in info["fields"] if n.startswith("Cena ")]) != 1
                ):
                    continue
                kind = "price"
                value = str(Decimal(sig["price"]).normalize())
                unit = "PLN"
                field = "Cena " + sig["key"]
            elif sig["kind"] == "renew" and "dostaw" in fold(sig["key"]):
                kind = "delivery"
                value = sig["date"]
                unit = ""
                field = sig["key"].capitalize()
            else:
                continue
            item = dict(
                citation(doc, doc["parts"][sig["idx"]], sig["quote"]),
                value=value,
                unit=unit,
                field=field,
                corrected=bool(sig.get("correction")),
            )
            facts[kind].append(item)
    result = {}
    for kind, items in facts.items():
        chosen = [
            i
            for i in items
            if (d := info["choices"].get(i["field"]))
            and d["sid"] == i["sid"]
            and d["quote"] == i["quote"]
        ]
        candidates = chosen or [i for i in items if i["corrected"]] or items
        keys = {
            (
                i["value"],
                i["unit"],
                money_context(i["quote"]) if kind == "price" else "",
            )
            for i in candidates
        }
        result[kind] = {
            "current": candidates[-1] if len(keys) == 1 else None,
            "options": candidates,
            "all": items,
        }
    from .changes import case_changes
    from wallfice.domain.pdf_analysis import CASH_RE, number, parse_day

    for ev in case_changes(store, p, info["case"], info["docs"]):
        kind = {"Cena": "price", "Termin dostawy": "delivery"}.get(ev.field)
        if not kind or ev.mode not in ("Potwierdzenie", "Zatwierdzone w sprawie"):
            continue
        if kind == "delivery":
            day = parse_day(ev.value)
            val, unit = (day.isoformat() if day else ev.value), ""
        else:
            amount = CASH_RE.search(ev.value)
            val = str(number(amount["number"])) if amount else ""
            unit = (
                {"zl": "PLN", "€": "EUR"}.get(
                    fold(amount["unit"]), amount["unit"].upper()
                )
                if amount
                else ""
            )
        if val:
            fact = dict(
                ev.evidence, value=val, unit=unit, field=ev.field, corrected=True
            )
            group = result.setdefault(kind, {"all": [], "options": [], "current": None})
            group["current"] = fact
            group["options"] = [fact]
            if not any(
                r["sid"] == fact["sid"] and r["quote"] == fact["quote"]
                for r in group["all"]
            ):
                group["all"].append(fact)
    return info, result


def review(store, p, c, text, documents=(), unread=()):
    info, ref = reference(store, p, c)
    notes = []
    checks = 0
    observed = defaultdict(list)

    def note(level, title, *sources):
        obj = {"level": level, "title": title, "sources": list(sources)}
        if obj not in notes:
            notes.append(obj)

    for name in unread:
        note("uwaga", "Treść załącznika wymaga sprawdzenia: " + str(name)[:160])
    typed = {
        "name": "Szkic wiadomości",
        "parts": [{"label": "Treść szkicu", "text": authored(text)}],
    }
    for doc in [typed, *documents]:
        if not any(x["text"].strip() for x in doc["parts"]):
            note("uwaga", "Brak czytelnej treści: " + doc["name"])
            continue
        for kind, val, unit, f in fields(doc["parts"]):
            here = citation(doc, doc["parts"][f.page - 1], f.quote)
            observed[kind].append((val, unit, here, doc is typed))
            bucket = ref.get(kind, {})
            current = bucket.get("current")
            if not current:
                note(
                    "uwaga",
                    (
                        "Brak jednoznacznego ustalenia w sprawie."
                        if not bucket
                        else "W źródłach są różne ustalenia. Wybierz obowiązujące w sprawie."
                    ),
                    here,
                    *bucket.get("options", [])[:4],
                )
                continue
            if kind == "price":
                a, b = money_context(f.quote), money_context(current["quote"])
                if unit != current["unit"] or any(
                    x and y and x != y for x, y in zip(a, b)
                ):
                    note(
                        "uwaga",
                        "Różna waluta, okres lub podstawa ceny. Sprawdź porównywalność.",
                        here,
                        current,
                    )
                    continue
                equal = Decimal(val) == Decimal(current["value"])
            else:
                equal = val == current["value"]
            checks += 1
            if not equal:
                note(
                    "różnica",
                    ("Cena" if kind == "price" else "Termin dostawy")
                    + " odbiega od ustalenia w sprawie.",
                    here,
                    current,
                )
            elif kind == "price" and any(bool(x) != bool(y) for x, y in zip(a, b)):
                note(
                    "uwaga",
                    "Kwota jest zgodna. Sprawdź, czy oba zapisy dotyczą tego samego okresu i podstawy ceny.",
                    here,
                    current,
                )
        if doc is typed:
            continue
        if "price" in ref and (cur := ref["price"]["current"]):
            for old in ref["price"]["all"]:
                if old["value"] == cur["value"]:
                    continue
                src = next((d for d in info["docs"] if d["id"] == old["sid"]), None)
                if src and (
                    src["hash"] == doc.get("hash")
                    or any(
                        i.get("attachment_hash") == doc.get("hash")
                        and i["label"] == old["label"]
                        for i in src["parts"]
                    )
                ):
                    note("różnica", "Załączasz wcześniejszą wersję oferty.", old, cur)
                    break
    for kind, seen in observed.items():
        for val, unit, r, typed_flag in seen:
            if not typed_flag:
                continue
            for other, unit2, r2, is_typed in seen:
                if is_typed or unit != unit2:
                    continue
                if kind == "price" and any(
                    x and y and x != y
                    for x, y in zip(
                        money_context(r["quote"]), money_context(r2["quote"])
                    )
                ):
                    continue
                differs = (
                    Decimal(val) != Decimal(other) if kind == "price" else val != other
                )
                if differs:
                    note(
                        "różnica",
                        "Szkic i załącznik podają różne "
                        + ("ceny." if kind == "price" else "terminy dostawy."),
                        r,
                        r2,
                    )
    if (
        not documents
        and not unread
        and re.search(r"w załącz|załączam|przesyłam w zał", text, re.I)
    ):
        note("uwaga", "Szkic wspomina o załączniku. Sprawdź, czy został dodany.")
    if not checks and not notes:
        note("uwaga", "Brak ceny lub terminu dostawy do porównania z ustaleniami.")
    return {
        "case": info["case"]["code"],
        "checks": checks,
        "files": [d["name"] for d in documents],
        "issues": notes,
        "summary": (
            "Wykryto różnice"
            if any(n["level"] == "różnica" for n in notes)
            else "Wymaga sprawdzenia" if notes else "Sprawdzone wartości są zgodne"
        ),
    }


def inspect_files(items):
    docs = []
    unread = []
    for name, data in items:
        try:
            docs.append(read_bytes(name, data, attachments=False))
        except (ValueError, OSError, RuntimeError, TypeError, KeyError):
            unread.append(name)
        except Exception:
            unread.append(name)
    return docs, unread
