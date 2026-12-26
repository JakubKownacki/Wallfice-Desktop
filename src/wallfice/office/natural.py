"""Opt-in Piper packs. No network access from playback or the synthesis worker."""
from hashlib import sha256
from pathlib import Path
import os
import platform
import subprocess
import sys
import tempfile
import time
from urllib.request import Request, urlopen
from zipfile import ZipFile

from . import guard, speech, voice_assets as assets

DEFAULTS = {"pl": "gosia", "en": "alba", "es": "davefx", "de": "thorsten"}
NAMES = {"gosia": "Gosia", "darkman": "Darkman", "alba": "Alba",
         "davefx": "Davefx", "thorsten": "Thorsten"}


def profile(lang, mode):
    if mode == "classic":
        return None
    if mode not in ("natural", "darkman"):
        raise ValueError("Nieznany profil lektora.")
    return "darkman" if lang == "pl" and mode == "darkman" else DEFAULTS.get(lang)


def root():
    from ..storage.workspace import default_home
    return default_home() / "models" / "piper"


def files(names):
    if not names:
        return ()
    if platform.system() == "Windows" and sys.version_info[:2] == (3, 13):
        engine = assets.WINDOWS
    elif (sys.platform == "linux" and platform.machine() == "x86_64"
          and sys.version_info[:2] == (3, 12)):
        engine = assets.LINUX
    else:
        raise ValueError("Uruchom wersję Windows x64 Wallfice lub wybierz głos klasyczny.")
    models = tuple(item for name in dict.fromkeys(names) for item in assets.VOICES[name])
    return assets.COMMON + engine + models


def target(item):
    return root() / item[0].rsplit("/", 1)[-1]


def missing(names):
    result = []
    for item in files(names):
        p = target(item)
        if p.is_symlink() or not p.is_file() or p.stat().st_size != item[1]:
            result.append(item)
    return result


def _copy(source, dest, item, stop, progress):
    size, digest = item[1:]
    total = 0
    check = sha256()
    while True:
        speech.check(stop)
        data = source.read(512 * 1024)
        if not data:
            break
        total += len(data)
        if total > size:
            raise ValueError("Nieprawidłowy rozmiar pakietu lektora.")
        dest.write(data)
        check.update(data)
        if progress:
            progress(f"Pobieram {target(item).name.split('-')[0]} · {total * 100 // size}%")
    if total != size or check.hexdigest() != digest:
        raise ValueError("Niezgodna suma SHA-256 pakietu lektora. Pobierz pakiet ponownie.")
    speech.check(stop)


def install(names, stop, progress, *, consent=False):
    """Call only after explicit consent. Preserve the previous file on failure."""
    if not consent:
        raise ValueError("Pobranie lektora wymaga zgody.")
    folder = root()
    folder.mkdir(parents=True, exist_ok=True)
    for item in files(names):
        speech.check(stop)
        path = target(item)
        if path.is_file() and not path.is_symlink() and path.stat().st_size == item[1]:
            with path.open("rb") as src:
                if sha256_stream(src, stop) == item[2]:
                    continue
        req = Request(item[0], headers={"User-Agent": "Wallfice/1.0", "Accept-Encoding": "identity"})
        progress("Łączę się z dostawcą pakietu lektora…")
        try:
            with tempfile.TemporaryDirectory(dir=folder) as temp:
                tmp = Path(temp) / "pack"
                with guard.model_transfer(), urlopen(req, timeout=30) as src, tmp.open("xb") as dest:
                    if not src.geturl().startswith("https://"):
                        raise ValueError("Pobranie lektora wymaga HTTPS.")
                    _copy(src, dest, item, stop, progress)
                tmp.replace(path)
        except InterruptedError:
            raise
        except OSError as e:
            raise ValueError("Nie udało się pobrać głosu. Sprawdź połączenie i wolne miejsce. "
                             "Spróbuj ponownie lub wybierz głos klasyczny.") from e
    return True


def sha256_stream(src, stop):
    h = sha256()
    while block := src.read(1024 * 1024):
        speech.check(stop)
        h.update(block)
    return h.hexdigest()


def prepare(name, folder, stop):
    """Verify private snapshots before importing any native code. Never import from the cache."""
    for item in files([name]):
        speech.check(stop)
        path = target(item)
        if path.is_symlink() or not path.is_file():
            raise ValueError("Brakuje plików lektora. Pobierz głos w edytorze.")
        tmp = folder / path.name
        with path.open("rb") as src, tmp.open("xb") as out:
            _copy(src, out, item, stop, None)
        if path.suffix == ".whl":
            with ZipFile(tmp) as z:
                for member in z.infolist():
                    speech.check(stop)
                    if member.filename.split("/")[0] in (
                        "piper_tts", "onnxruntime", "google", "flatbuffers", "pathvalidate", "packaging"
                    ):
                        z.extract(member, folder)
            tmp.unlink()
    return target(assets.VOICES[name][0]).name


def render(lines, name, speed, stop, progress):
    """Load once per track. Only a single cue can be in flight, even for long movies."""
    import json
    import numpy as np
    with tempfile.TemporaryDirectory(prefix="wf-voice-") as temp:
        folder = Path(temp)
        progress(f"Przygotowuję głos · {NAMES[name]}")
        model = prepare(name, folder, stop)
        worker = Path(__file__).with_name("voice_worker.py").resolve()
        cmd = [sys.executable, "-I", "-B", "-X", "utf8", str(worker), model, str(speed)]
        speech.check(stop)
        with subprocess.Popen(cmd, cwd=folder, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)) as proc:
            try:
                output = folder / "voice.pcm"
                for i, line in enumerate(lines, 1):
                    speech.check(stop)
                    progress(f"{NAMES[name]} · wypowiedź {i} z {len(lines)}")
                    deadline = time.monotonic() + 120
                    try:
                        proc.stdin.write(json.dumps(line, ensure_ascii=False).encode("utf-8") + b"\n")
                        proc.stdin.flush()
                    except OSError as e:
                        raise ValueError("Nie można uruchomić głosu. Sprawdź pakiet lektora.") from e
                    while not output.exists():
                        speech.check(stop)
                        if proc.poll() is not None or time.monotonic() > deadline:
                            raise ValueError(f"Wiersz {i} · nie udało się utworzyć głosu. Sprawdź tekst i pakiet lektora.")
                        time.sleep(.025)
                    data = np.fromfile(output, dtype="<i2")
                    output.unlink()
                    yield data
            finally:
                if proc.poll() is None:
                    proc.kill()
                proc.wait()
