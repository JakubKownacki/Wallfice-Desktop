"""Place documents from one explicitly selected input folder into its subfolders."""
import ctypes
import json
import os
import re
import stat
import time
import uuid
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from wallfice.domain.language import fold
from .backup import hashfile

SCHEMA = """
CREATE TABLE IF NOT EXISTS sort_settings(project INTEGER PRIMARY KEY,root TEXT UNIQUE,enabled INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS sort_moves(id INTEGER PRIMARY KEY,project INTEGER NOT NULL,root TEXT NOT NULL,
    batch TEXT NOT NULL,src TEXT NOT NULL,dst TEXT NOT NULL,digest TEXT NOT NULL,state TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS sort_history ON sort_moves(project,root,state,id);
"""
OUTPUT = "Uporządkowane"
GROUPS = {"PDF": {".pdf"}, "Dokumenty": {".docx", ".odt", ".doc", ".txt", ".rtf"},
          "Arkusze": {".xlsx", ".xlsm", ".csv", ".ods", ".xls"}, "Wiadomości": {".eml"},
          "Prezentacje": {".pptx", ".odp"}, "Zdjęcia": {".jpg", ".jpeg", ".png", ".webp"}}
RULES = (("Faktury", r"\b(faktur|invoice|fv\b)"), ("Umowy", r"\b(umow|aneks)"),
         ("Oferty", r"\b(ofert|kosztorys|wycen)"), ("Protokoły", r"\b(protok)"),
         ("Licencje i subskrypcje", r"\b(licencj|subskrypcj|abonament)"))
MAX_BATCH = 100
MAX_BYTES = 64 * 1024 * 1024


def category(name):
    kind = next((k for k, extensions in GROUPS.items() if Path(name).suffix.lower() in extensions), None)
    if kind:
        words = fold(Path(name).stem).replace("_", " ")
        return next((k for k, pattern in RULES if re.search(pattern, words)), kind)


def document_category(store, project, root, name, info):
    suggested = category(name)
    if suggested not in GROUPS:
        return suggested
    indexed = store.db.execute("""SELECT d.signals FROM office_inputs i
        JOIN office_origins o ON o.input=i.id JOIN office_docs d ON d.sid=o.sid
        WHERE i.project=? AND i.kind='folder' AND i.address=? AND o.active AND o.item=? AND o.stamp=?""",
        (project, str(root), name, f"{info.st_mtime_ns}/{info.st_size}")).fetchone()
    if indexed:
        signals = json.loads(indexed[0])
        if any(s["kind"] == "invoice" for s in signals):
            return "Faktury"
        if any(s["kind"] == "renew" and re.search("licencj|subskrypcj|abonament", fold(s["key"])) for s in signals):
            return "Licencje i subskrypcje"
        if any(s["kind"] == "offer" for s in signals):
            return "Oferty"
    return suggested


def regular(path, directory=False):
    info = path.lstat()
    test = stat.S_ISDIR if directory else stat.S_ISREG
    return test(info.st_mode) and not getattr(info, "st_file_attributes", 0) & 1024


def check_root(store, root):
    root = Path(root).absolute()
    if any(not regular(p, True) for p in (root, *root.parents)):
        raise ValueError("Wybierz zwykły folder, bez skrótów ani dowiązań.")
    root = root.resolve(strict=True)
    home = store.home.resolve()
    if root == Path(root.anchor) or root.is_relative_to(home) or home.is_relative_to(root):
        raise ValueError("Wybierz folder na dokumenty, poza katalogiem danych programu.")
    return root


@contextmanager
def locked(store):
    from PySide6.QtCore import QLockFile
    lock = QLockFile(str(store.home / "sort-files.lock"))
    lock.setStaleLockTime(0)
    if not lock.tryLock(0):
        raise ValueError("Trwa porządkowanie. Spróbuj ponownie za chwilę.")
    try:
        yield
    finally:
        lock.unlock()


def settings(store, project):
    return store.db.execute("SELECT root,enabled FROM sort_settings WHERE project=?", (project,)).fetchone()


def configure(store, project, folder, enabled=False):
    with locked(store), store.db:
        root = str(check_root(store, folder)) if enabled else str(Path(folder).absolute())
        if not enabled and (not settings(store, project) or settings(store, project)[0] != root):
            root = str(check_root(store, folder))
        other = store.db.execute("SELECT project FROM sort_settings WHERE root=?", (root,)).fetchone()
        if other and other[0] != project:
            raise ValueError("Ten folder należy już do innego projektu.")
        store.db.execute("INSERT INTO sort_settings VALUES(?,?,?) ON CONFLICT(project) DO UPDATE SET root=excluded.root,enabled=excluded.enabled",
                         (project, root, int(enabled)))


@dataclass(frozen=True)
class Item:
    name: str
    group: str
    fingerprint: tuple


def fingerprint(info):
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns


def preview(store, project, *, automatic=False, stop=lambda: False):
    setting = settings(store, project)
    if not setting or (automatic and not setting[1]):
        return []
    root = check_root(store, setting[0])
    skipped = {}
    for name, digest in store.db.execute("SELECT src,digest FROM sort_moves WHERE project=? AND root=? AND state='undone'", (project, str(root))):
        skipped.setdefault(name, set()).add(digest)
    items = []
    with os.scandir(root) as entries:
        for entry in entries:
            if stop() or len(items) >= MAX_BATCH:
                break
            name = entry.name
            kind = category(name)
            if not kind or name.startswith((".", "~")):
                continue
            path = root / name
            try:
                if not regular(path):
                    continue
                info = path.stat()
                if info.st_size > MAX_BYTES or (automatic and time.time() - info.st_mtime < 60):
                    continue
                if name in skipped and hashfile(path) in skipped[name]:
                    continue
                items.append(Item(name, document_category(store, project, root, name, info), fingerprint(info)))
            except OSError:
                continue
    return sorted(items, key=lambda x: x.name.casefold())


