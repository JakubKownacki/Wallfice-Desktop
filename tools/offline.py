"""Build the USB variant from the same checked stage. Never download an asset."""

import argparse
import json
import os
from pathlib import Path
import shutil
import sys
import subprocess
import tomllib

from build import OUT, ROOT, version

sys.path.insert(0, str(ROOT / "scripts/windows"))
import offline_verify as usb
from build_installer import build
from verify_stage import verify

V = tomllib.loads((ROOT / "pyproject.toml").read_text("utf8"))["project"]["version"]
BASIC = f"Wallfice-{V}-Offline-x64.exe"
FULL = f"Wallfice-{V}-Full-Offline-x64.exe"


def distribution(signed=None):
    dest = OUT / "offline"
    shutil.copytree(OUT / "stage", dest)
    uninstaller = None
    if signed is not None:
        from repack import require_certificate
        uninstaller = signed / "Odinstaluj.exe"
        require_certificate(uninstaller)
        require_certificate(signed / "Wallfice.exe")
        shutil.copyfile(signed / "Wallfice.exe", dest / "Wallfice.exe")
    shutil.copy2(ROOT / "scripts/windows/offline_verify.py", dest / "components.py")
    (dest / usb.MANIFEST).write_text(
        json.dumps(usb.inspect(dest), indent=1) + "\n", "utf8"
    )
    usb.verify(dest)
    folder = OUT / "files"
    installer = folder / BASIC
    build(dest, installer, installed=dest, offline=True, final_uninstaller=uninstaller)
    version(installer)
    check = OUT / "check-offline"
    unzip = os.environ.get("SEVENZIP") or shutil.which("7zz") or "7z"
    subprocess.run(
        [unzip, "x", installer, "-o" + str(check), "-y", "-bso0"], check=True
    )
    verify(dest, check)
    copied = next(p.parent for p in check.rglob(usb.MANIFEST))
    if uninstaller is not None:
        # NSIS writes this only after checking the payload. Match that order.
        embedded, = check.rglob("Odinstaluj.exe")
        if usb.digest(embedded) != usb.digest(uninstaller):
            raise ValueError("Niezgodny podpisany deinstalator")
        embedded.unlink()
    subprocess.run(
        [sys.executable, "-I", "-B", copied / "components.py", installer], check=True
    )
    for filename in [usb.MANIFEST, "components.json"]:
        shutil.copy2(dest / filename, folder / filename)
    sums(folder)


def sums(folder):
    files = sorted(
        p for p in folder.iterdir() if p.is_file() and p.name != "SHA256SUMS.txt"
    )
    (folder / "SHA256SUMS.txt").write_text(
        "".join(f"{usb.digest(p)}  {p.name}\n" for p in files), "utf8"
    )


def split(model):
    folder = OUT / "full"
    if model.stat().st_size != usb.SIZE or usb.digest(model) != usb.SHA:
        raise ValueError("Niewłaściwy model GGUF")
    folder.mkdir()
    shutil.copy2(OUT / "files" / BASIC, folder / FULL)
    with model.open("rb") as f:
        for i, name in enumerate(usb.PARTS):
            with (folder / name).open("xb") as out:
                remaining = min(usb.BLOCK, usb.SIZE - i * usb.BLOCK)
                while remaining:
                    data = f.read(min(4 << 20, remaining))
                    if not data:
                        raise EOFError(name)
                    out.write(data)
                    remaining -= len(data)
    for source in [
        "docs/licencje/Qwen-Apache-2.0",
        "docs/Zaleznosci.md",
        "THIRD-PARTY-NOTICES.md",
        "docs/USB.md",
    ]:
        shutil.copy2(ROOT / source, folder / Path(source).name)
    sums(folder)
    copied = next(p.parent for p in (OUT / "check-offline").rglob(usb.MANIFEST))
    subprocess.run(
        [sys.executable, "-I", "-B", copied / "components.py", folder / FULL],
        check=True,
    )
    if usb.digest(copied / "models" / usb.MODEL) != usb.SHA:
        raise ValueError("Niezgodność zainstalowanych wag")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--model", type=Path, help="Build Full from an already validated Offline EXE"
    )
    args = parser.parse_args()
    split(args.model) if args.model else distribution()
