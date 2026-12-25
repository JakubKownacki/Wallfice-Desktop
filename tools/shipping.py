"""Build the USB wizard *after* signing its carrier. Never publish from here."""
import argparse
import json
from pathlib import Path
import shutil
import tempfile

import preview_rc4 as nsis
from build import OUT, PKG, ROOT, version
from build_desktop import portable
from offline import BASIC
from repack import require_certificate
from scripts.windows.offline_help import verify as check_help

PACKAGE = ROOT / "signed" / "package"
WIZARD = "Wallfice-3.0.0-USB.exe"
MANIFEST = "usb-3.0.0.json"
ZIP = PKG.removesuffix(".exe") + ".zip"


def public_help(stage):
    """Adjust staging only. Test instructions stay in unsigned builds."""
    changes = {
        "Pierwsze-kroki.txt": [
            (" • test bez podpisu", ""),
            ("W teście USB skopiuj Wallfice-Instaluj.exe z paczki do folderu zestawu\nprzed uruchomieniem kreatora.", "Do przygotowania USB uruchom Wallfice-3.0.0-USB.exe i wybierz folder."),
            ("przed testami", "przed aktualizacją"),
        ],
        "docs/USB.md": [
            ("zestaw testowy bez podpisu", "zestaw offline"),
            ("Skopiuj do niego Wallfice-Instaluj.exe z archiwum tej kompilacji. ", ""),
        ],
        "docs/Instrukcja.md": [
            (" · test bez podpisu", ""),
            ("To niepodpisany pakiet do testów. Nie ukończono weryfikacji na czystych Windows 10 i 11 x64. ",
             "Sprawdź podpis pobranego pliku i porównaj sumę SHA-256 z wydaniem. "),
            (" Użyj osobnego środowiska do prób.", ""),
        ],
        "docs/Praca-z-plikami.md": [
            ("Lokalna wersja testowa na podstawie RC2 (22cf2255adb0803d4469dc14840d36f6d339c460).",
             "Wallfice 3.0.0 dla Windows x64."),
        ],
    }
    for name, edits in changes.items():
        path = stage / name
        content = path.read_text("utf8")
        for before, after in edits:
            if content.count(before) != 1:
                raise ValueError(f"Review the release text in {name}")
            content = content.replace(before, after)
        path.write_text(content, "utf8")
    check_help(stage)


def wizard():
    for name in (PKG, BASIC, nsis.CARRIER):
        require_certificate(PACKAGE / name)
    output = OUT / "wizard"
    output.mkdir()
    with tempfile.TemporaryDirectory() as work:
        _, file = nsis.wizard_for(PACKAGE / nsis.CARRIER, output, Path(work), OUT / "web", release=True)
        version(file)
    shutil.copyfile(output / MANIFEST, PACKAGE / MANIFEST)
    portable(OUT / "stage", PACKAGE / ZIP)


def finish():
    signed = ROOT / "signed" / "wizard" / WIZARD
    require_certificate(signed)
    carrier = PACKAGE / nsis.CARRIER
    require_certificate(carrier)
    manifest = PACKAGE / MANIFEST
    if json.loads(manifest.read_text("utf8")) != nsis.manifest_for(carrier):
        raise ValueError("USB installer changed after building wizard")
    with tempfile.TemporaryDirectory() as work:
        nsis.verify_wizard(signed, manifest, Path(work))
    shutil.copyfile(signed, PACKAGE / WIZARD)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("step", choices=("wizard", "finish"))
    if parser.parse_args().step == "wizard":
        wizard()
    else:
        finish()
