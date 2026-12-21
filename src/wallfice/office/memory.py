"""Local, project-scoped search with stable page and attachment references."""

from dataclasses import dataclass
from datetime import datetime
import json
from pathlib import Path
import re

from wallfice.domain.language import fold
from wallfice.office.actions import Entry
from wallfice.office.catalog import ACTIVE
from wallfice.readers.ocr import source_label


SCHEMA = """
CREATE VIRTUAL TABLE IF NOT EXISTS memory_text USING fts5(filename,title,place,body);
CREATE TABLE IF NOT EXISTS memory_attachment(mail INTEGER,digest TEXT,PRIMARY KEY(mail,digest));
CREATE INDEX IF NOT EXISTS memory_digest ON memory_attachment(digest);
CREATE TABLE IF NOT EXISTS memory_name(id INTEGER PRIMARY KEY,input INTEGER,item TEXT,UNIQUE(input,item));
CREATE VIRTUAL TABLE IF NOT EXISTS memory_path USING fts5(path);
CREATE TRIGGER IF NOT EXISTS memory_name_added AFTER INSERT ON memory_name BEGIN
    INSERT INTO memory_path(rowid,path) VALUES(new.id,replace(replace(new.item,'ł','l'),'Ł','L'));
END;
CREATE TRIGGER IF NOT EXISTS memory_name_removed AFTER DELETE ON memory_name BEGIN
    DELETE FROM memory_path WHERE rowid=old.id;
END;
CREATE TRIGGER IF NOT EXISTS memory_origin_added AFTER INSERT ON office_origins
WHEN EXISTS(SELECT 1 FROM office_inputs WHERE id=new.input AND kind='folder') BEGIN
    INSERT OR IGNORE INTO memory_name(input,item) VALUES(new.input,new.item);
END;
CREATE TRIGGER IF NOT EXISTS memory_input_removed AFTER DELETE ON office_inputs BEGIN
    DELETE FROM memory_name WHERE input=old.id;
    DELETE FROM memory_walk WHERE input=old.id;
    DELETE FROM memory_dir WHERE input=old.id;
    DELETE FROM memory_queue WHERE input=old.id;
    DELETE FROM memory_seen WHERE input=old.id;
END;
CREATE TABLE IF NOT EXISTS memory_walk(input INTEGER PRIMARY KEY,errors INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS memory_dir(input INTEGER,item TEXT,PRIMARY KEY(input,item));
CREATE TABLE IF NOT EXISTS memory_queue(input INTEGER,item TEXT,PRIMARY KEY(input,item));
CREATE TABLE IF NOT EXISTS memory_seen(input INTEGER,item TEXT,PRIMARY KEY(input,item));
"""

# A source can have many spreadsheet rows. Keep its explicit FTS rowids stable across VACUUM.
SHIFT = 32


def index_document(db, sid, doc, replace=True):
    base = sid << SHIFT
    if replace:
        db.execute("DELETE FROM memory_text WHERE rowid BETWEEN ? AND ?", (base, base + (1 << SHIFT) - 1))
        db.execute("DELETE FROM memory_attachment WHERE mail=?", (sid,))
    meta = doc["meta"]
    filename = fold(doc["name"])
    title = fold(" ".join([meta.get("subject", ""), meta.get("from", ""), meta.get("to", "")]))
    parts = doc["parts"]
    db.executemany("INSERT INTO memory_text(rowid,filename,title,place,body) VALUES(?,?,?,?,?)", (
        (base + i, filename, title, fold(part["label"]), fold(part["text"])) for i, part in enumerate(parts)
    ))
    if not parts:
        db.execute("INSERT INTO memory_text(rowid,filename,title) VALUES(?,?,?)", (base, filename, title))
    if doc["ext"] == ".eml":
        db.executemany("INSERT INTO memory_attachment VALUES(?,?)", (
            (sid, digest) for digest in {p["attachment_hash"] for p in parts if p.get("attachment_hash")}
        ))


def migrate(db):
    db.executescript("BEGIN IMMEDIATE;\n" + SCHEMA)
    with db:
        if db.execute("PRAGMA user_version").fetchone()[0] >= 6:
            return
        for row in db.execute("SELECT id,name,ext,meta,parts FROM sources"):
            doc = dict(row, meta=json.loads(row["meta"]), parts=json.loads(row["parts"]))
            index_document(db, row["id"], doc, replace=False)
        db.execute("""INSERT OR IGNORE INTO memory_name(input,item)
            SELECT o.input,o.item FROM office_origins o JOIN office_inputs i ON i.id=o.input WHERE i.kind='folder'""")
        db.execute("PRAGMA user_version=6")


