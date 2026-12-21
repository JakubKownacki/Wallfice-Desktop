"""Package static assets and bind the website to ten checked local downloads."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import zipfile
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'src'),str(ROOT)]
from scripts.windows import offline_verify as ov
from wallfice.office.media_lock import PACKS


def manifest(usb):
    result=[]
    qwen=hashlib.sha256()
    for i,name in enumerate([*ov.PARTS,*PACKS,'Wallfice-Instaluj.exe']):
        file=usb/name
        if not file.is_file() or file.is_symlink():
            raise ValueError(name)
        digest=hashlib.sha256()
        with file.open('rb') as stream:
            while chunk:=stream.read(4<<20):
                digest.update(chunk)
                if name in ov.PARTS:
                    qwen.update(chunk)
        n=file.stat().st_size
        if name in ov.PARTS and n!=min(ov.BLOCK,ov.SIZE-i*ov.BLOCK):
            raise ValueError(name)
        if name in PACKS and (n,digest.hexdigest())!=PACKS[name][:2]:
            raise ValueError(name)
        if not 0<n<=500000000:
            raise ValueError(name)
        result.append(dict(name=name,bytes=n,sha256=digest.hexdigest()))
    if qwen.hexdigest()!=ov.SHA:
        raise ValueError('Qwen')
    return result


def site(usb,out):
    items=manifest(usb)
    out.mkdir()
    folder=out/'htdocs'
    shutil.copytree(ROOT/'docs/site',folder/'site')
    for f in ('Instrukcja.md','PRIVACY.md'):
        shutil.copyfile(ROOT/'docs'/f,folder/f)
    page=(ROOT/'docs/index.html').read_text('utf8')
    if page.count('<!--usb-manifest-->')!=1:
        raise ValueError('Missing marker')
    page=page.replace("<!--usb-manifest-->","<script>window.wallficeFiles="+json.dumps(items)+";</script>")
    (folder/"index.html").write_text(page,"utf8")
    parts=folder/'wallfice'
    parts.mkdir()
    (parts/"SHA256SUMS.txt").write_text("".join(item["sha256"]+"  "+item["name"]+"\n" for item in items),"utf8")
    (out/"HOSTING.txt").write_text(
        "Kopia do testów. Wstrzymaj publiczną publikację do akceptacji.\n"
        "Skopiuj zawartość htdocs do katalogu strony. Do podfolderu wallfice dodaj 10 oryginalnych plików "
        "z katalogu USB wymienionych w wallfice/SHA256SUMS.txt. Nazwy i zawartość muszą się zgadzać.\n"
        "Serwer musi obsłużyć statyczne pliki .exe oraz .001–.005 do 500 000 000 bajtów każdy i co najmniej 4,54 GB danych. "
        "Sprawdź regulamin i limity hostingu. Zwykła strona to za mało, by zainstalować aplikację. "
        "W obsługującej przeglądarce przez HTTPS można pobrać komplet do wybranego folderu. "
        "Gdy ta funkcja jest niedostępna, widoczne będą linki do ręcznego pobrania. Pliki nie uruchamiają się same.\n",encoding="utf8")
    with zipfile.ZipFile(out/"Wallfice-htdocs.zip","x",zipfile.ZIP_DEFLATED) as z:
        z.write(out/"HOSTING.txt","HOSTING.txt")
        for f in folder.rglob("*"):
            if f.is_file():
                z.write(f,f.relative_to(out))
    print(sum(x['bytes'] for x in items),'required bytes')


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument('usb',type=Path)
    cli.add_argument('out',type=Path)
    opts=cli.parse_args()
    site(opts.usb,opts.out)
