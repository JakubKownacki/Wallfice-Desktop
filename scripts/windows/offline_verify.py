"""Standard library only. Run before NSIS switches the live directory."""

import hashlib
import json
from pathlib import Path
import sys

MANIFEST = "offline-sha256.json"
MODEL = "Qwen3-4B-Instruct-2507-Q4_K_M.gguf"
SHA = "3605803b982cb64aead44f6c1b2ae36e3acdb41d8e46c8a94c6533bc4c67e597"
SIZE = 2497281120
BLOCK = 500_000_000
PARTS = tuple(f"Wallfice-Qwen.{i:03d}" for i in range(1, 6))


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def inspect(root):
    result = {}
    for file in sorted(root.rglob("*")):
        if file.is_symlink() or getattr(file, "is_junction", lambda: False)():
            raise ValueError("Niedozwolone dowiązanie.")
        if file.is_file() and file != root / MANIFEST:
            result[file.relative_to(root).as_posix()] = digest(file)
    return result


def verify(root):
    hashes = json.loads((root / MANIFEST).read_text("utf-8"))
    if not hashes or hashes != inspect(root):
        raise ValueError(
            "Niezgodny zestaw lub suma SHA-256. Pobierz ponownie komplet u źródła."
        )
    print("SHA-256 OK", len(hashes))


def install_model(root, installer):
    folder = installer.parent
    whole = folder / MODEL
    parts = [folder / n for n in PARTS]
    supplied = any(p.exists() or p.is_symlink() for p in parts)
    if whole.exists() or whole.is_symlink():
        if supplied:
            raise ValueError("Zostaw jeden model, w całości lub w częściach.")
        parts = [whole]
    elif not supplied and not (root/"full-install.json").is_file() and "full-offline" not in installer.name.casefold():
        return False
    for i, part in enumerate(parts):
        length = SIZE if len(parts) == 1 else min(BLOCK, SIZE - i * BLOCK)
        if part.is_symlink() or not part.is_file() or part.stat().st_size != length:
            raise ValueError("Brak lub niewłaściwy rozmiar: " + part.name)
    target = root / "models"
    target.mkdir(exist_ok=False)
    state = hashlib.sha256()
    temp = target / (MODEL + ".part")
    try:
        with temp.open("xb") as out:
            for part in parts:
                with part.open("rb") as src:
                    while data := src.read(4 << 20):
                        out.write(data)
                        state.update(data)
        if state.hexdigest() != SHA or digest(temp) != SHA:
            raise ValueError("Niezgodna suma modelu Qwen.")
        temp.rename(target / MODEL)
    finally:
        temp.unlink(missing_ok=True)
    print("Qwen SHA-256 OK", SHA)
    return True


def install_speech(root, installer):
    """The requirement travels inside the EXE, independent of the chosen filename."""
    lock = root / "full-install.json"
    if not lock.exists():
        return
    packs = json.loads(lock.read_text(encoding="utf-8"))
    if not packs or any(name != f"Wallfice-Mowa.{i:03d}" for i, name in enumerate(packs, 1)):
        raise ValueError("Nieprawidłowy spis modeli językowych.")
    import shutil
    for name, (size, checksum, _) in packs.items():
        path = installer.parent / name
        if not path.is_file() or path.is_symlink() or path.stat().st_size != size:
            raise ValueError("Brak lub błąd części " + name)
    required = sum(v[0] for v in packs.values()) + SIZE + (128 << 20)
    if shutil.disk_usage(root).free < required:
        raise ValueError("Za mało wolnego miejsca na dołączenie modeli.")
    for name, (size, checksum, _) in packs.items():
        print("Sprawdzam", name, flush=True)
        dst = root / "speech" / name
        with (installer.parent / name).open("rb") as src, dst.open("xb") as out:
            shutil.copyfileobj(src, out, length=4 << 20)
        if dst.stat().st_size != size or digest(dst) != checksum:
            raise ValueError("Niezgodny skrót SHA-256 pakietu " + name)


def install_parts(root, installer, reuse=None):
    """Install into the new stage only, never modify the active copy."""
    if reuse is None:
        speech_file=model_file=installer
    else:
        for location in (reuse, reuse/"models", reuse/"speech"):
            if not location.is_dir() or location.is_symlink() or getattr(location,'is_junction',lambda:False)():
                raise ValueError("Nie można bezpiecznie odczytać starej instalacji. Wskaż oryginalny zestaw offline.")
        speech_file=reuse/"speech"/installer.name
        model_file=reuse/"models"/installer.name
    install_speech(root,speech_file)
    ok=install_model(root,model_file)
    if (root/"full-install.json").is_file() and not ok:
        raise ValueError("Brak pełnego modelu tekstowego.")


if __name__ == "__main__":
    root = Path(__file__).resolve().parent
    verify(root)
    if len(sys.argv)==4 and sys.argv[2]=="--reuse":
        install_parts(root, Path(sys.argv[1]),Path(sys.argv[3]))
    elif len(sys.argv)==2:
        install_parts(root,Path(sys.argv[1]))
    else:
        raise ValueError("Uruchom instalator bez dodatkowych parametrów.")
