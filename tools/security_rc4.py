"""Rebuild RC4 from the published RC3 portable archive and the locked PDF wheel."""
from hashlib import file_digest, sha256
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
BASE = '33f188fdbc8c0b572cd70eb432c425064ce638aecccae67788cca58b24ea358c'
PREFIX = 'Wallfice/runtime/Lib/site-packages/'
EXCLUDED = {'PIL/ImageMath.py', 'PIL/_imagingmath.cp313-win_amd64.pyd', 'PIL/_imagingmath.pyi'}


def digest(path):
    with path.open('rb') as f:
        return file_digest(f, 'sha256').hexdigest()


def build(original, pdf, output):
    sources = json.loads((ROOT/'tools/pypi.json').read_text('utf8'))
    runtime = json.loads((ROOT/'tools/runtime.json').read_text('utf8'))
    wheel = 'pypdf-7.4.2-py3-none-any.whl'
    if digest(original) != BASE or digest(pdf) != sources[wheel]['sha256']:
        raise ValueError('Wrong RC3 archive or pypdf wheel')
    with ZipFile(original) as base, ZipFile(pdf) as z:
        components = json.loads(base.read('Wallfice/components.json'))
        prior = components.pop('pypdf-6.21.4-py3-none-any.whl')
        omit = {'Wallfice/'+row[0] for row in prior['files']}
        omit.update(PREFIX+x for x in EXCLUDED)
        if not omit.issubset(base.namelist()):
            raise ValueError('Unexpected base runtime')
        pillow = components['pillow-13.0.0-cp313-cp313-win_amd64.whl']
        pillow['files'] = [row for row in pillow['files'] if row[1] not in EXCLUDED]
        for dest, member, _, checksum in pillow['files']:
            if runtime['Wallfice/'+dest][1:] != [member, checksum]:
                raise ValueError(member)
        components[wheel] = dict(sources[wheel], files=[])
        updates = {}
        for member in sorted(z.namelist()):
            name = PREFIX+member
            data = z.read(member)
            checksum = sha256(data).hexdigest()
            if runtime[name] != [wheel, member, checksum]:
                raise ValueError(member)
            updates[name] = data
            components[wheel]['files'].append([name.split('/', 1)[1], member, len(data), checksum])
        for doc in ('docs/Instrukcja.md', 'docs/Zaleznosci.md'):
            updates['Wallfice/'+doc] = (ROOT/doc).read_bytes()
        manifest = (json.dumps(dict(sorted(components.items())), ensure_ascii=False, indent=1)+'\n').encode()
        updates['Wallfice/components.json'] = manifest
        print('Manifest', sha256(manifest).hexdigest(), flush=True)
        members = (set(base.namelist()) - omit) | set(updates)
        if not members.issuperset(runtime):
            raise ValueError('Incomplete runtime')
        with ZipFile(output, 'x') as archive:
            for name in sorted(members):
                data = updates[name] if name in updates else base.read(name)
                if name in runtime and sha256(data).hexdigest() != runtime[name][2]:
                    raise ValueError(name)
                entry = ZipInfo(name, (2026, 12, 24, 0, 0, 0))
                archive.writestr(entry, data, compress_type=ZIP_DEFLATED, compresslevel=5)
    print('Portable', digest(output))


if __name__ == '__main__':
    build(*(Path(x) for x in sys.argv[1:]))
