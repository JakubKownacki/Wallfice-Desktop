"""Explicit local capture and conversion. No background recording."""
import os,sys,subprocess,tempfile,time,shutil
from pathlib import Path
from PySide6.QtCore import Qt,QTimer,QElapsedTimer
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QFileDialog,QDoubleSpinBox,QListWidget,
    QAbstractItemView,QApplication,QComboBox,QLineEdit,QPlainTextEdit)
from wallfice.office import quick,dom_media
from .dom_widgets import row,label,btn,save,combo,confirm,guarded,notice,folder,reveal
from . import comparison

ACTIONS={'join':'Połącz filmy w kolejności z listy','gif':'GIF z fragmentu filmu','still':'Pojedyncza klatka PNG',
         'mute':'Film bez dźwięku','square':'Kwadrat 1:1','portrait':'Pion 9:16','wide':'Poziom 16:9',
         'blur':'Rozmyj środek kadru','noise':'Ogranicz szum w głosie','silence':'Skróć ciszę w nagraniu',
         'words':'Napisy AI po polsku i angielsku','mp3':'Dźwięk MP3','mp4':'Przytnij film lub dodaj napisy'}

def transcribe(source,target,cancel,progress):
    if sys.platform!='win32':raise ValueError("Rozpoznawanie wymaga lokalnego pakietu mowy Windows.")
    import av,wave
    with tempfile.TemporaryDirectory() as td:
        wav=Path(td)/'voice.wav'
        with Path(source).open('rb') as raw,av.open(raw,options={'protocol_whitelist':'none'}) as inp,wave.open(str(wav),'wb') as out:
            if not inp.streams.audio:raise ValueError('Brak ścieżki audio.')
            out.setparams((1,2,16000,0,'NONE',''))
            resampler=av.AudioResampler(format='s16',layout='mono',rate=16000)
            for frame in inp.decode(audio=0):
                if cancel():raise InterruptedError("Anulowano.")
                for f in resampler.resample(frame):out.writeframesraw(bytes(f.planes[0])[:2*f.samples])
                if out.tell()>16000*3600:raise ValueError("Wybierz do godziny nagrania.")
            for f in resampler.resample(None):out.writeframesraw(bytes(f.planes[0])[:2*f.samples])
        progress('Rozpoznawanie mowy w lokalnym silniku Windows…')
        command=r'''$ErrorActionPreference="Stop"
Add-Type -AssemblyName System.Speech
$rec = New-Object System.Speech.Recognition.SpeechRecognitionEngine
try {
 $rec.LoadGrammar((New-Object System.Speech.Recognition.DictationGrammar))
 $rec.SetInputToWaveFile($env:WALLFICE_REC_SOURCE)
 $writer = [System.IO.StreamWriter]::new($env:WALLFICE_REC_RESULT,$false,[System.Text.UTF8Encoding]::new($false))
 try {
  while ($null -ne ($x = $rec.Recognize([TimeSpan]::FromSeconds(60)))) {
   $t=$x.Audio.AudioPosition
   $u=$t+$x.Audio.Duration
   $writer.WriteLine(("{0:hh\:mm\:ss\,fff} --> {1:hh\:mm\:ss\,fff}" -f $t,$u))
   $writer.WriteLine($x.Text)
   $writer.WriteLine()
  }
 } finally {$writer.Dispose()}
} finally {$rec.Dispose()}'''
        ps=Path(os.environ["SystemRoot"])/'System32/WindowsPowerShell/v1.0/powershell.exe'
        with subprocess.Popen([str(ps),'-NoProfile','-NonInteractive','-Command',command],
                  creationflags=subprocess.CREATE_NO_WINDOW,env=dict(os.environ,WALLFICE_REC_SOURCE=str(wav),WALLFICE_REC_RESULT=str(target)),
                  stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL) as proc:
            while proc.poll() is None:
                if cancel():proc.terminate();raise InterruptedError('Anulowano.')
                time.sleep(.15)
            if proc.returncode or not target.exists() or not target.stat().st_size:
                raise ValueError("Brak rozpoznanej mowy. Sprawdź dostępność lokalnego mechanizmu System.Speech i domyślny język rozpoznawania Windows.")

