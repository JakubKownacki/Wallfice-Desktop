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

def screen_image(screen,area,mask):
    from PIL import Image,ImageDraw
    from PySide6.QtGui import QImage
    rect=screen.geometry()
    x,y,w,h=area or (0,0,rect.width(),rect.height())
    raw=screen.grabWindow(0,x,y,w,h).toImage().convertToFormat(QImage.Format_RGB888)
    if raw.isNull():raise ValueError("Ekran niedostępny.")
    img=Image.frombytes('RGB',(raw.width(),raw.height()),bytes(raw.constBits()),'raw','RGB',raw.bytesPerLine())
    if mask:
        left,top,width,height=mask
        fx,fy=img.width/w,img.height/h
        ImageDraw.Draw(img).rectangle((int((left-x)*fx)-2,int((top-y)*fy)-2,int((left+width-x)*fx)+2,int((top+height-y)*fy)+2),fill='#142338')
    return img


def record(s,initial=0):
    from .design.theme import bind
    from .dom_widgets import STYLE
    from PySide6.QtWidgets import QCheckBox,QWidget
    from PySide6.QtCore import QRect
    from PySide6.QtWidgets import QRubberBand
    class Region(QDialog):
        def __init__(self,parent,screen):
            super().__init__(parent,Qt.FramelessWindowHint|Qt.WindowStaysOnTopHint|Qt.Dialog)
            self.selection=None
            self.setGeometry(screen.geometry())
            self.setWindowOpacity(.45)
            self.setStyleSheet('background:#142338;')
            self.setCursor(Qt.CrossCursor)
            self.band=QRubberBand(QRubberBand.Rectangle,self)
            self.anchor=None
        def mousePressEvent(self,ev):
            self.anchor=ev.position().toPoint()
            self.band.setGeometry(QRect(self.anchor,self.anchor));self.band.show()
        def mouseMoveEvent(self,ev):
            if self.anchor is not None:self.band.setGeometry(QRect(self.anchor,ev.position().toPoint()).normalized().intersected(self.rect()))
        def mouseReleaseEvent(self,ev):
            self.mouseMoveEvent(ev)
            rect=self.band.geometry()
            if rect.width()<12 or rect.height()<12:return self.reject()
            self.selection=rect.getRect()
            self.accept()

    d=QDialog(s);d.setWindowTitle("Nagrywanie");d.resize(610,280);d.setWindowFlag(Qt.WindowStaysOnTopHint,True)
    bind(d,STYLE)
    box=QVBoxLayout(d)
    box.addWidget(label("Wybierz źródło","heading"))
    mode=combo(['Dyktuj polecenie lokalnie w Windows','Mikrofon do WAV','Nagrywaj ekran bez dźwięku','Napisy z pliku audio lub wideo'])
    box.addWidget(mode)
    settings=QWidget();layout=QVBoxLayout(settings);layout.setContentsMargins(0,0,0,0)
    screens=QApplication.screens()
    monitor=combo([f'Ekran {i+1}   ·   {scr.name()}   ·   {scr.size().width()} × {scr.size().height()}' for i,scr in enumerate(screens)])
    monitor.setCurrentIndex(screens.index(s.screen()) if s.screen() in screens else 0)
    layout.addWidget(monitor)
    # QScreen wrappers can be invalidated while the recording dialog is open.
    # Reacquire the selected monitor and stop if its identity or geometry changes.
    def identity(screen):
        return (screen.name(), screen.serialNumber(), screen.geometry(), screen.devicePixelRatio())
    selected_screens = [identity(screen) for screen in screens]
    def selected_screen():
        index = monitor.currentIndex()
        current = QApplication.screens()
        if not (0 <= index < len(current) and index < len(selected_screens)) or identity(current[index]) != selected_screens[index]:
            raise ValueError("Zmienił się ekran. Otwórz nagrywanie ponownie i sprawdź kadr oraz maskę.")
        return current[index]
    regions=[None,None]
    def pick(j):
        dialog=Region(d,selected_screen())
        if dialog.exec():regions[j]=dialog.selection
        dialog.deleteLater();refresh()
    def refresh(reset=False):
        if reset:regions[:]=[None,None]
        info.setText(('Kadr '+str(regions[0]) if regions[0] else 'Cały ekran')+'    ·    '+('Maska '+str(regions[1]) if regions[1] else 'Bez maski'))
    info=label('','mini',True)
    layout.addLayout(row(btn('Wybierz obszar',lambda:pick(0)),btn('Zakryj prywatny fragment',lambda:pick(1)),btn('Wyczyść',lambda:refresh(True))))
    layout.addWidget(info)
    monitor.currentIndexChanged.connect(lambda *_:refresh(True));refresh()
    layout.addWidget(label('Zaznacz prostokąt myszą. Maska pozostaje w miejscu. Nie przesuwaj chronionego okna. Limit 15 minut.', 'mini', True))
    guide=QCheckBox('Po zapisie przygotuj również instrukcję z kadrów')
    layout.addWidget(guide)
    box.addWidget(settings)
    settings.setVisible(False)
    mode.currentIndexChanged.connect(lambda n:settings.setVisible(n==2))
    mode.setCurrentIndex(initial)
    consent=QCheckBox('Mam zgodę na nagranie')
    box.addWidget(consent)
    consent.setVisible(initial!=3)
    mode.currentIndexChanged.connect(lambda n:consent.setVisible(n!=3))
    elapsed=[0]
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
            t=timebox.elapsed()+elapsed[0]
            state.setText(f"Trwa nagranie   ·   {t//60000:02}:{t//1000%60:02}")
            if t>=(60000 if mode.currentIndex()==0 else 900000):return stop()
            if live[0]=='mic':return
            import av
            dest,stream,prev=live[0]
            screen=selected_screen()
            img=screen_image(screen,*regions)
            frame=av.VideoFrame.from_image(img).reformat(width=stream.width,height=stream.height,format='yuv420p')
            frame.pts=live[0][2]=max(prev+1,round(t/100))
            for packet in stream.encode(frame):dest.mux(packet)
        except Exception as exc:
            try:finish()
            finally:d.reject();notice(s,str(exc))
    def go():
        if mode.currentIndex()==3:d.accept();return
        if not consent.isChecked():raise ValueError('Najpierw potwierdź zgodę na nagranie.')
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
            screen=selected_screen();w,h=screen.size().width(),screen.size().height()
            if regions[0]:w,h=regions[0][2:]
            if min(w,h)<32:raise ValueError('Powiększ obszar nagrania.')

            dest=av.open(str(out[0]),mode='w',format='mp4')
            try:
                scale=min(1.,1600/max(w,h))
                stream=dest.add_stream('libx264',rate=10)
                stream.width=max(2,int(w*scale)//2*2)
                stream.height=max(2,int(h*scale)//2*2)
                stream.pix_fmt='yuv420p';stream.options={'preset':'ultrafast','crf':'24'}
            except Exception:
                dest.close()
                out[0].unlink(missing_ok=True)
                raise
            settings.hide();consent.hide()
            pause.show()
            d.adjustSize()
            live[0]=[dest,stream,-1]
        consent.setEnabled(False);mode.setEnabled(False);start.setEnabled(False);end.setEnabled(True);timebox.start();timer.start(100);tick()
    def toggle():
        if timer.isActive():
            elapsed[0]+=timebox.elapsed()
            timer.stop();pause.setText("Wznów")
            state.setText("Pauza   ·   ekran nie jest rejestrowany")
        elif live[0]:
            timebox.restart();timer.start(100);pause.setText("Pauza");tick()
    pause=btn('Pauza',toggle);pause.hide()
    timer.timeout.connect(tick)
    start=btn('Rozpocznij',go,'Mic','go');end=btn('Zatrzymaj',stop,'Square');end.setEnabled(False)
    def update_start():
        file_mode=mode.currentIndex()==3
        start.setText('Wybierz plik…' if file_mode else 'Rozpocznij')
        start.setEnabled(not live[0] and (file_mode or consent.isChecked()))
    consent.toggled.connect(update_start)
    mode.currentIndexChanged.connect(update_start)
    update_start()
    box.addLayout(row(btn('Anuluj',d.reject),None,start,pause,end))
    try:accepted=d.exec()
    finally:finish()
    k=mode.currentIndex();want_guide=guide.isChecked();d.deleteLater()
    if not accepted:
        if out[0]:out[0].unlink(missing_ok=True)
        return
    if k==3:return s.run('captions')
    if k==0:
        def job(c,p):
            target=quick.free_path(s.h.temp,'Dyktowanie','.srt')
            try:
                transcribe(out[0],target,c.is_set,p)
                return ' '.join(x for x in target.read_text('utf8').splitlines() if x and '-->' not in x)
            finally:
                out[0].unlink(missing_ok=True)
                target.unlink(missing_ok=True)
        return comparison.run_job(s.h.w,s.h,'Dyktowanie',job,lambda t:(s.input.setText(t),s.input.setFocus()))
    if k==2:
        import av
        with av.open(str(out[0])) as movie:
            if not movie.streams.video or not next(movie.decode(video=0),None):raise ValueError('Nie odczytano nagrania. Spróbuj ponownie.')
    try:
        dest=save(s,'Nagranie',out[0].suffix,out[0])
    except (OSError,ValueError) as exc:
        raise ValueError(f'Nie zapisano kopii. {exc}\nPrzed zamknięciem programu skopiuj nagranie tymczasowe z {out[0]}') from exc
    out[0].unlink(missing_ok=True)
    if dest and k==2 and want_guide:
        from .walkthrough import from_film
        from_film(s,[dest])
    return dest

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

