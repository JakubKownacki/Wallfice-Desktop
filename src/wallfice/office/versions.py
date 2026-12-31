"""Per-document recovery. Snapshots commit together with the corresponding draft."""
from io import BytesIO
from difflib import unified_diff
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS recent_work(
 seq INTEGER PRIMARY KEY AUTOINCREMENT,project INTEGER NOT NULL,kind TEXT NOT NULL,draft INTEGER NOT NULL,UNIQUE(project,kind,draft));
CREATE TRIGGER IF NOT EXISTS recent_edit AFTER INSERT ON editor_files BEGIN
 INSERT OR REPLACE INTO recent_work(project,kind,draft) VALUES(NEW.project,NEW.kind,NEW.id);
END;
CREATE TRIGGER IF NOT EXISTS recent_sheet AFTER INSERT ON sheet_drafts BEGIN
 INSERT OR REPLACE INTO recent_work(project,kind,draft) VALUES(NEW.project,'xlsx',NEW.id);
END;
CREATE TRIGGER IF NOT EXISTS recent_edit_update AFTER UPDATE OF revision ON editor_files BEGIN
 DELETE FROM recent_work WHERE project=NEW.project AND kind=NEW.kind AND draft=NEW.id;
 INSERT INTO recent_work(project,kind,draft) VALUES(NEW.project,NEW.kind,NEW.id);
END;
CREATE TRIGGER IF NOT EXISTS recent_sheet_update AFTER UPDATE OF revision ON sheet_drafts BEGIN
 DELETE FROM recent_work WHERE project=NEW.project AND kind='xlsx' AND draft=NEW.id;
 INSERT INTO recent_work(project,kind,draft) VALUES(NEW.project,'xlsx',NEW.id);
END;
CREATE TABLE IF NOT EXISTS file_versions(
 id INTEGER PRIMARY KEY,project INTEGER NOT NULL,kind TEXT NOT NULL,draft INTEGER NOT NULL,
 revision INTEGER NOT NULL,stamp TEXT NOT NULL DEFAULT (datetime('now','localtime')),
 data BLOB NOT NULL,state TEXT, UNIQUE(project,kind,draft,revision));
CREATE TABLE IF NOT EXISTS cost_links(
 project INTEGER,draft INTEGER,source_hash TEXT,PRIMARY KEY(project,draft,source_hash));
CREATE TABLE IF NOT EXISTS cost_indexed(project INTEGER,draft INTEGER,PRIMARY KEY(project,draft));
CREATE TABLE IF NOT EXISTS old_origins(project INTEGER,sid INTEGER,input INTEGER,item TEXT,
 PRIMARY KEY(project,sid,input,item));
CREATE TRIGGER IF NOT EXISTS save_origin BEFORE INSERT ON office_origins
BEGIN
 INSERT OR IGNORE INTO old_origins SELECT i.project,NEW.sid,i.id,NEW.item FROM office_inputs i
 WHERE i.id=NEW.input AND i.kind='folder' AND NEW.sid IS NOT NULL;
END;
CREATE TABLE IF NOT EXISTS quote_exports(project INTEGER, sheet INTEGER, document INTEGER,
 pdf INTEGER,mail BLOB,PRIMARY KEY(project,sheet));