def record(s):
    d=QDialog(s);d.setWindowTitle("Nagrywanie");d.resize(610,280)
    box=QVBoxLayout(d)
    box.addWidget(label("Wybierz źródło","heading"))
    mode=combo(['Dyktuj polecenie lokalnie w Windows','Mikrofon do WAV','Nagrywaj ekran bez dźwięku','Napisy z pliku audio lub wideo'])
    box.addWidget(mode)
    box.addWidget(label("Nagrywaj tylko za zgodą uczestników. Dyktowanie korzysta z pakietu mowy Windows. Napisy PL i EN działają lokalnie z dołączonym modelem.","mini",True))
    state=label("Nagrywanie jest wyłączone.","title",True);box.addWidget(state)
    timer=QTimer(d);timebox=QElapsedTimer();live=[None];out=[None]
    def mci(command):
        import ctypes
        if ctypes.windll.winmm.mciSendStringW(command,None,0,None):raise ValueError("Sprawdź mikrofon, uprawnienia i urządzenie do nagrywania.")
    def finish():
        timer.stop()
        current=live[0];live[0]=None
        if current=='mic':
            try:mci('stop wallficeMic');mci(f'save wallficeMic "{out[0]}"')
            finally:mci('close wallficeMic')
        elif current:
            dest,stream,*_=current
            try:
                for packet in stream.encode():dest.mux(packet)
            finally:dest.close()
    def stop():
        if not live[0]:return
        finish();d.accept()
    def tick():
        try:
            t=timebox.elapsed()
            state.setText(f"Trwa nagranie   ·   {t//60000:02}:{t//1000%60:02}")
            if t>=(60000 if mode.currentIndex()==0 else 900000):return stop()
            if live[0]=='mic':return
            import av
            from PIL import Image
            from PySide6.QtGui import QImage
            dest,stream,screen,prev=live[0]
            raw=screen.grabWindow(0).toImage().convertToFormat(QImage.Format_RGB888)
            if raw.isNull():raise ValueError("Ekran niedostępny.")
            img=Image.frombytes('RGB',(raw.width(),raw.height()),bytes(raw.constBits()),'raw','RGB',raw.bytesPerLine())
            frame=av.VideoFrame.from_image(img).reformat(width=stream.width,height=stream.height,format='yuv420p')
            frame.pts=live[0][3]=max(prev+1,round(t/100))
            for packet in stream.encode(frame):dest.mux(packet)
        except Exception as exc:
            try:finish()
            finally:d.reject();notice(s,str(exc))
    def go():
        if mode.currentIndex()==3:d.accept();return
        if mode.currentIndex()<2:
            if os.name!='nt':raise ValueError("Mikrofon jest dostępny w wersji Windows.")
            out[0]=quick.free_path(s.h.temp,'Nagranie','.wav')
            mci('open new type waveaudio alias wallficeMic')
            try:mci('record wallficeMic')
            except Exception:mci('close wallficeMic');raise
            live[0]='mic'
        else:
            import av
            out[0]=quick.free_path(s.h.temp,'Ekran','.mp4')
            screen=s.screen();w,h=screen.size().width(),screen.size().height()
            dest=av.open(str(out[0]),mode='w',format='mp4')
            stream=dest.add_stream('libx264',rate=10);stream.width=min(1600,w)//2*2;stream.height=round(stream.width*h/w)//2*2
            stream.pix_fmt='yuv420p';stream.options={'preset':'ultrafast','crf':'24'}
            live[0]=[dest,stream,screen,-1]
        mode.setEnabled(False);start.setEnabled(False);end.setEnabled(True);timebox.start();timer.start(100);tick()
    timer.timeout.connect(tick)
    start=btn('Rozpocznij',go,'Mic','go');end=btn('Zatrzymaj',stop,'Square');end.setEnabled(False)
    box.addLayout(row(btn('Anuluj',d.reject),None,start,end))
    try:accepted=d.exec()
    finally:finish()
    k=mode.currentIndex();d.deleteLater()
    if not accepted:return
    if k==3:return s.run('captions')
    if k==0:
        def job(c,p):
            target=quick.free_path(s.h.temp,'Dyktowanie','.srt')
            transcribe(out[0],target,c.is_set,p)
            return ' '.join(x for x in target.read_text('utf8').splitlines() if x and '-->' not in x)
        return comparison.run_job(s.h.w,s.h,'Dyktowanie',job,lambda t:(s.input.setText(t),s.input.setFocus()))
    return save(s,'Nagranie',out[0].suffix,out[0])

