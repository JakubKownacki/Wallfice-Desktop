"""Recreate pinned, byte-checked Windows dependencies without requiring Git LFS."""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
from tempfile import TemporaryDirectory
from urllib.request import Request, urlopen
from zipfile import ZipFile, ZIP_DEFLATED
from contextlib import ExitStack

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parent
DOWNLOADS = {
    'py313.zip': ('https://www.python.org/ftp/python/3.13.17/python-3.13.17-embed-amd64.zip',
                  '9e35319bffedab8b36ad44d8f377cb4f1733bcec257a0b6d04d94f01486ddb38'),
    'llama.zip': ('https://github.com/ggml-org/llama.cpp/releases/download/b8075/llama-b8075-bin-win-cpu-x64.zip',
                  '4490222578160a1e52bf0b13f212d7fbe33b14ae9dc58bf387550cf1ae11fa34'),
    'ggml.bin': ('https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-small-q5_1.bin',
                 'ae85e4a935d7a567bd102fe55afc16bb595bdb618e11b2fc7591bc08120411bb'),
    'en.zip': ('https://argos-net.com/v1/translate-en_pl-1_9.argosmodel',
               '85d865369326b6d8220876fbd7bc552fa5ec8b99e81161fab4a26f78187cedbc'),
    'pl.zip': ('https://argos-net.com/v1/translate-pl_en-1_9.argosmodel',
               '07eda9edbd6ae5121df7c1d7bd847030423269b8c5056f1c222495c4a81e1721'),
}

def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()

def validate(path, expected):
    if sha(path) != expected:
        raise ValueError(f'Niezgodna suma SHA-256 dla {path.name}. Sprawdź źródło pliku.')

def inside(path):
    if not path.resolve().is_relative_to(ROOT):
        raise ValueError(f'Niepoprawna ścieżka {path}')
    return path

def get_archive(cache, name, offline):
    target = cache / name
    url, digest = DOWNLOADS[name]
    if not target.is_file():
        if offline:
            raise FileNotFoundError(target)
        print(f'Pobieranie {name}',flush=True)
        for attempt in range(3):
            try:
                with TemporaryDirectory(dir=cache) as tmp:
                    dest = Path(tmp)/name
                    with urlopen(Request(url,headers={'User-Agent':'Wallfice-build/1.2.1'}), timeout=180) as source, dest.open('wb') as out:
                        shutil.copyfileobj(source,out)
                    validate(dest, digest)
                    dest.replace(target)
                break
            except OSError:
                if attempt == 2:
                    raise
                time.sleep(3*(attempt+1))
    validate(target,digest)
    return target

def graphics():
    """Unpack the original PNGs from this repository, with no network calls."""
    import re
    archive=TOOLS/'graphics.zip'
    validate(archive, '86d6794627c2218e0a58f00573107702c5ce86fb74c4c26a391998360eb78c66')
    with ZipFile(archive) as z:
        for name in z.namelist():
            if not re.fullmatch(r'(?:site[0-9]+-[0-9]+|word-icons/[a-zA-Z0-9_-]+)\.png',name):
                raise ValueError(f'Niepoprawna nazwa grafiki {name}')
            dest=inside(ROOT/'src/wallfice/resources'/name)
            raw=z.read(name)
            if dest.exists():
                if dest.read_bytes()!=raw:
                    raise ValueError(f'Własna zmiana grafiki w {dest}. Zachowaj kopię przed odtworzeniem zasobów.')
                continue
            dest.parent.mkdir(parents=True,exist_ok=True)
            with dest.open('xb') as f:
                f.write(raw)
        print(f'Zweryfikowano {len(z.namelist())} grafik interfejsu.',flush=True)

