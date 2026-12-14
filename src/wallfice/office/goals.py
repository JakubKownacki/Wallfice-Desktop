"""Evidence-based monitoring of a specific recipient, case and expected outcome."""

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from email.utils import parseaddr, getaddresses
import json, re
from email.parser import BytesHeaderParser
from . import cases
from .catalog import fold
from .preflight import authored, body, citation
from wallfice.domain.pdf_analysis import CASH_RE, DATE_RE, parse_day, number

SCHEMA = """
CREATE TABLE IF NOT EXISTS follow_goals(id INTEGER PRIMARY KEY,project INTEGER NOT NULL,case_id INTEGER NOT NULL,title TEXT NOT NULL,sender TEXT NOT NULL,due TEXT NOT NULL,amount TEXT,unit TEXT,document TEXT,baseline INTEGER NOT NULL,started TEXT NOT NULL,archived INTEGER DEFAULT 0);
CREATE INDEX IF NOT EXISTS follow_project ON follow_goals(project,archived);
"""


def parse(text, today=None):
    today = today or date.today()
    t = fold(text)
    cash = CASH_RE.search(text)
    due = None
    dates = [parse_day(d) for d in DATE_RE.findall(text)]
    if dates:
        due = dates[0]
    elif "jutr" in t:
        due = today + timedelta(days=1)
    else:
        for i, k in enumerate(
            ("poniedzial", "wtork", "srod", "czwart", "piat", "sobot", "niedziel")
        ):
            if k in t:
                due = today + timedelta(days=(i - today.weekday()) % 7)
                break
    doc = next(
        (
            k
            for k, pattern in (
                ("WZ", r"\bwz\b"),
                ("Faktura", r"faktur"),
                ("Zamówienie", r"zamowien"),
                ("Oferta", r"ofert"),
            )
            if re.search(pattern, t)
        ),
        None,
    )
    return dict(
        amount=str(number(cash["number"])) if cash else "",
        unit={"ZŁ": "PLN", "€": "EUR"}.get(cash["unit"].upper(), cash["unit"].upper())
        if cash
        else "PLN",
        document=doc or "",
        due=due,
    )


def create(store, p, c, title, sender, due, amount="", unit="PLN", document=""):
    cases.get(store.db, p, c)
    if not title.strip() or not (amount or document):
        raise ValueError("Wybierz kwotę do potwierdzenia lub dokument.")
    date.fromisoformat(due)
    if document and document not in cases.TYPES:
        raise ValueError("Nieznany dokument.")
    sender = parseaddr(sender)[1].lower().strip()
    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", sender):
        raise ValueError("Podaj adres osoby, od której oczekujesz odpowiedzi.")
    if amount:
        if not re.fullmatch(
            r"\d{1,12}(?:[.,]\d{1,2})?", amount.replace(" ", "")
        ) or unit not in ("PLN", "EUR", "USD"):
            raise ValueError("Sprawdź kwotę i walutę.")
        amount = str(Decimal(amount.replace(" ", "").replace(",", ".")))
    baseline = store.db.execute(
        "SELECT COALESCE(MAX(id),0) FROM sources WHERE project=?", (p,)
    ).fetchone()[0]
    with store.db:
        return store.db.execute(
            "INSERT INTO follow_goals(project,case_id,title,sender,due,amount,unit,document,baseline,started) VALUES(?,?,?,?,?,?,?,?,?,?)",
            (
                p,
                c,
                title.strip(),
                sender,
                due,
                amount,
                unit,
                document,
                baseline,
                datetime.now(timezone.utc).isoformat(),
            ),
        ).lastrowid


def _amounts(line):
    return {
        (
            number(m["number"]),
            {"ZŁ": "PLN", "€": "EUR"}.get(m["unit"].upper(), m["unit"].upper()),
        )
        for m in CASH_RE.finditer(line)
    }


