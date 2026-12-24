"""Recheck the installed files independently of the downloader on a clean CI host."""
import hashlib
import json
from pathlib import Path
import sys


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def inspect(root, manifest):
    if digest(root / "components.json") != digest(manifest):
        raise ValueError("Installer manifest differs from the original build")
    seen = set()
    packages = json.loads(manifest.read_text("utf-8"))
    if any(x.get("project", "").lower() in {"pillow", "pypdf"} for x in packages.values()):
        site = root / "runtime/Lib/site-packages"
        if not (site / "pypdf-7.4.2.dist-info/METADATA").is_file():
            raise ValueError("Missing patched pypdf")
        if any(p.name != "pypdf-7.4.2.dist-info" for p in site.glob("pypdf-*.dist-info")):
            raise ValueError("Stale pypdf")
        for path in (site / "PIL").rglob("*"):
            if path.name.casefold().startswith(("imagemath.", "_imagingmath.")):
                raise ValueError("ImageMath must not be in the installed runtime")
    for package in packages.values():
        for relative, _member, size, expected in package["files"]:
            path = (root / relative).resolve()
            if not path.is_relative_to(root) or path in seen:
                raise ValueError(f"Unexpected component path {relative}")
            if path.stat().st_size != size or digest(path) != expected:
                raise ValueError(f"Installed file mismatch {relative}")
            seen.add(path)
    if not seen:
        raise ValueError("Empty manifest")
    print(f"Verified {len(seen)} downloaded files after installation")


if __name__ == "__main__":
    inspect(Path(sys.argv[1]).resolve(), Path(sys.argv[2]))
