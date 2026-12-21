"""Reproduce the 3.0 web stage from a verified USB kit and vendor cache."""
import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from prepare import ROOT, DOWNLOADS, sha, validate
from usb_candidate import NAME, REVIEW, extract, audit
from scripts.windows.build_installer import build
from scripts.windows.components import assemble
from scripts.windows.verify_stage import verify

def prepare(stage, web, cache):
    runtime = json.loads((ROOT/'tools/runtime.json').read_text('utf8'))
    sources = json.loads((stage/'components.json').read_text('utf8'))
    lock = json.loads((ROOT/'tools/pypi.json').read_text('utf8'))
    for name in ('llama.zip', 'ggml.bin', 'en.zip', 'pl.zip'):
        url, digest = DOWNLOADS[name]
        lock[name] = dict(url=url, sha256=digest)
    if sources.keys() != lock.keys():
        raise ValueError('Different vendor list')
    external = set()
    for name, item in sources.items():
        for field in ('url', 'sha256'):
            if item[field] != lock[name][field]:
                raise ValueError(name)
        validate(cache/name, item['sha256'])
        external.update(f[0] for f in item['files'])
    for file in sorted(stage.rglob('*')):
        if not file.is_file():
            continue
        rel = file.relative_to(stage).as_posix()
        if rel in external or rel in ('full-install.json','offline-sha256.json','components.py','Pierwsze-kroki.txt'):
            continue
        if file.suffix.lower() in {'.exe','.dll','.pyd'} and rel != 'Wallfice.exe':
            origin, _, digest = runtime['Wallfice/'+rel]
            if origin != 'py313.zip':
                raise ValueError(rel)
            validate(file, digest)
        (web/rel).parent.mkdir(exist_ok=True, parents=True)
        shutil.copy2(file, web/rel)
    shutil.copy2(ROOT/'scripts/windows/components.py', web/'components.py')
    shutil.copy2(ROOT/'Start-tutaj-3.0.txt', web/'Pierwsze-kroki.txt')
    with TemporaryDirectory(dir=web.parent) as tmp:
        installed = shutil.copytree(web, Path(tmp)/'Wallfice')
        assemble(installed, cache)
        expected = {p.relative_to(stage) for p in stage.rglob('*') if p.is_file()}
        expected -= {Path('full-install.json'), Path('offline-sha256.json')}
        actual = {p.relative_to(installed) for p in installed.rglob('*') if p.is_file()}
        if actual != expected:
            raise ValueError(expected ^ actual)
        for rel in actual - {Path('components.py'),Path('Pierwsze-kroki.txt')}:
            if sha(installed/rel) != sha(stage/rel):
                raise ValueError(rel)
        if any({'tests','test','__pycache__','qa'} & set(p.parts) for p in actual):
            raise ValueError('Unexpected development files')
        yield installed

def main(usb, out):
    audit(usb, REVIEW)
    out.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=out.parent) as temp:
        tmp = Path(temp)
        stage = extract(usb/NAME, tmp/'stage')
        web = tmp/'web'
        setup = out/'Wallfice-3.0.0-Windows-x64.exe'
        for installed in prepare(stage, web, ROOT/'.build-cache'):
            build(web, setup, installed=installed)
        import os
        subprocess.run([os.environ.get('SEVENZIP','7z'),'x','-y','-bso0',str(setup),'-o'+str(tmp/'check')],check=True)
        verify(web, tmp/'check')
        subprocess.run(['makensis','-V2',f'-DROOT={ROOT}',f'-DWEB={web}',f'-DOUT={out}',
                        str(ROOT/'scripts/windows/USB.nsi')],check=True)

if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('usb',type=Path)
    cli.add_argument('out',type=Path)
    args = cli.parse_args()
    main(args.usb.resolve(),args.out.resolve())