def restore_models(cache, offline):
    entries = [line.split('  ',1) for line in (TOOLS/'deps.sha256').read_text('utf8').splitlines()]
    for digest,relative in entries:
        if not relative.startswith('speech/'):
            continue
        target = inside(ROOT/relative)
        if not target.is_file() and target.suffix == '.bin':
            target.parent.mkdir(parents=True,exist_ok=True)
            with TemporaryDirectory(dir=target.parent) as tmp:
                dest = Path(tmp)/target.name
                if relative == 'speech/ggml-small-q5_1.bin':
                    shutil.copyfile(get_archive(cache,'ggml.bin',offline),dest)
                else:
                    name = 'en.zip' if 'translate-en_pl' in relative else 'pl.zip'
                    with ZipFile(get_archive(cache,name,offline)) as z, z.open(relative[7:]) as src, dest.open('wb') as f:
                        shutil.copyfileobj(src,f)
                validate(dest,digest)
                dest.replace(target)
        validate(target,digest)
    print('Zweryfikowano dane napisów PL i EN.',flush=True)

def wheels(cache,offline):
    locked = json.loads((TOOLS/'wheels.json').read_text('utf8'))
    if not offline and any(not (cache/f).is_file() for f in locked):
        subprocess.run([sys.executable,'-m','pip','download','--only-binary=:all:','--implementation','cp',
                        '--platform','win_amd64','--python-version','3.13','--abi','cp313','--no-deps',
                        '--require-hashes','--disable-pip-version-check','--dest',str(cache),'-r',str(TOOLS/'wheels.txt')],check=True)
    for name,digest in locked.items():
        validate(cache/name,digest)
    for line in (TOOLS/'deps.sha256').read_text('utf8').splitlines():
        digest, rel = line.split('  ',1)
        if not rel.startswith('scripts/windows/wheels/'):
            continue
        target=inside(ROOT/rel)
        if not target.exists():
            target.parent.mkdir(parents=True,exist_ok=True)
            with TemporaryDirectory(dir=target.parent) as tmp:
                temp = Path(tmp)/target.name
                shutil.copyfile(cache/target.name,temp)
                validate(temp,digest)
                temp.replace(target)
        validate(target,digest)
    print('Zweryfikowano pakiety Windows x64.',flush=True)

def verify_runtime(path):
    files = json.loads((TOOLS/'runtime.json').read_text('utf8'))
    with ZipFile(path) as z:
        if len(z.infolist()) != len(files) or set(z.namelist()) != set(files):
            raise ValueError('Niezgodna lista plików środowiska')
        for rel,(_,_,digest) in files.items():
            with z.open(rel) as raw:
                if hashlib.file_digest(raw,'sha256').hexdigest() != digest:
                    raise ValueError('Zmieniona zawartość środowiska '+rel)
    print(f'Zweryfikowano {len(files)} plików środowiska Windows.',flush=True)

def restore_runtime(cache,offline):
    target = inside(ROOT/'Runtime-Windows-x64.zip')
    if target.exists():
        verify_runtime(target)
        return
    files = json.loads((TOOLS/'runtime.json').read_text('utf8'))
    for src in ('py313.zip','llama.zip'):
        get_archive(cache,src,offline)
    with TemporaryDirectory(dir=ROOT) as td:
        tmp=Path(td)/target.name
        with ExitStack() as stack, ZipFile(tmp,'w',compression=ZIP_DEFLATED,compresslevel=5) as z:
            loaded={}
            for name,(origin,member,digest) in files.items():
                if origin=='built-in':
                    raw=member.encode('ascii')
                else:
                    if origin not in loaded:
                        loaded[origin]=stack.enter_context(ZipFile(cache/origin))
                    raw=loaded[origin].read(member)
                if hashlib.sha256(raw).hexdigest()!=digest:
                    raise ValueError(f'Niezgodność danych {origin} / {name}')
                z.writestr(name,raw)
        verify_runtime(tmp)
        tmp.replace(target)

def prepare(cache,offline=False,models=False):
    graphics()
    cache.mkdir(parents=True,exist_ok=True)
    restore_models(cache,offline)
    if not models:
        wheels(cache,offline)
        restore_runtime(cache,offline)

if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--cache',type=Path,default=ROOT/'.build-cache')
    cli.add_argument('--offline',action='store_true')
    cli.add_argument('--models-only',action='store_true')
    cli.add_argument('--graphics-only',action='store_true')
    args=cli.parse_args()
    if args.graphics_only:
        graphics()
        raise SystemExit(0)
    prepare(args.cache.resolve(),args.offline,args.models_only)
