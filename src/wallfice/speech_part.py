"""Install just the pinned recognition model from the second offline volume.

This script runs with the bundled interpreter and only uses the standard library.
The installer calls it before validating the complete payload or touching an
existing installation. The same check is used while preparing an offline kit.
"""
import hashlib
from pathlib import Path
import sys
import zipfile

SETUP = "Wallfice-1.3.4-Test-Instaluj.exe"
VOLUME = "Wallfice-1.3.4-Test-Mowa.zip"
SHA256 = "4087dc5c2dcbab4d2f9774ac5731a52ac8cb64daad20b667f06e35eb52731114"
SIZE = 190085655
MODEL = "ggml-small-q5_1.bin"
MODEL_HASH = "ae85e4a935d7a567bd102fe55afc16bb595bdb618e11b2fc7591bc08120411bb"


def validate(file, stop):
    digest = hashlib.sha256()
    size = 0
    while part := file.read(1 << 20):
        if stop():
            raise InterruptedError("Anulowano sprawdzanie paczki mowy.")
        size += len(part)
        if size > SIZE:
            raise ValueError(f"Zła wielkość pliku {VOLUME}.")
        digest.update(part)
    if size != SIZE or digest.hexdigest() != SHA256:
        raise ValueError(f"Niepoprawna suma SHA-256 pliku {VOLUME}.")


def install(archive, target):
    destination = target / MODEL
    with archive.open('rb') as raw:
        validate(raw, lambda: False)
        raw.seek(0)
        with zipfile.ZipFile(raw) as z, z.open("Wallfice/speech/" + MODEL) as source:
            with destination.open("xb") as out:
                digest = hashlib.sha256()
                while block := source.read(1 << 20):
                    digest.update(block)
                    out.write(block)
                if digest.hexdigest() != MODEL_HASH:
                    raise ValueError("Niepoprawny model rozpoznawania mowy.")


if __name__ == "__main__":
    install(Path(sys.argv[1]), Path(__file__).resolve().parents[2] / "speech")
