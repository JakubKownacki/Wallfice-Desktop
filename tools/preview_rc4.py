"""Reproduce the two RC4 installers and the USB wizard from the portable archive."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT/'src')]
from scripts.review.resources import check
from scripts.windows.build_installer import build
from scripts.windows import offline_verify as ov
from scripts.windows.inspect_install import inspect
from scripts.windows.verify_stage import verify
from wallfice.office.media_lock import PACKS

PORTABLE = 'b1c3307c7d2568772ddf44d0bef69c0e7946373ced14df08b4258afbe0f5bb5d'
COMPONENTS = '21129f43ed5c0bee3911f6a43b5a4357eeb11ab7f21a891bb900f5d26eb1a267'
CARRIER = 'Wallfice-Instaluj.exe'


def unpack(file, dest):
    subprocess.run([os.environ.get('SEVENZIP', '7z'), 'x', '-y', '-bso0',
                    str(file), '-o'+str(dest)], check=True)


def build_carrier(stage, output, work, manifest, *, uninstaller=None):
    shutil.copyfile(ROOT/'scripts/windows/offline_verify.py', stage/'components.py')
    (stage/'full-install.json').write_text(json.dumps(PACKS, indent=2)+'\n', 'utf8')
    (stage/ov.MANIFEST).write_text(json.dumps(ov.inspect(stage), indent=1)+'\n', 'utf8')
    ov.verify(stage)
    carrier = output/CARRIER
    build(stage, carrier, installed=stage, offline=True, final_uninstaller=uninstaller)
    unpack(carrier, work/'usb-test')
    verify(stage, work/'usb-test')
    installed, = (p.parent for p in (work/'usb-test').rglob(ov.MANIFEST))
    if uninstaller is not None:
        embedded, = (work/'usb-test').rglob('Odinstaluj.exe')
        if ov.digest(embedded) != ov.digest(uninstaller):
            raise ValueError('Uninstaller mismatch')
        embedded.unlink()  # only from the disposable extraction, as in offline.distribution
    ov.verify(installed)
    inspect(installed, manifest)
    print('USB', carrier.stat().st_size, ov.digest(carrier), flush=True)
    return carrier


def manifest_for(carrier):
    # Rebuild the checksum list from the new carrier, retaining the nine frozen model hashes.
    usb = 'releases/usb-3.0.0.json'
    files = json.loads((ROOT/usb).read_text('utf8'))
    item, = (v for v in files if v['name'] == CARRIER)
    item.update(size=carrier.stat().st_size, sha256=ov.digest(carrier))
    if {v['name'] for v in files} != set(PACKS) | set(ov.PARTS) | {CARRIER} or len(files) != 10:
        raise ValueError('USB parts mismatch')
    for v in files:
        if v['name'] in PACKS and tuple(PACKS[v['name']][:2]) != (v['size'], v['sha256']):
            raise ValueError(v['name'])
    known = {}
    for line in (ROOT/'releases/v3.0.0-rc.1.sha256').read_text('utf8').splitlines():
        if line.strip():
            digest, name = line.split()
            known[name] = digest
    for v in files:
        name = v['name']
        if name != CARRIER and known[name] != v['sha256']:
            raise ValueError('Frozen checksum mismatch: ' + name)
        if name in ov.PARTS and v['size'] != min(ov.BLOCK, ov.SIZE - ov.BLOCK * ov.PARTS.index(name)):
            raise ValueError('Wrong model length: ' + name)
    return files


def verify_wizard(wizard, manifest, work):
    unpack(wizard, work/'wizard-test')
    for f in (manifest, ROOT/'scripts/windows/download_usb.py', ROOT/'scripts/windows/components.py'):
        copy, = (work/'wizard-test').rglob(f.name)
        if ov.digest(copy) != ov.digest(f):
            raise ValueError(f.name)


def wizard_for(carrier, output, work, web, *, release=False):
    files = manifest_for(carrier)
    usb = 'releases/usb-3.0.0.json'
    kit = work/'wizard'
    for f in ('scripts/windows/components.py','scripts/windows/download_usb.py','LICENSE'):
        (kit/f).parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(ROOT/f, kit/f)
    (kit/'releases').mkdir()
    (kit/usb).write_text(json.dumps(files, ensure_ascii=False, indent=2)+'\n','utf8')
    shutil.copyfile(kit/usb, output/'usb-3.0.0.json')
    subprocess.run(['makensis', '-V2', *(['-DRELEASE_WIZARD'] if release else []),
                    f'-DROOT={kit}', f'-DWEB={web}', f'-DOUT={output}',
                    str(ROOT/'scripts/windows/USB.nsi')], check=True)
    wizard = output/'Wallfice-3.0.0-USB.exe'
    verify_wizard(wizard, kit/usb, work)
    return files, wizard


def package(archive, output, work, *, expected=PORTABLE, expected_components=COMPONENTS):
    if ov.digest(archive) != expected:
        raise ValueError('Expected the published RC4 portable archive')
    with zipfile.ZipFile(archive) as z:
        z.extractall(work)
    stage = work/'Wallfice'
    manifest = stage/'components.json'
    if ov.digest(manifest) != expected_components:
        raise ValueError('Wrong vendor manifest')
    inspect(stage, manifest)
    check(stage)
    check(ROOT)
    for base in ('src', 'rozszerzenie-gmail'):
        for f in (stage/base).rglob('*'):
            if f.is_file() and ov.digest(f) != ov.digest(ROOT/f.relative_to(stage)):
                raise ValueError(f)
    for f in (ROOT/'src').rglob('*.py'):
        if not (stage/f.relative_to(ROOT)).is_file():
            raise ValueError(f)
    for file in ('start.py', 'THIRD-PARTY-NOTICES.md', 'LICENSE', 'PRIVACY.md'):
        if ov.digest(stage/file) != ov.digest(ROOT/file):
            raise ValueError(file)
    packages = json.loads(manifest.read_text('utf8'))
    external = {Path(file[0]) for item in packages.values() for file in item['files']}
    web = work/'web'
    if (stage/'components.py').read_bytes() != (ROOT/'scripts/windows/components.py').read_bytes():
        raise ValueError('Downloader mismatch')
    for f in stage.rglob('*'):
        rel = f.relative_to(stage)
        if f.is_file() and rel not in external:
            (web/rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(f, web/rel)
    setup = output/'Wallfice-3.0.0-Windows-x64.exe'
    build(web, setup, installed=stage)
    unpack(setup, work/'web-test')
    verify(web, work/'web-test')
    print('Web', setup.stat().st_size, ov.digest(setup), flush=True)

    carrier = build_carrier(stage, output, work, manifest)
    files, wizard = wizard_for(carrier, output, work, web)
    hashes = {v['name']:v['sha256'] for v in files}
    hashes.update({f.name:ov.digest(f) for f in (wizard, setup, archive)})
    (output/'SHA256SUMS.txt').write_text(''.join(f'{d}  {n}\n' for n,d in sorted(hashes.items())), 'utf8')
    print('Wizard', wizard.stat().st_size, 'USB total', sum(i['size'] for i in files), flush=True)


if __name__ == '__main__':
    args = argparse.ArgumentParser()
    args.add_argument('archive', type=Path)
    args.add_argument('output', type=Path)
    ns = args.parse_args()
    ns.output.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory() as work:
        package(ns.archive.resolve(), ns.output.resolve(), Path(work))
