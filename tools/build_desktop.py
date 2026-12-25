"""Build web and offline installers from the same clean, verified Windows distribution."""
from pathlib import Path
import tempfile, zipfile, shutil
import preview_rc4 as nsis
from build import OUT,build,version
from scripts.windows.offline_help import verify

COMPONENTS = '494436d3a6760d0b209810bc596c64f4de66763f219c00634fcf1a1c0b8a37ea'

def portable(stage, archive):
    with zipfile.ZipFile(archive,'x',zipfile.ZIP_DEFLATED,compresslevel=5) as z:
        for path in sorted(stage.rglob('*')):
            if not path.is_file():continue
            entry=zipfile.ZipInfo('Wallfice/'+path.relative_to(stage).as_posix(),(2026,12,24,0,0,0))
            entry.compress_type=zipfile.ZIP_DEFLATED
            with z.open(entry,'w') as stream,path.open('rb') as source:
                shutil.copyfileobj(source,stream,1024*1024)

def package():
    from scripts.windows.demo_data import generate
    generate(nsis.ROOT)
    build()
    stage=OUT/'stage'
    verify(stage)
    if nsis.ov.digest(stage/'components.json')!=COMPONENTS:
        raise ValueError('Vendor lock changed. Review sources and file order before packaging.')
    output=Path('candidate').resolve()
    output.mkdir()
    archive=output/'Wallfice-3.0.0-Windows-x64.zip'
    portable(stage, archive)
    checksum=nsis.ov.digest(archive)
    print('Portable',archive.stat().st_size,checksum,flush=True)
    with tempfile.TemporaryDirectory() as work:
        nsis.package(archive,output,Path(work),expected=checksum,expected_components=COMPONENTS)
    for file in output.glob('*.exe'):version(file)
    for file in sorted(output.iterdir()):print('ASSET',file.name,file.stat().st_size,nsis.ov.digest(file))

if __name__=='__main__':package()
