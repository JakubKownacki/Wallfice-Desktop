"""Pack a staged end-user distribution with NSIS 3."""
import argparse
from pathlib import Path
import struct
import subprocess
from tempfile import TemporaryDirectory

def removal_commands(payload):
    entries = sorted(payload.rglob("*"))
    def dest(path):
        item = str(path.relative_to(payload)).replace("/", "\\").replace("$", "$$")
        return '"$0\\' + item + '"'
    files = ["Delete " + dest(p) for p in entries if p.is_file()]
    # All editions share the same signed uninstaller. Never use a wildcard
    # or recurse through a directory which can contain user files.
    managed = [payload / "full-install.json", payload / "offline-sha256.json"]
    managed.extend(payload / "speech" / f"Wallfice-Mowa.{i:03d}" for i in range(1, 5))
    files.extend("Delete " + dest(p) for p in managed if not p.is_file())
    dirs = sorted((p for p in entries if p.is_dir()), key=lambda p: -len(p.parts))
    files.extend([r'Delete "$0\models\Qwen3-4B-Instruct-2507-Q4_K_M.gguf"', r'RMDir "$0\models"'])
    return "\n".join(files + ["RMDir " + dest(p) for p in dirs])

def validate_launcher(file):
    data = file.read_bytes()
    if data[:2] == b"MZ" and len(data) >= 64:
        offset, = struct.unpack_from("<I", data, 60)
        if offset + 94 <= len(data) and data[offset:offset+4] == b"PE\0\0":
            machine, = struct.unpack_from("<H", data, offset+4)
            magic, = struct.unpack_from("<H", data, offset+24)
            subsystem, = struct.unpack_from("<H", data, offset+24+68)
            if (machine, magic, subsystem) == (0x8664, 0x20b, 2):
                return
    raise ValueError("Wallfice.exe musi być programem okienkowym dla Windows x64.")


def build(payload, output, export_uninstaller=None, final_uninstaller=None, installed=None, offline=False, split_speech=False):
    for name in ("Wallfice.exe", "start.py", "runtime/pythonw.exe", "runtime/LICENSE.txt", "components.json", "components.py", "LICENSE", "PRIVACY.md"):
        if not (payload/name).is_file():
            raise ValueError(f"Brak pliku w wydaniu: {name}")
    validate_launcher(payload/"Wallfice.exe")
    with TemporaryDirectory() as temp:
        manifest = Path(temp)/"uninstall.nsh"
        manifest.write_text(removal_commands(installed or payload), encoding="utf-8-sig")
        options = []
        if not offline and (payload/"runtime/Lib/site-packages/PySide6/Qt6Core.dll").is_file():
            options.append("-DBUNDLED")
        if split_speech:
            if "-DBUNDLED" not in options or not (payload/"src/wallfice/speech_part.py").is_file():
                raise ValueError("The speech volume requires a complete bundled installer")
            options.append("-DSPLIT_SPEECH")
        if offline:
            if not (payload/"offline-sha256.json").is_file():
                raise ValueError("Brak manifestu wersji offline")
            options.append("-DOFFLINE")
            if (payload/"full-install.json").is_file():
                options.append("-DALL_MODELS")
        if export_uninstaller:
            options.append(f"-DEXPORT_UNINSTALLER={export_uninstaller.resolve()}")
        if final_uninstaller:
            if not final_uninstaller.is_file():
                raise FileNotFoundError(final_uninstaller)
            options.append(f"-DFINAL_UNINSTALLER={final_uninstaller.resolve()}")
        subprocess.run(["makensis", "-V2", *options, f"-DPAYLOAD={payload}", f"-DOUTPUT={output}",
                        f"-DMANIFEST={manifest}", str(Path(__file__).with_name("Wallfice.nsi"))], check=True)

if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("payload",type=Path)
    cli.add_argument("output",type=Path)
    cli.add_argument("--installed",type=Path,required=True)
    cli.add_argument("--offline",action="store_true")
    cli.add_argument("--split-speech",action="store_true")
    group = cli.add_mutually_exclusive_group()
    group.add_argument("--export-uninstaller", type=Path)
    group.add_argument("--final-uninstaller", type=Path)
    args = cli.parse_args()
    build(args.payload.resolve(),args.output.resolve(), args.export_uninstaller, args.final_uninstaller, args.installed.resolve(),args.offline,args.split_speech)
