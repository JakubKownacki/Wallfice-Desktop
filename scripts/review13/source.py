"""Ship all tracked files, plus required resources already verified during assembly."""
import subprocess, sys
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

stage=Path(sys.argv[1])
tracked={Path(k):Path(k) for k in subprocess.check_output(['git','ls-files','-z']).decode().split('\0') if k}
for f in (stage/'src').rglob('*'):
    if f.is_file() and f.suffix!='.pyc':
        path=f.relative_to(stage)
        if path in tracked and f.read_bytes()!=tracked[path].read_bytes():
            raise ValueError(f'Unexpected file {path}')
        tracked[path]=f
with ZipFile(sys.argv[2],'w',ZIP_DEFLATED,compresslevel=6) as z:
    for name,f in sorted(tracked.items()):
        z.write(f,'Wallfice-1.3.3/'+name.as_posix())
with ZipFile(sys.argv[2]) as z:
    assert z.testzip() is None
    print(len(z.namelist()),'source files')
