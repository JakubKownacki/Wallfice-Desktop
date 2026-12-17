"""Run extracted offline installer model assembly with host Python, without launching a PE."""
import hashlib
import json
from pathlib import Path
import tempfile
import time
import subprocess
import sys
import shutil
import os

from scripts.windows import offline_verify as ov

def check(payload,usb):
    # Use same-volume links to verified read-only program files for this test.
    # In particular the Windows runtime is never executed on the test host.
    assert ov.digest(payload/'components.py') == ov.digest(Path(ov.__file__))
    with tempfile.TemporaryDirectory(dir=payload.parent) as tmp:
        target=Path(tmp)/'Wallfice'
        shutil.copytree(payload,target,copy_function=os.link,
                        ignore=shutil.ignore_patterns('Wallfice-Mowa.00?', '__pycache__'))
        prog=target/'components.py'
        def run(exe):
            return subprocess.run([sys.executable,'-I','-B','-X','utf8','-u',prog,exe],
                                  capture_output=True,text=True,timeout=420)
        original=(target/'start.py').read_bytes()
        (target/'start.py').unlink()
        (target/'start.py').write_bytes(original+b'\n')
        p=run(usb/'Wallfice-Instaluj.exe')
        assert p.returncode and 'Niezgodny zestaw' in p.stderr and not (target/'models').exists(),p
        print('Modified application rejected')
        (target/'start.py').write_bytes(original)
        p=run(Path(tmp)/'Wallfice-Instaluj.exe')
        assert p.returncode and 'Wallfice-Mowa.001' in p.stderr and not (target/'models').exists(),p
        print('Missing parts rejected')
        start=time.monotonic()
        p=run(usb/'Wallfice-Instaluj.exe')
        print(p.stdout,flush=True)
        assert not p.returncode,p.stderr
        assert ov.digest(target/'models'/ov.MODEL)==ov.SHA
        packs=json.loads((target/'full-install.json').read_text('utf8'))
        assert len(packs)==4
        for part,(size,sha,_) in packs.items():
            dest=target/'speech'/part
            assert dest.stat().st_size==size and ov.digest(dest)==sha
        print('Model assembly, readback and verification OK',round(time.monotonic()-start,1),'s')

if __name__=='__main__':
    check(*[Path(a).resolve() for a in sys.argv[1:]])
