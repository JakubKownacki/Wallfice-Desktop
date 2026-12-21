"""Reassemble an offline Windows carrier or audit the exported review. No HTTP requests."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/"src"),str(ROOT),str(ROOT/"tools")]
from scripts.windows import offline_verify as ov
from scripts.windows.verify_stage import verify
from scripts.windows.build_installer import build, validate_launcher
from scripts.windows.build_launcher import build as build_launcher
from scripts.windows.inspect_install import inspect
from wallfice.office.media_lock import PACKS
from hosting import manifest

CARRIER = "ff315b87dc2d7aae218c687ef2043fbad3c52409ef47aea9f2c9b10f50d16a19"
PREVIOUS = "5542cfa02c39654ba058c90a53afa6c1418d4bc7d3b3c5b26394dced6ca07484"
PRE_REVIEW = "425716a116833eb9c01e7d26f3b2605a9c36c434acace619dd6af37a100fd38c"
OLDER_REVIEW = "8316e61d5b9d14f54b4e8797edaab8fa86c88095a9420d81199e8a9e3a3ec862"
REVIEW = "1fc2aff893f941f143f7d2d3777348ceba0f403e92d06d15338de6cd258e6d2e"
NAME = "Wallfice-Instaluj.exe"
COMMON = ("src/wallfice/resources/wallfice-logo.png","src/wallfice/resources/wallfice.ico","start.py","NOTICE","PRIVACY.md","LICENSE","THIRD-PARTY-NOTICES.md","docs/Zaleznosci.md",
          "docs/licencje/espeakng-loader.txt","tools/media-lock.json","docs/Instrukcja.md")


def extract(installer, folder):
    cmd = os.environ.get("SEVENZIP") or shutil.which("7zz") or "7z"
    subprocess.run([cmd,"x","-y","-bso0",str(installer),"-o"+str(folder)],check=True)
    (stage,) = [p.parent for p in folder.rglob(ov.MANIFEST)]
    ov.verify(stage)
    validate_launcher(stage/"Wallfice.exe")
    return stage


def verify_media(usb):
    model = hashlib.sha256()
    for i, name in enumerate(ov.PARTS):
        part = usb/name
        if part.is_symlink() or part.stat().st_size != min(ov.BLOCK,ov.SIZE-i*ov.BLOCK):
            raise ValueError(name)
        with part.open("rb") as f:
            while chunk:=f.read(4<<20):
                model.update(chunk)
    if model.hexdigest()!=ov.SHA:
        raise ValueError("Qwen SHA-256")
    for name,(size,digest,_) in PACKS.items():
        p=usb/name
        if p.is_symlink() or p.stat().st_size!=size or ov.digest(p)!=digest:
            raise ValueError(name)
    print("Qwen + speech packs verified",flush=True)


def audit(usb,expected=REVIEW):
    if ov.digest(usb/NAME)!=expected:
        raise ValueError("Review EXE digest mismatch")
    with tempfile.TemporaryDirectory() as temp:
        stage=extract(usb/NAME,Path(temp))
        inspect(stage,stage/'components.json')
        manifest(usb)
        app={p.relative_to(ROOT) for p in (ROOT/'src').rglob("*.py")}
        if app!={p.relative_to(stage) for p in (stage/'src').rglob('*.py')}:
            raise ValueError('Different Python files')
        for rel in [*COMMON,*app]:
            if ov.digest(stage/rel)!=ov.digest(ROOT/rel):
                raise ValueError(rel)
        if ov.digest(stage/'components.py')!=ov.digest(ROOT/'scripts/windows/offline_verify.py'):
            raise ValueError('Installer verification source')
        if json.loads((stage/'full-install.json').read_text('utf8'))!={k:list(v) for k,v in PACKS.items()}:
            raise ValueError('Embedded speech lock mismatch')
        print('Matched all',len(app),'Python application files, notices, launcher, installer checks, 9 model parts and EXE.')


def rebuild(carrier, usb):
    if ov.digest(carrier) not in (CARRIER, PREVIOUS, PRE_REVIEW, OLDER_REVIEW, REVIEW):
        raise ValueError("Unknown carrier")
    if any((usb/f).exists() for f in (NAME,ov.MANIFEST,'components.json','full-install.json')):
        raise FileExistsError('Use a clean output with the nine parts only.')
    verify_media(usb)
    with tempfile.TemporaryDirectory(dir=usb.parent) as tmp:
        temp = Path(tmp)
        stage = extract(carrier,temp/"base")
        for file in (stage/"src").rglob("*.py"):
            if not (ROOT/file.relative_to(stage)).is_file():
                raise ValueError(str(file))
        for file in sorted((ROOT/"src").rglob("*.py")):
            if file.is_symlink() or "__pycache__" in file.parts:
                raise ValueError(str(file))
            dest=stage/file.relative_to(ROOT)
            dest.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(file,dest)
        for rel in COMMON:
            (stage/rel).parent.mkdir(exist_ok=True,parents=True)
            shutil.copyfile(ROOT/rel,stage/rel)
        # Regenerate the Windows icon embedded in the shortcut target too.
        build_launcher(stage/"Wallfice.exe",os.environ.get("ZIG","zig"))
        validate_launcher(stage/"Wallfice.exe")
        shutil.copyfile(ROOT/"docs/Instrukcja.md",stage/"Pierwsze-kroki.txt")
        shutil.copyfile(ROOT/"scripts/windows/offline_verify.py",stage/"components.py")
        (stage/"full-install.json").write_text(json.dumps(PACKS,indent=2)+"\n","utf8")
        (stage/ov.MANIFEST).write_text(json.dumps(ov.inspect(stage),indent=1)+"\n","utf8")
        ov.verify(stage)
        exe=temp/NAME
        build(stage,exe,installed=stage,offline=True)
        copy=extract(exe,temp/"round")
        verify(stage,temp/"round")
        if not (copy/"full-install.json").is_file():
            raise ValueError("Missing model manifest")
        for name in (ov.MANIFEST,"full-install.json","components.json"):
            shutil.copyfile(copy/name,usb/name)
        exe.rename(usb/NAME)
        print("Verified installer",ov.digest(usb/NAME), (usb/NAME).stat().st_size,flush=True)


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Run with verification enabled")
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("usb",type=Path)
    cli.add_argument("--carrier",type=Path,help="Rebuild instead of auditing an existing kit")
    cli.add_argument("--expected",help="SHA-256 of this release from a trusted copy of the delivery sums")
    args=cli.parse_args()
    if args.carrier:
        rebuild(args.carrier.resolve(),args.usb.resolve())
    else:
        audit(args.usb.resolve(),args.expected or REVIEW)
