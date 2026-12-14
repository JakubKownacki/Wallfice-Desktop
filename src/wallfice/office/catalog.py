"""Local document index, source subscriptions and evidence records."""

import json
import re
from wallfice.domain.language import authored, fold, modality
from datetime import datetime
from pathlib import Path
from wallfice.domain.licences import explicit_dates
from wallfice.domain.offers import recognize
from wallfice.readers.ocr import source_label
from wallfice.domain.pdf_analysis import CASH_RE, DATE_RE, number, parse_day

SCHEMA = """
CREATE TABLE IF NOT EXISTS office_inputs(id INTEGER PRIMARY KEY AUTOINCREMENT,project INTEGER NOT NULL,kind TEXT NOT NULL,address TEXT NOT NULL,secret BLOB,paused INTEGER DEFAULT 0,status TEXT DEFAULT '',last_run TEXT DEFAULT '',epoch TEXT DEFAULT '',UNIQUE(project,kind,address));
CREATE TABLE IF NOT EXISTS office_origins(input INTEGER NOT NULL,item TEXT NOT NULL,stamp TEXT NOT NULL,sid INTEGER,thread TEXT DEFAULT '',sent INTEGER DEFAULT 0,active INTEGER DEFAULT 1,issue TEXT DEFAULT '',PRIMARY KEY(input,item));
CREATE INDEX IF NOT EXISTS office_origin_thread ON office_origins(input,thread,active);
CREATE INDEX IF NOT EXISTS office_origin_sid ON office_origins(sid,active);
CREATE TABLE IF NOT EXISTS office_docs(sid INTEGER PRIMARY KEY,project INTEGER NOT NULL,managed INTEGER DEFAULT 0,signals TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS office_docs_project ON office_docs(project);
CREATE TABLE IF NOT EXISTS office_pages(sid INTEGER NOT NULL,idx INTEGER NOT NULL,label TEXT NOT NULL,search TEXT NOT NULL,PRIMARY KEY(sid,idx));
CREATE TABLE IF NOT EXISTS office_dismiss(project INTEGER NOT NULL,fingerprint TEXT NOT NULL,PRIMARY KEY(project,fingerprint));
CREATE TABLE IF NOT EXISTS office_pending(input INTEGER,uid INTEGER,PRIMARY KEY(input,uid));
CREATE TABLE IF NOT EXISTS office_mail_state(input INTEGER PRIMARY KEY,epoch TEXT,high INTEGER,reconciled REAL,total INTEGER);
CREATE TABLE IF NOT EXISTS office_prefs(name TEXT PRIMARY KEY,value TEXT);
"""
ACTIVE = """(d.managed=0 OR EXISTS(SELECT 1 FROM office_origins o
    JOIN office_inputs i ON i.id=o.input WHERE o.sid=d.sid AND o.active=1 AND i.project=d.project))"""
ASK = re.compile(
    r"\b(prosz[ęeą]|czy mog|czy (?:pan|pani|państwo|moż)|potrzebuj(?:ę|emy)|daj znać|potwierdzisz|podeślij|prześlij|prosimy)\b|\?\s*$",
    re.I,
)
INV = re.compile(
    r"\b(?:faktura(?:\s+vat)?|faktury|invoice)\s*(?:nr\.?|numer|no\.?)?\s*[:#]?\s*([\w./-]*\d[\w./-]*)",
    re.I,
)
TOTAL = re.compile(
    r"\b(?:do zapłaty|razem brutto|kwota brutto|suma brutto|total due)\b", re.I
)
DUE = re.compile(r"\b(?:termin płatności|płatne do|zapłacić do|due date)\b", re.I)
ISSUED = re.compile(r"\b(?:data wystawienia|wystawiono|invoice date)\b", re.I)


def lines(parts):
    for idx, part in enumerate(parts):
        for line in part["text"].splitlines():
            if line.strip():
                yield idx, line.strip()


