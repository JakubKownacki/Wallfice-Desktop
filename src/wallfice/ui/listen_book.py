"""Local installed System.Speech voices only. Text travels via stdin."""
import shutil,subprocess,re,sys,json,base64,os
from pathlib import Path
from PySide6.QtWidgets import QDialog,QVBoxLayout,QListWidget,QComboBox
from PySide6.QtCore import QTimer
from .dom_widgets import row,label,btn,num
HEADER=r"""$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Speech
$s=New-Object System.Speech.Synthesis.SpeechSynthesizer
"""
def listen(w):
    if not w.parts:raise ValueError('Otwórz książkę.')
    if sys.platform!='win32':raise ValueError('Czytanie głosowe wymaga polskiego głosu z Windows.')
    shell=Path(os.environ['SystemRoot'])/'System32/WindowsPowerShell/v1.0/powershell.exe'
    argv=[str(shell),'-NoLogo','-NoProfile','-NonInteractive','-Command']
    query=HEADER+r"""[Console]::OutputEncoding=[Text.Encoding]::UTF8
$s.GetInstalledVoices()|Where-Object {$_.Enabled -and $_.VoiceInfo.Culture.Name -like 'pl-*'}|ForEach-Object {$_.VoiceInfo.Name}
$s.Dispose()"""
    result=subprocess.run(argv+[query],capture_output=True,creationflags=subprocess.CREATE_NO_WINDOW,timeout=10)
    names=result.stdout.decode('utf-8-sig',errors='replace').strip().splitlines()
    if result.returncode or not names:raise ValueError('Windows nie udostępnia lokalnego polskiego głosu System.Speech. Sprawdź zainstalowane głosy i ustawienia mowy.')
    lines=[line.strip() for line in re.split(r'(?<=[.!?…])\s+|\n+',w.content(w.index)) if line.strip()]
    if not lines:raise ValueError('Brak tekstu do przeczytania. Dla skanu użyj OCR.')
    d=QDialog(w);d.setWindowTitle('Czytaj głosowo');d.resize(660,500);box=QVBoxLayout(d)
    opts=QComboBox();opts.addItems(names);speed=num(-6,6,0)
    box.addLayout(row((opts,1),'Tempo',speed));ls=QListWidget();ls.setWordWrap(True);ls.addItems(lines);ls.setCurrentRow(0);box.addWidget(ls)
    status=label('Zaznacz zdanie. Wznowienie rozpoczyna je od początku.','mini',True);box.addWidget(status)
    p=[None];timer=QTimer(d);timer.setInterval(160)
    def stop():
        timer.stop()
        if p[0] and p[0].poll() is None:p[0].terminate();p[0].wait(timeout=3)
        p[0]=None;status.setText('Wstrzymano. Wznów od wybranego zdania.')
    def speak():
        stop()
        payload=json.dumps(dict(voice=opts.currentText(),rate=speed.value(),sentences=lines,start=ls.currentRow()),ensure_ascii=False).encode()
        code=HEADER+r"""$data=[Text.Encoding]::UTF8.GetString([Convert]::FromBase64String([Console]::ReadLine()))|ConvertFrom-Json
$s.SelectVoice($data.voice)
$s.Rate=$data.rate
for ($i=$data.start;$i -lt $data.sentences.Count;$i++) { $s.Speak([string]$data.sentences[$i]) }
$s.Dispose()"""
        p[0]=subprocess.Popen(argv+[code],creationflags=subprocess.CREATE_NO_WINDOW,stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        p[0].stdin.write(base64.b64encode(payload)+b'\r\n');p[0].stdin.close();timer.start()
        status.setText('Czytam od zdania '+str(ls.currentRow()+1)+'. Możesz zaznaczyć inne zdanie i ponownie wybrać Czytaj.')
    def poll():
        if p[0] and p[0].poll() is not None:
            timer.stop();status.setText('Koniec fragmentu.' if p[0].returncode==0 else 'System nie mógł odczytać tekstu wybranym głosem.')
    timer.timeout.connect(poll)
    box.addLayout(row(btn('Zamknij',d.accept),None,btn('Zatrzymaj',stop),btn('Czytaj od zaznaczenia',speak,'BookOpen','go')))
    try:d.exec()
    finally:stop();d.deleteLater()