CREATE TABLE IF NOT EXISTS alert_history(project INTEGER, fingerprint TEXT, PRIMARY KEY(project,fingerprint));
"""

def init(db):
    if db.execute("SELECT 1 FROM office_prefs WHERE name='recovery_schema_25'").fetchone() and db.execute(
            "SELECT 1 FROM sqlite_master WHERE name='recent_sheet_update'").fetchone():
        return
    db.executescript(SCHEMA)
    with db:
        if not db.execute("SELECT 1 FROM office_prefs WHERE name='origin_archive_25'").fetchone():
            db.execute("""INSERT OR IGNORE INTO old_origins SELECT i.project,o.sid,i.id,o.item
                FROM office_origins o JOIN office_inputs i ON i.id=o.input WHERE i.kind='folder' AND o.sid IS NOT NULL""")
            db.execute("INSERT OR IGNORE INTO office_prefs VALUES('origin_archive_25','1')")
        db.execute("INSERT OR IGNORE INTO office_prefs VALUES('recovery_schema_25','1')")

def remember(db, project, kind, draft, revision, data, state=None):
    key = (project, kind, draft)
    db.execute("""INSERT OR IGNORE INTO file_versions
        (project,kind,draft,revision,data,state) VALUES(?,?,?,?,?,?)""",
        (*key, revision, data, state))
    count = 0
    for index, row in enumerate(db.execute("""SELECT id,length(data)+COALESCE(length(state),0)
            FROM file_versions WHERE project=? AND kind=? AND draft=? ORDER BY id DESC""", key)):
        count += row[1]
        if index >= 12 or (index and count > 96 * 1024**2):
            db.execute("DELETE FROM file_versions WHERE project=? AND kind=? AND draft=? AND id<=?",
                       (*key, row[0]))
            break

def history(store, p, kind, draft):
    return store.db.execute("""SELECT id,revision,stamp FROM file_versions
          WHERE project=? AND kind=? AND draft=? ORDER BY id DESC""", (p,kind,draft)).fetchall()

def snapshot(store, p, kind, draft, version):
    row = store.db.execute("""SELECT data,state FROM file_versions WHERE project=? AND kind=?
        AND draft=? AND id=?""", (p,kind,draft,version)).fetchone()
    if not row:
        raise ValueError("Ta wersja jest już niedostępna.")
    return row

def copy_version(store, p, kind, draft, version, title):
    row = snapshot(store, p, kind, draft, version)
    title += " · odzyskana"
    if kind == "xlsx":
        from wallfice.sheets.workspace import Draft
        from wallfice.sheets.book import Book
        book = Book(row["data"], pending_state=True)
        book.restore(row["state"])
        buf = BytesIO()
        book._write(buf)
        result=Draft.create(store,p,title,buf.getvalue())
    else:
        from wallfice.editors.files import DocumentDraft
        result=DocumentDraft(store,p,kind,title,row["data"])
    with store.db:
        store.db.execute("INSERT OR IGNORE INTO artifact_evidence SELECT project,kind,?,sid FROM artifact_evidence WHERE project=? AND kind=? AND draft=?",(result.id,p,kind,draft))
    return result

def text_lines(kind, data, state=None):
    if kind == "docx":
        from docx import Document
        from docx.oxml.ns import qn
        doc = Document(BytesIO(data))
        for par in doc.element.body.iter(qn("w:p")):
            yield "".join(t.text or "" for t in par.iter(qn("w:t")))
    elif kind=="pptx":
        from .decks import load
        for i,s in enumerate(load(data).slides,1):
            yield f"Slajd {i}"
            for x in s.shapes:
                if x.has_text_frame:yield x.text
                elif x.has_chart:
                    for series in x.chart.series:yield str(series.values)
    elif kind == "pdf":
        from pypdf import PdfReader
        for i,page in enumerate(PdfReader(BytesIO(data)).pages,1):
            yield f"Strona {i}"
            yield from (page.extract_text() or "").splitlines()
    else:
        from wallfice.sheets.book import Book
        book = Book(data, pending_state=bool(state))
        if state:
            book.restore(state)
        for name, sheet in book.sheets.items():
            for addr in sorted(sheet.base.keys() | sheet.changes.keys()):
                typ,value = book.raw(name,addr)
                if typ != "blank":
                    yield f"{name} · {addr}   {value}"

def compare(kind, before, after):
    from itertools import islice
    def lines(args):
        result = list(islice(text_lines(kind,*args), 30001))
        if len(result) > 30000:
            raise ValueError("Porównanie obsługuje maksymalnie 30 000 wierszy tekstu lub komórek.")
        return result
    changes = unified_diff(lines(before), lines(after), "Wcześniejsza wersja", "Obecna wersja", n=1, lineterm="")
    output = list(islice(changes, 2001))
    if len(output) > 2000:
        output[-1] = "… pokazano pierwsze 2000 wierszy różnic."
    return "\n".join(output) or "Tekst i wartości są zgodne. Porównanie pomija formatowanie i grafikę."


def recent(store,p,limit=3):
    return store.db.execute("""WITH docs AS (
        SELECT id,kind,title,revision FROM editor_files WHERE project=?
        UNION ALL SELECT id,'xlsx',title,revision FROM sheet_drafts WHERE project=?)
        SELECT d.* FROM docs d LEFT JOIN recent_work r ON r.kind=d.kind AND r.draft=d.id AND r.project=?
        ORDER BY r.seq DESC,d.id DESC LIMIT ?""",(p,p,p,limit)).fetchall()
