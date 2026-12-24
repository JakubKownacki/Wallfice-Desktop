"""Rebuild RC7 with the exact RC4 vendor runtime, media and license files."""
from pathlib import Path
import tempfile
import sys
import shutil
import zipfile
import ast
import preview_rc4 as base


def refresh(original, dest):
    if base.ov.digest(original)!=base.PORTABLE:
        raise ValueError('Expected the verified RC4 base')
    root=base.ROOT
    prefix='Wallfice/'
    sources={prefix+p.relative_to(root).as_posix():p for p in (root/'src').rglob('*.py')}
    for path in sources.values():
        ast.parse(path.read_text(encoding='utf-8-sig'),str(path))
    with zipfile.ZipFile(original) as src,zipfile.ZipFile(dest,'x',zipfile.ZIP_DEFLATED,compresslevel=5) as out:
        names=set(src.namelist())
        if len(names)!=len(src.namelist()):raise ValueError('Duplicate entry')
        for name in sorted(names|sources.keys()):
            entry=zipfile.ZipInfo(name,(2026,12,24,0,0,0))
            entry.compress_type=zipfile.ZIP_DEFLATED
            with out.open(entry,'w') as stream:
                if name in sources:
                    stream.write(sources[name].read_bytes())
                else:
                    with src.open(name) as f:shutil.copyfileobj(f,stream,1024*1024)
    print('Portable',dest.stat().st_size,base.ov.digest(dest),flush=True)


def build(original,output):
    output.mkdir(parents=True,exist_ok=False)
    archive=output/'Wallfice-3.0.0-RC7-Windows-x64.zip'
    refresh(original,archive)
    with tempfile.TemporaryDirectory() as work:
        base.package(archive,output,Path(work),expected=base.ov.digest(archive))


if __name__=='__main__':build(*(Path(f).resolve() for f in sys.argv[1:]))
