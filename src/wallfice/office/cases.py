"""Case timeline, explicit document links, checklist and dated decisions."""

import getpass
import json
import re
from datetime import datetime
from .catalog import ACTIVE, fold

SCHEMA = """
CREATE TABLE IF NOT EXISTS work_case_index(sid INTEGER PRIMARY KEY);
CREATE TABLE IF NOT EXISTS work_cases(id INTEGER PRIMARY KEY,project INTEGER NOT NULL,title TEXT NOT NULL,code TEXT NOT NULL,requirements TEXT NOT NULL,created TEXT NOT NULL,UNIQUE(project,code));
CREATE TABLE IF NOT EXISTS work_links(case_id INTEGER,sid INTEGER,active INTEGER NOT NULL,PRIMARY KEY(case_id,sid));
CREATE TABLE IF NOT EXISTS work_decisions(id INTEGER PRIMARY KEY,case_id INTEGER NOT NULL,field TEXT NOT NULL,value TEXT NOT NULL,sid INTEGER NOT NULL,idx INTEGER NOT NULL,quote TEXT NOT NULL,author TEXT NOT NULL,stamp TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS work_states(project INTEGER,fingerprint TEXT,action TEXT NOT NULL,until_day TEXT,reason TEXT,PRIMARY KEY(project,fingerprint));
CREATE TABLE IF NOT EXISTS work_reports(id INTEGER PRIMARY KEY,project INTEGER NOT NULL,name TEXT NOT NULL,topic TEXT NOT NULL,first_month TEXT NOT NULL,folder TEXT NOT NULL,enabled INTEGER DEFAULT 1,UNIQUE(project,name));
CREATE TABLE IF NOT EXISTS work_runs(report INTEGER,month TEXT,path TEXT,ids TEXT,PRIMARY KEY(report,month));
CREATE TABLE IF NOT EXISTS work_oauth(input INTEGER PRIMARY KEY,params TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS work_api_queue(input INTEGER,msg TEXT,PRIMARY KEY(input,msg));
CREATE TABLE IF NOT EXISTS work_api_state(input INTEGER PRIMARY KEY,stage TEXT,cursor TEXT,history TEXT,generation INTEGER);
CREATE TABLE IF NOT EXISTS work_api_seen(input INTEGER,msg TEXT,generation INTEGER,PRIMARY KEY(input,msg));
"""
REF = re.compile(
    r"\b(?:ofert[ayę]|zleceni[aeu]|zamówieni[aeu]|spraw[ay])\s*(?:nr\.?|numer)?\s*[:#]?\s*([A-Z0-9]{1,14}(?:[-/][A-Z0-9]{1,14})+)\b",
    re.I,
)
TYPES = {
    "Zamówienie": r"\b(?:zamówienie|potwierdzenie zamówienia)\b",
    "WZ": r"\b(?:WZ(?:\s+(?:nr\.?\s*)?[\w/-]*\d[\w/-]*)|wydanie zewnętrzne)\b",
    "Faktura": r"\b(?:faktura|invoice)\b",
    "Oferta": r"\boferta\b",
}
DEFAULT = ("Zamówienie", "WZ", "Faktura")


def stamp():
    return datetime.now().astimezone().isoformat(timespec="seconds")


def create(db, p, title, code, requirements=DEFAULT):
    code = code.strip().upper()
    title = title.strip()
    if not title or not code or len(code) > 100:
        raise ValueError("Podaj nazwę i oznaczenie sprawy.")
    if any(v not in TYPES for v in requirements):
        raise ValueError("Nieznany rodzaj dokumentu.")
    cur = db.execute(
        "INSERT INTO work_cases(project,title,code,requirements,created) VALUES(?,?,?,?,?)",
        (p, title, code, json.dumps(list(requirements)), stamp()),
    )
    return cur.lastrowid


