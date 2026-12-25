"""One local review surface for timed speech, translation and narration."""
from pathlib import Path
import os,re
from PySide6.QtCore import Qt, QUrl, QTimer, QTemporaryDir
from PySide6.QtGui import QDesktopServices, QImage, QPixmap, QColor, QPainter
from PySide6.QtWidgets import (QCheckBox, QDialog, QFileDialog, QFrame, QGridLayout,
    QHeaderView, QScrollArea, QSlider, QTableWidget, QTableWidgetItem, QTabWidget,
    QVBoxLayout, QWidget)
from ...office import lingua, media_tracks as tracks, subtitles
from ..dom_widgets import btn, label, combo, edit, row, num, confirm, notice, guarded
from ..caption_studio import work
from .theme import bind


def pane(tabs, text):
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setFrameShape(QFrame.NoFrame)
    inner = QWidget()
    inner.setObjectName('projectForm')
    area.setWidget(inner)
    tabs.addTab(area, text)
    layout = QVBoxLayout(inner)
    layout.setSpacing(12)
    return layout


class CueStrip(QWidget):
    def __init__(self, owner):
        super().__init__()
        self.owner=owner
        self.rows=[]
        self.setFixedHeight(34)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip("Kliknij blok, aby wybrać wypowiedź. Przesuń znacznik, aby ustawić czas.")
        owner.slider.valueChanged.connect(lambda _:self.update())

    def paintEvent(self,e):
        p=QPainter(self)
        p.fillRect(self.rect(),QColor("#112b43"))
        scale=self.width()/max(1,self.owner.slider.maximum())
        index=self.owner.table.currentRow()
        for i,r in enumerate(self.rows):
            x=int(scale*r["a"])
            width=max(1,int(scale*r["b"])-x-2)
            p.fillRect(x,5,width,24,QColor("#66e1c4" if i==index else "#457faa"))
            if width>38:
                p.setPen(QColor("#112b43" if i==index else "#ffffff"))
                p.drawText(x,5,width,24,Qt.AlignCenter,str(i+1))
        x=min(self.width()-2,int(scale*self.owner.slider.value()))
        p.fillRect(x,0,2,34,QColor("#ffce6b"))
        p.end()

    def move_head(self,e,select=False):
        o=self.owner
        ms=round(e.position().x()*o.slider.maximum()/max(1,self.width()))
        if select:
            for i,r in enumerate(self.rows):
                if r["a"]<=ms<r["b"]:
                    o.table.setCurrentCell(i,2+o.preview.currentIndex())
                    break
        o.slider.setValue(ms)
        o.tick.start(65)

    def mousePressEvent(self,e):
        self.move_head(e,True)

    def mouseMoveEvent(self,e):
        if e.buttons() & Qt.LeftButton:self.move_head(e)