def records(doc):
    parts = [dict(p, text=authored(p["text"])) if p["label"]=="Treść wiadomości" else p for p in doc["parts"]]
    info = []
    # One attachment can contain a separate invoice or offer.
    groups = {}
    for idx, part in enumerate(parts):
        group = (part.get("attachment_hash", ""), part["label"].rpartition(" · ")[0])
        groups.setdefault(group, []).append(idx)
    for indices in groups.values():
        sub = [parts[i] for i in indices]
        listing = list(lines(sub))
        ids = {m[1].rstrip(".") for _, line in listing for m in INV.finditer(line)}
        for local_idx, line in listing:
            m = re.match(
                r"^(Termin (?:dostawy|odpowiedzi|złożenia ofert(?:y)?|realizacji)|Umowa (?:wygasa|ważna do))\s*[:–-]?\s*",
                line,
                re.I,
            )
            if (
                m
                and modality(line) != "Propozycja"
                and len(found := DATE_RE.findall(line[m.end() :])) == 1
                and (day := parse_day(found[0]))
            ):
                info.append(
                    dict(
                        kind="renew",
                        key=m[1],
                        date=day.isoformat(),
                        idx=indices[local_idx],
                        quote=line,
                    )
                )
        group_hash = parts[indices[0]].get("attachment_hash") or doc["hash"]
        if len(ids) == 1:
            amounts = []
            dates = {}
            issued = {}
            for i, line in listing:
                if TOTAL.search(line):
                    for m in CASH_RE.finditer(line):
                        amounts.append(
                            (
                                number(m["number"]),
                                {"ZŁ": "PLN", "€": "EUR"}.get(
                                    m["unit"].upper(), m["unit"].upper()
                                ),
                                i,
                                line,
                            )
                        )
                for regex, bucket in ((DUE, dates), (ISSUED, issued)):
                    if regex.search(line):
                        for m in DATE_RE.finditer(line):
                            if day := parse_day(m[0]):
                                bucket[day.isoformat()] = (indices[i], line)
            distinct = {(a, c) for a, c, _, _ in amounts}
            if len(distinct) == 1:
                a, c, i, q = amounts[0]
                info.append(
                    dict(
                        kind="invoice",
                        key=next(iter(ids)),
                        amount=str(a),
                        currency=c,
                        idx=indices[i],
                        quote=q,
                        due=next(iter(dates)) if len(dates) == 1 else "",
                        issued=next(iter(issued)) if len(issued) == 1 else "",
                        origin=group_hash,
                        paid=any(
                            re.search(
                                r"^\s*(?:status\s*[:–-]\s*)?(?:opłacona|zapłacono|zapłacona|paid)\s*[.!]?\s*$",
                                line,
                                re.I,
                            )
                            for _, line in listing
                        ),
                        due_evidence=next(iter(dates.values()))
                        if len(dates) == 1
                        else None,
                    )
                )
            else:
                i, q = next((i, line) for i, line in listing if INV.search(line))
                info.append(
                    dict(
                        kind="check",
                        key=next(iter(ids)),
                        idx=indices[i],
                        quote=q,
                        origin=group_hash,
                        why="Sprawdź kwotę brutto lub do zapłaty w oryginale.",
                    )
                )
        for i in indices:
            for word in dict.fromkeys(parts[i].get("uncertain_numbers", [])):
                line = next(
                    (line for line in parts[i]["text"].splitlines() if word in line), ""
                )
                if line and (
                    CASH_RE.search(line)
                    or DATE_RE.search(line)
                    or TOTAL.search(line)
                    or DUE.search(line)
                ):
                    info.append(
                        dict(
                            kind="check",
                            key=doc["name"],
                            idx=i,
                            quote=line,
                            why=f"OCR: sprawdź zapis „{word}” w oryginale.",
                        )
                    )
            if parts[i].get("ocr") in ("error", "empty"):
                info.append(
                    dict(
                        kind="check",
                        key=doc["name"],
                        idx=i,
                        quote=parts[i]["text"][:150] or "Brak tekstu na stronie",
                        why="Sprawdź obraz strony.",
                    )
                )
        for title, day, label, q in explicit_dates(sub):
            idx = next(
                n
                for n in indices
                if parts[n]["label"] == label and q in parts[n]["text"]
            )
            info.append(
                dict(kind="renew", key=title, date=day.isoformat(), idx=idx, quote=q)
            )
        fact = recognize(
            dict(
                doc,
                parts=sub,
                meta=doc["meta"]
                if not parts[indices[0]].get("attachment_hash")
                else {},
            )
        )
        if fact:
            info.append(dict(fact, kind="offer", idx=indices[fact["idx"]]))
    meta = doc["meta"]
    if doc["ext"] == ".eml":
        # Ignore quoted history, newsletters and automated notifications when suggesting replies.
        automated = meta.get("automated") or re.search(
            r"no-?reply|do-?not-?reply", meta.get("from", ""), re.I
        )
        for i, p in enumerate(parts):
            if automated or p["label"] != "Treść wiadomości":
                continue
            for line in p["text"].splitlines():
                line = line.strip()
                if re.match(
                    r"^(?:>|On .+ wrote:|W dniu .+|Od: |From: |--\s*$)", line, re.I
                ):
                    break
                if len(line) >= 9 and ASK.search(line):
                    info.append(
                        dict(
                            kind="reply",
                            key=meta.get("subject") or doc["name"],
                            idx=i,
                            quote=line[:500],
                            sender=meta.get("from", ""),
                            date=meta.get("date", ""),
                        )
                    )
                    break
    for signal in info:
        signal["label"] = source_label(parts[signal["idx"]])
        if signal.get("due_evidence"):
            signal["due_label"] = source_label(parts[signal["due_evidence"][0]])
    return info