def move_no_replace(src, dst):
    if os.name == "nt":
        os.rename(src, dst)  # On Windows an existing target raises FileExistsError.
        return
    # Linux test/runtime: same-filesystem, atomic, exclusive rename.
    rename = getattr(ctypes.CDLL(None, use_errno=True), "renameat2", None)
    if not rename:
        raise OSError("System nie obsługuje bezpiecznego przenoszenia.")
    if rename(-100, os.fsencode(src), -100, os.fsencode(dst), 1):
        err = ctypes.get_errno()
        raise OSError(err, os.strerror(err), str(dst))


def destination(root, group):
    for folder in (root / OUTPUT, root / OUTPUT / group):
        folder.mkdir(exist_ok=True)
        if not regular(folder, True):
            raise ValueError("Folder docelowy jest skrótem lub dowiązaniem.")
    return folder


def paths(root, row):
    rel = Path(row["dst"])
    src = row["src"]
    if (Path(src).name != src or rel.name in (".","..") or len(rel.parts) != 3 or rel.parts[0] != OUTPUT
            or rel.parts[1] not in set(GROUPS) | {k for k, _ in RULES}
            or not regular(root / OUTPUT, True) or not regular(root / OUTPUT / rel.parts[1], True)):
        raise ValueError("Ścieżka w historii nie wskazuje na zwykły folder projektu.")
    return root / src, root / rel


def state(db, ident, value):
    with db:
        db.execute("UPDATE sort_moves SET state=? WHERE id=?", (value, ident))


def reconcile(store, project, root):
    for row in store.db.execute("SELECT * FROM sort_moves WHERE project=? AND root=? AND state IN ('moving','undoing')",
                                (project, str(root))).fetchall():
        src, dst = paths(root, row)
        back = row["state"] == "undoing"
        origin, target = (dst, src) if back else (src, dst)
        if not os.path.lexists(origin) and os.path.lexists(target) and regular(target) and hashfile(target) == row["digest"]:
            state(store.db, row["id"], "undone" if back else "done")
        else:
            state(store.db, row["id"], "done" if back else "skipped")


@dataclass
class Outcome:
    count: int = 0
    errors: int = 0
    detail: str = ""

    def issue(self, message):
        self.errors += 1
        self.detail = str(message)


def apply(store, project, selected=None, *, automatic=False, stop=lambda: False, expected_root=None):
    report = Outcome()
    with locked(store):
        setting = settings(store, project)
        if not setting or (automatic and not setting[1]):
            return report
        root = check_root(store, setting[0])
        if expected_root is not None and root != Path(expected_root):
            raise ValueError("Wybrany folder się zmienił. Odśwież podgląd.")
        reconcile(store, project, root)
        items = preview(store, project, automatic=automatic, stop=stop) if selected is None else selected
        batch = uuid.uuid4().hex
        for item in items:
            if stop():
                break
            try:
                if Path(item.name).name != item.name or not category(item.name):
                    raise ValueError("Niepoprawna nazwa pliku.")
                src = root / item.name
                if not regular(src) or fingerprint(src.stat()) != item.fingerprint:
                    raise ValueError("Plik zmienił się od chwili podglądu.")
                if document_category(store, project, root, item.name, src.stat()) != item.group:
                    raise ValueError("Kategoria dokumentu zmieniła się. Odśwież podgląd.")
                digest = hashfile(src)
                folder = destination(root, item.group)
                number = 1
                while True:
                    name = src.name if number == 1 else f"{src.stem} ({number}){src.suffix}"
                    dst = folder / name
                    number += 1
                    if os.path.lexists(dst):
                        continue
                    if fingerprint(src.lstat()) != item.fingerprint:
                        raise ValueError("Plik zmienił się podczas przygotowania.")
                    with store.db:
                        ident = store.db.execute("INSERT INTO sort_moves(project,root,batch,src,dst,digest,state) VALUES(?,?,?,?,?,?,'moving')",
                                (project, str(root), batch, src.name, str(dst.relative_to(root)), digest)).lastrowid
                    try:
                        move_no_replace(src, dst)
                    except FileExistsError:
                        state(store.db, ident, "skipped")
                        continue
                    state(store.db, ident, "done")
                    report.count += 1
                    break
            except (OSError, ValueError) as exc:
                report.issue(f"{item.name} · {exc}")
    return report


def undo(store, project, *, expected_root=None, stop=lambda: False):
    report = Outcome()
    with locked(store):
        setting = settings(store, project)
        if not setting:
            return report
        root = check_root(store, setting[0])
        if expected_root is not None and root != Path(expected_root):
            raise ValueError("Wybrany folder się zmienił. Odśwież podgląd.")
        reconcile(store, project, root)
        batch = store.db.execute("SELECT batch FROM sort_moves WHERE project=? AND root=? AND state='done' ORDER BY id DESC LIMIT 1",
                                 (project, str(root))).fetchone()
        if not batch:
            return report
        for row in store.db.execute("SELECT * FROM sort_moves WHERE batch=? AND state='done' ORDER BY id DESC", (batch[0],)).fetchall():
            if stop():
                break
            try:
                src, dst = paths(root, row)
                if os.path.lexists(src):
                    raise ValueError("Pierwotna nazwa jest już zajęta.")
                if not regular(dst) or hashfile(dst) != row["digest"]:
                    raise ValueError("Plik docelowy został zmieniony.")
                state(store.db, row["id"], "undoing")
                move_no_replace(dst, src)
                state(store.db, row["id"], "undone")
                report.count += 1
            except (OSError, ValueError) as exc:
                report.issue(f"{row['src']} · {exc}")
    return report
