"""Audit every locked dependency, then determine applicability to the Windows payload."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import urllib.request
import zipfile

TOOLS = Path(__file__).resolve().parents[2] / "tools"
WHEEL = "pillow-13.0.0-cp313-cp313-win_amd64.whl"
SHA = "9dda0788a9932776a75d8bcc020076edc308ce2508b51f6739a45e3158b3fc42"
PREFIX = "Wallfice/runtime/Lib/site-packages/"
OMITTED = {"PIL/ImageMath.py", "PIL/_imagingmath.cp313-win_amd64.pyd", "PIL/_imagingmath.pyi"}
ADVISORY = {"CVE-2026-137940", "GHSA-rr9w-vmjp-9cg9"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(name):
    return json.loads((TOOLS / name).read_text(encoding="utf-8"))


def key(name):
    return re.sub(r"[-_.]+", "-", name).lower()


def lock():
    sources = read("pypi.json")
    hashes = read("wheels.json")
    require(hashes == {name: s["sha256"] for name, s in sources.items()}, "Wheel hash mismatch")
    pins = {}
    for line in (TOOLS / "wheels.txt").read_text().splitlines():
        spec, digest = line.split(" --hash=sha256:")
        name, version = spec.split("==")
        require(key(name) not in pins, "Duplicate pin")
        pins[key(name)] = (version, digest)
    require(len(pins) == len(sources) and pins == {
        key(s["project"]): (s["version"], s["sha256"]) for s in sources.values()
    }, "Inconsistent dependency locks")
    require(pins["pillow"] == ("13.0.0", SHA) and hashes[WHEEL] == SHA,
            "Review Pillow and the ImageMath mitigation for the new version")
    return {k: v[0] for k, v in pins.items()}


def check_paths(paths):
    for path in paths:
        parts = [p.rstrip(" .").casefold() for p in path.replace("\\", "/").split("/")]
        require(not any(p.split(".")[0] in ("imagemath", "_imagingmath") for p in parts),
                f"Forbidden ImageMath module: {path}")


def is_pillow(path):
    parts = path.replace("\\", "/").casefold().split("/")
    return any(p.rstrip(" .") == "pil" or p.startswith("pillow-") for p in parts)


def verify_manifest(manifest, wheel):
    require(hashlib.sha256(wheel).hexdigest() == SHA, "Pillow source hash mismatch")
    with zipfile.ZipFile(io.BytesIO(wheel)) as z:
        require(OMITTED <= set(z.namelist()), "Unexpected Pillow contents")
        expected = {PREFIX + p: [WHEEL, p, hashlib.sha256(z.read(p)).hexdigest()]
                    for p in z.namelist() if p not in OMITTED}
    check_paths(manifest)
    actual = {p: v for p, v in manifest.items() if v[0] == WHEEL or is_pillow(p)}
    require(actual == expected, "Pillow payload differs from the verified wheel minus ImageMath")
    return {p: v[2] for p, v in expected.items()}


def verify_zip(archive, expected):
    with zipfile.ZipFile(archive) as z:
        check_paths(z.namelist())
        paths = [p for p in z.namelist() if is_pillow(p) and not p.endswith("/")]
        require(len(paths) == len(expected) and set(paths) == expected.keys(), "Unexpected Pillow files")
        for p in paths:
            require(hashlib.sha256(z.read(p)).hexdigest() == expected[p], f"Changed file: {p}")


def evaluate(report, pins, status):
    seen = {}
    issues = []
    for dep in report["dependencies"]:
        name = key(dep["name"])
        require(name not in seen and "skip_reason" not in dep and isinstance(dep["vulns"], list),
                "Skipped, invalid or duplicate dependency")
        seen[name] = dep["version"]
        for finding in dep["vulns"]:
            print(name, dep["version"], finding["id"], finding["aliases"], "fixes", finding["fix_versions"])
            issues.append((name, dep["version"], finding))
    require(seen == pins, "Incomplete pip-audit results")
    require(status == int(bool(issues)), "Unexpected pip-audit exit code")
    for name, version, finding in issues:
        require((name, version) == ("pillow", "13.0.0") and
                {finding["id"], *finding["aliases"]} == ADVISORY and finding["fix_versions"] == [],
                "Unmitigated advisory or upstream fix available. Review and update the lock.")
        print("::warning::CVE-2026-137940 affects full Pillow 13.0.0. Windows payload only: "
              "not affected (vulnerable_code_not_present). ImageMath and _imagingmath omitted.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wheel", type=Path, help="Local copy of the exact pinned Windows wheel")
    parser.add_argument("--portable", type=Path, help="Check the inner Windows ZIP as well")
    args = parser.parse_args()
    pins = lock()
    if args.wheel:
        wheel = args.wheel.read_bytes()
    else:
        source = read("pypi.json")[WHEEL]
        require(source["url"].startswith("https://files.pythonhosted.org/packages/"), "Unexpected host")
        with urllib.request.urlopen(source["url"], timeout=45) as response:
            wheel = response.read(8_000_000)
    expected = verify_manifest(read("runtime.json"), wheel)
    if args.portable:
        verify_zip(args.portable, expected)
    print(f"Verified {len(expected)} Pillow files against the pinned Windows wheel.")
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "requirements.txt"
        path.write_text("".join(f"{n}=={v}\n" for n, v in pins.items()), encoding="utf-8")
        result = subprocess.run([sys.executable, "-I", "-m", "pip_audit", "--disable-pip",
                                 "--no-deps", "--strict", "-r", str(path), "--format", "json"],
                                stdout=subprocess.PIPE)
    evaluate(json.loads(result.stdout), pins, result.returncode)
    print(f"Audited {len(pins)} packages for the Windows distribution.")


if __name__ == "__main__":
    main()
