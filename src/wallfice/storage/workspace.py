from contextlib import nullcontext
from hashlib import sha256
import json
import os
import sqlite3
import tempfile
from datetime import datetime, timedelta
from pathlib import Path
from wallfice import PROFILE_FOLDER

from wallfice.domain.licences import LEGACY_KINDS, project_dates
from wallfice.domain.offers import amount, recognize


from wallfice.office.catalog import ACTIVE, SCHEMA, index_doc
from wallfice.office import project_facts
from wallfice.readers.files import file_bytes, read_bytes
from wallfice.readers.ocr import needs_ocr, scan_part


SCHEMA_VERSION = 11


def default_home():
    return Path(
        os.environ.get("WALLFICE_HOME")
        or (
            Path(os.environ.get("LOCALAPPDATA") or Path.home() / ".local/share")
            / PROFILE_FOLDER
        )
    )


def dump(o):
    return json.dumps(o, ensure_ascii=False)


class Workspace:
    def __init__(self, home):
        self.home = Path(home)
        self.files = self.home / "sources"
        self.files.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(self.home / "workspace.sqlite", timeout=10)
        self.db.row_factory = sqlite3.Row
        version = self.db.execute("PRAGMA user_version").fetchone()[0]
        if version > SCHEMA_VERSION:
            self.db.close()
            raise ValueError("Baza wymaga nowszej wersji Wallfice.")
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS projects(id INTEGER PRIMARY KEY,name TEXT NOT NULL,unit INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS sources(id INTEGER PRIMARY KEY,project INTEGER,hash TEXT,name TEXT,ext TEXT,meta TEXT,parts TEXT,UNIQUE(project,hash));
        CREATE TABLE IF NOT EXISTS offers(project INTEGER,code TEXT,data TEXT,PRIMARY KEY(project,code));
        CREATE TABLE IF NOT EXISTS history(id INTEGER PRIMARY KEY,project INTEGER,code TEXT,before TEXT,after TEXT,label TEXT,stamp TEXT,undone INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS reminders(id INTEGER PRIMARY KEY,project INTEGER,title TEXT,day TEXT);
        CREATE TABLE IF NOT EXISTS reminder_sources(reminder INTEGER PRIMARY KEY,source INTEGER NOT NULL,part TEXT NOT NULL,quote TEXT NOT NULL);
        CREATE INDEX IF NOT EXISTS reminders_by_day ON reminders(project,day);
        CREATE INDEX IF NOT EXISTS project_history ON history(project,id);
        """)

        from wallfice.office.cases import SCHEMA as CASE_SCHEMA
        from wallfice.office.maildesk import SCHEMA as DESK_SCHEMA
        from wallfice.office.goals import SCHEMA as GOAL_SCHEMA

        from wallfice.office.mail_retention import SCHEMA as RETENTION_SCHEMA
        self.db.executescript(RETENTION_SCHEMA + SCHEMA + CASE_SCHEMA + DESK_SCHEMA + GOAL_SCHEMA + project_facts.SCHEMA)
        if version < 3:
            with self.db:
                self.db.execute(
                    "CREATE TABLE IF NOT EXISTS comparison_options(project INTEGER PRIMARY KEY, data TEXT NOT NULL)"
                )
                self.db.execute("PRAGMA user_version=3")

        if version < 4:
            # One transaction, including the version marker. No source or draft is rewritten.
            self.db.executescript("""
            BEGIN IMMEDIATE;
            CREATE TABLE IF NOT EXISTS today_decision(decision INTEGER PRIMARY KEY, through_sid INTEGER NOT NULL);
            INSERT OR IGNORE INTO today_decision SELECT d.id,coalesce(max(s.id),0) FROM work_decisions d JOIN work_cases c ON c.id=d.case_id LEFT JOIN sources s ON s.project=c.project GROUP BY d.id;
            CREATE TRIGGER IF NOT EXISTS today_choice AFTER INSERT ON work_decisions BEGIN
                INSERT INTO today_decision SELECT new.id,coalesce(max(s.id),0) FROM sources s JOIN work_cases c ON c.project=s.project WHERE c.id=new.case_id;
            END;
            CREATE TABLE IF NOT EXISTS today_visits(project INTEGER PRIMARY KEY,watermark INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS today_import(sid INTEGER PRIMARY KEY,stamp TEXT NOT NULL);
            CREATE TRIGGER IF NOT EXISTS today_source_added AFTER INSERT ON sources BEGIN
                INSERT INTO today_import VALUES(new.id,strftime('%d.%m.%Y','now','localtime'));
            END;
            CREATE TABLE IF NOT EXISTS mail_success(input INTEGER PRIMARY KEY,stamp TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS style_reset(project INTEGER PRIMARY KEY,through_sid INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS thread_edits(project INTEGER,account INTEGER,thread TEXT,
                sid INTEGER NOT NULL,draft TEXT NOT NULL,PRIMARY KEY(project,account,thread));
            CREATE TABLE IF NOT EXISTS local_drafts(project INTEGER,slot TEXT,signature TEXT,draft TEXT,PRIMARY KEY(project,slot));
            INSERT OR IGNORE INTO mail_success SELECT id,last_run FROM office_inputs
                WHERE kind IN ('google','gmail') AND (status LIKE 'Połączono z Google.%' OR status LIKE 'Wiadomości w folderze Wszystkie:%');
            UPDATE desk_options SET style=0;
            PRAGMA user_version=4;
            COMMIT;
            """)

        if version < 5:
            from wallfice.office.delivery import SCHEMA as DELIVERY_SCHEMA
            self.db.executescript("BEGIN IMMEDIATE;\n" + DELIVERY_SCHEMA + "\nPRAGMA user_version=5; COMMIT;")

        if version < 6:
            from wallfice.office.memory import migrate
            migrate(self.db)
        if version < 7:
            from wallfice.office.automation import SCHEMA as AUTOMATION_SCHEMA
            self.db.executescript("BEGIN IMMEDIATE;\n" + AUTOMATION_SCHEMA + "\nPRAGMA user_version=7; COMMIT;")

        if version < 8:
            from wallfice.sheets.estimate import SCHEMA as SHEET_SCHEMA
            self.db.executescript("BEGIN IMMEDIATE;\n" + SHEET_SCHEMA + "\nPRAGMA user_version=8; COMMIT;")

        if version < 9:
            from wallfice.editors.files import SCHEMA as EDITOR_SCHEMA
            self.db.executescript("BEGIN IMMEDIATE;\n" + EDITOR_SCHEMA + "\nPRAGMA user_version=9; COMMIT;")

        if version < 10:
            from wallfice.office.inbox import SCHEMA as INBOX_SCHEMA
            self.db.executescript("BEGIN IMMEDIATE;\n" + INBOX_SCHEMA + "\nPRAGMA user_version=10; COMMIT;")

        if version < 11:
            from wallfice.office.organizer import SCHEMA as SORT_SCHEMA
            self.db.executescript("BEGIN IMMEDIATE;\n" + SORT_SCHEMA + "\nPRAGMA user_version=11; COMMIT;")

        from wallfice.office import versions
        versions.init(self.db)
        from wallfice.office import hub
        hub.init(self.db)

    def comparison_options(self, p):
        r = self.db.execute(
            "SELECT data FROM comparison_options WHERE project=?", (p,)
        ).fetchone()
        return json.loads(r[0]) if r else {}

    def put_options(self, p, options):
        self.db.execute(
            "INSERT INTO comparison_options VALUES(?,?) ON CONFLICT(project) DO UPDATE SET data=excluded.data",
            (p, dump(options)),
        )

    def review_import(self, p, enabled):
        with self.db:
            self.put_options(p, dict(self.comparison_options(p), review_import=enabled))

    def projects(self):
        return list(self.db.execute("SELECT * FROM projects ORDER BY id"))

    def new_project(self, name):
        with self.db:
            return self.db.execute(
                "INSERT INTO projects(name) VALUES(?)", (name,)
            ).lastrowid

    def sources(self, p):
        return list(
            self.db.execute(
                "SELECT id,name,ext FROM sources WHERE project=? ORDER BY id", (p,)
            )
        )

    def source(self, s):
        r = self.db.execute("SELECT * FROM sources WHERE id=?", (s,)).fetchone()
        return (
            dict(r, parts=json.loads(r["parts"]), meta=json.loads(r["meta"]))
            if r
            else None
        )

    def rows(self, p):
        return [
            json.loads(r[0])
            for r in self.db.execute(
                "SELECT data FROM offers WHERE project=? ORDER BY code", (p,)
            )
        ]

    def row(self, p, k):
        r = self.db.execute(
            "SELECT data FROM offers WHERE project=? AND code=?", (p, k)
        ).fetchone()
        return json.loads(r[0]) if r else None

    def write(self, p, k, row):
        if row is None:
            self.db.execute("DELETE FROM offers WHERE project=? AND code=?", (p, k))
        else:
            self.db.execute(
                "INSERT INTO offers VALUES(?,?,?) ON CONFLICT(project,code) DO UPDATE SET data=excluded.data",
                (p, k, dump(row)),
            )

    def change(self, p, k, row, label):
        before = self.row(p, k)
        if before == row:
            return
        self.write(p, k, row)
        self.db.execute(
            "INSERT INTO history(project,code,before,after,label,stamp) VALUES(?,?,?,?,?,?)",
            (
                p,
                k,
                dump(before),
                dump(row),
                label,
                datetime.now().isoformat(timespec="seconds"),
            ),
        )

    def apply(self, p, sid, fact, approved=False):
        k = fact["key"]
        old = self.row(p, k)
        if old and old.get("ai") and not approved:
            return False
        if old and not approved:
            if old["correction"] and not fact["correction"]:
                return False
            if (
                old["correction"]
                and fact["correction"]
                and (not fact["date"] or fact["date"] <= old["date"])
            ):
                return False
            if not fact["correction"]:
                return False
        row = dict(fact, sid=sid, locked=old["locked"].copy() if old else [])
        if old:
            for field in row["locked"]:
                row[field] = old[field]
            if row["seats"] is None:
                row["seats"] = old["seats"]
        self.change(p, k, row, "Korekta ceny" if old else "Dodano ofertę")
        return True

    def import_path(
        self,
        project,
        path,
        *,
        retry=False,
        name=None,
        progress=None,
        cancel=None,
        managed=False,
    ):
        data = file_bytes(path)
        digest = sha256(data).hexdigest()
        row = self.db.execute(
            "SELECT id FROM sources WHERE project=? AND hash=?", (project, digest)
        ).fetchone()
        old = self.source(row[0]) if row else None
        if old:
            pending = any(
                scan_part(old["ext"], p)
                and needs_ocr(p)
                and (retry or not p.get("ocr"))
                for p in old["parts"]
            )
            if not managed:
                with self.db:
                    self.db.execute(
                        "UPDATE office_docs SET managed=0 WHERE sid=?", (old["id"],)
                    )
            if not pending:
                return "duplicate", old["id"]
        doc = read_bytes(
            old["name"] if old else name or Path(path).name,
            data,
            cached=old["parts"] if old else (),
            progress=progress,
            cancel=cancel,
        )
        if not managed and not old:
            doc["meta"]["file_modified"] = Path(path).stat().st_mtime
        if cancel and cancel():
            raise InterruptedError("Anulowano odczyt.")
        if old:
            return self.update_scan(project, old["id"], doc), old["id"]
        status = self.ingest(project, doc, managed=managed)
        sid = self.db.execute(
            "SELECT id FROM sources WHERE project=? AND hash=?", (project, digest)
        ).fetchone()[0]
        return status, sid

    def update_scan(self, project, sid, doc):
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            old = self.source(sid)
            if not old or old["project"] != project or old["hash"] != doc["hash"]:
                raise ValueError("Dokument źródłowy uległ zmianie.")
            parts = old["parts"]
            if [x["label"] for x in parts] != [x["label"] for x in doc["parts"]]:
                raise ValueError("Układ źródła jest inny niż przy pierwszym imporcie.")
            previous_dates = {(k, day) for k, day, _, _ in project_dates(parts)}
            changed = False
            for part, new in zip(parts, doc["parts"]):
                if scan_part(old["ext"], part) and needs_ocr(part) and new.get("ocr"):
                    if new != part:
                        part.update(new)
                        changed = True
            if not changed:
                return "duplicate"
            self.db.execute(
                "UPDATE sources SET parts=? WHERE id=? AND project=?",
                (dump(parts), sid, project),
            )
            index_doc(self.db, project, sid, dict(doc, parts=parts))
            self.add_dates(project, sid, old["name"], parts, skip=previous_dates)
            if not self.comparison_options(project).get("review_import"):
                fact = recognize(dict(doc, parts=parts))
                if fact and self.apply(project, sid, fact):
                    return "offer"
            return "source"

    def ingest(self, p, doc, *, managed=False, in_transaction=False):
        fact = (
            None if self.comparison_options(p).get("review_import") else recognize(doc)
        )
        with (nullcontext() if in_transaction else self.db):
            # Serialize ownership checks with local mail cleanup.
            if not self.db.in_transaction:
                self.db.execute("BEGIN IMMEDIATE")
            target = self.files / (doc["hash"] + doc["ext"])
            if not target.exists():
                with tempfile.NamedTemporaryFile(dir=self.files, delete=False) as t:
                    t.write(doc["data"])
                    name = t.name
                os.replace(name, target)
            cur = self.db.execute(
                """INSERT OR IGNORE INTO sources(id,project,hash,name,ext,meta,parts)
                VALUES(1+max(coalesce((SELECT max(id) FROM sources),0),
                             coalesce((SELECT max(id) FROM retired_source),0)),?,?,?,?,?,?)""",
                (
                    p,
                    doc["hash"],
                    doc["name"],
                    doc["ext"],
                    dump(doc["meta"]),
                    dump(doc["parts"]),
                ),
            )
            if cur.rowcount == 0:
                return "duplicate"
            sid = cur.lastrowid
            index_doc(self.db, p, sid, doc, managed)
            self.add_dates(p, sid, doc["name"], doc["parts"])
            return "offer" if fact and self.apply(p, sid, fact) else "source"

    def add_dates(self, p, sid, name, parts, skip=(), *, new_kinds_only=False):
        for kind, day, label, quote in project_dates(parts):
            if (kind, day) in skip or (new_kinds_only and kind in LEGACY_KINDS):
                continue
            entries = [(kind, day)]
            if kind == "Koniec ważności licencji" and day.toordinal() > 7:
                entries.append(
                    (
                        "Sprawdź odnowienie licencji (7 dni przed końcem)",
                        day - timedelta(days=7),
                    )
                )
            for title, when in entries:
                entry = self.db.execute(
                    "INSERT INTO reminders(project,title,day) VALUES(?,?,?)",
                    (p, title + " · " + name, when.isoformat()),
                )
                self.db.execute(
                    "INSERT INTO reminder_sources VALUES(?,?,?,?)",
                    (entry.lastrowid, sid, label, quote),
                )

    def edit(self, p, k, field, value):
        row = self.row(p, k)
        if field == "price":
            value = amount(value)
        elif field == "period":
            v = value.strip().lower()
            if v not in ("rok", "miesiąc", "brak danych", ""):
                raise ValueError("Podaj: rok, miesiąc lub brak danych.")
            value = v if v in ("rok", "miesiąc") else None
        elif field in ("currency", "scope", "tax"):
            options = {
                "currency": ("PLN", "EUR", "USD"),
                "scope": ("pakiet", "stanowisko"),
                "tax": ("netto", "brutto"),
            }
            value = value.strip() or None
            if value and value not in options[field]:
                raise ValueError("Możliwe wartości: " + ", ".join(options[field]))
        elif field == "seats":
            value = int(value) if value.strip() else None
            if value is not None and not 1 <= value <= 999999:
                raise ValueError("Podaj dodatnią liczbę stanowisk.")
        elif field == "cancel":
            value = value.strip() or None
        elif field == "supplier":
            value = value.strip()
            if not value:
                raise ValueError("Nazwa dostawcy nie może być pusta.")
        else:
            raise ValueError("To pole jest wyliczane.")
        if row.get(field) == value:
            return
        row[field] = value
        row.get("proofs", {}).pop(field, None)
        if field not in row["locked"]:
            row["locked"].append(field)
        with self.db:
            self.change(p, k, row, "Ręczna zmiana")

    def history(self, p):
        return list(
            self.db.execute(
                "SELECT * FROM history WHERE project=? ORDER BY id DESC", (p,)
            )
        )

    def undo(self, p):
        with self.db:
            h = self.db.execute(
                "SELECT * FROM history WHERE project=? AND undone=0 ORDER BY id DESC LIMIT 1",
                (p,),
            ).fetchone()
            if not h:
                return False
            self.write(p, h["code"], json.loads(h["before"]))
            self.db.execute("UPDATE history SET undone=1 WHERE id=?", (h["id"],))
            return True

    def unit(self, p):
        return bool(
            self.db.execute("SELECT unit FROM projects WHERE id=?", (p,)).fetchone()[0]
        )

    def enable_unit(self, p):
        with self.db:
            self.db.execute("UPDATE projects SET unit=1 WHERE id=?", (p,))
            settings = self.comparison_options(p)
            if settings.get("columns") and "unit" not in settings["columns"]:
                self.put_options(
                    p, dict(settings, columns=[*settings["columns"], "unit"])
                )

    def reminders(self, p):
        return list(
            self.db.execute(
                f"""SELECT r.*, s.source, s.part, s.quote, e.uid AS event_uid FROM reminders r LEFT JOIN event_identity e ON e.reminder=r.id
                LEFT JOIN reminder_sources s ON s.reminder=r.id LEFT JOIN office_docs d ON d.sid=s.source
                WHERE r.project=? AND (d.sid IS NULL OR {ACTIVE}) ORDER BY r.day,r.id""",
                (p,),
            )
        )

    def remind(self, p, title, day):
        with self.db:
            self.db.execute(
                "INSERT INTO reminders(project,title,day) VALUES(?,?,?)",
                (p, title, day),
            )

    def remove_reminder(self, p, i):
        with self.db:
            removed = self.db.execute(
                "DELETE FROM reminders WHERE id=? AND project=?", (i, p)
            )
            if removed.rowcount:
                self.db.execute("DELETE FROM reminder_sources WHERE reminder=?", (i,))
