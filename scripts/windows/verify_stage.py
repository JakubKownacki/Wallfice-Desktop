"""Verify that unpacking the NSIS installer produced every staged byte."""
from pathlib import Path
import hashlib,sys,ast

def digest(f):
    with open(f,'rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()

def verify(payload,folder):
    targets=[f.parent for f in folder.rglob("start.py") if (f.parent/"runtime/pythonw.exe").is_file()]
    assert len(targets)==1,targets
    extracted=targets[0]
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
    for f in ("Wallfice.exe","runtime/pythonw.exe","engine/llama-server.exe","src/wallfice/ui/studio.py",
              "runtime/Lib/site-packages/pptx/__init__.py","runtime/Lib/site-packages/PySide6/plugins/platforms/qwindows.dll",
              "scripts/windows/test_release.py","Sprawdz-Wallfice.cmd"):
        assert Path(f) in required,f

if __name__=="__main__":verify(*(Path(arg).resolve() for arg in sys.argv[1:]))
