"""Consistent, verifiable snapshots. Restore into a new profile before switching."""

from contextlib import closing
import hashlib, json, os, re, shutil, sqlite3, tempfile, uuid
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED


def hashfile(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def atomic_text(path, text):
    with tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=path.parent, delete=False
    ) as t:
        t.write(text)
        name = t.name
    try:
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)


def active_home(root):
    root = Path(root)
    marker = root / "active-profile.txt"
    if not marker.exists():
        return root
    name = marker.read_text("utf-8").strip()
    if name == "default":
        return root
    if (
        not re.fullmatch(r"[a-f0-9]{32}", name)
        or not (root / "profiles" / name / "workspace.sqlite").is_file()
    ):
        raise ValueError("Wybrany profil jest niedostępny.")
    return root / "profiles" / name


REPORT_PATH = re.compile(r"wyniki/[1-9][0-9]*/(?:Koszty|Sprzedaz|Grafik-[0-9-]+|Raport-[0-9-]+)(?:-[0-9]+)?\.xlsx")


def create(store, dest):
    dest = Path(dest)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        folder = Path(tmp)
        dbfile = folder / "workspace.sqlite"
        with closing(sqlite3.connect(dbfile)) as copy:
            store.db.backup(copy)
            with copy:
                copy.execute("PRAGMA secure_delete=ON")
                copy.execute("UPDATE office_inputs SET secret=NULL,paused=1")
                copy.execute("UPDATE work_reports SET enabled=0")
                copy.execute("DELETE FROM sort_settings")
                copy.execute("DELETE FROM sort_moves")
                copy.execute("DELETE FROM desk_bridge")
                copy.execute("DELETE FROM dl_qr")
                copy.execute("UPDATE auto_rule SET enabled=0")
                copy.execute("UPDATE hub_rule SET enabled=0")
                copy.execute("UPDATE desk_options SET enabled=0")
                copy.execute("DELETE FROM work_oauth")
                copy.execute(
                    "DELETE FROM office_prefs WHERE name IN ('team_folder','oauth_client','local_speech')"
                )
            copy.execute("VACUUM")
            files = copy.execute("SELECT DISTINCT hash,ext FROM sources").fetchall()
            outputs = copy.execute("SELECT project,file FROM auto_output").fetchall()
        contents = {"workspace.sqlite": hashfile(dbfile)}
        zpath = folder / "backup.zip"
        with ZipFile(zpath, "w", ZIP_DEFLATED) as z:
            z.write(dbfile, "workspace.sqlite")
            for digest, ext in files:
                if not re.fullmatch("[a-f0-9]{64}", digest) or not re.fullmatch(
                    r"\.[a-z0-9]{1,6}", ext
                ):
                    raise ValueError("Nieprawidłowy identyfikator oryginału.")
                src = store.files / (digest + ext)
                if hashfile(src) != digest:
                    raise ValueError("Kopia źródła jest niekompletna.")
                key = "sources/" + src.name
                contents[key] = digest
                z.write(src, key)
            for project, filename in outputs:
                key = f"wyniki/{project}/{filename}"
                if not REPORT_PATH.fullmatch(key):
                    raise ValueError("Nieprawidłowa nazwa raportu.")
                source = store.home / key
                if source.is_file():
                    staged = folder / "arkusz.xlsx"
                    shutil.copyfile(source, staged)
                    contents[key] = hashfile(staged)
                    z.write(staged, key)
            z.writestr("manifest.json", json.dumps({"format": 1, "files": contents}))
        os.replace(zpath, dest)


def restore(root, archive):
    root = Path(root)
    profiles = root / "profiles"
    profiles.mkdir(exist_ok=True, parents=True)
    name = uuid.uuid4().hex
    target = profiles / name
    with tempfile.TemporaryDirectory(dir=profiles) as tmp:
        stage = Path(tmp) / "stage"
        (stage / "sources").mkdir(parents=True)
        with ZipFile(archive) as z:
            if z.getinfo("manifest.json").file_size > 32_000_000:
                raise ValueError("Manifest jest za duży.")
            manifest = json.loads(z.read("manifest.json"))
            files = manifest["files"]
            if (
                manifest.get("format") != 1
                or "workspace.sqlite" not in files
                or len(z.namelist()) != len(files) + 1
                or set(z.namelist()) != set(files) | {"manifest.json"}
            ):
                raise ValueError("Niepełna kopia Wallfice.")
            for key, digest in files.items():
                if key != "workspace.sqlite" and not re.fullmatch(
                    r"sources/[a-f0-9]{64}\.[a-z0-9]{1,6}", key
                ) and not REPORT_PATH.fullmatch(key):
                    raise ValueError("Nieprawidłowa ścieżka w kopii.")
                if not re.fullmatch(r"[a-f0-9]{64}", digest) or (
                    key.startswith("sources/") and Path(key).stem != digest
                ):
                    raise ValueError("Nieprawidłowa suma kontrolna.")
                (stage / key).parent.mkdir(parents=True, exist_ok=True)
                with z.open(key) as src, (stage / key).open("wb") as out:

                    shutil.copyfileobj(src, out)
                if hashfile(stage / key) != digest:
                    raise ValueError("Błąd sumy kontrolnej kopii.")
        with closing(sqlite3.connect(stage / "workspace.sqlite")) as db:
            if db.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise ValueError("Uszkodzona baza danych.")
            names = {
                "sources/" + h + e
                for h, e in db.execute("SELECT hash,ext FROM sources")
            }
            outputs = {key for key in files if key.startswith("wyniki/")}
            if outputs:
                if not db.execute("SELECT 1 FROM sqlite_master WHERE name='auto_output'").fetchone():
                    raise ValueError("Brak rejestru raportów w kopii.")
                known = {f"wyniki/{p}/{name}" for p,name in db.execute("SELECT project,file FROM auto_output")}
                if not outputs.issubset(known):
                    raise ValueError("Lista raportów nie odpowiada bazie.")
            if names != set(files) - {"workspace.sqlite"} - outputs:
                raise ValueError("Lista źródeł nie odpowiada bazie.")
            from wallfice.storage.workspace import SCHEMA_VERSION
            if db.execute("PRAGMA user_version").fetchone()[0] > SCHEMA_VERSION:
                raise ValueError("Kopia wymaga nowszej wersji.")
            with db:
                if db.execute("SELECT 1 FROM sqlite_master WHERE name='sort_settings'").fetchone():
                    db.execute("DELETE FROM sort_settings")
                    db.execute("DELETE FROM sort_moves")
                db.execute("UPDATE office_inputs SET paused=1,secret=NULL")
                db.execute("UPDATE work_reports SET enabled=0")
                if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='desk_bridge'").fetchone():
                    db.execute("DELETE FROM desk_bridge")
                    db.execute("UPDATE desk_options SET enabled=0")
                if db.execute("SELECT 1 FROM sqlite_master WHERE name='dl_qr'").fetchone():
                    db.execute("DELETE FROM dl_qr")
                if db.execute("SELECT 1 FROM sqlite_master WHERE name='auto_rule'").fetchone():
                    db.execute("UPDATE auto_rule SET enabled=0")
                if db.execute("SELECT 1 FROM sqlite_master WHERE name='hub_rule'").fetchone():
                    db.execute("UPDATE hub_rule SET enabled=0")
                db.execute("DELETE FROM work_oauth")
                db.execute(
                    "DELETE FROM office_prefs WHERE name IN ('team_folder','oauth_client','local_speech')"
                )
        stage.rename(target)
    atomic_text(root / "active-profile.txt", name)
    return target