def discover(db, p, doc):
    # Avoid merging on a common company name or the word 'dostawa'.
    texts = [
        doc["meta"].get("subject", ""),
        doc["name"],
        *(v["text"] for v in doc["parts"]),
    ]
    refs = {
        m[1].upper()
        for t in texts
        for m in REF.finditer(t)
        if any(c.isdigit() for c in m[1])
    }
    for ref in sorted(refs):
        if not db.execute(
            "SELECT 1 FROM work_cases WHERE project=? AND code=?", (p, ref)
        ).fetchone():
            create(db, p, "Sprawa " + ref, ref)


def get(db, p, c):
    row = db.execute(
        "SELECT * FROM work_cases WHERE id=? AND project=?", (c, p)
    ).fetchone()
    if not row:
        raise ValueError("Sprawa poza projektem.")
    return row


def list_cases(db, p):
    return db.execute(
        "SELECT * FROM work_cases WHERE project=? ORDER BY title,id", (p,)
    ).fetchall()


def scoped(store, p, sid):
    src = store.source(sid)
    if not src or src["project"] != p:
        raise ValueError("Dokument poza projektem.")
    return src


def link(store, p, c, sid, active):
    get(store.db, p, c)
    scoped(store, p, sid)
    with store.db:
        store.db.execute(
            "INSERT OR REPLACE INTO work_links VALUES(?,?,?)", (c, sid, int(active))
        )


def requirements(db, p, c, items):
    get(db, p, c)
    if any(v not in TYPES for v in items):
        raise ValueError("Nieznany rodzaj dokumentu.")
    with db:
        db.execute(
            "UPDATE work_cases SET requirements=? WHERE id=?",
            (json.dumps(list(items)), c),
        )


def timeline(store, p, c):
    case = get(store.db, p, c)
    code = fold(case["code"])
    # The search index narrows candidates, exact token boundaries protect similarly numbered jobs.
    boundary = re.compile(r"(?<![\w/-])" + re.escape(code) + r"(?![\w/-])")
    rows = store.db.execute(
        f"""SELECT s.id,s.name,s.meta,l.active FROM office_docs d JOIN sources s ON s.id=d.sid
       LEFT JOIN work_links l ON l.sid=s.id AND l.case_id=? WHERE d.project=? AND COALESCE(l.active,1)=1 AND
       (l.active=1 OR ({ACTIVE} AND (instr(lower(s.name),?)>0 OR instr(lower(s.meta),?)>0 OR EXISTS
       (SELECT 1 FROM office_pages pg WHERE pg.sid=s.id AND instr(pg.search,?)>0)))) ORDER BY s.id""",
        (c, p, code, code, code),
    )
    docs = []
    for r in rows:
        src = store.source(r["id"])
        texts = [
            src["meta"].get("subject", ""),
            src["name"],
            *(x["text"] for x in src["parts"]),
        ]
        if r["active"] == 1 or any(boundary.search(fold(t)) for t in texts):
            docs.append(src)
    anchors = [d["id"] for d in docs if d["ext"] == ".eml"]
    seen = {d["id"] for d in docs}
    for sid in anchors:
        related = store.db.execute(
            """SELECT DISTINCT b.sid FROM office_origins a JOIN office_origins b
            ON a.input=b.input AND a.thread=b.thread JOIN office_inputs i ON i.id=a.input
            LEFT JOIN work_links l ON l.case_id=? AND l.sid=b.sid
            WHERE i.project=? AND a.sid=? AND a.thread<>'' AND a.active AND b.active AND COALESCE(l.active,1)=1""",
            (c, p, sid),
        )
        for row in related:
            if row[0] and row[0] not in seen:
                candidate = scoped(store, p, row[0])
                refs = {
                    m[1].upper()
                    for part in candidate["parts"]
                    for m in REF.finditer(part["text"])
                    if any(x.isdigit() for x in m[1])
                }
                if not refs or case["code"] in refs:
                    docs.append(candidate)
                    seen.add(row[0])
    from .delivery_work import apply_fragments
    docs = apply_fragments(store, p, c, docs)
    return sorted(docs, key=lambda d: (d["meta"].get("date", ""), d["id"]))


def evidence(doc, idx, q):
    part = doc["parts"][idx]
    return dict(sid=doc["id"], idx=idx, label=part["label"], name=doc["name"], quote=q)


