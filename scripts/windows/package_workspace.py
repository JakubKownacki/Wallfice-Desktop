"""Combine the unmodified RC2 Windows runtime and this checkout, then verify every entry."""

import argparse
import hashlib
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[2]
BASE_SHA = "fed3c1974598fb8e8e1535c945399ec52c9cfb28ba359f5ad82fac0a5be7c3e0"


def package(base, output):
    with base.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != BASE_SHA:
            raise ValueError(
                "Oczekiwano oryginalnej paczki Windows x64 RC2 z dziewięcioma ulepszeniami."
            )
    files = {
        "Wallfice/" + p.relative_to(ROOT).as_posix(): p.read_bytes()
        for p in (ROOT / "src/wallfice").rglob("*.py")
        if "__pycache__" not in p.parts
    }
    files["Wallfice/Praca-z-plikami.txt"] = (ROOT / "docs/Praca-z-plikami.md").read_bytes()
    with ZipFile(base) as old:
        files[
            "Wallfice/Pierwsze-kroki.txt"
        ] = "Nowe opcje opisano w Praca-z-plikami.txt. W programie wybierz Pomoc → Poznaj nowe funkcje.\r\n\r\n".encode() + old.read(
            "Wallfice/Pierwsze-kroki.txt"
        )
        with ZipFile(output, "x", ZIP_DEFLATED, compresslevel=5) as new:
            for n in old.namelist():
                if n not in files:
                    new.writestr(n, old.read(n))
            for n, data in files.items():
                new.writestr(n, data)
        with ZipFile(output) as check:
            names = check.namelist()
            if len(names) != len(set(names)) or set(names) != set(old.namelist()) | set(files):
                raise ValueError("Nieprawidłowa lista plików")
            if any("/tests/" in n or "__pycache__" in n for n in names):
                raise ValueError("Zbędne pliki w paczce")
            for n in names:
                if check.read(n) != (files[n] if n in files else old.read(n)):
                    raise ValueError(n)
            print("OK", len(names), "files, launcher and runtime unchanged")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    package(args.base, args.output)
