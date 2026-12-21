"""Synchronised local narration. One native engine, never an internet voice."""
import ctypes as ct
from functools import lru_cache
import os
from pathlib import Path
import tempfile
import threading
import wave
from . import speech

RATE = 44100
_LOCK = threading.Lock()
# The shipped Arabic and Korean translation models do not imply voice support.
VOICES = dict(en="en-us", es="es", pl="pl", de="de", fr="fr-fr", it="it", pt="pt",
              uk="uk", ru="ru", cs="cs", zh="cmn", ja="ja", ko="ko", ar="ar")
CALLBACK = ct.CFUNCTYPE(ct.c_int, ct.POINTER(ct.c_short), ct.c_int, ct.c_void_p)


@lru_cache(maxsize=1)
def _load():
    if os.name == "nt":
        from .lingua import archive
        import atexit
        from _ctypes import FreeLibrary
        temp = tempfile.TemporaryDirectory(prefix="wf-")
        base = Path(temp.name)
        with archive("lektor") as z:
            for name in z.namelist():
                if not name.startswith("lektor/"):
                    continue
                dest = base / name.split("/", 1)[1]
                if not dest.resolve().is_relative_to(base.resolve()) or ":" in name or "\\" in name:
                    raise ValueError("Uszkodzony pakiet głosów.")
                dest.parent.mkdir(parents=True, exist_ok=True)
                with dest.open("xb") as f:
                    f.write(z.read(name))
        lib = ct.CDLL(str(base / "espeak-ng.dll"))
        atexit.register(temp.cleanup)
        atexit.register(FreeLibrary, lib._handle)
    else:
        import espeakng_loader
        lib = ct.CDLL(espeakng_loader.get_library_path())
        base = Path(espeakng_loader.get_data_path()).parent
    rate = lib.espeak_Initialize(2, 0, str(base).encode("utf-8"), 0x8000)
    if rate <= 0:
        raise ValueError("Nie można wczytać głosów eSpeak NG.")
    lib.espeak_Synth.argtypes = [ct.c_char_p, ct.c_size_t, ct.c_uint, ct.c_int, ct.c_uint,
                                ct.c_uint, ct.c_void_p, ct.c_void_p]
    return lib, rate


def narrate(rows, language, file, seconds, stop, progress, speed=160, pitch=48, volume=90, variant=""):
    import numpy as np
    if language not in VOICES or variant not in ("", "+f3", "+m3"):
        raise ValueError("Wybierz jeden z dostępnych głosów.")
    if not (85 <= speed <= 300 and 0 <= pitch <= 99 and 5 <= volume <= 150 and 0 < seconds <= 14400):
        raise ValueError("Sprawdź ustawienia lektora.")
    with _LOCK:
        lib, hz = _load()
    with _LOCK, wave.open(str(file), "wb") as out:
        out.setparams((1, 2, RATE, 0, "NONE", ""))
        name = (VOICES[language] + variant).encode()
        if lib.espeak_SetVoiceByName(name) != 0:
            raise ValueError("Brak pasującego głosu. Wybierz inny język lektora.")
        lib.espeak_SetParameter(1, speed, 0)
        lib.espeak_SetParameter(3, pitch, 0)
        buffers = []

        @CALLBACK
        def append(samples, n, events):
            if samples and n > 0:
                buffers.append(ct.string_at(samples, 2*n))
            return int(stop())

        def fill(count):
            if count < 0:
                raise ValueError("Napisy zachodzą na siebie lub wykraczają poza film.")
            while count:
                speech.check(stop)
                n = min(count, RATE)
                out.writeframesraw(bytes(n*2))
                count -= n

        lib.espeak_SetSynthCallback(append)
        try:
            for i, row in enumerate(rows, 1):
                speech.check(stop)
                progress(f"Lektor {language.upper()} · nagranie {i} z {len(rows)}")
                first, last = (round(row[k]*RATE/1000) for k in ("a", "b"))
                fill(first - out.tell())
                buffers.clear()
                src = row[language].replace("[[", " ").replace("]]", " ").encode("utf8")
                rc = lib.espeak_Synth(src, len(src)+1, 0, 1, 0, 1, None, None)
                speech.check(stop)
                data = np.frombuffer(b"".join(buffers), dtype="<i2")
                voiced = np.flatnonzero(data)
                if rc or not len(voiced):
                    raise ValueError(f"Wiersz {i} · lektor nie odczytał tego tekstu.")
                data = data[:voiced[-1]+1]
                # Shrink long speech to the available cue. Never drift into the next cue.
                n = min(last-first, round(len(data)*RATE/hz))
                if n <= 0:
                    raise ValueError("Brak miejsca na wypowiedź.")
                y = np.interp(np.linspace(0, len(data)-1, n), np.arange(len(data)), data)
                out.writeframesraw(np.clip(y*volume/100, -32768, 32767).astype("<i2").tobytes())
            fill(round(seconds*RATE) - out.tell())
        finally:
            lib.espeak_SetSynthCallback(None)


def mix(samples, wav, pos, amount):
    import numpy as np
    wav.setpos(max(0, min(wav.getnframes(), pos)))
    values = np.frombuffer(samples, dtype="<f4")
    words = np.frombuffer(wav.readframes(len(values)), dtype="<i2")
    audio = values * (amount/100)
    audio[:len(words)] += words / 32768
    return np.clip(audio, -1, 1).astype("<f4").tobytes()
