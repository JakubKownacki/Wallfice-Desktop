"""Generate and inspect the unsigned Wallfice Windows test installer. Does not publish."""
from pathlib import Path
import os,sys,hashlib,subprocess,shutil,re,struct,ast,zipfile
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'out'
VER='3.0.0.10'
PKG='Wallfice-3.0.0-Windows-x64.exe'
def check_deps():
    paths=set()
    for entry in (ROOT/'tools/deps.sha256').read_text('utf8').splitlines():
        h,rel=entry.split('  ',1)
        if rel in paths or not re.fullmatch('[a-f0-9]{64}',h) or not (ROOT/rel).resolve().is_relative_to(ROOT): raise ValueError(rel)
        paths.add(rel)
        with (ROOT/rel).open('rb') as f:
            if hashlib.file_digest(f,'sha256').hexdigest()!=h:raise RuntimeError('Niezgodne SHA-256 dla '+rel)
    supplied={p.relative_to(ROOT).as_posix() for p in (ROOT/'scripts/windows/wheels').iterdir() if p.is_file()}
    supplied.update(p.relative_to(ROOT).as_posix() for p in (ROOT/'speech').rglob('*') if p.is_file())
    from prepare import verify_runtime
    verify_runtime(ROOT/'Runtime-Windows-x64.zip')
    if supplied!=paths:raise RuntimeError(f'Niezgodna lista danych: {supplied^paths}')
    print('SHA-256 · zgodne dane wejściowe',len(paths),flush=True)
def version(p):
    with p.open('rb') as f:header=f.read(512*1024)
    if not all(s.encode('utf-16le') in header for s in ['Wallfice',VER,'ProductVersion','ProductName']):raise ValueError('Metadane wersji '+p.name)
    offset=struct.unpack_from('<I',header,60)[0]
    if header[offset:offset+4]!=b'PE\x00\x00':raise ValueError(p)
    print('PE',p.name,'·',VER,flush=True)
def run(*args):
    print('>',*args,flush=True)
    subprocess.run(args,cwd=ROOT,check=True)
def build():
    if not __debug__:raise RuntimeError("Uruchom testy bez opcji -O")
    if OUT.exists():raise FileExistsError('Użyj czystej kopii projektu, katalog out już istnieje.')
    from prepare import graphics
    graphics()
    run(sys.executable,'scripts/review/resources.py')
    check_deps()
    zig=os.environ.get('ZIG','zig')
    if subprocess.check_output([zig,'version'],text=True).strip()!='0.14.1':raise RuntimeError("Wymagany Zig 0.14.1")
    if not shutil.which("makensis"):raise RuntimeError("Brak NSIS 3")
    unzip=os.environ.get('SEVENZIP') or shutil.which('7zz') or shutil.which('7z')
    if not unzip:raise RuntimeError('Brak 7-Zip')
    os.environ['PYTHONDONTWRITEBYTECODE']='1'
    OUT.mkdir()
    def task(name,*args):run(sys.executable,'scripts/windows/'+name+'.py',*args)
    starter=OUT/'Wallfice.exe'
    stage=OUT/'stage'
    check=OUT/'check'
    result=OUT/'files'
    result.mkdir()
    installer=result/PKG
    task('build_launcher',starter,'--zig',zig)
    version(starter)
    task('stage_release',ROOT/'Runtime-Windows-x64.zip',starter,stage)
    run(sys.executable,'scripts/review/resources.py',stage)
    run(sys.executable,'scripts/qa12/native.py',stage)
    from websetup import make
    web=OUT/'web'
    make(stage,web,ROOT/'.build-cache')
    task('build_installer',web,installer,'--installed',stage,'--export-uninstaller',OUT/'Odinstaluj.exe')
    version(installer)
    run(unzip,'x',installer,'-o'+str(check),'-y','-bso0')
    task('verify_stage',web,check)
    with installer.open('rb') as f:
        digest=hashlib.file_digest(f,'sha256').hexdigest()
    print('SHA-256',digest,installer.name,flush=True)
    (result/'SHA256SUMS.txt').write_text(f'{digest}  {installer.name}\n',encoding='ascii')
if __name__=='__main__':build()