STOP = set("""gdzie jest sa mam znajde znalezc znajduje sie pokaz prosze wyszukaj znajdz szukaj odszukaj
    plik pliki pliku dokument dokumenty dokumentu mi moja moje moj mojej ostatni ostatnia ostatnie ostatniej
    najnowszy najnowsza najnowsze najnowszej najnowszego ostatniego wersja wersje wersji czy dla za na
    do z w ze o od i a u ten ta te to ktory ktora ktore dotyczacy dotyczaca dotyczace mail maila
    maile email emaila wiadomosc wiadomosci""".split())
LATEST = re.compile(r"\b(?:ostatn|najnowsz)\w*")
MAIL = re.compile(r"\b(?:e-?mail(?:a|e)?|mail(?:a|e)?|wiadomosc(?:i)?)\b")
LOOKUP = re.compile(r"^(?:gdzie (?:jest|sa|znajde|znajduj)|(?:znajdz|odszukaj|wyszukaj) (?:plik|dokument|mail|wiadomosc))")


def lookup(query):
    return bool(LOOKUP.match(fold(query.strip())))


def tokens(query):
    words = re.findall(r"[^\W_]+", fold(query).replace("e-mail", "email"), re.UNICODE)
    result = []
    for word in words:
        if word in STOP:
            continue
        if word.isalpha() and len(word) >= 5:
            for ending in ("ami", "ach", "owi", "ow", "ie", "ej", "em", "om", "a", "e", "u", "y", "i"):
                if word.endswith(ending) and len(word) - len(ending) >= 4:
                    word = word[:-len(ending)]
                    break
        if word not in result:
            result.append(word)
    return result[:16]


@dataclass(frozen=True)
class Hit:
    sid: int
    idx: int
    name: str
    label: str
    location: str
    date: str
    digest: str
    ext: str


def payment_request(query):
    """Polish payment paraphrases. Never drop a counterparty or arbitrary qualifier."""
    text = fold(query.lower()).strip(" ?.!")
    match = re.fullmatch(
        r"(?:(?:znajdz|pokaz|wyszukaj)(?: mi)? )?(?:umow[aeiy]|kontrakt|faktur[aeiy])"
        r"(?:,? (?:w ktorej|w ktorym) (?:byla mowa|pisano|jest mowa))?"
        r" (?:o |na |z |za )?(?:platnosc\w*|zaplat\w*|kwot\w*|naleznosc\w*)"
        r"(?: (?:w wysokosci|na kwote))? (\d{1,3}(?:[ \xa0]\d{3})+|\d{1,9}) (?:zl|pln)", text)
    if not match:
        return None
    return text, re.sub(r"\s", "", match.group(1))


def payment_expression(query):
    request = payment_request(query)
    if not request:
        return None
    text, number = request
    value = f'"{number}"'
    if len(number)>3:
        value = '('+value+' OR "'+format(int(number),",").replace(","," ")+'")'
    kind = '"faktur"*' if "faktur" in text else '("umow"* OR "kontrakt"*)'
    return kind+' AND ("platn"* OR "zaplat"* OR "kwot"* OR "nalezn"* OR "wynagrodzen"*) AND '+value+' AND ("zl" OR "pln")'


