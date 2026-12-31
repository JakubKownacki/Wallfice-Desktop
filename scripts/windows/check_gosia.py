"""Fresh-profile test using the voice bundled inside the offline edition."""
from pathlib import Path
import os
import tempfile
import wave


def run(home):
    os.environ["WALLFICE_HOME"] = str(home)
    from wallfice.office import guard, natural, atelier_media, voice
    from wallfice.office.speech import ROOT
    import numpy as np
    guard.network(home, True)
    assert not natural.root().exists()
    assert natural.polish_default() == 1
    assert natural.verified(["gosia"], lambda: False, print)
    assert all(natural.installed(item).parent == ROOT / "piper"
               for item in natural.files(["gosia"]))
    text = "Dzień dobry! Zaczynamy o 17:05."
    atelier_media.speak(home, {"text": text}, {}, lambda: False, print)
    srt = (home / "Napisy.srt").read_text(encoding="utf-8-sig")
    assert srt.count("-->") == 2 and "Zaczynamy o 17:05." in srt
    with wave.open(str(home / 'Lektor.wav')) as stream:
        assert stream.getframerate() == voice.RATE and stream.getnchannels() == 1
        signal = np.frombuffer(stream.readframes(stream.getnframes()), dtype="<i2")
        assert len(signal) > voice.RATE and np.std(signal) > 400
    assert not natural.root().exists()
    print("Gosia offline WAV + SRT, no cached model", len(signal), "frames")


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as d:
        run(Path(d))
