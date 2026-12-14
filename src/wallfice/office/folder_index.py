"""Resumable breadth of work for folders and drives. Queue paths are relative to one source."""

import os
from pathlib import Path
import stat
import sqlite3

from wallfice.office.catalog import attach, finish
from wallfice.readers.files import SUPPORTED


SYSTEM_AT_ROOT = {"windows", "program files", "program files (x86)", "programdata", "recovery",
                  "system volume information", "$recycle.bin", "perflogs", "windows.old"}


def excluded(path, excluded_roots, drive):
    if path.name.startswith((".", "~$")) or path.is_symlink() or path.is_junction():
        return True
    if drive:
        if path.parent == drive and path.name.casefold() in SYSTEM_AT_ROOT:
            return True
        if path.name.casefold() == "appdata" and path.parent.parent == drive / "Users":
            return True
    return path in excluded_roots


def folders(store, source, stop, progress, limit=35):
    root = Path(source["address"])
    if not root.is_dir():
        raise OSError("Folder niedostępny. Sprawdź dysk lub połączenie.")
    if root.resolve().is_relative_to(store.home.resolve()):
        raise ValueError("Wybierz folder poza katalogiem danych Wallfice.")
    db, key = store.db, source["id"]
    drive = root if os.name == "nt" and root.parent == root else None
    blocked = {store.home.resolve(), Path(__file__).resolve().parents[3]}
    if store.home.parent.name == "profiles":
        blocked.add(store.home.parent.parent.resolve())
    if drive and os.getenv("LOCALAPPDATA"):
        # User caches may be large and contain the app's own source archive.
        blocked.add(Path(os.environ["LOCALAPPDATA"]).parent.resolve())

    with db:
        if db.execute("INSERT OR IGNORE INTO memory_walk(input) VALUES(?)", (key,)).rowcount:
            db.execute("INSERT INTO memory_dir VALUES(?, '')", (key,))
    imported = visited = 0

    def valid_path(path):
        # A queued path may have been replaced by a link since directory discovery.
        resolved = path.resolve()
        return resolved == path and resolved.is_relative_to(root) and not any(
            resolved.is_relative_to(p) for p in blocked if not root.is_relative_to(p)
        )

    while True:
        if stop():
            raise InterruptedError()
        batch = db.execute("SELECT item FROM memory_queue WHERE input=? ORDER BY item LIMIT ?",
                           (key, max(1, limit - imported))).fetchall()
        if batch and imported >= limit:
            break
        for row in batch:
            if stop():
                raise InterruptedError()
            item = row[0]
            path = root / item
            stamp = None
            try:
                if valid_path(path) and not path.is_symlink() and not path.is_junction():
                    st = path.stat()
                    if stat.S_ISREG(st.st_mode):
                        stamp = f"{st.st_mtime_ns}/{st.st_size}"
                        progress(path.name)
                        _, sid = store.import_path(source["project"], path, managed=True, cancel=stop)
                        attach(db, key, item, stamp, sid)
            except (InterruptedError, sqlite3.Error):
                raise
            except FileNotFoundError:
                with db:
                    db.execute("DELETE FROM memory_seen WHERE input=? AND item=?", (key, item))
            except Exception as exc:
                if stamp is not None and not isinstance(exc, (OSError, MemoryError)):
                    attach(db, key, item, stamp, None, issue=str(exc)[:250])
                else:
                    with db:
                        db.execute("UPDATE memory_walk SET errors=errors+1 WHERE input=?", (key,))
            with db:
                db.execute("DELETE FROM memory_queue WHERE input=? AND item=?", (key, item))
            imported += 1
        if batch:
            continue
        pending = db.execute("SELECT item FROM memory_dir WHERE input=? ORDER BY item LIMIT 1", (key,)).fetchone()
        if not pending:
            with db:
                errors = db.execute("SELECT errors FROM memory_walk WHERE input=?", (key,)).fetchone()[0]
                if not errors:
                    db.execute("""UPDATE office_origins SET active=0 WHERE input=? AND active AND NOT EXISTS
                        (SELECT 1 FROM memory_seen WHERE input=? AND item=office_origins.item)""", (key,key))
                count = db.execute("SELECT count(*) FROM memory_seen WHERE input=?", (key,)).fetchone()[0]
                issues = db.execute("SELECT count(*) FROM office_origins WHERE input=? AND active AND issue<>''", (key,)).fetchone()[0]
                db.execute("DELETE FROM memory_seen WHERE input=?", (key,))
                db.execute("DELETE FROM memory_walk WHERE input=?", (key,))
            finish(db, key, f"Pliki w folderze: {count}. Do sprawdzenia: {issues + errors}.")
            return False
        if visited >= 150:
            break
        rel = pending[0]
        directory = root / rel
        subdirs, files, changed = [], [], []
        errors = 0
        if valid_path(directory):
            try:
                with os.scandir(directory) as entries:
                    for entry in entries:
                        if stop():
                            raise InterruptedError()
                        path = directory / entry.name
                        if excluded(path, blocked, drive):
                            continue
                        item = str(path.relative_to(root))
                        try:
                            if entry.is_dir(follow_symlinks=False):
                                subdirs.append((key, item))
                            elif path.suffix.lower() in SUPPORTED and entry.is_file(follow_symlinks=False):
                                files.append((key, item))
                                st = entry.stat(follow_symlinks=False)
                                stamp = f"{st.st_mtime_ns}/{st.st_size}"
                                if not db.execute("SELECT 1 FROM office_origins WHERE input=? AND item=? AND stamp=? AND active",
                                                  (key, item, stamp)).fetchone():
                                    changed.append((key, item))
                        except OSError:
                            errors += 1
            except InterruptedError:
                raise
            except OSError:
                errors += 1
        with db:
            db.executemany("INSERT OR IGNORE INTO memory_dir VALUES(?,?)", subdirs)
            db.executemany("INSERT OR IGNORE INTO memory_seen VALUES(?,?)", files)
            db.executemany("INSERT OR IGNORE INTO memory_queue VALUES(?,?)", changed)
            db.execute("UPDATE memory_walk SET errors=errors+? WHERE input=?", (errors,key))
            db.execute("DELETE FROM memory_dir WHERE input=? AND item=?", (key,rel))
        visited += 1
    finish(db, key, "Indeksowanie trwa. Kolejna partia wznowi zapisany odczyt.")
    return True
