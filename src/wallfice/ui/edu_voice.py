"""Explicit, short local recordings for vocabulary exercises."""

import os
import tempfile
from pathlib import Path
from PySide6.QtWidgets import QDialog, QVBoxLayout, QFileDialog, QDialogButtonBox
from PySide6.QtCore import QTimer
from .edu_style import text


def transcribe(path, lang, cancel, progress):
    from ..office import speech, media_tracks

    seconds = min(30, media_tracks.duration(path)[0])
    _, rows = speech.recognize(
        path, 0, seconds, lang, cancel.is_set, progress, languages=("pl", "en", "es", "de")
    )
    result = " ".join(r[lang] for r in rows).strip()
    if not result:
        raise ValueError("Nie rozpoznano słów. Nagraj odpowiedź ponownie.")
    return result


def read_voice(window, lang, answer):
    name, _ = QFileDialog.getOpenFileName(
        window, "Odpowiedź głosowa · pierwsze 30 sekund", "", "Audio (*.wav *.mp3 *.m4a *.ogg *.flac)"
    )
    if name:
        window.job(
            "Rozpoznawanie odpowiedzi",
            lambda cancel, p: transcribe(Path(name), lang, cancel, p),
            answer.setText,
        )


def say(window, value, lang):
    from ..office import voice, natural

    if os.name != "nt":
        raise ValueError("Odsłuch jest dostępny na Windows.")

    def audio(cancel, progress):
        seconds = min(60, max(4, len(value) / 8))
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "word.wav"
            voice.narrate(
                [{"a": 0, "b": round(seconds * 1000), lang: value}],
                lang,
                path,
                seconds,
                cancel.is_set,
                progress,
                speed=143,
                variant="" if natural.missing([natural.profile(lang, "natural")]) else "natural",
            )
            import winsound

            winsound.PlaySound(str(path), winsound.SND_FILENAME | winsound.SND_NODEFAULT)

    window.job("Wymowa · " + lang.upper(), audio, lambda _: None)


def record(window, lang, answer):
    if os.name != "nt":
        raise ValueError("Mikrofon jest dostępny na Windows. Możesz wczytać nagranie z pliku.")
    import ctypes

    def send(command):
        if ctypes.windll.winmm.mciSendStringW(command, None, 0, None):
            raise ValueError("Sprawdź dostęp do mikrofonu w ustawieniach Windows.")

    temp = tempfile.TemporaryDirectory()
    out = Path(temp.name) / "answer.wav"
    dialog = QDialog(window)
    dialog.setWindowTitle("Odpowiedź głosowa")
    layout = QVBoxLayout(dialog)
    label = text("Nagrywam · 30 s", "subtitle", False)
    layout.addWidget(label)
    buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
    buttons.button(QDialogButtonBox.Save).setText("Zakończ i sprawdź")
    buttons.button(QDialogButtonBox.Cancel).setText("Anuluj")
    buttons.accepted.connect(dialog.accept)
    buttons.rejected.connect(dialog.reject)
    layout.addWidget(buttons)
    timer = QTimer(dialog)
    remain = 30

    def tick():
        nonlocal remain
        remain -= 1
        label.setText(f"Nagrywam · {remain} s")
        if remain <= 0:
            dialog.accept()

    timer.timeout.connect(tick)
    send("open new type waveaudio alias eduVoice")
    try:
        send("record eduVoice")
        timer.start(1000)
        if not dialog.exec():
            return
        send("stop eduVoice")
        send(f'save eduVoice "{out}"')
    finally:
        timer.stop()
        dialog.deleteLater()
        send("close eduVoice")

    def job(cancel, p):
        try:
            return transcribe(out, lang, cancel, p)
        finally:
            temp.cleanup()

    window.job("Rozpoznawanie odpowiedzi", job, answer.setText)
