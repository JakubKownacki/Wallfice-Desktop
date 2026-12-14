"""Source-backed prices and terms used by the local project desk."""
import json
import re
from collections import defaultdict

from wallfice.domain.language import authored, fold, modality
from wallfice.sheets.estimate import CASH, basis, decimal_value, parse_parts, unit_code

SCHEMA = """CREATE TABLE IF NOT EXISTS project_facts(
    sid INTEGER PRIMARY KEY, facts TEXT NOT NULL);"""

PALLET = r"palet(?:a|y|ę|e|ach|ami|om)?"
PER_PALLET = re.compile(r"(?:\bza\s+(?:jedną\s+|1\s+)?|/)\s*" + PALLET + r"\b", re.I)
PER_ITEM = re.compile(r"(?:/|\bza\s+(?:jedną\s+|1\s+)?)\s*(?:szt(?:uk[ęea])?\.?|sztukę)\b", re.I)
PERIOD = re.compile(r"\b(?:miesięczn\w*|roczn\w*|kwartaln\w*)\b|(?:za\s+|/\s*)(?:miesiąc|mies\.?|rok|kwartał)\b", re.I)
RATE_TITLE = re.compile(r"\b(?:cena|koszt|stawka)\s+(?:(?:jednej\s+|1\s+)?palety|za\s+(?:jedną\s+|1\s+)?palet[ęe])\b", re.I)
NEGATIVE = re.compile(r"\b(?:nieaktualn\w*|anulowan\w*|rabat\w*|kaucj\w*|zwrot\w*|od\s+\d|do\s+\d)\b|\d\s*[-–—]\s*\d")
PROPERTY = re.compile(r"^\s*([^:|\n]{2,60})\s*[:|]\s*(\S.{0,340})$")
SKIP_PROPERTIES = {"cena", "kwota", "cena netto", "cena brutto"}


def period(text):
    m = PERIOD.search(text)
    if not m:
        return ""
    t = fold(m[0])
    if "kwart" in t:
        return "kwartał"
    return "rok" if "rocz" in t or "rok" in t else "miesiąc"


def clean_parts(doc):
    for i, part in enumerate(doc["parts"]):
        yield i, dict(part, text=authored(part["text"])) if part["label"] == "Treść wiadomości" else part


def table_parameters(parts):
    """Align values with the header of their own worksheet or Word table."""
    subject_headers = {"produkt", "nazwa", "usluga", "subskrypcja", "licencja", "abonament", "model",
                       "pozycja", "nazwa uslugi", "nazwa produktu", "asortyment", "dostawca"}
    group, head, key = None, [], None
    for i, part in parts:
        table, sep, _ = part["label"].rpartition(", wiersz ")
        if not sep:
            continue
        if group != table:
            group, head, key = table, [], None
        values = [x.strip() for x in part["text"].split("|")]
        subject = next((j for j, x in enumerate(values) if fold(x) in subject_headers), None)
        if subject is not None and len(values) > 1:
            head, key = values, subject
            continue
        if key is not None and len(values) > key and values[key]:
            yield i, values[key], dict(zip(head, values)), head[key]


