"""Opt-in microphone and local Polish transcription for editable call notes."""
import ctypes
import os
from pathlib import Path
import subprocess
import uuid


class Microphone:
    def __init__(self):
        if os.name != 'nt':
            raise ValueError('Nagrywanie mikrofonu jest dostępne w wydaniu Windows. Możesz też otworzyć plik WAV.')
        self.alias = 'wf' + uuid.uuid4().hex
        self.opened = False

    def command(self, text):
        rc = ctypes.windll.winmm.mciSendStringW(text, None, 0, None)
        if rc:
            buf = ctypes.create_unicode_buffer(256)
            ctypes.windll.winmm.mciGetErrorStringW(rc, buf, len(buf))
            raise OSError(buf.value or 'Mikrofon jest niedostępny.')

    def start(self):
        self.command('open new type waveaudio alias ' + self.alias)
        self.opened = True
        try:
            self.command('set ' + self.alias + ' time format milliseconds bitspersample 16 samplespersec 16000 channels 1 alignment 2 bytespersec 32000')
            self.command('record ' + self.alias)
        except Exception:
            self.close()
            raise

    def stop(self, path):
        try:
            self.command('stop ' + self.alias)
            self.command(f'save {self.alias} "{path}"')
        finally:
            self.close()

    def close(self):
        if self.opened:
            self.opened = False
            self.command('close ' + self.alias)


def transcribe(wav, exe=None, model=None):
    if exe and model:
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / 'transkrypcja'
            result = subprocess.run([str(exe), '-m', str(model), '-f', str(wav), '-l', 'pl', '-otxt', '-of', str(out)], capture_output=True, timeout=240)
            if result.returncode or not out.with_suffix('.txt').exists():
                raise ValueError('Lokalny whisper.cpp nie odczytał nagrania. Sprawdź model i format WAV PCM.')
            text = out.with_suffix('.txt').read_text('utf-8-sig').strip()
    else:
        if os.name != 'nt':
            raise ValueError('Wybierz lokalny program whisper-cli i wielojęzyczny model.')
        script="""
$ErrorActionPreference='Stop'
[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)
Add-Type -AssemblyName System.Speech
$info=[System.Speech.Recognition.SpeechRecognitionEngine]::InstalledRecognizers() | Where-Object {$_.Culture.Name -eq 'pl-PL'} | Select-Object -First 1
if(-not $info){throw 'Brak lokalnego silnika pl-PL'}
$r=[System.Speech.Recognition.SpeechRecognitionEngine]::new($info)
try {
 $r.LoadGrammar([System.Speech.Recognition.DictationGrammar]::new())
 $r.SetInputToWaveFile($env:WALLFICE_NOTE_WAV)
 while($null -ne ($v=$r.Recognize())){[Console]::WriteLine($v.Text)}
} finally {$r.Dispose()}
"""
        proc = subprocess.run(['powershell.exe', '-NoProfile', '-NonInteractive', '-Command', script], env=dict(os.environ, WALLFICE_NOTE_WAV=str(wav)), capture_output=True, timeout=120, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        if proc.returncode:
            raise ValueError('Brak dostępnego rozpoznawania pl-PL. Wybierz lokalny whisper.cpp z modelem wielojęzycznym albo wpisz notatkę.')
        text = proc.stdout.decode('utf-8-sig', 'replace').strip()
    if not text:
        raise ValueError('Nie rozpoznano mowy. Spróbuj ponownie lub wpisz treść.')
    return text
