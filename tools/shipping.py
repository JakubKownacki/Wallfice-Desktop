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
    """Keep signing and USB instructions specific to the signed package."""
    changes = {
        "Pierwsze-kroki.txt": [
            (" • bez podpisu cyfrowego", ""),
            ("Skopiuj Wallfice-Instaluj.exe z archiwum USB do pustego folderu na pendrivie.", "Utwórz pusty folder na pendrivie."),
        ],
        "docs/USB.md": [
            ("Instalator nie ma podpisu cyfrowego.", "Przed instalacją sprawdź podpis cyfrowy."),
            ("Przenieś plik Wallfice-1.3.3-Windows-x64.exe na drugi komputer.", "Przenieś zweryfikowany instalator na drugi komputer."),
        ],
        "docs/Instrukcja.md": [
            ("Instalator nie ma podpisu cyfrowego.", "Przed instalacją sprawdź podpis cyfrowy."),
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