def extract(doc):
    facts = []
    groups = defaultdict(list)
    for i, part in clean_parts(doc):
        groups[part.get("attachment_hash") or doc["hash"]].append((i, part))
    for digest, parts in groups.items():
        def add(kind, i, name, line, **values):
            facts.append(dict(kind=kind, idx=i, name=name[:200], quote=line[:1200], origin=digest, **values))

        periods = {}
        for i, subject, columns, key in table_parameters(parts):
            line = doc["parts"][i]["text"]
            for field, value in columns.items():
                if field == key or not value:
                    continue
                add("field", i, field, line, value=value[:500], subject=subject)
                if fold(field) in ("okres", "cykl", "rozliczenie", "okres rozliczeniowy"):
                    periods[i] = {"miesiac": "miesiąc", "rok": "rok", "kwartal": "kwartał"}.get(fold(value), period(value))
                elif fold(field).startswith(("cena", "stawka")) and period(field):
                    periods[i] = period(field)
        # Table headers specify price units, basis and currency for subsequent rows.
        for r in parse_parts(parts, doc):
            if "|" not in r["quote"] or r["price"] is None or not r["currency"]:
                continue
            if doc["parts"][r["idx"]].get("uncertain_numbers") or modality(r["quote"]) == "Propozycja" or NEGATIVE.search(fold(r["name"])):
                continue
            pallet_name = re.search(r"\bpalet(?:a|y|ę|e)?\b", r["name"], re.I)
            unit = fold(r["unit"]).strip(". ")
            pallet = bool(re.fullmatch(PALLET, unit) or (pallet_name and unit in ("szt", "sztuka", "")))
            add("price", r["idx"], r["name"], r["quote"], price=r["price"], currency=r["currency"],
                basis=r["basis"], unit="paleta" if pallet else r["unit"], period=periods.get(r["idx"], ""))
        for i, part in parts:
            for raw in part["text"].splitlines():
                line = raw.strip()
                if not line or modality(line) == "Propozycja":
                    continue
                props = PROPERTY.fullmatch(line)
                if props and props[1].casefold() not in SKIP_PROPERTIES and len(line.split("|")) <= 2:
                    add("field", i, props[1].strip(), line, value=props[2].strip())
                if "|" in line or NEGATIVE.search(fold(line)) or part.get("uncertain_numbers"):
                    continue
                prices = list(CASH.finditer(line))
                if len(prices) != 1:
                    continue
                price = prices[0]
                before, after = line[:price.start()], line[price.end():]
                # Rates for transport or goods in a pallet are not rates for the pallet itself.
                subject = re.sub(r"^(?:(?:oferta|cena jednostkowa)\s*[:–-]\s*)", "", before, flags=re.I)
                pallet_subject = re.match(r"^(?:europalet\w*|" + PALLET + r")\b", subject.strip(), re.I)
                explicit_per = PER_PALLET.search(line)
                pallet = (pallet_subject and (explicit_per or PER_ITEM.search(after))) or RATE_TITLE.search(before)
                if not pallet and explicit_per and not before.strip(" :–-"):
                    pallet = True
                cycle = period(line)
                if not pallet and not cycle:
                    continue
                name = before.strip(" \t:–—-") or ("Paleta" if pallet else "Opłata")
                add("price", i, name, line, price=decimal_value(price[1]), currency=unit_code(price[2]),
                    basis=basis(line), unit="paleta" if pallet else "", period=cycle)
    return facts


def write(db, sid, doc):
    facts = extract(doc)
    for f in facts:
        if f["quote"] == doc["parts"][f["idx"]]["text"]:
            del f["quote"]
    db.execute("INSERT OR REPLACE INTO project_facts VALUES(?,?)",
               (sid, json.dumps(facts, ensure_ascii=False, separators=(",", ":"))))


def backfill(store, project, stop):
    """Upgrade old sources once, in batches, without reviving dismissed licence reminders."""
    from .catalog import ACTIVE
    rows = store.db.execute(f"""SELECT d.sid FROM office_docs d LEFT JOIN project_facts f ON f.sid=d.sid
        WHERE d.project=? AND f.sid IS NULL AND {ACTIVE} ORDER BY d.sid LIMIT 24""", (project,)).fetchall()
    for (sid,) in rows:
        if stop():
            raise InterruptedError("Anulowano odczyt.")
        with store.db:
            store.db.execute("BEGIN IMMEDIATE")
            if store.db.execute("SELECT 1 FROM project_facts WHERE sid=?", (sid,)).fetchone():
                continue
            doc = store.source(sid)
            write(store.db, sid, doc)
            store.add_dates(project, sid, doc["name"], doc["parts"], new_kinds_only=True)
    return len(rows) == 24
