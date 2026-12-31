"""Integration probe for the actual packaged Python, with a disposable voice cache."""
from pathlib import Path
import os
import tempfile
import wave
import hashlib

import av
import numpy as np
from wallfice.office import guard, natural, voice, media_tracks


def probe(root, online=True):
    path = Path("examples/Napisy/polski.mp4").resolve()
    original = hashlib.sha256(path.read_bytes()).digest()
    with av.open(str(path)) as clip:
        seconds = clip.duration / av.time_base
    rows = [dict(a=0, b=1043, pl="Dzień dobry."),
            dict(a=1043, b=6240, pl="Dzisiaj pokażę wam, jak zrobić film i dodać do niego napisy.")]
    stop = lambda: False
    guard.network(root, True)
    if online:
        natural.install(["gosia"], stop, lambda _: None, consent=True)
    assert guard.offline and not natural.missing(["gosia"])
    wav = root / "próba.wav"
    for attempt in range(2):
        voice.narrate(rows, "pl", wav, seconds, stop, print, variant="natural")
    with wave.open(str(wav)) as stream:
        assert stream.getnframes() == round(seconds * voice.RATE)
        signal = np.frombuffer(stream.readframes(stream.getnframes()), dtype="<i2")
        split = round(1.043 * voice.RATE)
        assert all(np.std(part) > 400 for part in (signal[:split], signal[split:]))
    dest = media_tracks.export(path, root, rows, "pl", ["pl"], seconds, stop, lambda _: None,
                               voice="pl", movie=True, background=0, variant="natural",
                               preview_audio=("pl", wav))
    assert wav.read_bytes() == (dest / "Lektor_PL.wav").read_bytes()
    with av.open(str(dest / "Film_lektor_PL.mp4")) as result:
        assert result.streams.video and result.streams.audio
        peak = max(float(np.max(np.abs(f.to_ndarray()))) for f in result.decode(audio=0))
        assert peak > .12
    assert hashlib.sha256(path.read_bytes()).digest() == original
    print("Piper PL OK: two cues, offline inference, identical WAV, audible MP4, unchanged source.")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="wallfice-voice-") as folder:
        os.environ["WALLFICE_HOME"] = folder
        probe(Path(folder))
