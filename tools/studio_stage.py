import os,hashlib,sys,json,zipfile
from pathlib import Path
src=Path(sys.argv[1])
stage=Path("installed")
web=Path("web")
manifest={}
with zipfile.ZipFile(src) as z:
    external={path:(size,sha) for obj in json.loads(z.read('Wallfice/components.json')).values() for path,member,size,sha in obj['files']}
    payload=hashlib.sha256()
    for f in z.infolist():
        name=Path(f.filename).relative_to('Wallfice').as_posix()
        if name in manifest or '..' in name or name.startswith('/') or '\\' in name: raise ValueError(name)
        data=z.read(f)
        digest=hashlib.sha256(data).hexdigest()
        payload.update((digest+'  '+name+'\n').encode())
        manifest[name]=digest
        p=stage/name
        p.parent.mkdir(parents=True,exist_ok=True)
        p.write_bytes(data)
        os.utime(p,(1798429072,1798429072))
        if name in external:
            if external.pop(name)!=(len(data),digest): raise ValueError(name)
        else:
            (web/name).parent.mkdir(parents=True,exist_ok=True)
            os.link(p,web/name)
    if external or len(manifest)!=2842 or payload.hexdigest()!='555f25ed89eef8acfe1b8e52c7368471ba39eb3bc4f8ee43eb6ea4a1e3f5d257':
        raise ValueError('Package differs from the original Studio WWW archive')
    print('All files verified:',len(manifest))
    Path('manifest.json').write_text(json.dumps(manifest),encoding='utf-8')
