"""Static Windows x64 check for direct imports of the new native modules. Needs objdump."""
from pathlib import Path
import subprocess,sys,re
base=Path(sys.argv[1])/"runtime"
site=base/"Lib/site-packages"
roots=[site/"ctranslate2",site/"numpy",site/"numpy.libs",site/"sentencepiece",site/"sentencepiece.libs"]
binaries=[p for root in roots for p in root.rglob("*") if p.suffix.lower() in (".dll",".pyd")]
binaries.extend(p for p in site.iterdir() if p.name.lower().startswith(("_pywhispercpp","ggml","whisper-","vcomp140-","msvcp140-")))
have={p.name.lower() for p in base.rglob("*") if p.is_file()}
external=set()
for p in binaries:
    data=subprocess.check_output(["objdump","-p",str(p)]).decode("utf8","replace")
    assert "pei-x86-64" in data,p.name
    for name in re.findall("DLL Name: (.+)",data):
        name=name.strip().lower()
        if name not in have and not name.startswith(("api-ms-win-", "ext-ms-win-")):external.add(name)
print("Moduły PE x64",len(binaries))
print("Pozostałe biblioteki systemowe",", ".join(sorted(external)))
