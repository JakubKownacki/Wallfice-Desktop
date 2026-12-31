"""Reproduce the offline Windows payload using the hash-pinned public portable runtime."""
import hashlib
from pathlib import Path
import shutil
import sys
import zipfile

ARCHIVE = '404e5b0eaef60b7de4b5900346a7f1f6c4b8919cd8268ca71532696c931af015'
EXPECTED = '58de929097f6489e015ab3cdcbddbad936b2ad6115c6652d674b35e51e1b2e4c'


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def manifest(root):
    return {f.relative_to(root).as_posix():digest(f) for f in sorted(root.rglob('*')) if f.is_file()}


def check(root):
    data = manifest(root)
    data.pop('Wallfice.exe')
    body = ''.join(f'{v}  {k}\n' for k,v in sorted(data.items()))
    return hashlib.sha256(body.encode()).hexdigest()


def bundle_voice(target, cache=None):
    """Bundle the same verified voice used by offline playback, including attribution."""
    import runpy
    import subprocess
    data = runpy.run_path("src/wallfice/office/voice_assets.py")
    folder = target / "speech" / "piper"
    folder.mkdir(parents=True, exist_ok=True)
    items = [(url.rsplit("/", 1)[1], url, size, sha) for url, size, sha in
             data["COMMON"] + data["WINDOWS"] + data["VOICES"]["gosia"]]
    items.extend([
        ("legal/MODEL_CARD.gosia", data["BASE"]+"pl/pl_PL/gosia/medium/MODEL_CARD",
         452, "238bae411adb04592aedec7f297270323b6f6f4a41542232cfc1c25fb61f75a9"),
        ("legal/MODEL_REPO.md", data["BASE"]+"README.md",
         497, "33e93643fce5180886300f9f0070eeeab8af148efb8e84361f8904def80fd9fb"),
    ])
    for rel, url, size, sha in items:
        dest = folder / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        if cache is None:
            subprocess.run(["curl", "--fail", "--location", "--proto", "=https",
                            "--proto-redir", "=https", "--retry", "3", "--max-time", "300",
                            "--output", str(dest), url], check=True)
        else:
            shutil.copyfile(cache / rel, dest)
        if dest.stat().st_size != size or digest(dest) != sha:
            raise ValueError(f"Incorrect voice asset: {rel}")


def main():
    archive, launcher, target = map(Path, sys.argv[1:])
    if digest(archive) != ARCHIVE or target.exists():
        raise ValueError('Incorrect archive or non-empty destination')
    target.mkdir()
    with zipfile.ZipFile(archive) as z:
        for m in z.infolist():
            rel = Path(m.filename).relative_to('Wallfice')
            if m.is_dir() or rel.parts[0] == 'examples' or rel.as_posix().startswith('src/wallfice/resources/fala/'):
                continue
            if '..' in rel.parts or rel.is_absolute() or rel.suffix == '.py' and rel.parts[0]=='src':
                continue
            to = target/rel
            to.parent.mkdir(exist_ok=True,parents=True)
            with to.open('xb') as f,z.open(m) as b:
                shutil.copyfileobj(b,f)
    for f in Path("src").rglob("*"):
        if f.is_file() and '__pycache__' not in f.parts and f.suffix != '.pyc' and '/resources/fala/' not in f.as_posix():
            (target/f).parent.mkdir(exist_ok=True, parents=True)
            shutil.copyfile(f,target/f)
    for f in ('NOTICE','Pierwsze-kroki.txt','PRIVACY.md','THIRD-PARTY-NOTICES.md','start.py',
              'docs/Instrukcja.md','docs/Funkcje.md','docs/Praca-z-plikami.md','docs/USB.md','docs/Zaleznosci.md','docs/Poczta.md'):
        shutil.copyfile(f,target/f)
    # Keep the web catalogue online while installing a self-contained help tree.
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'windows'))
    from offline_help import install
    install(target)
    shutil.copyfile('scripts/windows/components.py',target/'components.py')
    shutil.copyfile(launcher,target/'Wallfice.exe')
    voice=Path('espeakng_loader-0.2.4-py3-none-win_amd64.whl')
    if digest(voice)!='41f1e08ac9deda2efd1ea9de0b81dab9f5ae3c4b24284f76533d0a7b1dd7abd7':
        raise ValueError('Incorrect speech runtime')
    shutil.copyfile(voice,target/'speech'/voice.name)
    bundle_voice(target)
    result=check(target)
    print('Payload without separately compiled launcher',result,flush=True)
    if result!=EXPECTED:
        raise ValueError("Files differ from the locally tested package")

if __name__ == '__main__':
    main()
