"""Remove Wallfice-managed data only. No path supplied by a project is followed."""
from contextlib import contextmanager
import os
from pathlib import Path
from wallfice import PROFILE_FOLDER
import re
import stat
from uuid import uuid4

from PySide6.QtCore import QLockFile

from .workspace import default_home

FILES = (
    "offline.flag", "efs.pending", "start-error.txt", "daily.settings", "ai-cpu.txt",
    "local-ai.json", "tested-model.json", "local-ai.lock", "office-sync.lock",
    "sort-files.lock", "quick-queue.lock", "workspace.sqlite-shm",
    "workspace.sqlite-wal", "workspace.sqlite-journal", "workspace.sqlite",
)
FOLDERS = ("sources", "excel", "word", "wyniki", "models", "Przykłady", "film-projects", "wallfice-cache")
BUSY = "Zamknij pozostałe okna Wallfice i spróbuj ponownie."


def _private_path(path):
    info = path.lstat()
    if (stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0)
            & stat.FILE_ATTRIBUTE_REPARSE_POINT or (stat.S_ISDIR(info.st_mode) and path.is_mount())):
        raise ValueError(f"Folder zawiera odnośnik lub osobny dysk. Sprawdź {path}")
    if not (stat.S_ISDIR(info.st_mode) or stat.S_ISREG(info.st_mode)):
        raise ValueError(f"Nieznany rodzaj pliku w profilu. Sprawdź {path}")
    return stat.S_ISDIR(info.st_mode)


def validated_root(root):
    root = Path(root).absolute()
    standard = Path(os.environ.get("LOCALAPPDATA") or Path.home()/".local/share") / PROFILE_FOLDER
    if (not standard.is_absolute() or root != standard or root != default_home().absolute()
            or root == Path.home() or root.parent == Path(root.anchor)):
        raise ValueError("Dane są w niestandardowym folderze. Dla ochrony innych plików "
                         "Wallfice nie czyści go automatycznie.\n" + str(root))
    if not _private_path(root):
        raise ValueError("Brak folderu Wallfice.")
    return root


def configure_temporary_files(root):
    """Keep transient OCR, media and document files inside the managed profile."""
    import tempfile
    if os.name != "nt" or os.environ.get("WALLFICE_HOME"):
        return
    folder = validated_root(root) / "wallfice-cache"
    folder.mkdir(exist_ok=True)
    if not _private_path(folder):
        raise ValueError("Nie można przygotować folderu plików roboczych.")
    tempfile.tempdir = str(folder)
    # Qt, temporary helper processes and Python now share a disposable location.
    for name in ("TMP", "TEMP", "TMPDIR"):
        os.environ[name] = str(folder)


def _lock(path):
    lock = QLockFile(str(path))
    lock.setStaleLockTime(0)
    if not lock.tryLock(0):
        raise RuntimeError(BUSY)
    return lock


def register(root):
    """Normal sessions can coexist. Prevent a new one during a reset."""
    root = Path(root).absolute()
    root.parent.mkdir(parents=True, exist_ok=True)
    gate = _lock(root.parent / ('.' + root.name + '.reset.lock'))
    try:
        root.mkdir(exist_ok=True)
        return _lock(root / ('.wallfice-' + uuid4().hex + '.lock'))
    finally:
        gate.unlock()


@contextmanager
def exclusive(root, session=None):
    root = validated_root(root)
    gate = _lock(root.parent / ('.' + root.name + '.reset.lock'))
    try:
        for path in root.glob(".wallfice-*.lock"):
            if not re.fullmatch(r"\.wallfice-[0-9a-f]{32}\.lock", path.name):
                continue
            if session and path == Path(session.fileName()):
                continue
            _private_path(path)
            check = _lock(path)
            check.unlock()
        yield
    finally:
        gate.unlock()


def _walk(path):
    if _private_path(path):
        for child in path.iterdir():
            yield from _walk(child)
        yield path, True
    else:
        yield path, False


def _contents(home):
    for name in FOLDERS:
        path = home / name
        if os.path.lexists(path):
            if not _private_path(path):
                raise ValueError(f"Oczekiwano folderu {path}")
            yield from _walk(path)
    for name in FILES:
        path = home / name
        if os.path.lexists(path):
            if _private_path(path):
                raise ValueError(f"Oczekiwano pliku {path}")
            yield path, False


def _plan(root):
    # Restores have a generated 32-character ID. Preserve unrelated files.
    profiles = root / "profiles"
    if os.path.lexists(profiles) and _private_path(profiles):
        for home in profiles.iterdir():
            if re.fullmatch("[0-9a-f]{32}", home.name) and _private_path(home):
                yield from _contents(home)
                yield home, None
        yield profiles, None
    yield from _contents(root)
    for name in ("active-profile.txt", "start.required", "start.lock"):
        path = root / name
        if os.path.lexists(path):
            if _private_path(path):
                raise ValueError(f"Oczekiwano pliku {path}")
            yield path, False


def remove_data(root):
    root = validated_root(root)
    with exclusive(root):
        plan = list(_plan(root))  # Validate the whole tree before the first unlink.
        for path, folder in plan:
            # Do not let a reparse point substituted after the preflight
            # redirect traversal outside the profile.
            for parent in path.parents:
                _private_path(parent)
                if parent == root:
                    break
            _private_path(path)
            if folder is None:
                if not any(path.iterdir()):
                    path.rmdir()
            elif folder:
                path.rmdir()
            else:
                path.unlink()
        if not any(root.iterdir()):
            root.rmdir()
