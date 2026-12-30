"""Join the five signed Windows jobs without rebuilding an installer."""
from pathlib import Path
import hashlib
import shutil
import sys

from build import PKG, ROOT
from offline import BASIC, FULL, sums, usb


EXTRA_PROOFS = {
    "USB": ("Wallfice-3.0.0-USB.exe", "Wallfice-Instaluj.exe", "usb-3.0.0.json"),
    "Portable": ("Wallfice-3.0.0-Windows-x64.zip",),
}


def assemble(folder, checks, model):
    expected = {PKG, BASIC, "components.json", usb.MANIFEST, "SHA256SUMS.txt"}
    for files in EXTRA_PROOFS.values():
        expected.update(files)
    if {p.name for p in folder.iterdir()} != expected or any(
        p.is_symlink() or not p.is_file() for p in folder.iterdir()
    ):
        raise ValueError("Unexpected signing output")
    proofs = {
        variant: (checks / ("proof-" + variant) / "digest.txt").read_text("ascii").splitlines()
        for variant in ("Windows", "Offline", "Full-Offline", *EXTRA_PROOFS)
    }
    for variant, files in EXTRA_PROOFS.items():
        if proofs[variant] != [usb.digest(folder / name) for name in files]:
            raise ValueError("Delivery differs from Windows job: " + variant)
    for variant, name in (("Windows", PKG), ("Offline", BASIC)):
        if proofs[variant] != [usb.digest(folder / name)]:
            raise ValueError("Installer differs from Windows job: " + variant)
    full = proofs["Full-Offline"]
    if len(full) != 1 + len(usb.PARTS) or full[0] != proofs["Offline"][0]:
        raise ValueError("Incomplete or inconsistent Full proof")
    if model.stat().st_size != usb.SIZE:
        raise ValueError("Unexpected model size")
    total = hashlib.sha256()
    with model.open("rb") as source:
        for index, name in enumerate(usb.PARTS):
            dest = folder / name
            remaining = min(usb.BLOCK, usb.SIZE - index * usb.BLOCK)
            with dest.open("xb") as target:
                while remaining:
                    data = source.read(min(remaining, 4 << 20))
                    if not data:
                        raise EOFError(name)
                    target.write(data)
                    total.update(data)
                    remaining -= len(data)
            if usb.digest(dest) != full[index + 1]:
                raise ValueError("Model part differs from Windows job: " + name)
        if source.read(1) or total.hexdigest() != usb.SHA:
            raise ValueError("Wrong model digest")
    shutil.copyfile(folder / BASIC, folder / FULL)
    if usb.digest(folder / FULL) != full[0]:
        raise ValueError("Full copy mismatch")
    for path in ("docs/licencje/Qwen-Apache-2.0", "THIRD-PARTY-NOTICES.md",
                 "docs/USB.md", "docs/Zaleznosci.md", "LICENSE"):
        shutil.copyfile(ROOT / path, folder / Path(path).name)
    sums(folder)


if __name__ == "__main__":
    assemble(*(Path(arg) for arg in sys.argv[1:]))
