"""Non-destructive clip list using the same offline media engine as quick export."""
import tempfile,json
from pathlib import Path
from .design.theme import bind as bind_theme
from PySide6.QtWidgets import QDialog,QVBoxLayout,QHBoxLayout,QFileDialog,QListWidget,QListWidgetItem,QLabel,QSlider,QInputDialog,QAbstractItemView
from PySide6.QtCore import Qt,QTimer,QElapsedTimer
from PySide6.QtWidgets import QCheckBox, QSizePolicy
from ..office import subtitles as sub, speech, fala
from .caption_studio import CaptionStudio, STYLE, work, export_button
from PySide6.QtGui import QPixmap,QImage
from .dom_widgets import row,label,btn,save,combo,confirm,guarded,notice,edit,num
from wallfice.office import quick,dom_media as media
def clip(p):
    import av
    with Path(p).open('rb') as f,av.open(f,options={'protocol_whitelist':'none'}) as inp:
        if not inp.streams.video:raise ValueError('Wybierz film z obrazem.')
        stream=inp.streams.video[0]
        length=inp.duration/av.time_base if inp.duration else float(stream.duration*stream.time_base)
        if not 0<length<=14400:raise ValueError('Wybierz film do 4 godzin.')
        sound=bool(inp.streams.audio)
    return dict(sound=sound,grade='original',fade=False,canvas='original',path=str(Path(p).absolute()),start=0.,end=round(length,3),length=round(length,3),gain=100,caption='',sub='',blur=[])
def frame(item,seconds):
    import av
    from PIL import ImageFilter
    with Path(item['path']).open('rb') as f,av.open(f,options={'protocol_whitelist':'none'}) as inp:
        v=inp.streams.video[0];base=(inp.start_time or 0)/av.time_base
        seconds=max(0,min(seconds,item['length']-.08))
        try:inp.seek(int((seconds+base)*av.time_base),backward=True)
        except Exception:pass
        x=None
        for x in inp.decode(video=0):
            if x.time is not None and x.time-base>=seconds-.04:break
        if x is None:return
        im=x.to_image()
        if x.rotation:im=im.rotate(x.rotation,expand=True)
        size=dimensions(item.get("canvas"))
        if size:
            im=media.canvas(im,tuple(int(n*.25) for n in size))
        im.thumbnail((730,340))
        if item['blur']:
            box=tuple(round(x*size/100) for x,size in zip(item['blur'],im.size*2))
            im.paste(im.crop(box).filter(ImageFilter.GaussianBlur(radius=14)),box)
        im=media.grade_frame(im,item.get('grade'),item.get('fade'),seconds,item['start'],item['end'])
        text=next((t for a,b,t in media.captions(item['sub']) if a<=seconds<b),item['caption'])
        if text:media.stamp(im,text)
        return im
def dimensions(canvas):
    return {'portrait':(720,1280),'square':(720,720),'wide':(1280,720)}.get(canvas)

def validate(items):
    if not 1<=len(items)<=16:raise ValueError('Dodaj od 1 do 16 klipów.')
    for d in items:
        if not(0<=d['start']<d['end']<=d['length']<=14400 and 0<=d['gain']<=200):raise ValueError('Sprawdź zakres i głośność.')
        if d['blur']:
            l,u,r,b=d['blur']
            if not (0<=l<r<=100 and 0<=u<b<=100):raise ValueError('Podaj lewy, górny, prawy i dolny brzeg w procentach od 0 do 100.')
        if d.get("canvas","original") not in sub.CANVASES or d.get("grade","original") not in sub.GRADES:
            raise ValueError("Nieznany efekt.")
        if d.get("mode","both") not in sub.LANGS or d.get("language","auto") not in ("auto","pl","en"):
            raise ValueError("Nieznany język projektu.")
        if not isinstance(d["caption"],str) or len(d["caption"])>165 or not isinstance(d["sub"],str):
            raise ValueError("Sprawdź napisy projektu.")
        sub.validate(d.get("cues",[]),round(d["length"]*1000))
        media.captions(d['sub'])
        if not Path(d['path']).is_file():raise ValueError('Brak pliku '+Path(d['path']).name)
