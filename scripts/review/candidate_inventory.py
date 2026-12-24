"""Generate a separate partial CycloneDX for the exact local installer, without touching the beta."""
from pathlib import Path
from hashlib import sha256
import json
import sys
import csv
from zipfile import ZipFile
import re
import beta_inventory as beta

# RC4 updates the PDF wheel only. Keep the beta inventory and its licenses immutable.
# Both complete locks are pinned so an unreviewed download still stops packaging.
RC4_LOCKS = {
    'tools/pypi.json': '73606e4272bdd8fa9a2a5ac92fb065294defbc4912fcfa6324187a70631c9afb',
    'tools/wheels.json': 'e41b1c4a7a468c36d40143a66a806496581f3db48d59c7b8f7ef26d15330ef30',
}


def rc4_pdf():
    for path, expected in RC4_LOCKS.items():
        if digest(Path(path)) != expected:
            raise ValueError(f'Update license and origin for changed input: {path}')
    wheels = json.loads(Path('tools/wheels.json').read_text())
    packages = json.loads(Path('tools/pypi.json').read_text())
    if wheels != {n: item['sha256'] for n, item in packages.items()}:
        raise ValueError('Wheel digest mismatch')
    original = json.loads(beta.source('tools/pypi.json'))
    original.pop('pypdf-6.21.4-py3-none-any.whl')
    pdf = packages.pop('pypdf-7.4.2-py3-none-any.whl')
    if packages != original:
        raise ValueError('Unexpected dependency change')
    ref = 'pkg:pypi/pypdf@' + pdf['version']
    return beta.component(ref, 'library', 'pypdf', pdf['version'], pdf['sha256'],
                          pdf['url'], 'BSD-3-Clause', 'installer-download', purl=ref)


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
            # Streaming and CPU management changed. Pin this audited revision and
            # require byte-identical model name, URL, revision, digest and build.
            if sha256(actual).hexdigest() != '52259f5c1cc7bf3488f72dc65a971fb574beb0d96adff0ac803bbf83d0fcc9ad':
                raise ValueError(f'Unreviewed engine: {path}')
            keys = (b'MODEL = ', b'REV = ', b'URL = ', b'SHA = ', b'BUILD = ')
            def inputs(data):
                return [line for line in data.splitlines() if line.startswith(keys)]
            if inputs(actual) != inputs(beta.source(path)) or len(inputs(actual)) != len(keys):
                raise ValueError('Model source changed')
            return
        if sha256(actual).digest()!=sha256(beta.source(path)).digest():
            raise ValueError(f'Update license and origin for changed input: {path}')
    for path in ('tools/prepare.py','src/wallfice/ai/engine.py'):
        source(path)
    data=beta.generate()
    pdf, = (c for c in data['components'] if c['name'] == 'pypdf')
    data['components'][data['components'].index(pdf)] = rc4_pdf()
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
    for package in packages.values():
        if package.get('project', '').lower() == 'pillow':
            if any(Path(row[1]).name.lower().startswith(('imagemath.', '_imagingmath.'))
                   for row in package['files']):
                raise ValueError('Unexpected ImageMath in installed Pillow')
            pillow, = (c for c in data['components'] if c['name'] == 'pillow')
            pillow['properties'].append(dict(name='wallfice:excluded', value='PIL.ImageMath, PIL._imagingmath'))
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
