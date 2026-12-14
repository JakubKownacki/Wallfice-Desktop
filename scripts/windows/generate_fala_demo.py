"""Generate Wallfice's own synthetic audio examples; no sampled recordings."""
from pathlib import Path
import wave

RATE = 8000
SPECS = (
    (24, (262, 330, 392, 330, 294, 349, 440, 349)),
    (27, (220, 262, 330, 392, 330, 262, 196, 247)),
    (25, (330, 392, 440, 392, 294, 349, 392, 349)),
)


def generate(destination):
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    step = RATE // 2
    for number, (seconds, notes) in enumerate(SPECS):
        samples = bytearray(RATE * seconds)
        for i in range(len(samples)):
            j = i % step
            frequency = notes[(i // step) % len(notes)]
            phase = (j * frequency) % RATE
            triangle = min(phase, RATE - phase)
            envelope = min(j, step - 1 - j, 400)
            samples[i] = 128 + (triangle - RATE // 4) * envelope * 36 // (RATE // 4 * 400)
        with wave.open(str(destination / f'{number}.wav'), 'wb') as output:
            output.setparams((1, 1, RATE, 0, 'NONE', 'not compressed'))
            output.writeframes(samples)


if __name__ == '__main__':
    generate(Path(__file__).resolve().parents[2] / 'src/wallfice/resources/fala')
