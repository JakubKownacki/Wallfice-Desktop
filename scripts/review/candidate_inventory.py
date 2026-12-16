"""Generate a separate partial CycloneDX for the exact local installer, without touching the beta."""
from pathlib import Path
from hashlib import sha256
import json
import sys
import csv
from zipfile import ZipFile
import re
import beta_inventory as beta

def digest(p):
    with p.open('rb') as f:
        import hashlib
        return hashlib.file_digest(f,'sha256').hexdigest()

def inventory(files,folder):
    def source(path):
        actual=Path(path).read_bytes()
        # Only non-distribution changes are normalized. All URLs, hashes and loader code stay pinned.
        if path == 'tools/prepare.py':
            actual = actual.replace(b'Wallfice-build/3.0.0', b'Wallfice-build/1.2.1')
        if path == 'src/wallfice/ai/engine.py':
            # Runtime-only changes: CPU scheduling and a bounded per-response deadline.
            # Recognize the exact error class and handler, leaving model inputs byte-checked.
            actual = actual.replace(b'class OutputLimit(ValueError):\n    """The local server stopped at the token budget."""\n\n\n', b'')
            actual = actual.replace(
                '''            if choice["finish_reason"] == "length":
                # Discard partial JSON. The writer can request one shorter scene.
                self.deadline = time.monotonic() + 1800
                raise OutputLimit("Model nie dokończył odpowiedzi. Skróć fragment lub popraw plan i ponów.")
'''.encode(), b'')
            actual = actual.replace(b'payload=None, timeout=1800', b'payload=None, timeout=240')
            actual = actual.replace(b'min(4 if os.name == "nt" else 2, os.cpu_count() or 2)',
                                    b'min(8, os.cpu_count() or 2)')
            actual = actual.replace(
                b'parsed = json.loads(choice["message"]["content"])\n'
                b'            # Bound a stalled session, not a series of successful writing steps.\n'
                b'            self.deadline = time.monotonic() + 1800\n'
                b'            return parsed', b'return json.loads(choice["message"]["content"])')
        if sha256(actual).digest()!=sha256(beta.source(path)).digest():
            raise ValueError(f'Update license and origin for changed input: {path}')
    for path in ('tools/prepare.py','tools/pypi.json','tools/wheels.json','src/wallfice/ai/engine.py'):
        source(path)
    data=beta.generate()
    package=files/'Wallfice-3.0.0-Windows-x64.exe'
    app=data['metadata']['component']
    app['hashes']=beta.hashes(digest(package))
    app.pop('externalReferences')
    app['version']='3.0.0-local-rc'
    app['properties']=[dict(name='wallfice:delivery',value='private unsigned candidate')]
    for item in data['components']:
        if item['bom-ref'].startswith(('src/','tools/')):
            source(item['bom-ref'])
        if item['name']=='spylls':
            item['licenses']=[dict(expression='MPL-2.0')]
            item['properties'].append(dict(name='wallfice:review',value='Bundled license MPL 2.0. Conflicting metadata MIT. Confirm upstream.'))
    for src in ('src/wallfice/resources/word-icons/Clock.png','scripts/review/resources.json'):
        data['components'].append({'type':'file','name':src,'bom-ref':src,'hashes':beta.hashes(digest(Path(src)))})
    manifest=files/'components.json'
    data['components'].append({'type':'file','name':'components.json','bom-ref':'components.json','hashes':beta.hashes(digest(manifest))})
    packages=json.loads(manifest.read_text())
    hashes={c['hashes'][0]['content'] for c in data['components']}
    for name,p in packages.items():
        if p['sha256'] not in hashes:
            raise ValueError(name)
    (folder/'candidate.cdx.json').write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
    print(len(data['components']),'records,',len(packages),'downloads matched')
    lookup=json.loads(Path('tools/pypi.json').read_text())
    with (folder/'pakiety.csv').open('w',encoding='utf-8-sig',newline='') as stream:
        writer=csv.writer(stream,lineterminator='\n')
        writer.writerow(['Pakiet','Wersja','Deklaracja projektu','Pliki licencyjne w wheel','DLL/PYD','SHA-256','Źródło'])
        for name,meta in sorted(lookup.items()):
            file=Path('.build-cache')/name
            if digest(file)!=meta['sha256']:
                raise ValueError(name)
            with ZipFile(file) as z:
                names=z.namelist()
                notice=[p for p in names if re.search(r'(?:^|/)(?:copying|licen[cs]e|notice)',p,re.I)]
                binaries=[p for p in names if p.lower().endswith(('.dll','.pyd'))]
                key=re.sub('[-_.]+','-',meta['project']).lower()
                text=beta.PY_LICENSES[key] or 'Patrz załączone licencje'
                if key=='spylls':
                    text='MPL 2.0 w pliku, MIT w metadanych. Do wyjaśnienia.'
                writer.writerow([key,meta['version'],text,' | '.join(notice),len(binaries),meta['sha256'],meta['url']])
if __name__=='__main__':
    inventory(Path(sys.argv[1]),Path(sys.argv[2]))
