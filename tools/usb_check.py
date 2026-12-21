"""Generate a read-only, self-contained offline check for the specific USB set."""
from pathlib import Path
import json
import sys
import re

def build(usb,sums,target):
    files=[]
    for line in sums.read_text(encoding="utf-8-sig").splitlines():
        sha,name=line.split('  ')
        assert re.fullmatch(r'Wallfice-(?:Instaluj\.exe|Qwen\.00[1-5]|Mowa\.00[1-4])', name)
        assert re.fullmatch('[a-f0-9]{64}',sha)
        files.append(dict(name=name,size=(usb/name).stat().st_size,sha=sha))
    assert len({f['name'] for f in files})==len(files)==10
    files.sort(key=lambda f:f['name'])
    html=Path(__file__).with_suffix('.html').read_text('utf-8')
    target.write_text(html.replace('/*PACKS*/[]',json.dumps(files)),encoding='utf-8')

if __name__=='__main__':
    build(*map(Path,sys.argv[1:]))
