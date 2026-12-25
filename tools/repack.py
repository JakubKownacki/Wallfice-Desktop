"""Repack the two SignPath outputs and compare every file after extraction.
Trust is finally checked using Authenticode on Windows, before any app is run.
"""
from pathlib import Path
import os, shutil
import struct
import sys
from build import ROOT, OUT, PKG, run, version

def require_certificate(path):
    with path.open('rb') as f:
        f.seek(60)
        offset, = struct.unpack('<I', f.read(4))
        f.seek(offset)
        if f.read(4) != b'PE\x00\x00':
            raise ValueError(f'Niepoprawny plik PE {path}')
        f.seek(offset+24)
        magic, = struct.unpack('<H', f.read(2))
        directory = {0x10b:96, 0x20b:112}[magic]
        f.seek(offset+24+directory+8*4)
        start, size = struct.unpack('<II', f.read(8))
        if not start or size < 8 or start+size > path.stat().st_size:
            raise ValueError(f'Brak danych podpisu {path}')
    version(path)

def repack():
    if not __debug__:
        raise RuntimeError('Testy wymagają włączonych asercji')
    signed = ROOT/'signed'/'parts'
    for name in ('Wallfice.exe','Odinstaluj.exe'):
        require_certificate(signed/name)
    stage = OUT/'web'
    from shipping import public_help
    from preview_rc4 import build_carrier
    for target in (stage, OUT/'stage'):
        shutil.copyfile(signed/'Wallfice.exe',target/'Wallfice.exe')
        public_help(target)
    result = OUT/'candidate'
    result.mkdir()
    installer = result/PKG
    run(sys.executable,'scripts/windows/build_installer.py',stage,installer,
        '--installed',OUT/'stage','--final-uninstaller',signed/'Odinstaluj.exe')
    version(installer)
    check = OUT/'verify-candidate'
    run(os.environ.get('SEVENZIP') or shutil.which('7zz') or '7z','x',installer,'-o'+str(check),'-y','-bso0')
    run(sys.executable,'scripts/windows/verify_stage.py',stage,check)
    uninstallers = list(check.rglob('Odinstaluj.exe'))
    if len(uninstallers)!=1 or uninstallers[0].read_bytes() != (signed/'Odinstaluj.exe').read_bytes():
        raise ValueError('Niezgodny deinstalator')
    from offline import BASIC, distribution
    distribution(signed)
    shutil.copyfile(OUT / "files" / BASIC, result / BASIC)
    # The legacy package has its own manifest. Add speech parts only for USB.
    import tempfile
    with tempfile.TemporaryDirectory() as work:
        carrier = build_carrier(OUT/'offline', result, Path(work), stage/'components.json',
                                uninstaller=signed/'Odinstaluj.exe')
        version(carrier)

if __name__ == '__main__':
    repack()