def evaluate(store, p, goal):
    if goal["project"] != p:
        raise ValueError("Cel poza projektem.")
    case = cases.get(store.db, p, goal["case_id"])
    docs = cases.timeline(store, p, goal["case_id"])
    price = paper = None
    wanted = (Decimal(goal["amount"]), goal["unit"]) if goal["amount"] else None
    for doc in docs:
        if doc["id"] <= goal["baseline"] or doc["ext"] != ".eml":
            continue
        meta = doc["meta"]
        if (
            meta.get("automated")
            or parseaddr(meta.get("from", ""))[1].casefold() != goal["sender"]
        ):
            continue
        try:
            if datetime.fromisoformat(meta["date"]) < datetime.fromisoformat(
                goal["started"]
            ).replace(microsecond=0):
                continue
        except (KeyError, ValueError, TypeError):
            continue
        if store.db.execute(
            "SELECT 1 FROM office_origins WHERE sid=? AND active AND sent=1",
            (doc["id"],),
        ).fetchone():
            continue
        if wanted:
            for part in doc["parts"]:
                if part["label"] != "Treść wiadomości":
                    continue
                for line in authored(part["text"]).splitlines():
                    t = fold(line)
                    if re.search(r"\b(nie|jednak|zmian\w*|koryg\w*)\b", t) and (
                        "cen" in t or _amounts(line)
                    ):
                        price = None
                        continue
                    if "?" in line or re.search(
                        r"\b(jesli|jezeli|warunkowo|po potwierdzeniu|prosze)\b", t
                    ):
                        continue
                    if not re.search(
                        r"\b(potwierdzam[y]?|potwierdzamy|akceptuje|akceptujemy|zatwierdzam|zgadzam sie)\b",
                        t,
                    ):
                        continue
                    values = _amounts(line)
                    if values:
                        price = (
                            citation(doc, part, line) if values == {wanted} else None
                        )
                    elif re.search(r"cen[ae]|kwot[ae]|stawk[eę]", t) and preceding(
                        store, p, doc, wanted, goal["sender"]
                    ):
                        price = citation(doc, part, line)
        if goal["document"]:
            for part in doc["parts"]:
                if not part.get("attachment_hash"):
                    continue
                refs = {
                    m[1].upper()
                    for m in cases.REF.finditer(part["text"])
                    if not m[0].lower().startswith("ofert")
                }
                if refs and case["code"] not in refs:
                    continue
                ls = part["text"].strip().splitlines()
                if ls and re.match(cases.TYPES[goal["document"]], ls[0], re.I):
                    paper = citation(doc, part, ls[0])
                    break
    missing = []
    if wanted and not price:
        missing.append(
            "potwierdzenie ceny "
            + goal["amount"].replace(".", ",")
            + " "
            + goal["unit"]
        )
    if goal["document"] and not paper:
        missing.append("dokument " + goal["document"])
    return {"price": price, "paper": paper, "missing": missing, "complete": not missing}


def preceding(store, p, doc, wanted, sender):
    for origin in store.db.execute(
        "SELECT input,thread FROM office_origins WHERE sid=? AND active AND thread<>''",
        (doc["id"],),
    ):
        rows = store.db.execute(
            """SELECT o.sid,o.sent,s.meta FROM office_origins o JOIN sources s ON s.id=o.sid WHERE o.input=? AND o.thread=? AND o.active AND s.project=? AND o.sid<>?""",
            (*origin, p, doc["id"]),
        )
        prior = []
        for row in rows:
            meta = json.loads(row["meta"])
            stamp = meta.get("date", "")
            if stamp and stamp < doc["meta"]["date"]:
                prior.append((stamp, row["sid"], row["sent"]))
        if prior:
            _, sid, sent = max(prior)
            if sent:
                previous = store.source(sid)
                recipients = previous["meta"].get("to", "")
                if not recipients:
                    with (store.files / (previous["hash"] + previous["ext"])).open(
                        "rb"
                    ) as f:
                        recipients = (
                            BytesHeaderParser().parsebytes(f.read(65536)).get("To", "")
                        )
                if sender not in {a.casefold() for _, a in getaddresses([recipients])}:
                    continue
                if _amounts(authored(body(previous))) == {wanted}:
                    return True
    return False
