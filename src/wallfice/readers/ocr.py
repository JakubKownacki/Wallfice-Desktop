"""Offline OCR for raster PDF pages and photos."""

import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory

IMAGES = {".png", ".jpg", ".jpeg"}
PAGE_NUMBER = re.compile(r"(?:strona\s+|page\s+)?\d+(?:\s*(?:/|z|of)\s*\d+)?", re.I)


def needs_ocr(part):
    text = part["text"].strip()
    return part.get("ocr") != "ok" and (not text or bool(PAGE_NUMBER.fullmatch(text)))


def scan_part(ext, part):
    if ext == ".eml":
        return bool(re.search(r"\.pdf · Strona \d+$", part["label"], re.I))
    return ext == ".pdf" or ext in IMAGES


def source_label(part):
    status = part.get("ocr")
    suffix = {
        "ok": "OCR",
        "empty": "OCR · brak czytelnego tekstu",
        "error": "OCR · błąd odczytu",
    }.get(status)
    if status == "ok" and part.get("confidence", 100) < 70:
        suffix = "OCR · niska pewność, sprawdź oryginał"
    return part["label"] + (" · " + suffix if suffix else "")


def recognize_pages(data, ext, parts, progress=None, cancel=None):
    numbers = [n for n, part in enumerate(parts, 1) if needs_ocr(part)]
    if not numbers:
        return
    if cancel and cancel():
        raise InterruptedError("Anulowano odczyt.")
    with TemporaryDirectory(prefix="wallfice-ocr-") as directory:
        root = Path(directory)
        filename = "input" + ext
        (root / filename).write_bytes(data)
        (root / "job.json").write_text(json.dumps(dict(input=filename, pages=numbers)))
        env = dict(os.environ, OMP_THREAD_LIMIT="2")
        worker = subprocess.Popen(
            [sys.executable, "-m", "wallfice.readers.ocr_worker", str(root)],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            env=env,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        try:
            for n in numbers:
                if progress:
                    progress(n, len(parts))
                result = root / f"{n}.json"
                deadline = time.monotonic() + 90
                while not result.exists():
                    if cancel and cancel():
                        raise InterruptedError("Anulowano odczyt.")
                    if worker.poll() is not None:
                        break
                    if time.monotonic() >= deadline:
                        worker.kill()
                        worker.wait()
                        break
                    time.sleep(0.08)
                if result.exists():
                    reading = json.loads(result.read_text(encoding="utf-8"))
                else:
                    reading = dict(
                        ocr="error",
                        text="",
                        detail="Nie ukończono odczytu strony. Spróbuj ponownie.",
                    )
                part = parts[n - 1]
                native = part["text"].strip()
                lines = reading["text"].splitlines()
                if native and not any(line.strip() == native for line in lines):
                    reading["text"] = (native + "\n" + reading["text"]).strip()
                if (
                    ext == ".pdf"
                    and reading["ocr"] == "ok"
                    and PAGE_NUMBER.fullmatch(reading["text"].strip())
                ):
                    reading["ocr"] = "empty"
                part.update(reading)
        finally:
            if worker.poll() is None:
                worker.kill()
            worker.wait()