def search(db, project, query, limit=60):
    terms = tokens(query)
    if not terms:
        return []
    expr = " AND ".join('"' + word + '"' + ('*' if len(word) > 2 and not word.isdigit() else '') for word in terms)
    expr = payment_expression(query) or expr
    order = "stamp DESC NULLS LAST, score" if LATEST.search(fold(query)) else "score, stamp DESC NULLS LAST"
    mail_only = bool(MAIL.search(fold(query)))
    # Match every significant term. A single hit per document opens its best page.
    # A renamed copy has its own searchable path; its origin must still be active.
    sql = f"""
        WITH hits AS MATERIALIZED (
            SELECT rowid >> 32 sid,rowid & 4294967295 idx,bm25(memory_text,1,2,3,8) score,NULL origin
            FROM memory_text WHERE memory_text MATCH ?
            UNION ALL
            SELECT o.sid,0,0.0,n.id FROM memory_path
              JOIN memory_name n ON n.id=memory_path.rowid
              JOIN office_origins o ON o.input=n.input AND o.item=n.item
              JOIN office_inputs i ON i.id=n.input
              WHERE memory_path MATCH ? AND i.project=? AND o.active AND o.sid IS NOT NULL
        ), scoped AS MATERIALIZED (
            SELECT h.*,s.name,s.ext,s.hash,s.meta,
                row_number() OVER(PARTITION BY h.sid ORDER BY h.score,h.idx) choice
            FROM hits h JOIN sources s ON s.id=h.sid JOIN office_docs d ON d.sid=h.sid
            WHERE s.project=? AND {ACTIVE} AND (?=0 OR s.ext='.eml')
              AND (d.managed=0 OR h.origin IS NOT NULL OR EXISTS(
                  SELECT 1 FROM office_origins o JOIN office_inputs i ON i.id=o.input
                  WHERE o.sid=s.id AND o.active AND i.project=d.project AND (i.kind<>'folder' OR
                    o.item=s.name OR substr(replace(o.item,char(92),'/'),-length(s.name)-1)='/'||s.name))
                OR (h.sid << 32) + h.idx IN (SELECT rowid FROM memory_text WHERE memory_text MATCH ?))
        ), folders AS (
            SELECT o.sid,i.address,o.item,CAST(o.stamp AS INTEGER)/1.0e9 modified,
                row_number() OVER(PARTITION BY o.sid ORDER BY
                  EXISTS(SELECT 1 FROM hits h JOIN memory_name n ON n.id=h.origin
                         WHERE h.origin IS NOT NULL AND h.sid=o.sid AND n.input=o.input AND n.item=o.item) DESC,
                  CAST(o.stamp AS INTEGER) DESC,i.id,o.item) chosen
            FROM (SELECT DISTINCT sid FROM scoped) h JOIN office_origins o ON o.sid=h.sid AND o.active
              JOIN office_inputs i ON i.id=o.input AND i.kind='folder' AND i.project=?
        ), docs AS (
            SELECT s.*,p.label,f.address,f.item,
                json_extract(s.meta,'$.date') mail_date,
                coalesce(unixepoch(json_extract(s.meta,'$.date')), f.modified,
                         json_extract(s.meta,'$.file_modified')) stamp
            FROM scoped s LEFT JOIN folders f ON f.sid=s.sid AND f.chosen=1
              LEFT JOIN office_pages p ON p.sid=s.sid AND p.idx=s.idx
            WHERE s.choice=1
        )
        SELECT * FROM docs d WHERE ? OR d.ext<>'.eml' OR NOT EXISTS(
            SELECT 1 FROM memory_attachment a JOIN docs file ON file.hash=a.digest AND file.ext<>'.eml'
            WHERE a.mail=d.sid AND d.label LIKE '% · %'
              AND a.digest=json_extract((SELECT parts FROM sources WHERE id=d.sid),'$['||d.idx||'].attachment_hash'))
        ORDER BY {order},name,sid LIMIT ?
    """
    hits = []
    body_query = "{title place body} : (" + expr + ")"
    for r in db.execute(sql, (expr, expr, project, project, mail_only, body_query, project, mail_only, limit)):
        path = str(Path(r["address"]) / r["item"]) if r["address"] else ""
        name = Path(path).name if path else r["name"]
        location = path or ("Poczta projektu" if r["ext"] == ".eml" else "Archiwum projektu")
        date = "Brak daty"
        if r["stamp"] is not None:
            try:
                date = ("Wysłano " if r["mail_date"] else "Zmieniono ") + datetime.fromtimestamp(r["stamp"]).strftime("%d.%m.%Y %H:%M")
            except (OverflowError, OSError, ValueError):
                pass
        hits.append(Hit(r["sid"], r["idx"], name, r["label"] or "Nazwa pliku", location, date, r["hash"], r["ext"]))
    return hits


def evidence(store, hit, query):
    src = store.source(hit.sid)
    if not src or hit.idx >= len(src["parts"]):
        return None
    part = src["parts"][hit.idx]
    terms = tokens(query)
    text = part["text"]
    # A heading can score higher than a spaced currency amount in the OCR text.
    request = payment_request(query)
    if request:
        number = request[1]
        # Compare whole amounts, including Polish thousands separators. A nearby
        # reference number, 2500,50 or 12 500 must not stand in for 2500 PLN.
        for match in re.finditer(
            r"(?<![\d,.])(?P<amount>\d{1,3}(?:[ \u00a0\u202f]\d{3})+|\d+)"
            r"(?:[,.]00)?[ \t\u00a0\u202f]*(?:PLN|z[łl])\b", text, re.I
        ):
            if re.sub(r"\s", "", match["amount"]) != number:
                continue
            start = max(text.rfind("\n", 0, match.start()) + 1, match.start() - 85)
            quote = text[start:start + 200].split("\n", 1)[0].strip()
            return Entry(hit.sid, hit.idx, hit.name, source_label(part), quote, [])
    # Prefer the line containing the most distinct query words.
    def overlap(line):
        normalized = fold(line)
        return sum(t in normalized for t in terms)

    line = max(text.splitlines(), key=overlap, default="")
    normalized = fold(line)
    pos = min((normalized.find(t) for t in terms if t in normalized), default=0)
    quote = line[max(pos - 45, 0):max(pos - 45, 0) + 200]
    return Entry(hit.sid, hit.idx, hit.name, source_label(part), quote, [])


def related(db, project, digest):
    return list(db.execute(f"""
        SELECT s.id,s.name,coalesce(nullif(json_extract(s.meta,'$.subject'),''),s.name) subject,
               json_extract(s.meta,'$.from') sender
        FROM memory_attachment a JOIN sources s ON s.id=a.mail JOIN office_docs d ON d.sid=s.id
        WHERE a.digest=? AND d.project=? AND {ACTIVE} ORDER BY json_extract(s.meta,'$.date') DESC,s.id
    """, (digest, project)))