def render(items,target,cancel,progress,fast=False):
    validate(items)
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        files=[]
        for i,d in enumerate(items):
            if cancel():raise InterruptedError('Anulowano montaż.')
            out=Path(tmp)/f'klip{i}.mp4';files.append(out)
            media.convert(Path(d['path']),out,'mp4',start=d['start'],end=d['end'],gain=d['gain'],caption=d['caption'],sub=d['sub'],cancel=cancel,progress=lambda t:progress(f'Klip {i+1}/{len(items)} · '+t),blur=d['blur'],grade=d.get('grade','original'),fade=d.get('fade',False),effect=d.get('canvas'),height=((960 if fast else 1280) if d.get('canvas')=='portrait' else (540 if fast else 720)),quality=28 if fast else 24)
        if len(files)>1:
            out=Path(tmp)/'wynik.mp4'
            size=dimensions(items[0].get('canvas'))
            if not size:
                import av
                with av.open(str(files[0])) as movie:
                    stream=movie.streams.video[0]
                    size=(720,1280) if stream.height>stream.width else (720,720) if stream.height==stream.width else (1280,720)
            if fast:size=tuple(int(x*.75)//2*2 for x in size)
            media.join(files,out,cancel,progress,size,[d['end']-d['start'] for d in items])
        if cancel():raise InterruptedError('Anulowano montaż.')
        quick.write_new(target,out)
    return target

def auto_edit(items, settings, stop, progress):
    """Build a proposal without modifying the current list or its source files."""
    result = []
    for i,old in enumerate(items):
        speech.check(stop)
        d = dict(old)
        if settings["bounds"]:
            d["start"],d["end"] = settings["bounds"]
        for key,default in (("grade","original"),("fade",False),("canvas","original"),("gain",100)):
            if settings[key]!=default:
                d[key]=settings[key]
        if settings["subs"] and d.get("cues"):
            d.update(mode=settings["mode"],sub=sub.track(d["cues"],settings["mode"]))
        validate([d])
        ranges = [(d["start"],d["end"])]
        if settings["cut"] and d.get("sound",True):
            ranges = speech.voice_ranges(d["path"],d["start"],d["end"],stop,progress)
            # If many gaps occur, keep the longest cuts within the timeline capacity.
            room = 16-len(result)-(len(items)-i-1)
            if len(ranges)>room:
                gaps = sorted(range(len(ranges)-1),key=lambda j:ranges[j+1][0]-ranges[j][1],reverse=True)
                borders = [0]+sorted(j+1 for j in gaps[:room-1])+[len(ranges)]
                ranges = [(ranges[a][0],ranges[b-1][1]) for a,b in zip(borders,borders[1:])]
        if settings["subs"] and d.get("sound",True) and not d.get("cues") and not d["sub"]:
            try:
                lang,rows = speech.bilingual(d["path"],d["start"],d["end"],"auto",stop,progress)
            except speech.SilentClip:
                rows=[]
            if rows:d.update(language=lang,cues=rows,mode=settings["mode"],sub=sub.track(rows,settings["mode"]))
        for start,end in ranges:
            piece = dict(d,start=start,end=end)
            if len(ranges)>1 and d.get("cues"):
                piece["cues"] = [dict(r,a=max(r["a"],round(start*1000)),b=min(r["b"],round(end*1000)))
                                 for r in d["cues"] if r["a"]<round(end*1000) and r["b"]>round(start*1000)]
                piece["sub"] = sub.track(piece["cues"],piece["mode"])
            result.append(piece)
    validate(result)
    return result


class Movie(QDialog):
    def __init__(self,parent,paths,text=""):
        super().__init__(parent)
        self.s = parent
        self.setWindowTitle("Wallfice   /   Montaż filmu")
        self.setWindowFlag(Qt.WindowMaximizeButtonHint)
        self.setObjectName("movie")
        bind_theme(self,STYLE)
        self.resize(1100,710)
        self.dirty = False
        self.current = None
        self.original = None
        self.sound = fala.Stream()
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(guarded(self,self.preview))
        self.playclock = QElapsedTimer()
        self.player = QTimer(self)
        self.player.timeout.connect(self.tick)
        v = QVBoxLayout(self)
        v.setContentsMargins(18,15,18,14)
        v.setSpacing(9)
        self.undo = btn("Cofnij montaż",self.restore,"History")
        self.undo.hide()
        from .edit_actions import Timeline,setup_project,project_buttons,workspace
        from .easy_start import BarTitle
        from PySide6.QtWidgets import QWidget
        setup_project(self)
        self.recovery=None
        self.autosave=QTimer(self)
        self.autosave.setSingleShot(True)
        self.autosave.timeout.connect(self.keep)
        self.history=Timeline(budget=24_000_000)
        self.replaying=False
        self.group=QTimer(self)
        self.group.setSingleShot(True)
        self.group.timeout.connect(self.remember)
        buttons=project_buttons(self,self.store,lambda:self.store(True),
                                lambda:self.travel(False),lambda:self.travel(True))
        self.resume_btn=btn('Wznów montaż',self.resume)
        self.resume_btn.hide()
        v.addLayout(row((BarTitle("Montaż filmu"),1),self.undo,self.resume_btn,
                        btn("Otwórz projekt",self.read,"FolderOpen"),*buttons))
        self.command = edit("Opisz montaż filmu")
        self.command.setText(text)
        self.command.returnPressed.connect(guarded(self,self.automatic))
        v.addLayout(row((self.command,1),btn("Zmontuj",self.automatic,"Scissors","tag")))
        self.info = label("Przeciągaj klipy, aby zmienić kolejność. Wszystkie zmiany dotyczą kopii.","mini",True)
        v.addWidget(self.info)
        canvas=QWidget()
        box=QHBoxLayout(canvas)
        box.setContentsMargins(0,0,0,0)
        workspace(v,canvas)
        left = QVBoxLayout()
        right = QVBoxLayout()
        box.addLayout(left,2)
        box.addLayout(right,5)
        self.ls = QListWidget()
        self.ls.setDragDropMode(QAbstractItemView.InternalMove)
        self.ls.model().rowsMoved.connect(self.modified)
        self.ls.currentItemChanged.connect(self.select)
        left.addWidget(self.ls,1)
        left.addLayout(row(btn("Dodaj film",self.browse,"FolderOpen"),btn("Usuń",self.remove)))
        self.grade = combo(["Oryginał","Kinowy","Ciepły","Czarno-biały","Żywe kolory"])
        self.canvas = combo(["Oryginalny kadr","Pion 9:16","Kwadrat 1:1","Poziom 16:9"])
        self.fade = QCheckBox("Łagodne wejście i wyjście")
        for t,k in (("Kolor",self.grade),("Kadr",self.canvas)):
            left.addLayout(row(t,(k,1)))
            k.currentIndexChanged.connect(self.change)
        self.fade.toggled.connect(self.change)
        left.addWidget(self.fade)
        left.addWidget(btn("Zastosuj wygląd do wszystkich",self.copy_style))
        self.screen = QLabel("Dodaj film, aby zobaczyć podgląd")
        self.screen.setMinimumSize(360,170)
        self.screen.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Ignored)
        self.screen.setAlignment(Qt.AlignCenter)
        self.screen.setStyleSheet("background:#102837;color:white;border-radius:12px")
        right.addWidget(self.screen,1)
        self.slider = QSlider(Qt.Horizontal)
        self.slider.setAccessibleName("Klatka filmu")
        self.slider.sliderPressed.connect(self.stop)
        self.slider.actionTriggered.connect(lambda _ : setattr(self,"start_at_head",False))
        self.slider.valueChanged.connect(lambda *_:self.timer.start(90) if not self.player.isActive() else None)
        self.play = btn("Odtwórz",self.toggle)
        self.stamp = label("","accent")
        right.addLayout(row(self.play,(self.slider,1),self.stamp))
        self.start = num(0,14400,0," s",3)
        self.end = num(0,14400,0," s",3)
        self.gain = num(0,200,100," %")
        for k in (self.start,self.end,self.gain):
            k.valueChanged.connect(self.change)
        right.addLayout(row("Od",self.start,"Do",self.end,"Dźwięk",self.gain,None,btn("Przetnij",self.split,"Scissors")))
        self.caption = edit("Stały napis na klipie")
        self.caption.setMaxLength(165)
        from .edit_actions import TextHistory
        self.edit_filter=TextHistory(self,buttons[2].click,buttons[3].click)
        self.caption.installEventFilter(self.edit_filter)
        self.caption.textEdited.connect(self.change)
        right.addLayout(row((self.caption,1),btn("Początek tutaj",lambda:self.start.setValue(self.slider.value()/1000)),
                            btn("Koniec tutaj",lambda:self.end.setValue(self.slider.value()/1000))))
        right.addLayout(row(btn("Napisy PL / EN",self.captions,"Mic","tag"),btn("Wklej SRT",self.srt),
                            btn("Rozmycie",self.blur),None,export_button(self,lambda:sub.joined(self.items()),"Montaż")))
        self.fast=QCheckBox('Mniejszy MP4')
        self.fast.setToolTip('Szybka kopia do wysłania. 540p w poziomie lub 540 × 960 w pionie.')
        left.addWidget(self.fast)
        self.total = label("","accent")
        self.total.setWordWrap(True)
        v.addLayout(row((self.total,1),btn("Napisy i lektor",self.voice_editor,"Mic"),
                        btn("Zamknij",self.reject),btn("Eksportuj MP4",self.finish,"Save","go")))
        from PySide6.QtWidgets import QPushButton
        for b in self.findChildren(QPushButton):b.setAutoDefault(False)
        self.add(paths)
        self.dirty = False
        self.autosave.stop()
        if self.project_store:
            from ..office import hub
            from hashlib import sha256
            token=str(Path(paths[0]).absolute()) if paths else ''
            self.recovery='film_131_cut_'+sha256(token.encode()).hexdigest()
            self.resume_btn.setVisible(bool(hub.get(self.project_store,self.project,self.recovery)))
        if text and paths and text.lower().strip() not in ("oś czasu","montaż","montaż filmu","edytor filmu","edytor wideo"):
            QTimer.singleShot(90,guarded(self,self.automatic))

    def keep(self):
        self.autosave.stop()
        if not self.recovery or not self.dirty or not self.ls.count():return False
        from ..office import hub
        try:
            data=self.items()
            validate(data)
            hub.put(self.project_store,self.project,self.recovery,json.dumps(data,ensure_ascii=False))
            self.resume_btn.show()
            return True
        except Exception:
            self.info.setText('Nie udało się zapisać szkicu. Zapisz projekt ręcznie.')
            return False

    def resume(self):
        from ..office import hub
        self.stop()
        if self.dirty and not confirm(self,'Przywrócić ostatni szkic montażu?'):return
        raw=hub.get(self.project_store,self.project,self.recovery)
        self.restore_list(raw,None)
        self.info.setText('Przywrócono klipy, ich kolejność, efekty i czasy.')

    def remember(self):
        self.group.stop()
        if self.replaying:return
        raw=json.dumps(self.items(),ensure_ascii=False).encode()
        self.history.record(raw,len(raw))

    def travel(self,redo):
        self.remember()
        index=max(0,self.ls.currentRow())
        def restore(raw):
            self.replaying=True
            try:
                clips=json.loads(raw)
                if clips:
                    self.replace_list(clips)
                    self.ls.setCurrentRow(min(index,len(clips)-1))
                else:
                    self.stop()
                    self.current=None
                    self.ls.clear()
                    self.modified()
            finally:
                self.replaying=False
        if not self.history.move(redo,restore):
            self.info.setText("Brak zmian do ponowienia." if redo else "Brak zmian do cofnięcia.")

    def modified(self,*_,group=False):
        if not self.replaying:
            if group:self.group.start(350)
            else:self.remember()
        self.dirty=True
        if self.recovery:self.autosave.start(800)
        self.total.setText(f"{self.ls.count()} klipów   /   {sum(d['end']-d['start'] for d in self.items()):.2f} s   /   MP4")

    def items(self):
        return [self.ls.item(i).data(Qt.UserRole) for i in range(self.ls.count())]

    def selected(self):
        self.stop()
        if not self.current:
            raise ValueError("Wybierz klip z listy.")
        return self.current.data(Qt.UserRole)

    def set_item(self,it,d):
        it.setData(Qt.UserRole,d)
        name=Path(d["path"]).name
        it.setText(name[:32]+"\n%.2f – %.2f s"%(d["start"],d["end"])+("   •   Napisy" if d["sub"] else ""))
        it.setToolTip(d["path"])

    def attach(self,d,pos=None):
        it = QListWidgetItem()
        self.set_item(it,d)
        self.ls.insertItem(self.ls.count() if pos is None else pos,it)
        return it

    def add(self,files):
        if self.group.isActive():self.remember()
        if self.ls.count()+len(files)>16:
            raise ValueError("Limit 16 klipów.")
        data = [clip(p) for p in files]
        for x in data:
            self.attach(x)
        if data:
            self.ls.setCurrentRow(self.ls.count()-len(data))
        self.modified()

    def browse(self):
        self.stop()
        self.add(QFileDialog.getOpenFileNames(self,"Wybierz filmy","","Filmy (*.mp4 *.mov *.avi *.mkv *.webm *.wmv)")[0])

    def remove(self):
        if self.group.isActive():self.remember()
        self.stop()
        if self.ls.currentRow()>=0:
            self.ls.takeItem(self.ls.currentRow())
            self.modified()

    def select(self,it,*_):
        self.stop()
        self.current = None
        self.screen.clear()
        if not it:return
        x=it.data(Qt.UserRole)
        self.slider.setRange(0,round(x["length"]*1000))
        first=x["start"]
        if x.get("fade"):first+=min(.55,(x["end"]-x["start"])/2)
        self.slider.setValue(round(first*1000))
        self.start_at_head=True
        self.start.setValue(x["start"])
        self.end.setValue(x["end"])
        self.gain.setValue(x["gain"])
        self.caption.setText(x["caption"])
        self.grade.setCurrentIndex(sub.GRADES.index(x.get("grade","original")))
        self.canvas.setCurrentIndex(sub.CANVASES.index(x.get("canvas","original")))
        self.fade.setChecked(x.get("fade",False))
        self.current=it
        self.timer.start(40)

    def change(self,*_):
        if self.current is None:return
        x=self.selected()
        x.update(start=self.start.value(),end=self.end.value(),caption=self.caption.text(),gain=self.gain.value(),
                 grade=sub.GRADES[self.grade.currentIndex()],canvas=sub.CANVASES[self.canvas.currentIndex()],fade=self.fade.isChecked())
        self.set_item(self.current,x)
        self.modified(group=True)
        self.timer.start(100)

    def copy_style(self):
        if self.group.isActive():self.remember()
        x=self.selected()
        for i,d in enumerate(self.items()):
            d.update({k:x.get(k,default) for k,default in (("canvas","original"),("grade","original"),("fade",False))})
            self.set_item(self.ls.item(i),d)
        self.modified()

    def split(self):
        if self.group.isActive():self.remember()
        if self.ls.count()>=16:raise ValueError("Limit 16 klipów.")
        x=self.selected()
        t=self.slider.value()/1000
        if not x["start"]<t<x["end"]:raise ValueError("Ustaw suwak wewnątrz klipu.")
        self.end.setValue(t)
        self.ls.setCurrentItem(self.attach(dict(x,start=t),self.ls.currentRow()+1))
        self.modified()

    def preview(self):
        if not self.current:return
        x=self.current.data(Qt.UserRole)
        t=self.slider.value()/1000
        im=frame(x,t)
        if im:
            img=QImage(im.tobytes(),im.width,im.height,im.width*3,QImage.Format_RGB888).copy()
            self.screen.setPixmap(QPixmap.fromImage(img).scaled(self.screen.size(),Qt.KeepAspectRatio,Qt.SmoothTransformation))
        self.stamp.setText(sub.clock(self.slider.value())[:-1])

    def stop(self):
        self.player.stop()
        self.sound.halt()
        self.play.setText("Odtwórz")

    def toggle(self):
        if self.player.isActive():
            return self.stop()
        x=self.selected()
        validate([x])
        t=self.slider.value()/1000
        self.at=t if not self.start_at_head and x["start"]<=t<x["end"]-.08 else x["start"]
        self.start_at_head=False
        self.playclock.restart()
        self.timer.stop()
        self.player.start(80)
        self.play.setText("Pauza")
        if x.get("sound",True) and x["gain"]:
            self.sound.volume=min(100,x["gain"])
            self.sound.start(x["path"],self.at,1.,(0,0,0),movie=True)

    def tick(self):
        try:
            t=self.at+self.playclock.elapsed()/1000
            if t>=self.end.value():
                self.stop()
                t=self.end.value()
            self.slider.setValue(round(t*1000))
            self.preview()
            while not self.sound.done.empty():
                token,error=self.sound.done.get()
                if token==self.sound.token and error:
                    self.info.setText("Podgląd bez dźwięku · "+error)
        except Exception as e:
            self.stop()
            self.info.setText(str(e))

    def update_clip(self,x):
        if self.group.isActive():self.remember()
        validate([x])
        self.set_item(self.current,x)
        self.modified()
        self.preview()

    def captions(self):
        x=self.selected()
        validate([x])
        if x["sub"] and not x.get("cues") and not confirm(self,"Zastosowanie napisów AI zastąpi wklejony SRT na tym klipie. Kontynuować?"):
            return
        dlg=CaptionStudio(self,x,x.get("mode","both"))
        if not x.get("cues") and x.get("sound",True):
            QTimer.singleShot(80,guarded(dlg,dlg.run))
        if dlg.exec():
            self.update_clip(dlg.result_item)
        dlg.deleteLater()

    def srt(self):
        x=self.selected()
        text,ok=QInputDialog.getMultiLineText(self,"Wklej SRT","Czasy odnoszą się do filmu źródłowego.",x["sub"])
        if ok and text!=x["sub"]:
            if x.get("cues") and not confirm(self,"Zastąpić dwujęzyczną tabelę tego klipu pojedynczą ścieżką SRT?"):return
            self.update_clip(dict(x,sub=text,cues=[]))

    def blur(self):
        x=self.selected()
        text,ok=QInputDialog.getText(self,"Rozmycie","Lewa, góra, prawa, dół w %. Puste pole wyłącza efekt. Obszar jest stały.",text=",".join(map(str,x["blur"] or [25,25,75,75])))
        if ok:self.update_clip(dict(x,blur=list(map(int,text.split(","))) if text.strip() else []))

    def replace_list(self,data):
        validate(data)
        self.stop()
        self.current=None
        self.ls.clear()
        for x in data:self.attach(x)
        self.ls.setCurrentRow(0)
        self.modified()

    def automatic(self):
        if self.group.isActive():self.remember()
        self.stop()
        data=self.items()
        validate(data)
        settings=sub.plan(self.command.text() or "zmontuj film")
        result=work(self,"Montaż filmu",lambda c,p:auto_edit(data,settings,c.is_set,p))
        if not result:return
        self.original=data
        self.undo.show()
        self.replace_list(result)
        delta=sum(d['end']-d['start'] for d in data)-sum(d['end']-d['start'] for d in result)
        message=f"Zmiana długości o {abs(delta):.2f} s. Sprawdź cięcia i napisy przed eksportem."
        if settings["subs"] and not all(d["sub"] for d in result):
            message+=" Część klipów nie ma napisów."
        self.info.setText(message)
        if settings["subs"] and len(result)==1 and result[0].get("cues"):
            self.captions()

    def restore(self):
        if self.original and confirm(self,"Wrócić do stanu sprzed ostatniego montażu automatycznego? Późniejsze poprawki zostaną cofnięte."):
            self.replace_list(self.original)
            self.original=None
            self.undo.hide()
            self.info.setText("Przywrócono klipy sprzed montażu automatycznego.")

    def store(self,choose=False):
        from .edit_actions import project_file
        self.stop()
        data=self.items()
        validate(data)
        raw=json.dumps(data,ensure_ascii=False).encode()
        if len(raw)>32000000:raise ValueError("Projekt przekracza 32 MB. Podziel go na części.")
        link=project_file(self,self.project_link,"Montaż",".wfvideo",raw,choose,limit=32_000_000)
        if not link:
            self.info.setText("Anulowano zapis projektu.")
        else:
            self.project_link=link
            self.dirty=False
            self.info.setText("Zapisano projekt z napisami. Zachowaj źródła w tych samych folderach.")

    def read(self):
        self.stop()
        path=QFileDialog.getOpenFileName(self,"Otwórz montaż","","Projekt (*.wfvideo)")[0]
        if not path:return
        p=Path(path)
        if p.stat().st_size>32000000:raise ValueError("Za duży projekt.")
        self.restore_list(p.read_bytes(),p)

    def restore_list(self,raw,p):
        data=json.loads(raw)
        if not isinstance(data,list) or not 1<=len(data)<=16:raise ValueError("Nieprawidłowy projekt.")
        names=[x["path"] for x in data]
        if any(not Path(n).is_absolute() or n.replace(chr(92),"/").startswith("//") or Path(n).suffix.lower() not in quick.MEDIA for n in names):
            raise ValueError("Wymagane są lokalne ścieżki do nagrań.")
        if p and not confirm(self,"Zastąpić obecną listę i otworzyć pliki źródłowe?\n"+"\n".join(names)):return
        for x in data:
            if len(x["caption"])>165:raise ValueError("Sprawdź długość napisów.")
            source=clip(x["path"])
            x.update(length=source["length"],sound=source["sound"])
        self.replace_list(data)
        self.history.clear()
        self.remember()
        from hashlib import sha256
        self.project_link=(p.absolute(),sha256(raw).digest()) if p and p.suffix.lower()==".wfvideo" else None
        self.original=None
        self.undo.hide()
        self.dirty=False

    def voice_editor(self):
        from .design.media import Media
        self.stop()
        data=self.items()
        validate(data)
        first=data[0]
        if (len(data)==1 and first["start"]==0 and first["end"]==first["length"]
                and first["gain"]==100 and not any(first.get(k) for k in ("caption","sub","blur","fade"))
                and first.get("canvas","original")==first.get("grade","original")=="original"):
            path=Path(first["path"])
        else:
            if self.project_store:
                from .design.film_controls import working_folder
                import uuid
                folder=working_folder(self,None)
                out=folder/('Montaż-'+uuid.uuid4().hex+'.mp4')
                fast=self.fast.isChecked()
                path=work(self,"Przygotowuję montaż do dalszej edycji",lambda c,p:render(data,out,c.is_set,p,fast))
            else:path=self.finish()
            if not path:return
        editor=Media(self,path)
        try:editor.exec()
        finally:editor.deleteLater()

    def finish(self):
        self.stop()
        data=self.items()
        validate(data)
        target=QFileDialog.getSaveFileName(self,"Eksport filmu","Montaż.mp4","MP4 (*.mp4)")[0]
        if not target:return
        name=Path(target if target.lower().endswith(".mp4") else target+".mp4")
        if name.exists():raise ValueError("Podaj nową nazwę pliku.")
        fast=self.fast.isChecked()
        result=work(self,"Eksport filmu",lambda c,p:render(data,name,c.is_set,p,fast))
        if result:
            self.info.setText("Zapisano film   ·   "+str(result))
            from .saved_notice import show
            show(self,result,start=self.s)
        return result

    def reject(self):
        self.stop()
        if self.dirty and not self.keep() and not confirm(self,"Zamknąć bez zapisywania projektu? Wyeksportowane pliki pozostaną na dysku."):return
        super().reject()


def timeline(s,paths,text=""):
    d=Movie(s,paths,text)
    d.exec()
    d.stop()
    d.timer.stop()
    d.deleteLater()
