"""Verify that unpacking the NSIS installer produced every staged byte."""
from pathlib import Path
import hashlib,sys,ast

def digest(f):
    with open(f,'rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()

def verify(payload,folder):
    if __package__:from .offline_help import verify as check_help
    else:from offline_help import verify as check_help
    targets=[f.parent for f in folder.rglob("start.py") if (f.parent/"runtime/pythonw.exe").is_file()]
    assert len(targets)==1,targets
    extracted=targets[0]
    if (payload/"docs/Poczta.md").exists():check_help(extracted)
    required={f.relative_to(payload) for f in payload.rglob("*") if f.is_file()}
    actual={f.relative_to(extracted) for f in extracted.rglob("*") if f.is_file()}
    missing=required-actual
    assert not missing,sorted(missing)[:10]
    extra=actual-required
    assert not extra-{Path("Odinstaluj.exe")},extra
    for p in required:
        assert digest(payload/p)==digest(extracted/p),p
        if p.suffix==".py" and p.parts[0]=="src":ast.parse((extracted/p).read_text("utf-8-sig"))
    assert not any(p.suffix in (".sqlite",".pyc",".wfs",".gguf") for p in required)
    print("Zgodne pliki instalatora",len(required))
    for f in ("Wallfice.exe","runtime/pythonw.exe","components.json","src/wallfice/ui/studio.py",
              "src/wallfice/resources/word-icons/Clock.png","NOTICE","THIRD-PARTY-NOTICES.md","components.py","LICENSE","PRIVACY.md","runtime/LICENSE.txt",
              "src/wallfice/ui/tool_catalog.py","src/wallfice/ui/project_tools.py"):
        assert Path(f) in required,f
    for f in ("scripts/windows/test_release.py","Sprawdz-Wallfice.cmd"):
        assert Path(f) not in required, f
    assert not any(p.parts[0] in ('tests','qa') for p in required)

if __name__=="__main__":verify(*(Path(arg).resolve() for arg in sys.argv[1:]))
