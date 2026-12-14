"""Resolve user supplied folder names only against the current project's index."""
from pathlib import PurePosixPath
import re
from wallfice.domain.language import fold

FOLDER = re.compile(r'\b(?:z|ze|w|tylko z)\s+(?:folderu|folderze|katalogu)\s+(.+)$')
END = re.compile(r'\s+(?:(?:i\s+)?(?:wybierz|przygotuj|zapisz|dodaj|dolicz|uwzglednij|wyslij|wygeneruj|utworz|zrob|napisz)|w (?:excelu|arkuszu|wordzie)|z (?:marza|transportem))\b')
QUOTED = re.compile(r'^[„"«“](.+?)["”»“](.*)$')

def split_folder(text):
    match = FOLDER.search(text)
    if not match:
        return text, ""
    rest = match[1]
    quoted = QUOTED.match(rest)
    if quoted:
        folder, tail = quoted.groups()
    else:
        end = END.search(rest)
        pos = end.start() if end else len(rest)
        folder, tail = rest[:pos], rest[pos:]
    name = folder.strip(' ,.:/"„”«»')
    return (text[:match.start()].strip() + tail).strip(), name or "?"

def normalized(path):
    return fold(str(path).replace("\\", "/").rstrip("/"))

def members(db, project, folder):
    if not folder:
        return None
    requested = normalized(folder)
    paths = {}
    for row in db.execute("""SELECT i.address,o.item,o.sid FROM office_inputs i
            LEFT JOIN office_origins o ON i.id=o.input AND o.active AND o.sid IS NOT NULL
            WHERE i.project=? AND i.kind='folder'""", (project,)):
        root = PurePosixPath(row["address"].replace("\\", "/"))
        entry = root / (row["item"] or "").replace("\\", "/")
        for directory in (entry.parents if row["item"] else [root]):
            if not directory.is_relative_to(root):
                break
            key = normalized(directory)
            if key == requested or key.endswith("/" + requested):
                # Distinct spellings that fold to the same Polish name need a decision.
                ids = paths.setdefault(str(directory), set())
                if row["sid"] is not None:
                    ids.add(row["sid"])
    if not paths:
        raise ValueError(f'Nie znaleziono folderu „{folder}” w tym projekcie. Dodaj go lub podaj pełną ścieżkę.')
    if len(paths) > 1:
        raise ValueError(f'Kilka folderów pasuje do „{folder}”. Wpisz pełną ścieżkę w cudzysłowie.')
    ids = next(iter(paths.values()))
    if not ids:
        raise ValueError("Wybrany folder nie zawiera odczytanych dokumentów.")
    return ids
