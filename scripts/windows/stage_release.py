"""Assemble the user-facing distribution from a matching source tree and a portable runtime."""
import argparse
from pathlib import Path
from shutil import copy2, copytree, ignore_patterns
from tempfile import TemporaryDirectory
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]
IGNORE = ignore_patterns("__pycache__", "*.pyc", ".git", ".DS_Store")
def stage(portable, launcher, dest):
    if __package__:from .vendor_filter import include_member
    else:from vendor_filter import include_member
    if dest.exists():
        raise ValueError("Katalog docelowy musi być nowy.")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=dest.parent) as temp:
        work = Path(temp)/"Wallfice"
        work.mkdir()
        with ZipFile(portable) as src:
            for info in src.infolist():
                _, _, rel = info.filename.partition("/")
                if rel.startswith(("runtime/", "engine/")) and not info.is_dir():
                    if ".." in Path(rel).parts or "\\" in rel:
                        raise ValueError("Niepoprawna ścieżka w archiwum.")
                    target = work/rel
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(src.read(info))
        for name in ("src", "speech", "rozszerzenie-gmail", "docs/licencje"):
            copytree(ROOT/name, work/name, ignore=IGNORE)
        from demo_data import generate
        copytree(ROOT/"examples"/"Napisy", work/"examples"/"Napisy", ignore=IGNORE)
        generate(work)
        for name in ("LICENSE", "NOTICE", "THIRD-PARTY-NOTICES.md", "PRIVACY.md", "start.py", "docs/Zaleznosci.md", "scripts/windows/Aktualizuj.ps1"):
            (work/name).parent.mkdir(parents=True, exist_ok=True)
            copy2(ROOT/name, work/name)
        copy2(ROOT/"Start-tutaj-3.0.txt", work/"Pierwsze-kroki.txt")
        from offline_help import install
        install(work)
        copy2(launcher, work/"Wallfice.exe")
        site = work/"runtime/Lib/site-packages"
        for wheel in sorted((ROOT/"scripts/windows/wheels").glob("*")):
            if wheel.suffix not in (".whl",".zip"):continue
            with ZipFile(wheel) as pkg:
                for info in pkg.infolist():
                    name=info.filename.split(".data/platlib/")[-1]
                    if info.is_dir() or not include_member(name):continue
                    if not (site/name).resolve().is_relative_to(site.resolve()):raise ValueError(name)
                    (site/name).parent.mkdir(parents=True,exist_ok=True)
                    (site/name).write_bytes(pkg.read(info))
        if not (site/"pptx/__init__.py").is_file():
            raise ValueError("Brak pakietu python-pptx.")
        copy2(site/"PySide6/msvcp140.dll",work/"runtime/msvcp140.dll")
        for name in ("_pywhispercpp.cp313-win_amd64.pyd", "ctranslate2/ctranslate2.dll",
                     "sentencepiece/__init__.py","numpy/__init__.py"):
            if not (site/name).is_file():
                raise ValueError("Brak składnika napisów: "+name)
        from hashlib import file_digest
        for line in (work/"speech/SHA256SUMS").read_text("utf8").splitlines():
            sha,name=line.split("  ",1)
            with (work/"speech"/name).open("rb") as f:
                if file_digest(f,"sha256").hexdigest()!=sha:
                    raise ValueError("Sprawdź dane modelu: "+name)
        work.rename(dest)

if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("portable",type=Path)
    cli.add_argument("launcher",type=Path)
    cli.add_argument("destination",type=Path)
    args = cli.parse_args()
    stage(args.portable, args.launcher, args.destination)