def details(store, p, c):
    case = get(store.db, p, c)
    docs = timeline(store, p, c)
    found = {}
    fields = {}
    events = []
    for src in docs:
        for i, part in enumerate(src["parts"]):
            text = part["text"]
            lines = [l.strip() for l in text.splitlines() if l.strip()]
            for kind, pattern in TYPES.items():
                # A request for missing paperwork is not the paperwork itself.
                if src["ext"] == ".eml" and not part.get("attachment_hash"):
                    continue
                q = next(
                    (
                        l
                        for l in lines[:1]
                        if re.match(
                            r"^(?:(?:.{1,55}?)\s*\|\s*)?(?:" + pattern + r")", l, re.I
                        )
                    ),
                    None,
                )
                if q:
                    found.setdefault(kind, evidence(src, i, q))
        record = store.db.execute(
            "SELECT signals FROM office_docs WHERE sid=?", (src["id"],)
        ).fetchone()
        for sig in json.loads(record[0]) if record else []:
            if src.get("split") and not any(sig.get("quote") and sig["quote"] in x["text"] for x in src["parts"]):
                continue
            kind = sig["kind"]
            if kind == "offer":
                key = "Cena " + sig["key"]
                value = (
                    sig["price"]
                    + " PLN"
                    + (" / " + sig["period"] if sig["period"] else "")
                )
            elif kind == "renew":
                key = sig["key"].capitalize()
                value = sig["date"]
            elif kind == "invoice" and sig["due_evidence"]:
                key = "Termin płatności " + sig["key"]
                value = sig["due"]
                idx, q = sig["due_evidence"]
                fact = dict(evidence(src, idx, q), value=value)
                fields.setdefault(key, []).append(fact)
                continue
            else:
                continue
            fields.setdefault(key, []).append(
                dict(evidence(src, sig["idx"], sig["quote"]), value=value)
            )
        ev = next(
            (
                (i, x["text"].splitlines()[0][:240])
                for i, x in enumerate(src["parts"])
                if x["text"].strip()
            ),
            None,
        )
        if ev:
            events.append(dict(evidence(src, *ev), date=src["meta"].get("date", "")))
    audit = [
        dict(r)
        for r in store.db.execute(
            "SELECT * FROM work_decisions WHERE case_id=? ORDER BY id DESC", (c,)
        )
    ]
    choices = {}
    for d in audit:
        choices.setdefault(d["field"], d)
    question = ""
    mails = [d for d in docs if d["ext"] == ".eml"]
    if mails:
        last = mails[-1]
        outgoing = store.db.execute(
            "SELECT 1 FROM office_origins WHERE sid=? AND active AND sent=1",
            (last["id"],),
        ).fetchone()
        record = store.db.execute(
            "SELECT signals FROM office_docs WHERE sid=?", (last["id"],)
        ).fetchone()
        if record and not outgoing:
            question = next(
                (
                    sig["quote"]
                    for sig in json.loads(record[0])
                    if sig["kind"] == "reply" and (not last.get("split") or any(sig["quote"] in part["text"] for part in last["parts"]))
                ),
                "",
            )
    return dict(
        question=question,
        case=dict(case),
        docs=docs,
        events=events,
        found=found,
        missing=[k for k in json.loads(case["requirements"]) if k not in found],
        fields=fields,
        choices=choices,
        audit=audit,
    )


def decide(store, p, c, field, fact, value=None):
    info = details(store, p, c)
    if not any(
        all(f.get(k) == fact.get(k) for k in ("sid", "idx", "quote", "value"))
        for f in info["fields"].get(field, [])
    ):
        raise ValueError("Źródło zmieniło się. Odśwież sprawę.")
    value = (fact["value"] if value is None else value).strip()
    if not value:
        raise ValueError("Wpisz ustaloną wartość.")
    with store.db:
        store.db.execute(
            "INSERT INTO work_decisions(case_id,field,value,sid,idx,quote,author,stamp) VALUES(?,?,?,?,?,?,?,?)",
            (
                c,
                field,
                value,
                fact["sid"],
                fact["idx"],
                fact["quote"],
                getpass.getuser(),
                stamp(),
            ),
        )