class Media(QDialog):
    def __init__(self, parent, path=None, command=""):
        super().__init__(parent)
        self.setWindowTitle("Wallfice   /   Napisy i lektor")
        self.setObjectName("projectCreator")
        bind(self, "QLabel#mediaTitle{font-size:23px;font-weight:700} QLabel#film{background:#0d2a41;color:white;border-radius:12px;padding:8px}")
        area = self.screen().availableGeometry()
        self.resize(min(1024,area.width()-24), min(758,area.height()-48))
        self.path = self.source = self.result = None
        self.keys = []
        self.modified = False
        self.setAcceptDrops(True)
        root = QVBoxLayout(self)
        root.setContentsMargins(18,16,18,16)
        title = label("Napisy i lektor", "heading")
        title.setObjectName("mediaTitle")
        self.name = label("Przeciągnij nagranie", "mini")
        root.addLayout(row(title, None, (self.name,1), btn("Wybierz plik",self.pick,"FolderOpen")))
        self.tabs = QTabWidget()
        root.addWidget(self.tabs,1)
        layout = pane(self.tabs,"1   Języki")
        self.lang = combo(["Rozpoznaj automatycznie", *lingua.LANGS.values()])
        layout.addLayout(row("Język nagrania", (self.lang,1), None))
        layout.addLayout(row(label("Wybierz języki napisów","big"),None,
            btn("PL  +  EN  +  ES  +  DE",self.four_languages)))
        self.choices = {}
        grid = QGridLayout()
        grid.setSpacing(16)
        src,chosen,excluded,formats = lingua.preferences(command)
        if src:self.lang.setCurrentIndex(list(lingua.LANGS).index(src)+1)
        prompt=lingua.norm(command)
        self.as_is = QCheckBox("Tylko oryginał")
        self.as_is.setChecked(not chosen and "transkrypc" in command.casefold())
        self.as_is.toggled.connect(lambda checked:[box.setDisabled(checked) for box in self.choices.values()])
        for i, (k,name) in enumerate(lingua.LANGS.items()):
            item = self.choices[k] = QCheckBox(name)
            item.setChecked(k in (chosen or ["pl"]) and k not in excluded)
            item.setDisabled(self.as_is.isChecked())
            grid.addWidget(item,i//3,i%3)
        grid.addWidget(self.as_is,4,2)
        layout.addLayout(grid)
        layout.addWidget(label("Tłumaczenie z polskiego, angielskiego, hiszpańskiego i niemieckiego. Dla pozostałych nagrań wybierz „Tylko oryginał”. Lektor i rozszerzone tłumaczenia wymagają pełnego zestawu z pakietami mowy.", "mini", True))
        layout.addWidget(btn("Rozpoznaj mowę i przygotuj napisy", self.generate, "Mic", "go"))
        layout.addWidget(btn("Wznów korektę z pliku Transkrypcja.json", self.reopen))
        layout.addStretch()
        layout = pane(self.tabs,"2   Podgląd i korekta")
        self.frame = label("")
        self.frame.setFixedSize(310,175)
        self.frame.setAlignment(Qt.AlignCenter)
        self.frame.setObjectName("film")
        self.current = label("", "", True)
        self.current.setMinimumWidth(210)
        self.preview = combo([])
        self.preview.currentIndexChanged.connect(self.seek_row)
        layout.addLayout(row(self.frame,(self.current,1),self.preview))
        self.slider = QSlider(Qt.Horizontal)
        self.slider.setAccessibleName("Czas nagrania")
        self.tick = QTimer(self)
        self.tick.setSingleShot(True)
        self.tick.timeout.connect(lambda:self.seek(self.slider.value()) if self.keys else None)
        self.slider.sliderReleased.connect(lambda:self.tick.start(1))
        self.slider.actionTriggered.connect(lambda action:self.tick.start(100))
        self.strip=CueStrip(self)
        layout.addWidget(self.strip)
        layout.addWidget(self.slider)
        self.cut=btn("Montaż z napisami",self.open_movie,"Scissors")
        layout.addLayout(row(btn("Początek tutaj",lambda:self.mark("a")),
            btn("Koniec tutaj",lambda:self.mark("b")),None,self.cut))
        self.table = QTableWidget()
        self.table.setMinimumSize(590,152)
        self.table.setAlternatingRowColors(True)
        self.table.setWordWrap(True)
        self.table.verticalHeader().setDefaultSectionSize(56)
        self.table.currentCellChanged.connect(self.seek_row)
        self.table.itemChanged.connect(self.updated)
        layout.addWidget(self.table,1)
        self.offset = num(-600000,600000,0," ms")
        self.offset.setSingleStep(100)
        layout.addLayout(row(btn("Podziel", self.split),btn("Połącz z kolejnym", self.join),
            None,self.offset,btn("Przesuń wszystkie", self.shift)))
        self.find, self.replace = edit("Znajdź w wybranym języku"), edit("Zamień na")
        layout.addLayout(row((self.find,1),(self.replace,1),btn("Znajdź", self.search),btn("Zamień w tekście", self.replace_in)))
        layout = pane(self.tabs,"3   Pliki wynikowe")
        self.formats = {k:QCheckBox(k.upper()) for k in ("srt","vtt","txt","ass","ssa")}
        for key,item in self.formats.items():item.setChecked(key in formats)
        layout.addWidget(label("Oddzielne pliki dla wybranych języków","big"))
        layout.addLayout(row(*self.formats.values(),None))
        self.docs = QCheckBox("Transkrypcja z czasem wypowiedzi w DOCX i PDF")
        self.soft = QCheckBox("Jeden film MKV z przełączalnymi językami")
        self.burn = QCheckBox("Osobny film MP4 dla każdego języka z napisami na obrazie")
        self.learn = QCheckBox("Notatki i możliwe terminy z czasem źródłowym, prezentacja, fiszki i test")
        self.burn.setChecked(bool(re.search(r'\b(?:wtop\w*|wpal\w*|nanies\w* na obraz|na stale)\b',prompt)) and not re.search(r'\b(?:bez|nie) (?:wtop\w*|wpal\w*)',prompt))
        self.soft.setChecked(bool(re.search(r'\b(?:mkv|przelaczal\w*)\b',prompt)) and 'bez mkv' not in prompt)
        self.docs.setChecked(bool(re.search(r'\b(?:docx|pdf)\b',prompt)) and not re.search(r'\bbez (?:docx|pdf)\b',prompt))
        self.learn.setChecked(bool(re.search(r'\b(?:notatk\w*|fiszk\w*|stresc\w*|protokol\w*|podsumuj)\b',prompt)) and 'bez notat' not in prompt)
        for ctrl in (self.docs,self.learn,self.soft,self.burn):
            layout.addWidget(ctrl)
        self.font = combo(["Bezszeryfowa","Szeryfowa","Pogrubiona"])
        self.color = combo(["Biały","Kremowy","Błękitny"])
        self.top = combo(["Na dole","U góry"])
        self.box = QCheckBox("Tło tekstu")
        self.size = num(60,150,100," %")
        layout.addLayout(row((self.font,1),(self.color,1),(self.top,1),self.box,self.size))
        layout.addWidget(label("Syntezator głosu offline   ·   eSpeak NG","big"))
        self.voice = combo(["Bez lektora"])
        self.variant = combo(["Domyślny","Wyższy","Niższy"])
        self.movie = QCheckBox("Dodaj film MP4 z głosem")
        layout.addLayout(row((self.voice,1),(self.variant,1),self.movie))
        self.speed, self.pitch = num(85,300,160),num(0,99,48)
        self.volume, self.background = num(5,150,90," %"),num(0,100,18," %")
        layout.addLayout(row("Tempo",self.speed,"Ton",self.pitch,"Głos",self.volume,"Oryginał",self.background))
        self.preset=combo(["Standardowy","Spokojny","Reportaż","Dynamiczny"])
        self.preset.activated.connect(self.set_preset)
        self.batch=QCheckBox("Głos dla każdego wybranego języka")
        self.duck=QCheckBox("Przyciszaj tło tylko podczas wypowiedzi")
        self.duck.setChecked(True)
        self.with_text=QCheckBox("Dodaj napisy do filmu z lektorem")
        self.samples=QTemporaryDir()
        layout.addLayout(row(self.preset,btn("Odsłuchaj wiersz",self.audition),None,self.batch))
        layout.addLayout(row(self.duck,self.with_text,None))
        self.movie.toggled.connect(self.voice_controls)
        self.batch.toggled.connect(self.voice_controls)
        self.voice.currentIndexChanged.connect(self.voice_controls)
        layout.addWidget(label("Odsłuch używa wiersza wybranego w korekcie. W trybie wielu głosów usłyszysz język podglądu. Lektor zapisuje się także jako WAV. Ustaw 0% oryginału, by całkowicie wyciszyć tło.", "mini", True))
        layout.addStretch()
        self.status = label("Pracujesz lokalnie. Oryginał pozostanie bez zmian.", "mini", True)
        self.next = btn("Dalej", self.proceed, role="go")
        self.open_final = btn("Otwórz folder",self.show_folder)
        self.open_final.hide()
        root.addLayout(row((self.status,1),self.open_final,btn("Zamknij",self.reject),self.next))
        self.tabs.currentChanged.connect(self.update_buttons)
        self.dub = any(w in prompt for w in ("lektor","dubbing")) and not re.search(r"bez (?:lektor|dubbing)",prompt)
        self.summary=label("", "mini", True)
        self.tabs.widget(0).widget().layout().addWidget(self.summary)
        for choice in [*self.choices.values(),self.as_is,*self.formats.values(),self.docs,self.soft,self.burn,self.learn]:
            choice.toggled.connect(self.output_plan)
        self.output_plan()
        self.update_buttons()
        if path:
            self.load(path)

    def four_languages(self):
        self.as_is.setChecked(False)
        for k,box in self.choices.items():box.setChecked(k in ("pl","en","es","de"))

    def set_preset(self,index):
        pace,pitch,variant=[(160,48,0),(134,43,0),(166,45,2),(188,56,1)][index]
        self.speed.setValue(pace)
        self.pitch.setValue(pitch)
        self.variant.setCurrentIndex(variant)

    def voice_controls(self,*_):
        many=self.batch.isChecked()
        self.voice.setDisabled(many)
        enabled=bool(getattr(self,"video",False) and (many or self.voice.currentData()))
        if not enabled:self.movie.setChecked(False)
        self.movie.setEnabled(enabled)
        for ctrl in (self.duck,self.with_text,self.background):
            ctrl.setEnabled(self.movie.isChecked())

    def audition(self):
        from ...office import voice
        rows,_=self.checked()
        key=self.voice.currentData() if not self.batch.isChecked() else None
        key=key or self.preview.currentData()
        r=rows[max(0,self.table.currentRow())]
        duration=r["b"]-r["a"]
        if not self.samples.isValid():raise ValueError("Brak folderu tymczasowego do odsłuchu.")
        file=Path(self.samples.path())/"glos.wav"
        args=(self.speed.value(),self.pitch.value(),self.volume.value(),["","+f3","+m3"][self.variant.currentIndex()])
        if os.name=="nt":
            import winsound
            winsound.PlaySound(None,0)
        def synth(c,p):
            voice.narrate([dict(r,a=0,b=duration)],key,file,duration/1000,c.is_set,p,*args)
            return True
        if work(self,"Odsłuch · "+lingua.LANGS[key],synth):
            if os.name=="nt":
                winsound.PlaySound(str(file),winsound.SND_FILENAME|winsound.SND_ASYNC|winsound.SND_NODEFAULT)
            else:
                QDesktopServices.openUrl(QUrl.fromLocalFile(str(file)))

    def mark(self,edge):
        rows=self.read()
        i=self.table.currentRow()
        rows[i][edge]=self.slider.value()
        tracks.validate(rows,self.keys,self.slider.maximum())
        self.populate(rows,i)

    def open_movie(self):
        from ..timeline import Movie
        rows,_=self.checked()
        key=self.preview.currentData()
        if key in ("zh","ja","ko","ar"):raise ValueError("Dla tego języka użyj MKV lub oddzielnego pliku napisów.")
        if self.identity()!=self.stamp:raise ValueError("Nagranie się zmieniło.")
        editor=Movie(self,[self.path])
        try:
            editor.update_clip(dict(editor.selected(),sub=tracks.subfile(rows,key,"srt"),cues=[]))
            editor.exec()
        finally:editor.deleteLater()

    def update_buttons(self,*_):
        for index in (1,2):
            self.tabs.setTabEnabled(index,bool(self.keys))
        self.next.setVisible(self.tabs.currentIndex()!=0)
        self.next.setText("Wybierz pliki" if self.tabs.currentIndex()==1 else "Zapisz w folderze…")

    def dragEnterEvent(self, e):
        if len(e.mimeData().urls())==1 and e.mimeData().urls()[0].isLocalFile():
            e.acceptProposedAction()

    def dropEvent(self, e):
        guarded(self,lambda:self.load(e.mimeData().urls()[0].toLocalFile()))()
        e.acceptProposedAction()

    def pick(self):
        path = QFileDialog.getOpenFileName(self,"Film lub dźwięk","","Nagrania ("+" ".join("*"+s for s in sorted(lingua.MEDIA))+")")[0]
        if path:
            self.load(path)

    def load(self, path):
        if self.modified and not confirm(self,"Porzucić niezapisane zmiany napisów?"):
            return
        path = Path(path)
        if path.suffix.casefold() not in lingua.MEDIA or not path.is_file():
            raise ValueError("Wybierz jeden lokalny film lub plik dźwiękowy.")
        self.seconds, self.video = tracks.duration(path)
        self.path, self.modified = path, False
        self.stamp = self.identity()
        self.slider.setRange(0, round(self.seconds*1000))
        self.name.setText(self.name.fontMetrics().elidedText(path.name,Qt.ElideMiddle,256)+"   ·   "+subtitles.clock(self.slider.maximum())[:-4])
        self.name.setToolTip(str(path))
        for item in (self.burn,self.soft,self.movie):
            item.setEnabled(self.video)
            if not self.video:item.setChecked(False)
        self.cut.setEnabled(self.video)
        self.keys.clear()
        self.tabs.setCurrentIndex(0)
        self.update_buttons()
        self.open_final.hide()
        self.status.setText("Wybierz języki i rozpocznij rozpoznawanie.")

    def identity(self):
        stat = self.path.stat()
        return (stat.st_size, stat.st_mtime_ns, stat.st_ino)

    def reopen(self):
        if not self.path:
            self.pick()
            if not self.path:
                return
        if self.modified and not confirm(self,"Zastąpić bieżącą korektę zapisanym tekstem?"):
            return
        file=QFileDialog.getOpenFileName(self,"Otwórz korektę do wybranego nagrania",str(self.path.parent),"Transkrypcja (*.json)")[0]
        if file:
            data=work(self,"Sprawdzam zgodność nagrania",lambda c,p:tracks.resume(file,self.path,self.seconds,c.is_set))
            if data:
                self.review(*data)
                self.modified=False

    def output_plan(self,*_):
        languages=["oryginał"] if self.as_is.isChecked() else [k.upper() for k,v in self.choices.items() if v.isChecked()]
        kinds=[k.upper() for k,v in self.formats.items() if v.isChecked()]
        extras=[name for name,ctrl in (("DOCX i PDF",self.docs),("MKV",self.soft),("MP4 z napisami",self.burn),("materiały do nauki",self.learn)) if ctrl.isChecked()]
        results=kinds+extras+["JSON do dalszej edycji"]
        self.summary.setText(("Języki   "+", ".join(languages) if languages else "Wybierz język")+"    ·    "+", ".join(results)+"    ·    Zmień w zakładce 3")

    def generate(self):
        if not self.path:
            self.pick()
            if not self.path:
                return
        if self.identity()!=self.stamp:
            raise ValueError("Nagranie się zmieniło. Wybierz je ponownie.")
        if self.modified and not confirm(self,"Ponowne rozpoznanie zastąpi niezapisane napisy. Kontynuować?"):
            return
        selected = [] if self.as_is.isChecked() else [k for k,v in self.choices.items() if v.isChecked()]
        if not selected and not self.as_is.isChecked():
            raise ValueError("Wybierz języki lub zaznacz „Tylko oryginał”.")
        source = ["auto", *lingua.LANGS][self.lang.currentIndex()]
        result = work(self,"Rozpoznawanie mowy",lambda c,p:lingua.transcribe(self.path,self.seconds,source,selected,c.is_set,p))
        if result:
            self.review(*result, selected)

    def review(self, source, rows, selected):
        self.source = source
        self.selected = selected or [source]
        self.keys = list(dict.fromkeys([source,*self.selected]))
        self.preview.blockSignals(True)
        self.preview.clear()
        self.voice.clear()
        self.voice.addItem("Bez lektora")
        for k in self.keys:
            self.preview.addItem(lingua.LANGS[k],k)
            self.voice.addItem("WAV  ·  "+lingua.LANGS[k],k)
        self.preview.setCurrentIndex(self.keys.index(self.selected[0]))
        self.preview.blockSignals(False)
        self.batch.setChecked(self.dub and len(self.selected)>1)
        if self.dub:
            self.voice.setCurrentIndex(self.preview.currentIndex()+1)
            self.movie.setChecked(self.video)
        self.voice_controls()
        self.update_buttons()
        self.tabs.setCurrentIndex(1)
        self.populate(rows)

    def populate(self, rows, active=0):
        self.table.blockSignals(True)
        self.table.setColumnCount(len(self.keys)+2)
        self.table.setHorizontalHeaderLabels(["Od","Do"]+[lingua.LANGS[k]+("  ·  źródło" if k==self.source else "") for k in self.keys])
        self.table.setRowCount(len(rows))
        for i,r in enumerate(rows):
            for j,text in enumerate([subtitles.clock(r["a"]),subtitles.clock(r["b"]),*[r[k] for k in self.keys]]):
                self.table.setItem(i,j,QTableWidgetItem(text))
        for j in range(len(self.keys)+2):
            self.table.setColumnWidth(j,120 if j<2 else 235)
        header = self.table.horizontalHeader()
        header.setMinimumSectionSize(112)
        if len(self.keys)<=3:
            for j in range(len(self.keys)):
                header.setSectionResizeMode(j+2,QHeaderView.Stretch)
        if len(rows)<400:
            self.table.resizeRowsToContents()
        for i in range(min(160,len(rows))):
            self.table.setRowHeight(i,max(56,self.table.rowHeight(i)))
        self.table.blockSignals(False)
        self.table.setCurrentCell(active,2+self.preview.currentIndex())
        self.updated()
        self.seek_row()

    def read(self):
        result = []
        for i in range(self.table.rowCount()):
            data = [self.table.item(i,j).text().strip() for j in range(self.table.columnCount())]
            result.append(dict(zip(["a","b", *self.keys],[subtitles.millis(data[0]), subtitles.millis(data[1]), *data[2:]])))
        return result

    def checked(self):
        rows = self.read()
        return rows, tracks.validate(rows,self.keys,self.slider.maximum())

    def updated(self,*_):
        self.modified = True
        try:
            rows, warnings = self.checked()
            self.strip.rows=rows
            self.strip.update()
            self.status.setText(("Sprawdź tempo czytania w wierszach "+", ".join(warnings[:6])) if warnings else
                f"Źródło · {lingua.LANGS[self.source]}    /    {len(rows)} wypowiedzi. Sprawdź słowa i tłumaczenie.")
            self.seek_row()
        except ValueError as exc:
            self.strip.rows=[]
            self.strip.update()
            self.status.setText(str(exc))

    def seek_row(self,*_):
        i = self.table.currentRow()
        if i>=0:
            try:
                self.slider.setValue(subtitles.millis(self.table.item(i,0).text()))
                self.tick.start(90)
            except ValueError:
                pass

    def seek(self, ms):
        self.slider.setValue(ms)
        key = self.preview.currentData()
        try:
            cue = next((r for r in self.read() if r["a"]<=ms<r["b"]),None)
            text = cue[key] if cue and key else ""
            self.current.setText(subtitles.clock(ms)+"\n\n"+text)
            if not self.video:
                self.frame.setText("Nagranie dźwiękowe")
                return
            import av
            from ...office.dom_media import stamp
            with self.path.open("rb") as f, av.open(f,options={"protocol_whitelist":"none"}) as clip:
                t = (clip.start_time or 0) + ms*1000
                clip.seek(int(t))
                for i,frame in enumerate(clip.decode(video=0)):
                    if i>=120 or frame.pts is None or frame.time >= t/av.time_base:
                        image = frame.to_image()
                        image.thumbnail((720,400))
                        if text and key not in ("zh","ja","ko","ar"):
                            stamp(image,text,self.style_options())
                        data = image.tobytes()
                        q = QImage(data,*image.size,image.width*3,QImage.Format_RGB888).copy()
                        self.frame.setPixmap(QPixmap.fromImage(q).scaled(300,165,Qt.KeepAspectRatio,Qt.SmoothTransformation))
                        return
                self.frame.setText("Koniec nagrania")
        except Exception:
            self.frame.setText("Podgląd niedostępny")

    def split(self):
        rows,_ = self.checked()
        i = self.table.currentRow()
        r = rows[i]
        mid = (r["a"]+r["b"])//2
        if mid-r["a"]<120:
            raise ValueError("Wypowiedź jest za krótka.")
        a,b = dict(r,b=mid),dict(r,a=mid)
        for k in self.keys:
            parts = r[k].split()
            if len(parts)<2:
                parts = list(r[k])
                if len(parts)<2:
                    raise ValueError("Wypowiedź jest za krótka.")
                sep = ""
            else:
                sep = " "
            a[k],b[k] = sep.join(parts[:len(parts)//2]),sep.join(parts[len(parts)//2:])
        rows[i:i+1] = [a,b]
        self.populate(rows,i)

    def join(self):
        rows = self.read()
        i = self.table.currentRow()
        if i+1>=len(rows) or i<0:
            raise ValueError("Wybierz wcześniejszy wiersz.")
        a,b = rows[i:i+2]
        a["b"] = b["b"]
        for k in self.keys:
            a[k] += " "+b[k]
        rows.pop(i+1)
        self.populate(rows,i)

    def shift(self):
        rows = self.read()
        for r in rows:
            r["a"] += self.offset.value()
            r["b"] += self.offset.value()
        tracks.validate(rows,self.keys,self.slider.maximum())
        self.populate(rows)
        self.offset.setValue(0)

    def search(self):
        rows = self.read()
        for n in range(1,len(rows)+1):
            i = (self.table.currentRow()+n)%len(rows)
            if self.find.text().casefold() in rows[i][self.preview.currentData()].casefold():
                self.table.setCurrentCell(i,2+self.preview.currentIndex())
                return
        notice(self,"Nie znaleziono tekstu w wybranym języku.")

    def replace_in(self):
        rows = self.read()
        key = self.preview.currentData()
        if not self.find.text():
            return
        for r in rows:
            r[key] = r[key].replace(self.find.text(),self.replace.text())
        tracks.validate(rows,self.keys,self.slider.maximum())
        self.populate(rows)

    def style_options(self):
        fonts = ("arial.ttf","times.ttf","arialbd.ttf") if os.name=="nt" else ("DejaVuSans.ttf","DejaVuSerif.ttf","DejaVuSans-Bold.ttf")
        font = fonts[self.font.currentIndex()]
        if os.name=="nt":
            font = str(Path(os.environ.get("WINDIR","C:/Windows"))/"Fonts"/font)
        return dict(font=font, color=["#ffffff","#ffdf8a","#9bdeff"][self.color.currentIndex()],
                    box=self.box.isChecked(),top=bool(self.top.currentIndex()),size=self.size.value())

    def proceed(self):
        rows,warnings = self.checked()
        if self.tabs.currentIndex()==1:
            self.tabs.setCurrentIndex(2)
            return
        if self.identity()!=self.stamp:
            raise ValueError("Nagranie się zmieniło. Wybierz je ponownie.")
        if warnings and not confirm(self,"Niektóre napisy są długie lub zbyt szybkie. Zapisać mimo to?"):
            return
        opts = dict(formats=[k for k,v in self.formats.items() if v.isChecked()],
            docs=self.docs.isChecked(),learn=self.learn.isChecked(),soft=self.soft.isChecked(),burn=self.burn.isChecked(),
            voice=self.voice.currentData() or "", movie=self.movie.isChecked(),
            speed=self.speed.value(),pitch=self.pitch.value(),volume=self.volume.value(),
            background=self.background.value(),variant=["","+f3","+m3"][self.variant.currentIndex()],
            style=self.style_options(),all_voices=self.batch.isChecked(),duck=self.duck.isChecked(),
            voice_captions=self.movie.isChecked() and self.with_text.isChecked())
        folder = QFileDialog.getExistingDirectory(self,"Gdzie zapisać osobny folder wyników?",str(self.path.parent))
        if folder:
            result = work(self,"Zapis i kontrola plików",lambda c,p:tracks.export(
                self.path,folder,rows,self.source,self.selected,self.seconds,c.is_set,p,**opts))
            if result:
                self.result = result
                self.modified = False
                self.status.setText("Zapisano w folderze „"+result.name+"”.")
                self.open_final.show()

    def show_folder(self):
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.result)))

    def reject(self):
        if not self.modified or confirm(self,"Zamknąć bez zapisywania ostatnich zmian?"):
            if os.name=="nt" and (Path(self.samples.path())/"glos.wav").exists():
                import winsound
                winsound.PlaySound(None,0)
            super().reject()
