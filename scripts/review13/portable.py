from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED
import hashlib,sys,struct,subprocess,shutil,json
def sha(f):
 with f.open('rb') as src:return hashlib.file_digest(src,'sha256').hexdigest()
inst=Path(sys.argv[1]).resolve()
def items(p):return sorted(k.relative_to(p) for k in p.rglob('*') if k.is_file())
paths=items(inst)
if sys.argv[3:]:
 if sys.argv[3:]!=['--split-speech']:raise ValueError("Unknown arguments")
 paths.remove(Path('speech/ggml-small-q5_1.bin'))
for path in ['Wallfice.exe','runtime/pythonw.exe','runtime/python313.dll','runtime/Lib/site-packages/PySide6/Qt6Core.dll']:
 raw=(inst/path).read_bytes()[:4096]
 assert raw[:2]==b'MZ' and raw[struct.unpack_from('<I',raw,60)[0]:][:6]==b'PE\x00\x00\x64\x86'
 print('Windows amd64',path)
out=Path(sys.argv[2])
with ZipFile(out,'w',ZIP_DEFLATED,compresslevel=9) as z:
 for k in paths:z.write(inst/k,'Wallfice/'+k.as_posix())
with ZipFile(out) as z:
 assert len(z.infolist())==len(paths)
 for k in paths:
  with z.open('Wallfice/'+k.as_posix()) as f:assert hashlib.file_digest(f,'sha256').hexdigest()==sha(inst/k),k
print('Portable verified',len(paths),out.stat().st_size,sha(out))