def media(s,k,paths):
    if k=='record':return record(s)
    d=QDialog(s);d.setWindowTitle("Wallfice   /   Film i dźwięk");d.resize(700,490)
    box=QVBoxLayout(d);box.setContentsMargins(22,18,22,18)
    mode=combo(list(ACTIONS.values()));mode.setCurrentIndex(list(ACTIONS).index(k) if k in ACTIONS else 0)
    from .timeline import timeline
    def launch():
        chosen=[Path(ls.item(i).text()) for i in range(ls.count())]
        d.reject();timeline(s,chosen)
    box.addLayout(row(label("Film i dźwięk","title"),(mode,1),btn("Oś czasu",launch,"Scissors","go")))
    ls=QListWidget();ls.setDragDropMode(QAbstractItemView.InternalMove);box.addWidget(ls)
    def add(files):
        for f in files:
            if Path(f).suffix.lower() in quick.MEDIA:ls.addItem(str(f))
    add(paths)
    box.addLayout(row(btn("Dodaj pliki",lambda:add(QFileDialog.getOpenFileNames(d,'Wybierz nagrania')[0]),'FolderOpen'),
                      btn('Usuń z listy',lambda:ls.takeItem(ls.currentRow())),None))
    a=QDoubleSpinBox();a.setRange(0,72000);a.setSuffix(' s');n=QDoubleSpinBox();n.setRange(.1,15);n.setValue(4);n.setSuffix(' s')
    box.addLayout(row(label("Początek"),a,label('Długość GIF'),n,None))
    note=label('','mini',True);box.addWidget(note)
    def update(*_):
        action=list(ACTIONS)[mode.currentIndex()]
        a.setEnabled(action in ('gif','still'));n.setEnabled(action=='gif')
        note.setText({'blur':'Środkowa połowa szerokości i wysokości obrazu. Efekt nie śledzi twarzy ani tablic.',
           'join':'Przeciągaj pliki, aby ustalić kolejność. Wynik to MP4 HD z dźwiękiem.',
           'words':'Wykryj mowę, popraw napisy i zapisz SRT, VTT lub dokument.',
           'noise':'Mowa w pliku WAV mono, 16 kHz.','silence':'WAV mono. Słabo słyszalne fragmenty mogą zostać wycięte.'}.get(action,'Wybierz jeden plik. Oryginał pozostanie bez zmian.'))
    mode.currentIndexChanged.connect(update);update()
    box.addLayout(row(btn('Anuluj',d.reject),None,btn('Dalej',d.accept,'ChevronRight','go')))
    yes=d.exec();files=[Path(ls.item(i).text()) for i in range(ls.count())];action=list(ACTIONS)[mode.currentIndex()]
    begin,duration=a.value(),n.value();d.deleteLater()
    if not yes:return
    if not files or len(files)>1 and action!='join':raise ValueError('Wybierz jeden plik lub łączenie kilku filmów.')
    if action=='words':
        s.assign(files)
        return s.run('captions')
    if action in ('mp4','mp3'):
        from .everyday import setfiles
        return setfiles(s,files,action,'')
    ext={'still':'.png','gif':'.gif','noise':'.wav','silence':'.wav'}.get(action,'.mp4')
    target=QFileDialog.getSaveFileName(s,'Zapisz wynik',str(quick.free_path(folder(),files[0].stem+' - kopia',ext)),f'Wynik (*{ext})')[0]
    if not target:return
    name=Path(target if target.lower().endswith(ext) else target+ext)
    if name.exists():raise ValueError('Podaj nową nazwę pliku.')
    def job(c,p):
        with tempfile.TemporaryDirectory(dir=name.parent) as tmp:
            out=Path(tmp)/('wynik'+ext)
            if action in ('gif','still'):dom_media.stills(files[0],out,begin,duration,action=='gif',c.is_set,p)
            elif action=='join':dom_media.join(files,out,c.is_set,p)
            elif action in ('noise','silence'):dom_media.clean_audio(files[0],out,action,c.is_set,p)
            else:dom_media.convert(files[0],out,'mp4',cancel=c.is_set,progress=p,effect=action)
            if c.is_set():raise InterruptedError("Anulowano.")
            quick.write_new(name,out)
        return name
    comparison.run_job(s.h.w,s.h,'Przetwarzanie nagrania',job,lambda f:s.h.status.setText("Zapisano · "+str(f)))

