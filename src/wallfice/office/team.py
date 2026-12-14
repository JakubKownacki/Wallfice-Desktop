"""Shared case folders. A single revision holds status and history; only selected evidence is shared."""

import getpass, json, re, shutil, tempfile, uuid
from pathlib import Path
from PySide6.QtCore import QLockFile
from .backup import atomic_text, hashfile
from .cases import stamp, details


def board(store):
    row = store.db.execute(
        "SELECT value FROM office_prefs WHERE name='team_folder'"
    ).fetchone()
    if not row:
        return None
    return Path(row[0]) / "Wallfice-zespol"


def configure(store, directory):
    directory = Path(directory).resolve()
    if directory.is_relative_to(
        store.home.resolve()
    ) or store.home.resolve().is_relative_to(directory):
        raise ValueError("Wybierz osobny folder zespołu poza profilem Wallfice.")
    for row in store.db.execute(
        "SELECT address FROM office_inputs WHERE kind='folder'"
    ):
        if directory.is_relative_to(Path(row[0]).resolve()):
            raise ValueError("Wybierz osobny folder poza źródłami.")
    (directory / "Wallfice-zespol").mkdir(exist_ok=True)
    with store.db:
        store.db.execute(
            "INSERT OR REPLACE INTO office_prefs VALUES('team_folder',?)",
            (str(directory),),
        )


def publish(store, p, c, owner, selections):
    if not owner.strip():
        raise ValueError("Wpisz osobę odpowiedzialną.")
    folder = board(store)
    if not folder or not folder.is_dir():
        raise ValueError("Wskaż dostępny folder zespołu.")
    info = details(store, p, c)
    docs = {d["id"]: d for d in info["docs"]}
    key = uuid.uuid4().hex
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        stage = Path(tmp) / "case"
        stage.mkdir()
        material = []
        for sid, idx, quote, whole in selections:
            doc = docs.get(sid)
            if (
                not doc
                or not 0 <= idx < len(doc["parts"])
                or not quote
                or quote not in doc["parts"][idx]["text"]
            ):
                raise ValueError("Wybrany fragment uległ zmianie.")
            record = dict(
                name=doc["name"], label=doc["parts"][idx]["label"], quote=quote
            )
            if whole:
                if doc["ext"] == ".eml":
                    raise ValueError("Wiadomość udostępnia się jako wybrany fragment.")
                file = doc["hash"] + doc["ext"]
                if not re.fullmatch(
                    r"[a-f0-9]{64}\.(pdf|docx|xlsx|txt|csv|jpeg|jpg|png)", file
                ):
                    raise ValueError("Nieobsługiwany oryginał.")
                shutil.copyfile(store.files / file, stage / file)
                record["file"] = file
            material.append(record)
        event = dict(
            author=getpass.getuser(), stamp=stamp(), owner=owner, status="Do zrobienia"
        )
        snapshot = dict(
            id=key,
            version=1,
            title=info["case"]["title"],
            code=info["case"]["code"],
            owner=owner,
            status=event["status"],
            events=[event],
            material=material,
        )
        atomic_text(stage / "sprawa.json", json.dumps(snapshot, ensure_ascii=False))
        stage.rename(folder / key)
    return key


def read(folder, key):
    if not re.fullmatch("[a-f0-9]{32}", key):
        raise ValueError("Nieprawidłowa sprawa.")
    source = folder / key / "sprawa.json"
    if source.stat().st_size > 32_000_000:
        raise ValueError("Zbyt duża sprawa zespołowa.")
    d = json.loads(source.read_text("utf-8"))
    if d["id"] != key:
        raise ValueError("Niezgodny identyfikator.")
    return d


def change(folder, key, version, owner, status):
    if (
        status not in ("Do zrobienia", "W toku", "Czekamy", "Zakończona")
        or not owner.strip()
    ):
        raise ValueError("Wybierz stan i osobę.")
    lock = QLockFile(str(folder / key / ".edycja.lock"))
    lock.setStaleLockTime(120000)
    if not lock.tryLock(1500):
        raise ValueError("Ktoś zmienia tę sprawę. Odśwież listę.")
    try:
        data = read(folder, key)
        if data["version"] != version:
            raise ValueError("Sprawa zmieniła się na innym stanowisku. Odśwież listę.")
        data.update(version=version + 1, owner=owner, status=status)
        data["events"].append(
            dict(author=getpass.getuser(), stamp=stamp(), owner=owner, status=status)
        )
        atomic_text(folder / key / "sprawa.json", json.dumps(data, ensure_ascii=False))
    finally:
        lock.unlock()


def material_path(folder, key, record):
    file = record.get("file", "")
    if not re.fullmatch(r"[a-f0-9]{64}\.(pdf|docx|xlsx|txt|csv|jpeg|jpg|png)", file):
        raise ValueError("Brak udostępnionego oryginału.")
    path = folder / key / file
    if path.resolve().parent != (folder / key).resolve() or hashfile(path) != path.stem:
        raise ValueError("Oryginał jest niedostępny lub zmieniony.")
    return path
