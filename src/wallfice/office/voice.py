"""Synchronised local narration. Local neural speech or a classic compact voice."""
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
        import hashlib
        from zipfile import ZipFile
        pack=speech.ROOT / 'espeakng_loader-0.2.4-py3-none-win_amd64.whl'
        if pack.exists():
            if pack.is_symlink() or pack.stat().st_size!=9437292:
                raise ValueError('Nieprawidłowy pakiet głosu. Zainstaluj ponownie Wallfice.')
            with pack.open('rb') as f:raw=f.read(9437293)
            if hashlib.sha256(raw).hexdigest()!='41f1e08ac9deda2efd1ea9de0b81dab9f5ae3c4b24284f76533d0a7b1dd7abd7':
                raise ValueError('Uszkodzony pakiet głosu. Zainstaluj ponownie Wallfice.')
            from io import BytesIO
            z=ZipFile(BytesIO(raw))
            prefix="espeakng_loader/"
        else:
            z=archive("lektor")
            prefix="lektor/"
        with z:
            for name in z.namelist():
                if not name.startswith(prefix) or name.endswith((".py","/")):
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


def _fit(data, hz, available):
    """Time-stretch long lines at constant pitch, independently of resampling."""
    import av
    import numpy as np
    from fractions import Fraction
    if available<=0:
        raise ValueError("Brak miejsca na wypowiedź.")
    ratio=len(data)*RATE/(available*hz)
    if ratio>1.015:
        graph=av.filter.Graph()
        source=tail=graph.add("abuffer",f"time_base=1/{hz}:sample_rate={hz}:sample_fmt=s16:channel_layout=mono")
        while ratio>1:
            factor=min(2.,ratio)
            node=graph.add("atempo",f"{factor:.8f}")
            tail.link_to(node)
            tail=node
            ratio/=factor
        sink=graph.add("abuffersink")
        tail.link_to(sink)
        graph.configure()
        frame=av.AudioFrame.from_ndarray(data.reshape(1,-1),format="s16",layout="mono")
        frame.sample_rate=hz
        frame.pts=0
        frame.time_base=Fraction(1,hz)
        source.push(frame)
        source.push(None)
        parts=[]
        while True:
            try:parts.append(sink.pull().to_ndarray().ravel())
            except av.error.EOFError:break
        if not parts:
            raise ValueError("Wydłuż czas na odczytanie tekstu.")
        data=np.concatenate(parts)
    n=min(available,max(1,round(len(data)*RATE/hz)))
    y=np.interp(np.linspace(0,len(data)-1,n),np.arange(len(data)),data)
    fade=min(n//2,RATE//200)
    if fade:
        ramp=np.linspace(0,1,fade)
        y[:fade]*=ramp
        y[-fade:]*=ramp[::-1]
    peak=max(1.,np.max(np.abs(y)))
    y*=min(1.35,30000/peak)
    return y


def spoken_text(line,language):
    # Keep the written subtitle intact. Use the same Polish reading rules as the studio.
    if language=='pl':
        from .atelier_media import pronounce
        import re
        t=re.sub(r'(?<!\w)PDF(?!\w)','pe de ef',line)
        t=re.sub(r'(?<!\w)USB(?!\w)','u es be',t)
        t=re.sub(r'(?<!\w)WWW(?!\w)','wu wu wu',t)
        t=re.sub(r'(?<!\w)AI(?!\w)','ej aj',t)
        expanded=pronounce(t)
        if 0<len(expanded)<=350:return expanded
    return line


def _natural(rows, language, file, seconds, stop, progress, speed, volume, profile):
    from contextlib import closing
    from . import natural
    import numpy as np
    # Keep text literal, including inputs which look like Piper phoneme overrides.
    lines = [" ".join(spoken_text(r[language],language).replace("[", " ").replace("]", " ").split()) for r in rows]
    if any(not line or len(line) > 350 for line in lines):
        raise ValueError("Sprawdź tekst lektora. Maksymalnie 350 znaków na wiersz.")
    total = round(seconds * RATE)
    spans = [(round(r["a"] * RATE / 1000), round(r["b"] * RATE / 1000)) for r in rows]
    end = 0
    for a, b in spans:
        if not end <= a < b <= total:
            raise ValueError("Napisy zachodzą na siebie lub wykraczają poza film.")
        end = b

    with wave.open(file if hasattr(file,"write") else str(file), "wb") as out, closing(natural.render(lines, profile, speed, stop, progress)) as clips:
        out.setparams((1, 2, RATE, 0, "NONE", ""))

        def silence(until):
            while out.tell() < until:
                speech.check(stop)
                out.writeframesraw(bytes(2 * min(RATE, until - out.tell())))

        for i, ((a, b), clip) in enumerate(zip(spans, clips, strict=True), 1):
            speech.check(stop)
            if not len(clip):
                raise ValueError(f"Wiersz {i} · wpisz tekst do przeczytania.")
            # Keep pauses and normal diction. Don't turn an overfull subtitle into a speed run.
            if len(clip) * 2 > (b-a) * 1.22:
                raise ValueError(f"Wiersz {i} ({language.upper()}) · wydłuż pasek do ok. "
                                 f"{len(clip)/22050+.1:.1f} s lub skróć tekst lektora.")
            silence(a)
            y = _fit(clip, 22050, b-a)
            # Gentle peak limiting instead of clipping the tops of loud vowels.
            y *= volume / 100
            loud = np.abs(y) > 28000
            y[loud] = np.sign(y[loud]) * (28000 + 4500 * np.tanh((np.abs(y[loud])-28000)/4500))
            out.writeframesraw(y.astype("<i2").tobytes())
        silence(total)


def narrate(rows, language, file, seconds, stop, progress, speed=160, pitch=48, volume=90, variant=""):
    import numpy as np
    from . import natural
    if language not in VOICES or variant not in ("", "+f3", "+m3", "natural", "darkman"):
        raise ValueError("Wybierz jeden z dostępnych głosów.")
    if not (85 <= speed <= 300 and 0 <= pitch <= 99 and 5 <= volume <= 150 and 0 < seconds <= 14400):
        raise ValueError("Sprawdź ustawienia lektora.")
    if language=="pl":
        from .atelier_media import pronounce
        rows=[dict(row,pl=pronounce(row["pl"])) if any(c.isdigit() for c in row["pl"]) or "." in row["pl"] else row for row in rows]
    if variant in ("natural", "darkman"):
        profile = natural.profile(language, variant)
        if profile:
            return _natural(rows, language, file, seconds, stop, progress, speed, volume, profile)
        variant = ""
    with _LOCK:
        lib, hz = _load()
    with _LOCK, wave.open(file if hasattr(file,"write") else str(file), "wb") as out:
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
                src = spoken_text(row[language],language).replace("[[", " ").replace("]]", " ").encode("utf8")
                pace=speed
                for attempt in range(2):
                    buffers.clear()
                    lib.espeak_SetParameter(1,pace,0)
                    rc=lib.espeak_Synth(src,len(src)+1,0,1,0,1,None,None)
                    speech.check(stop)
                    data=np.frombuffer(b"".join(buffers),dtype="<i2")
                    voiced=np.flatnonzero(data)
                    if rc or not len(voiced):
                        raise ValueError(f"Wiersz {i} · lektor nie odczytał tego tekstu.")
                    data=data[max(0,voiced[0]-hz//100):voiced[-1]+1]
                    ratio=len(data)*RATE/(hz*max(1,last-first))
                    if ratio<1.04 or pace==300 or attempt:break
                    pace=min(300,round(speed*min(1.28,ratio)))
                if ratio>2.5:
                    raise ValueError(f"Wiersz {i} ({language.upper()}) · skróć tekst lub wydłuż czas lektora.")
                y=_fit(data,hz,last-first)
                # Fade truncated boundaries and soften loud consonants without
                # normalising away the differences between phrases.
                y=y.astype('float32')*(volume/100)
                n=min(len(y)//2,round(RATE*.004))
                if n:
                    ramp=np.linspace(0,1,n,dtype='float32')
                    y[:n]*=ramp;y[-n:]*=ramp[::-1]
                loud=np.abs(y)>26000
                y[loud]=np.sign(y[loud])*(26000+6400*np.tanh((np.abs(y[loud])-26000)/6400))
                out.writeframesraw(y.astype("<i2").tobytes())
            fill(round(seconds*RATE) - out.tell())
        finally:
            lib.espeak_SetSynthCallback(None)


def mix(samples, wav, pos, amount):
    import numpy as np
    wav.setpos(max(0, min(wav.getnframes(), pos)))
    values = np.frombuffer(samples, dtype="<f4")
    words = np.frombuffer(wav.readframes(len(values)), dtype="<i2")
    cues=getattr(wav,"duck_cues",None)
    if cues and 0<amount<100:
        from bisect import bisect_left
        t=np.arange(len(values))+pos
        envelope=np.zeros(len(values))
        attack,release=RATE*.12,RATE*.24
        ends=wav.duck_ends
        i=bisect_left(ends,pos-release)
        while i<len(cues) and cues[i][0]<pos+len(t)+attack:
            a,b=cues[i]
            envelope=np.maximum(envelope,np.minimum(1+(t-a)/attack,1+(b-t)/release))
            i+=1
        audio=values*(1-(1-amount/100)*np.minimum(envelope,1))
    else:
        audio=values*(amount/100)
    audio[:len(words)] += words / 32768
    peak=np.abs(audio)>.92
    audio[peak]=np.sign(audio[peak])*(.92+.08*np.tanh((np.abs(audio[peak])-.92)/.08))
    return np.clip(audio, -1, 1).astype("<f4").tobytes()

def sample_rows(rows, start, end):
    """Convert absolute subtitle times to a short independent preview."""
    return [dict(row,a=max(0,row['a']-start),b=min(end,row['b'])-start) for row in rows
            if min(end,row['b'])-max(start,row['a'])>=100]