def index_doc(db, p, sid, doc, managed=False):
    from .cases import discover
    from .memory import index_document

    db.execute("INSERT INTO desk_revisions VALUES(?,1) ON CONFLICT(sid) DO UPDATE SET rev=rev+1",(sid,))
    db.execute("DELETE FROM desk_notes WHERE sid=?",(sid,))
    db.execute("DELETE FROM desk_attempts WHERE sid=?",(sid,))
    discover(db, p, doc)
    db.execute("INSERT OR IGNORE INTO work_case_index VALUES(?)", (sid,))
    index_document(db, sid, doc)
    from . import project_facts
    project_facts.write(db, sid, doc)
    sig = records(doc)
    db.execute(
        """INSERT INTO office_docs VALUES(?,?,?,?) ON CONFLICT(sid) DO UPDATE SET signals=excluded.signals""",
        (sid, p, int(managed), json.dumps(sig, ensure_ascii=False)),
    )
    db.execute("DELETE FROM office_pages WHERE sid=?", (sid,))
    db.executemany(
        "INSERT INTO office_pages VALUES(?,?,?,?)",
        ((sid, i, x["label"], fold(x["text"])) for i, x in enumerate(doc["parts"])),
    )


def backfill(store, p, cancel):
    ids = store.db.execute(
        """SELECT id FROM sources WHERE project=? AND NOT EXISTS
                  (SELECT 1 FROM work_case_index WHERE sid=sources.id) ORDER BY id LIMIT 64""",
        (p,),
    ).fetchall()
    for row in ids:
        if cancel():
            break
        with store.db:
            doc = store.source(row[0])
            index_doc(store.db, p, row[0], doc)
    return len(ids) == 64


def subscribe(db, p, kind, address, secret=None):
    with db:
        return upsert_input(db, p, kind, address, secret)


def upsert_input(db, p, kind, address, secret=None):
    """Update an input inside the caller's transaction."""
    if kind == "folder":
        address = str(Path(address).resolve())
    else:
        address = address.strip().lower()
    db.execute(
        """INSERT INTO office_inputs(project,kind,address,secret) VALUES(?,?,?,?)
        ON CONFLICT(project,kind,address) DO UPDATE SET paused=0, secret=excluded.secret""",
        (p, kind, address, secret),
    )
    return db.execute(
        "SELECT id FROM office_inputs WHERE project=? AND kind=? AND address=?",
        (p, kind, address),
    ).fetchone()[0]


def attach(db, input_id, item, stamp, sid, thread="", sent=False, issue=""):
    with db:
        db.execute(
            """INSERT INTO office_origins(input,item,stamp,sid,thread,sent,issue) VALUES(?,?,?,?,?,?,?)
        ON CONFLICT(input,item) DO UPDATE SET stamp=excluded.stamp,sid=excluded.sid,thread=excluded.thread,
        sent=excluded.sent,issue=excluded.issue,active=1""",
            (input_id, item, stamp, sid, thread, int(sent), issue),
        )


def finish(db, i, status, *, success=False):
    with db:
        if success:
            db.execute("INSERT OR REPLACE INTO mail_success VALUES(?,?)", (i, datetime.now().astimezone().isoformat(timespec="seconds")))
        db.execute(
            "UPDATE office_inputs SET last_run=?,status=? WHERE id=?",
            (datetime.now().astimezone().isoformat(timespec="seconds"), status, i),
        )
