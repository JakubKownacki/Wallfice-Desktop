"""Generate an isolated v3 migration fixture from the public LT-4 demo.

No input profile, credentials, historical database or user files are used.
The destination is created exclusively so an original fixture is never replaced.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile
from contextlib import closing
import sqlite3

from wallfice.office import cases, maildesk
from wallfice.storage.workspace import Workspace

ROOT = Path(__file__).resolve().parents[2]


def generate(target):
    with TemporaryDirectory() as folder:
        home = Path(folder)
        store = Workspace(home)
        try:
            project = store.new_project("Transport demo")
            for name in ("01-Zamowienie.txt", "02-Oferta.txt", "03-Faktura.txt",
                         "Korekta-i-pytanie.eml"):
                store.import_path(project, ROOT / "examples/Sprawa-LT-4" / name)
            case = cases.list_cases(store.db, project)[0]["id"]
            dates = cases.details(store, project, case)["fields"]["Termin dostawy"]
            choice = next(d for d in dates if d["value"] == "2026-12-12")
            cases.decide(store, project, case, "Termin dostawy", choice)
            with store.db:
                row = store.row(project, "LT-4")
                row["supplier"] = "Dostawca wpisany ręcznie"
                store.change(project, "LT-4", row, "Edycja w profilu demonstracyjnym")
            maildesk.configure(store, project, True)
            maildesk.refresh(store, project)
            reply = maildesk.replies(store, project)[0]
            maildesk.save_edit(store, project, reply["sid"], reply["account"],
                               "Moja odpowiedź zapisana w 0.10.")

            # Materialise a clean v3 database. Never change the version number
            # on a current database, which would mask absent tables or triggers.
            path = home / "legacy.sqlite"
            with closing(sqlite3.connect(path)) as old:
                old.executescript(Path(__file__).with_name("schema_v3.sql").read_text("utf8"))
                tables = old.execute("SELECT name FROM sqlite_master WHERE type='table' "
                                     "AND name NOT LIKE 'sqlite_%'").fetchall()
                with old:
                    for (table,) in tables:
                        cols = [r[1] for r in old.execute(f'PRAGMA table_info("{table}")')]
                        fields = ", ".join(f'"{c}"' for c in cols)
                        records = store.db.execute(f'SELECT {fields} FROM "{table}"')
                        marks = ",".join("?" for _ in cols)
                        old.executemany(f'INSERT INTO "{table}" VALUES ({marks})', records)
                if old.execute("PRAGMA user_version").fetchone()[0] != 3 or len(tables) != 33:
                    raise ValueError("Invalid 0.10 schema")
                if old.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                    raise ValueError("Invalid migration fixture")
            target.parent.mkdir(parents=True, exist_ok=True)
            with ZipFile(target, "x", ZIP_DEFLATED) as archive:
                archive.write(path, "workspace.sqlite")
                for source in sorted(store.files.rglob("*")):
                    if source.is_file():
                        archive.write(source, source.relative_to(home))
        finally:
            store.db.close()


if __name__ == "__main__":
    generate(ROOT / "tests/materialy/profil-0.10.zip")
