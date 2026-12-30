"""Plan the web installer from a complete, verified reference installation."""
from pathlib import Path
from zipfile import ZipFile
from tempfile import TemporaryDirectory
from shutil import copy2,copytree
import json,sys,hashlib
from prepare import ROOT, DOWNLOADS, sha, validate
sys.path.insert(0,str(ROOT/'scripts/windows'))
from components import assemble
from vendor_filter import include_member

def make(payload, bundle, cache):
    runtime=json.loads((ROOT/'tools/runtime.json').read_text('utf8'))
    sources=json.loads((ROOT/'tools/pypi.json').read_text('utf8'))
    if {key:m['sha256'] for key,m in sources.items()}!=json.loads((ROOT/'tools/wheels.json').read_text()):
        raise RuntimeError('Weryfikacja pakietów PyPI nie powiodła się')
    for key,label in [('llama.zip','llama.cpp'),('ggml.bin','Whisper small'),('en.zip','Argos EN-PL'),('pl.zip','Argos PL-EN')]:
        url,digest=DOWNLOADS[key]
        sources[key]=dict(project=label,url=url,size=(cache/key).stat().st_size,sha256=digest)
    for name,meta in sources.items():
        validate(cache/name,meta['sha256'])
        if (cache/name).stat().st_size!=meta['size']:
            raise ValueError(name)
        meta['files']=[]
    origins={}
    def add(dst,origin,member):
        if dst in origins:
            raise ValueError('Powtórzony cel '+dst)
        origins[dst]=(origin,member)
    for full,(origin,member,digest) in runtime.items():
        relative=full.split('/',1)[1]
        validate(payload/relative,digest)
        if origin not in ('py313.zip','built-in'):
            add(relative,origin,member)
    for file in sorted((ROOT/'scripts/windows/wheels').glob('*.whl')):
        with ZipFile(file) as pkg:
            for info in pkg.infolist():
                if not info.is_dir() and include_member(info.filename.split(".data/platlib/")[-1]):
                    add('runtime/Lib/site-packages/'+info.filename.split('.data/platlib/')[-1],file.name,info.filename)
    add('runtime/msvcp140.dll',*origins['runtime/Lib/site-packages/PySide6/msvcp140.dll'])
    for file in (payload/'speech').rglob('*.bin'):
        relative=file.relative_to(payload).as_posix()
        if relative=='speech/ggml-small-q5_1.bin':
            add(relative,'ggml.bin','')
        else:
            add(relative,'en.zip' if 'translate-en_pl' in relative else 'pl.zip',relative[7:])
    for file in sorted(payload.rglob('*')):
        if not file.is_file():
            continue
        rel=file.relative_to(payload).as_posix()
        if rel in origins:
            name,member=origins.pop(rel)
            sources[name]['files'].append([rel,member,file.stat().st_size,sha(file)])
            continue
        if rel.startswith(('engine/','runtime/','speech/')) and ('Wallfice/'+rel not in runtime and not rel.startswith('speech/')):
            raise RuntimeError('Nieznany składnik '+rel)
        if file.suffix.lower() in {'.exe','.dll','.pyd'} and rel!='Wallfice.exe':
            if runtime['Wallfice/'+rel][0]!='py313.zip':
                raise ValueError(rel)
        (bundle/rel).parent.mkdir(exist_ok=True,parents=True)
        copy2(file,bundle/rel)
    if origins or not all(v['files'] for v in sources.values()):
        raise ValueError('Niezgodny wykaz składników')
    # Preserve the locked, audited component manifest across clean builds.
    sources=dict(sorted(sources.items()))
    for key,source in sources.items():
        if key.startswith("pypdf-"):source["files"].sort()
    for directory in (bundle,payload):
        copy2(ROOT/'scripts/windows/components.py',directory/'components.py')
        (directory/'components.json').write_text(json.dumps(sources,ensure_ascii=False,indent=1)+'\n',encoding='utf8')
    print('Źródła instalatora',len(sources),'bajtów',sum(s['size'] for s in sources.values()),flush=True)
    with TemporaryDirectory(dir=bundle.parent) as tmp:
        check=copytree(bundle,Path(tmp)/'Wallfice')
        assemble(check,cache)
        def hashes(p):
            return {f.relative_to(p):sha(f) for f in p.rglob('*') if f.is_file()}
        actual,expected=hashes(check),hashes(payload)
        if actual!=expected:
            raise ValueError('Instalacja próbna nie odpowiada pełnemu pakietowi.')
        print('Zgodne pliki pełnej instalacji',len(actual),flush=True)

if __name__=='__main__':
    make(ROOT/'out/stage', ROOT/'out/web',ROOT/'.build-cache')
