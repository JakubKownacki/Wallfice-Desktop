"""Cross-build the small GUI launcher with Zig 0.14.1; accepts an absolute output path."""
import argparse
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[2]

def build(output, zig):
    output.parent.mkdir(parents=True, exist_ok=True)
    windows = ROOT/"scripts/windows"
    with TemporaryDirectory() as temp:
        resource = Path(temp)/"launcher.res"
        subprocess.run([zig,"rc","/I",str(ROOT/"src/wallfice/resources"),"/fo",str(resource),
                        str(windows/"launcher.rc")],check=True)
        subprocess.run([zig,"cc","-target","x86_64-windows-gnu","-O2","-municode",
                        "-Wl,--subsystem,windows","-s",str(windows/"launcher.c"),str(resource),
                        "-o",str(output)],check=True)

if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("output",type=Path)
    cli.add_argument("--zig",default="zig")
    args = cli.parse_args()
    build(args.output.resolve(), args.zig)
