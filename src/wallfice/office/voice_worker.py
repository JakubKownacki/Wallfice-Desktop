"""One private CPU process per track. Input is text on stdin, never a command."""
import json
import os
from pathlib import Path
import sys


def main():
    def offline(event, args):
        if event.startswith("socket."):
            raise PermissionError("Synteza mowy odbywa się lokalnie.")

    sys.addaudithook(offline)
    sys.path.insert(0, str(Path.cwd()))
    if os.name == "nt":
        # The portable runtime ships these MSVC libraries with Qt. Keep the handle alive.
        runtime = Path(sys.executable).parent / "Lib" / "site-packages" / "PySide6"
        if runtime.is_dir():
            dll_directory = os.add_dll_directory(str(runtime))
    import numpy as np
    import onnxruntime as ort
    from piper_tts import PiperConfig, PiperVoice, SynthesisConfig

    model, speed = sys.argv[1:]
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 2
    opts.inter_op_num_threads = 1
    opts.add_session_config_entry("session.intra_op.allow_spinning", "0")
    config = PiperConfig.from_dict(json.loads(Path(model + ".json").read_text("utf8")))
    session = ort.InferenceSession(model, opts, providers=["CPUExecutionProvider"])
    engine = PiperVoice(session=session, config=config)
    # A full-volume int16 conversion before resampling can clip soft consonants.
    # Preserve the voice model's own intonation and duration variability.
    style = SynthesisConfig(length_scale=160 / int(speed), volume=.94)
    hz = config.sample_rate
    if hz != 22050:
        raise ValueError("Nieprawidłowa częstotliwość głosu.")
    for raw in sys.stdin.buffer:
        line = json.loads(raw)
        parts = []
        for chunk in engine.synthesize(line, style):
            samples = chunk.audio_int16_array
            active = np.flatnonzero(np.abs(samples.astype(np.int32)) > 96)
            if not active.size:
                continue
            if parts:
                parts.append(np.zeros(round(.18 * hz), dtype=np.int16))
            parts.append(samples[max(0, active[0] - hz // 24):active[-1] + hz // 10])
        tmp = Path("voice.tmp")
        tmp.write_bytes(b"".join(p.astype("<i2", copy=False).tobytes() for p in parts))
        tmp.replace("voice.pcm")


if __name__ == "__main__":
    main()
