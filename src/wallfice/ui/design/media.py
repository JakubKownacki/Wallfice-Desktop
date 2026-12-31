"""One local review surface for timed speech, translation and narration."""
from pathlib import Path
from bisect import bisect_right
from PySide6.QtCore import QElapsedTimer
from PySide6.QtWidgets import QInputDialog, QPushButton
from .media_preview import Canvas, Frames, preview_sound
from ...office import fala
import os,re,json
from ..edit_actions import Timeline,setup_project,project_buttons
from PySide6.QtCore import Qt, QUrl, QTimer, QTemporaryDir
from PySide6.QtGui import QDesktopServices, QColor, QPainter
from PySide6.QtWidgets import (QCheckBox, QDialog, QFileDialog, QFrame, QGridLayout,
    QHeaderView, QScrollArea, QSlider, QTableWidget, QTableWidgetItem, QTabWidget,
    QVBoxLayout, QWidget)
from ...office import lingua, media_tracks as tracks, subtitles, natural, guard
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


from .film_controls import Strips as CueStrip, Tools, page
from ...office import film_layers as film

class Media(QDialog):
    def __init__(self, parent, path=None, command=""):
        super().__init__(parent)
        self.setWindowTitle("Wallfice   /   Napisy i lektor")
        self.setWindowFlag(Qt.WindowMaximizeButtonHint)
        self.setObjectName("projectCreator")
        bind(self, "QLabel#mediaTitle{font-size:23px;font-weight:700} QLabel#film{background:#0d2a41;color:white;border-radius:12px;padding:8px}")
        area = self.screen().availableGeometry()
        self.resize(min(1150,area.width()-24), min(820,area.height()-48))
        self.video=False
        self.path = self.source = self.result = None
        self.keys = []
        self.modified = False
        self.setAcceptDrops(True)
        root = QVBoxLayout(self)
        root.setContentsMargins(18,16,18,16)
        title = label("Film, napisy i lektor", "heading")
        title.setObjectName("mediaTitle")
        self.name = label("Przeciągnij nagranie", "mini")
        root.addLayout(row(title, None, (self.name,1), btn("Wybierz plik",self.pick,"FolderOpen")))
        self.tabs = QTabWidget()
        root.addWidget(self.tabs,1)
        layout = self.start_layout = pane(self.tabs,"1   Nagranie")
        self.vbox=QWidget()
        self.vbox.setObjectName("projectForm")
        controls=QVBoxLayout(self.vbox)
        controls.setContentsMargins(0,0,0,0)
        self.frame=Canvas()
        self.decoder=Frames()
        self.sound=fala.Stream()
        self.sound.volume=100
        self.player=QTimer(self)
        self.player.setTimerType(Qt.PreciseTimer)
        self.clock=QElapsedTimer()
        self.player.timeout.connect(self.advance)
        self.active=-1
        self.starts=[]
        self.original=None
        self.voice_cache=None
        self.current=label("00:00 / 00:00","mini")
        self.preview_end=None
        self.sample10=btn("Próba 10 s",lambda:self.toggle(10))
        self.sample10.setToolTip("Posłuchaj od bieżącego miejsca. Przy włączonym lektorze przygotuję tylko ten fragment.")
        self.play=btn("Odtwórz",self.toggle)
        self.play.setAccessibleName("Odtwórz lub wstrzymaj film")
        self.frame.toggle_requested.connect(guarded(self,self.toggle))
        self.frame.moved.connect(self.move_caption)
        self.frame.edit_requested.connect(self.focus_caption)
        self.frame.drag_started.connect(self.pause)
        self.slider=QSlider(Qt.Horizontal)
        self.slider.setAccessibleName("Czas nagrania")
        self.tick=QTimer(self)
        self.tick.setSingleShot(True)
        self.tick.timeout.connect(lambda:self.seek(self.slider.value()) if self.path else None)
        self.slider.sliderPressed.connect(self.pause)
        self.slider.sliderMoved.connect(self.scrub)
        self.slider.sliderReleased.connect(lambda:self.tick.start(1))
        self.slider.actionTriggered.connect(self.scrub)
        controls.addWidget(self.frame,1)
        controls.addLayout(row(self.play,self.sample10,btn("−5 s",lambda:self.jump(-5000)),btn("+5 s",lambda:self.jump(5000)),
                               (self.slider,1),self.current))
        layout.addWidget(self.vbox,1)
        self.lang = combo(["Rozpoznaj automatycznie", *lingua.LANGS.values()])
        layout.addLayout(row("Język nagrania", (self.lang,1), None))
        layout.addLayout(row(label("Języki wyniku","big"),None,
            btn("PL  +  EN  +  ES  +  DE",self.four_languages)))
        self.choices = {}
        grid = QGridLayout()
        grid.setSpacing(7)
        src,chosen,excluded,formats = lingua.preferences(command)
        if src:self.lang.setCurrentIndex(list(lingua.LANGS).index(src)+1)
        prompt=self.request=lingua.norm(command)
        self.as_is = QCheckBox("Tylko oryginał")
        self.as_is.setChecked(not chosen and "transkrypc" in command.casefold())
        self.as_is.toggled.connect(lambda checked:[box.setDisabled(checked) for box in self.choices.values()])
        for i, (k,name) in enumerate(lingua.LANGS.items()):
            item = self.choices[k] = QCheckBox(name)
            item.setChecked(k in (chosen or ["pl"]) and k not in excluded)
            item.setDisabled(self.as_is.isChecked())
            grid.addWidget(item,i//4,i%4)
            if i>=4:item.setVisible(item.isChecked())
        self.more_lang=QCheckBox("Więcej języków")
        self.more_lang.setChecked(any(b.isChecked() for b in list(self.choices.values())[4:]))
        self.more_lang.toggled.connect(self.expand_languages)
        self.expand_languages()
        layout.addLayout(grid)
        layout.addLayout(row(self.as_is,self.more_lang,None,btn("Wznów korektę…",self.reopen)))
        layout.addWidget(label("Tłumaczenie z PL, EN, ES i DE. Dla innych nagrań wybierz tylko oryginał. Głosy naturalne pobierasz przy pierwszym użyciu.", "mini", True))
        self.auto=btn("Wygeneruj napisy",lambda:self.begin(False),"Mic","go")
        self.narrate=btn("Dodaj lektora",lambda:self.begin(True))
        layout.addLayout(row((self.auto,1),(self.narrate,1),btn("Wpisz ręcznie",self.manual)))
        layout=self.review_layout=pane(self.tabs,"2   Edytuj film")
        layout.setSpacing(7)
        self.side=QWidget()
        self.side.setObjectName("projectForm")
        box=QVBoxLayout(self.side)
        box.setContentsMargins(4,0,0,0)
        box.setSpacing(6)
        self.preview=combo([])
        self.preview.currentIndexChanged.connect(self.language_changed)
        box.addLayout(row("Język",(self.preview,1)))
        self.show_subs=QCheckBox("Napisy na filmie")
        self.show_subs.setChecked(True)
        self.dubbing=QCheckBox("Lektor")
        box.addLayout(row(self.show_subs,None,self.dubbing))
        self.line=edit("Tekst wybranej wypowiedzi")
        self.line.setAccessibleName("Edytuj tekst napisu i lektora")
        self.line.setMaxLength(350)
        self.line.textEdited.connect(self.write_caption)
        self.line.returnPressed.connect(self.focus_caption)
        box.addWidget(self.line)
        box.addLayout(row(btn("+ Napis",self.add_caption),btn("Usuń",self.remove_caption),None))
        self.size=num(60,150,100," %")
        self.size.setSingleStep(5)
        self.size.setAccessibleName("Rozmiar napisów")
        self.box=QCheckBox("Tło")
        self.top=combo(["Dół","Góra"])
        self.top.setAccessibleName("Domyślne położenie")
        self.top.activated.connect(self.reset_positions)
        box.addLayout(row(self.size,self.box,(self.top,1)))
        self.engine=combo([])
        self.engine.setAccessibleName("Głos lektora")
        self.engine.setToolTip("Głosy naturalne działają na komputerze. Klasyczny korzysta z pakietu mowy eSpeak NG.")
        box.addLayout(row("Głos",(self.engine,1)))
        self.mode="natural"
        self.preset=combo(["Standardowy","Spokojny","Reportaż","Dynamiczny"])
        self.preset.activated.connect(self.set_preset)
        self.preset.setAccessibleName("Styl lektora")
        self.listen=btn("Odsłuchaj",self.audition)
        box.addLayout(row((self.preset,1),self.listen))
        self.background=num(0,100,18," %")
        box.addLayout(row("Dźwięk filmu",None,self.background))
        self.background.setAccessibleName("Głośność filmu pod lektorem")
        box.addWidget(label("Przeciągnij napis na obrazie lub jego pasek na osi czasu.","mini",True))
        box.addLayout(row(btn('Tekst lektora',lambda:self.tools.speak()),btn('Zgraj z napisami',lambda:self.tools.sync())))
        box.addStretch()
        self.inspector=QTabWidget()
        self.inspector.setMinimumSize(360,248)
        self.inspector.setMaximumWidth(425)
        page(self.inspector,'Treść',self.side)
        self.stage=row(self.inspector)
        layout.addLayout(self.stage,3)
        self.strip=CueStrip(self)
        layout.addLayout(row(self.strip.legend,(self.strip,1)))
        self.cut=btn("Montaż klipów",self.composite_movie,"Scissors")
        self.cut.setToolTip("Połącz gotowy obraz i głos z innymi filmami.")
        self.extras=QCheckBox("Lista napisów")
        z=self.strip
        layout.addLayout(row(btn("−",lambda:z.change_zoom(.5)),z.counter,btn("+",lambda:z.change_zoom(2)),
            z.snap,None,btn("Tłumacz napisy",lambda:self.tools.translate()),self.extras))
        layout.addLayout(row(btn("Początek tutaj",lambda:self.mark("a")),
            btn("Koniec tutaj",lambda:self.mark("b")),btn("Podziel", self.split),
            btn("Połącz", self.join),None))
        self.table = QTableWidget()
        self.table.setMinimumSize(390,105)
        self.table.setAccessibleName("Czasy i tekst wypowiedzi")
        self.table.setAlternatingRowColors(True)
        self.table.setWordWrap(True)
        self.table.verticalHeader().setDefaultSectionSize(56)
        self.table.currentCellChanged.connect(self.seek_row)
        self.table.itemChanged.connect(self.updated)
        layout.addWidget(self.table,1)
        advanced=QWidget()
        advanced.setObjectName("projectForm")
        more=QVBoxLayout(advanced)
        more.setContentsMargins(0,0,0,0)
        self.offset=num(-600000,600000,0," ms")
        self.offset.setSingleStep(100)
        self.srt_to_cut=btn("Do montażu z edytowalnym SRT",self.open_movie)
        self.srt_to_cut.setToolTip("Przenieś do montażu tylko tekst i czas. Pełny efekt przekaż przez Film → Montaż klipów.")
        more.addLayout(row(self.srt_to_cut,None,self.offset,btn("Przesuń wszystkie",self.shift)))
        self.find,self.replace=edit("Znajdź w wybranym języku"),edit("Zamień na")
        more.addLayout(row((self.find,1),(self.replace,1),btn("Znajdź",self.search),btn("Zamień w tekście",self.replace_in)))
        layout.addWidget(advanced)
        advanced.hide()
        self.table.hide()
        self.extras.toggled.connect(self.table.setVisible)
        self.extras.toggled.connect(advanced.setVisible)
        layout = pane(self.tabs,"3   Opcje eksportu")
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
        layout.addLayout(row((self.font,1),(self.color,1)))
        layout.addWidget(label("Rozmiar, położenie napisów, styl lektora i głośność filmu zmienisz w edytorze.","mini",True))
        layout.addWidget(label("Głos lektora","big"))
        self.export_engine=combo([])
        self.export_engine.setAccessibleName("Głos do eksportu")
        layout.addLayout(row((self.export_engine,1),btn("Sprawdź pakiet głosu",self.check_pack)))
        self.voice = combo(["Bez lektora"])
        self.variant = combo(["Domyślny","Wyższy","Niższy"])
        self.movie = QCheckBox("Dodaj film MP4 z głosem")
        layout.addLayout(row((self.voice,1),(self.variant,1),self.movie))
        self.speed, self.pitch = num(85,300,160),num(0,99,48)
        self.volume = num(5,150,90," %")
        layout.addLayout(row("Tempo",self.speed,"Ton",self.pitch,"Głos",self.volume))
        self.batch=QCheckBox("Głos dla każdego wybranego języka")
        self.duck=QCheckBox("Przyciszaj tło tylko podczas wypowiedzi")
        self.duck.setChecked(True)
        self.with_text=QCheckBox("Dodaj napisy do filmu z lektorem")
        self.samples=QTemporaryDir()
        layout.addLayout(row(btn("Odsłuchaj wiersz",self.audition),None,self.batch))
        layout.addLayout(row(self.duck,self.with_text,None))
        self.movie.toggled.connect(self.voice_controls)
        self.batch.toggled.connect(self.voice_controls)
        self.voice.currentIndexChanged.connect(self.voice_controls)
        for ctrl in (self.engine,self.export_engine):
            ctrl.currentIndexChanged.connect(lambda _, box=ctrl:self.set_engine(box))
        self.update_engines()
        layout.addWidget(label("Odsłuch używa wiersza wybranego w korekcie. W trybie wielu głosów usłyszysz język podglądu. Lektor zapisuje się także jako WAV. Ustaw 0% oryginału, by całkowicie wyciszyć tło.", "mini", True))
        layout.addStretch()
        self.status = label("Pracujesz lokalnie. Oryginał pozostanie bez zmian.", "mini", True)
        self.next = btn("Dalej", self.proceed, role="go")
        self.open_final = btn("Otwórz folder",self.show_folder)
        self.open_final.hide()
        setup_project(self)
        self.recording_hash=None
        self.history=Timeline(budget=24_000_000)
        self.history_timer=QTimer(self)
        self.history_timer.setSingleShot(True)
        self.history_timer.timeout.connect(self.remember_cues)
        self.project_buttons=project_buttons(self,self.save_cues,lambda:self.save_cues(True),
            lambda:self.restore_cues(False),lambda:self.restore_cues(True),[self.line])
        self.project_buttons[0].setText("Zapisz projekt")
        self.project_buttons[0].setAccessibleName("Zapisz projekt filmu w pliku JSON")
        self.project_buttons[0].setToolTip("Zapisz projekt do nagrania (JSON)    ·    Ctrl+S")
        root.addLayout(row((self.status,1),*self.project_buttons,self.open_final,btn("Zamknij",self.reject),self.next))
        self.tabs.currentChanged.connect(self.update_buttons)
        self.dub = any(w in prompt for w in ("lektor","dubbing")) and not re.search(r"bez (?:lektor|dubbing)",prompt)
        self.summary=label("", "mini", True)
        if self.project_store and guard.offline and natural.missing(['gosia']):
            self.mode="classic"
            self.update_engines()
        self.tools=Tools(self)
        self.engine.currentIndexChanged.connect(self.tools.changed)
        self.start_layout.addLayout(row(btn('Wczytaj SRT',self.tools.srt),btn('Grafika i kadr',self.tools.visual),self.tools.resume_btn,None))
        self.start_layout.addWidget(self.summary)
        for choice in [*self.choices.values(),self.as_is,*self.formats.values(),self.docs,self.soft,self.burn,self.learn]:
            choice.toggled.connect(self.output_plan)
        self.show_subs.toggled.connect(self.refresh)
        self.dubbing.toggled.connect(self.dub_changed)
        self.box.toggled.connect(self.refresh)
        for item in (self.size,self.background,self.pitch,self.speed,self.volume):
            item.valueChanged.connect(self.refresh)
        for item in (self.color,self.font,self.variant):
            item.currentIndexChanged.connect(self.refresh)
        for b in self.findChildren(QPushButton):b.setAutoDefault(False)
        self.play.setEnabled(False)
        self.output_plan()
        self.update_buttons()
        if path:
            self.load(path)
            if self.video and re.search(r'logo|grafik|zdjec|nakladk|kadr|proporcj|przezroczyst|(?:dodaj|wstaw|podloz).*?(?:audio|nagranie|dzwiek|muzyk)',prompt):
                self.tools.visual()
                if re.search('kadr|proporcj|audio|nagranie|dzwiek|muzyk',prompt):self.inspector.setCurrentIndex(3)
            elif 'srt' in prompt and 'import' in prompt:QTimer.singleShot(60,guarded(self,self.tools.srt))

    def four_languages(self):
        self.as_is.setChecked(False)
        for k,box in self.choices.items():box.setChecked(k in ("pl","en","es","de"))

    def set_preset(self,index):
        pace,pitch,variant=[(160,48,0),(134,43,0),(166,45,2),(188,56,1)][index]
        self.speed.setValue(pace)
        self.pitch.setValue(pitch)
        self.variant.setCurrentIndex(variant)

    def set_engine(self,ctrl):
        self.mode=ctrl.currentData()
        self.update_engines()
        self.refresh()

    def update_engines(self):
        main=self.preview.currentData() or "pl"
        export=(self.voice.currentData() or main) if not self.batch.isChecked() else None
        for ctrl,key in ((self.engine,main),(self.export_engine,export)):
            ctrl.blockSignals(True)
            ctrl.clear()
            if key is None:
                ctrl.addItem("Naturalne PL, EN, ES, DE · pozostałe klasyczne","natural")
                if "pl" in getattr(self,"selected",[]):
                    ctrl.addItem("Naturalne z Darkman PL · pozostałe klasyczne","darkman")
            elif key in natural.DEFAULTS:
                name=natural.NAMES[natural.DEFAULTS[key]]
                ctrl.addItem("Gosia · kobiecy, offline" if key=="pl" and natural.polish_default() else name+" · naturalny","natural")
                if key=="pl":ctrl.addItem("Darkman · naturalny","darkman")
            ctrl.addItem("Klasyczny · eSpeak NG","classic")
            ctrl.setCurrentIndex(max(0,ctrl.findData(self.mode)))
            ctrl.blockSignals(False)
        classic=self.export_engine.currentData()=="classic"
        self.variant.setEnabled(classic)
        self.pitch.setEnabled(classic)
        self.speed.setRange(85 if classic else 120,300 if classic else 200)

    def voice_args(self,advanced=False):
        mode=(self.export_engine if advanced else self.engine).currentData()
        variant=["","+f3","+m3"][self.variant.currentIndex()] if mode=="classic" else mode
        return self.speed.value(),self.pitch.value(),self.volume.value(),variant

    def check_pack(self):
        keys=self.selected if self.batch.isChecked() else [self.voice.currentData() or self.preview.currentData()]
        if self.export_engine.currentData()=="classic":
            return notice(self,"Głos klasyczny korzysta z zestawu mowy Wallfice. Wybierz głos naturalny, aby sprawdzić jego pakiet.")
        if self.ensure_voices(keys,self.export_engine.currentData(),True):
            self.status.setText("Pakiet głosu jest gotowy.")

    def ensure_voices(self,keys,mode,repair=False):
        if not keys or mode not in ("natural","darkman"):return True
        names=list(dict.fromkeys(n for key in keys if (n:=natural.profile(key,mode))))
        if not names:return True
        if repair:
            checked=work(self,"Sprawdzam głos",lambda c,p:natural.verified(names,c.is_set,p))
            if checked is None:return False
            if checked:return True
        items=natural.missing(names) or (natural.files(names) if repair else ())
        if not items:return True
        size=sum(item[1] for item in items)
        action="Sprawdzić pakiet i pobrać brakujące lub uszkodzone pliki" if repair else "Pobrać pakiet głosu"
        question=(action+" · "+", ".join(natural.NAMES[n] for n in names)+
                  f" (do {(size+999999)//1000000} MB)?\n\n"+
                  ("Zezwalasz na jednorazowe połączenie w trybie offline. " if guard.offline else "")+
                  "Pliki Piper i ONNX Runtime pochodzą z PyPI, a głosy z Hugging Face. "+
                  "Film i tekst zostają na komputerze. Po pobraniu możesz pracować bez internetu. "+
                  "Możesz też wybrać głos klasyczny z zestawu mowy.")
        if not confirm(self,question):return False
        return bool(work(self,"Pakiet lektora",lambda c,p:natural.install(names,c.is_set,p,consent=True)))

    def voice_controls(self,*_):
        self.update_engines()
        many=self.batch.isChecked()
        self.voice.setDisabled(many)
        enabled=bool(getattr(self,"video",False) and (many or self.voice.currentData()))
        if not enabled:self.movie.setChecked(False)
        self.movie.setEnabled(enabled)
        for ctrl in (self.duck,self.with_text):
            ctrl.setEnabled(self.movie.isChecked())

    def audition(self):
        self.pause()
        from ...office import voice
        rows,_=self.checked()
        key=self.voice.currentData() if not self.batch.isChecked() else None
        key=key or self.preview.currentData()
        r=film.voice_rows(rows,key,self.slider.maximum())[max(0,self.table.currentRow())]
        duration=r["b"]-r["a"]
        if not self.samples.isValid():raise ValueError("Brak folderu tymczasowego do odsłuchu.")
        file=Path(self.samples.path())/"glos.wav"
        args=self.voice_args(self.tabs.currentIndex()==2)
        if not self.ensure_voices([key],args[-1]):return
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
        self.pause()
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

    def composite_movie(self):
        self.pause()
        from ..timeline import Movie
        from .film_controls import working_folder
        folder=working_folder(self,self.samples)
        path=self.proceed(folder)
        if path:
            editor=Movie(self,[path])
            try:editor.exec()
            finally:editor.deleteLater()

    def update_buttons(self,*_):
        self.pause()
        for index in (1,2):
            self.tabs.setTabEnabled(index,bool(self.keys) and (index!=2 or bool(self.table.rowCount())))
        tab=self.tabs.currentIndex()
        if tab==1:
            self.stage.insertWidget(0,self.vbox,3)
            self.stage.setStretch(1,2)
            self.vbox.show()
        elif tab==0:
            self.start_layout.insertWidget(0,self.vbox,1)
            self.vbox.show()
        for button in self.project_buttons:
            button.setVisible(tab!=0)
            button.setEnabled(tab!=0 and bool(self.keys))
        self.next.setVisible(tab!=0)
        self.next.setText(("Zapisz film MP4" if self.video else "Zapisz nagranie") if tab==1 else "Zapisz w folderze…")
        if self.path:self.tick.start(20)

    def dragEnterEvent(self, e):
        if len(e.mimeData().urls())==1 and e.mimeData().urls()[0].isLocalFile():
            e.acceptProposedAction()

    def dropEvent(self, e):
        guarded(self,lambda:self.load(e.mimeData().urls()[0].toLocalFile()))()
        e.acceptProposedAction()

    def pick(self):
        self.pause()
        path = QFileDialog.getOpenFileName(self,"Film lub dźwięk","","Nagrania ("+" ".join("*"+s for s in sorted(lingua.MEDIA))+")")[0]
        if path:
            self.load(path)

    def load(self, path):
        if self.modified and not self.remember_cues() and not confirm(self,"Porzucić niezapisane zmiany napisów?"):
            return
        path = Path(path)
        if path.suffix.casefold() not in lingua.MEDIA or not path.is_file():
            raise ValueError("Wybierz jeden lokalny film lub plik dźwiękowy.")
        import av
        seconds,video=tracks.duration(path)
        with path.open("rb") as f,av.open(f,options={"protocol_whitelist":"none"}) as src:
            self.has_audio=bool(src.streams.audio)
        self.pause()
        self.decoder.close()
        self.voice_cache=None
        self.seconds,self.video=seconds,video
        self.path, self.modified = path, False
        self.stamp = self.identity()
        self.slider.setRange(0, round(self.seconds*1000))
        self.name.setText(self.name.fontMetrics().elidedText(path.name,Qt.ElideMiddle,256)+"   ·   "+subtitles.clock(self.slider.maximum())[:-4])
        self.name.setToolTip(str(path))
        for item in (self.burn,self.soft,self.movie):
            item.setEnabled(self.video)
            if not self.video:item.setChecked(False)
        self.cut.setEnabled(self.video)
        self.srt_to_cut.setEnabled(self.video)
        self.history_timer.stop()
        self.history.clear()
        self.recording_hash=None
        self.project_link=None
        self.keys.clear()
        self.tools.reset()
        self.strip.update()
        self.strip.rows=[]
        self.starts=[]
        self.active=-1
        self.play.setEnabled(True)
        self.auto.setEnabled(self.has_audio)
        self.narrate.setEnabled(self.has_audio)
        self.slider.setValue(0)
        self.tabs.setCurrentIndex(0)
        self.update_buttons()
        self.open_final.hide()
        self.status.setText("Wybierz język i dodaj napisy lub głos." if self.has_audio else "Film bez dźwięku. Wpisz tekst ręcznie, a w edytorze możesz dodać lektora.")
        self.seek(0)

    def identity(self):
        stat = self.path.stat()
        return (stat.st_size, stat.st_mtime_ns, stat.st_ino)

    def reopen(self):
        self.pause()
        if not self.path:
            self.pick()
            if not self.path:
                return
        if self.modified and not confirm(self,"Zastąpić bieżącą korektę zapisanym tekstem?"):
            return
        file=QFileDialog.getOpenFileName(self,"Otwórz korektę do wybranego nagrania",str(self.path.parent),"Transkrypcja (*.json)")[0]
        if file:
            from hashlib import sha256
            path=Path(file).absolute()
            if path.stat().st_size>67_108_864:raise ValueError("Plik korekty jest za duży.")
            digest=sha256(path.read_bytes()).digest()
            data=work(self,"Sprawdzam zgodność nagrania",lambda c,p:tracks.resume(file,self.path,self.seconds,c.is_set))
            if data:
                raw=path.read_bytes()
                if sha256(raw).digest()!=digest:raise ValueError("Projekt zmienił się podczas otwierania.")
                self.review(*data,project=json.loads(raw).get('film',{}))
                if path.suffix.lower()==".json":self.project_link=(path,digest)
                self.modified=False

    def output_plan(self,*_):
        languages=["oryginał"] if self.as_is.isChecked() else [k.upper() for k,v in self.choices.items() if v.isChecked()]
        self.summary.setText(("Wynik   "+", ".join(languages) if languages else "Wybierz język")+"    ·    W edytorze możesz połączyć napisy i głos.")

    def generate(self):
        if not self.path:
            self.pick()
            if not self.path:return
        self.pause()
        if not self.has_audio:raise ValueError("Ten film nie ma dźwięku. Wybierz „Wpisz ręcznie”.")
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

    def save_cues(self,choose=False):
        from ..edit_actions import project_file
        self.pause()
        rows,warnings=self.checked() if self.table.rowCount() else ([],[])
        if not rows and not self.video:raise ValueError("Dodaj napis.")
        if self.identity()!=self.stamp:
            raise ValueError("Nagranie się zmieniło. Wybierz je ponownie.")
        if not self.recording_hash:
            digest=work(self,"Sprawdzam nagranie",lambda c,p:tracks.fingerprint(self.path,c.is_set))
            if not digest:return
            if self.identity()!=self.stamp:
                raise ValueError("Nagranie się zmieniło. Wybierz je ponownie.")
            self.recording_hash=digest
        data=dict(source=self.path.name,language=self.source,duration=self.seconds,rows=rows,
                  tracks=self.selected,sha256=self.recording_hash,review=warnings,film=self.tools.snapshot())
        link=project_file(self,self.project_link,"Napisy",".json",json.dumps(data,ensure_ascii=False).encode(),
                          choose,limit=67_108_864)
        if link:
            self.project_link=link
            self.modified=False
            self.status.setText("Zapisano projekt filmu · "+link[0].name)
        else:self.status.setText("Anulowano zapis napisów.")

    def remember_cues(self):
        self.history_timer.stop()
        if not self.keys or (self.table.rowCount() and not self.strip.rows):return False
        state=dict(rows=self.strip.rows,source=self.source,tracks=self.selected,film=self.tools.snapshot(),stamp=self.stamp)
        raw=json.dumps(state,ensure_ascii=False).encode()
        self.history.record(raw,len(raw))
        if not self.strip.rows and not self.tools.layers and not self.tools.extra and self.history.index==0:
            return False
        return self.draft(raw)

    def draft(self,raw):
        if not self.project_store:return False
        try:
            from ...office import hub
            hub.put(self.project_store,self.project,self.tools.slot(),raw.decode())
            self.tools.resume_btn.show()
            return True
        except Exception:
            self.status.setText("Nie udało się zapisać szkicu. Użyj przycisku Zapisz projekt.")
            return False

    def restore_cues(self,redo):
        row=max(0,self.table.currentRow())
        def restore(raw):
            data=json.loads(raw)
            rows=data['rows']
            if data['tracks']!=self.selected:
                self.review(data['source'],rows,data['tracks'],data['film'],replay=True)
            else:
                self.tools.restore(data['film'])
                self.populate(rows,min(row,len(rows)-1),replay=True)
            self.draft(raw)
        if not self.strip.rows and self.table.rowCount() and not redo and self.history.index>=0:
            restore(self.history.entries[self.history.index][0])
            return
        self.remember_cues()
        if not self.history.move(redo,restore):
            self.status.setText("Brak zmian do ponowienia." if redo else "Brak zmian do cofnięcia.")

    def review(self, source, rows, selected, project=None, replay=False):
        self.history_timer.stop()
        if not replay:self.history.clear()
        self.project_link=None
        self.pause()
        self.active=-1
        self.voice_cache=None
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
        self.show_subs.setChecked(not self.dub or self.with_text.isChecked() or self.burn.isChecked())
        self.dubbing.setChecked(self.dub)
        self.dub_changed(self.dub)
        self.voice_controls()
        self.update_buttons()
        self.tabs.setCurrentIndex(1)
        if project is not None:self.tools.restore(project)
        self.history_timer.stop()
        self.populate(rows,replay=replay)

    def populate(self, rows, active=0, replay=False):
        if self.history_timer.isActive() and not replay:self.remember_cues()
        self.pause()
        self.table.blockSignals(True)
        self.table.clearContents()
        self.table.setColumnCount(len(self.keys)+2)
        self.table.setHorizontalHeaderLabels(["Od","Do"]+[lingua.LANGS[k]+("  ·  źródło" if k==self.source else "") for k in self.keys])
        self.table.setRowCount(len(rows))
        self.tabs.setTabEnabled(2,bool(rows))
        for i,r in enumerate(rows):
            for j,text in enumerate([subtitles.clock(r["a"]),subtitles.clock(r["b"]),*[r[k] for k in self.keys]]):
                item=QTableWidgetItem(text)
                if j==0 and "xy" in r:item.setData(Qt.UserRole,r["xy"])
                if j==0:item.setData(Qt.UserRole+1,{k:r[k] for k in ('style','dub_time','spoken') if k in r})
                self.table.setItem(i,j,item)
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
        self.table.setCurrentCell(active,2+self.preview.currentIndex())
        self.table.blockSignals(False)
        self.updated()
        self.history_timer.stop()
        if not replay:self.remember_cues()
        self.seek_row()

    def read(self):
        result = []
        for i in range(self.table.rowCount()):
            data = [self.table.item(i,j).text().strip() for j in range(self.table.columnCount())]
            result.append(dict(zip(["a","b", *self.keys],[subtitles.millis(data[0]), subtitles.millis(data[1]), *data[2:]])))
            pos=self.table.item(i,0).data(Qt.UserRole)
            if pos is not None:result[-1]["xy"]=pos
            result[-1].update(self.table.item(i,0).data(Qt.UserRole+1) or {})
        return result

    def checked(self):
        rows = self.read()
        return rows, tracks.validate(rows,self.keys,self.slider.maximum())

    def updated(self,*_):
        self.pause()
        self.modified = True
        self.voice_cache=None
        try:
            rows, warnings = self.checked() if self.table.rowCount() else ([],[])
            self.strip.rows=rows
            self.history_timer.start(350)
            self.starts=[r["a"] for r in rows]
            self.strip.update()
            self.status.setText(("Sprawdź tempo czytania w wierszach "+", ".join(warnings[:6])) if warnings else
                f"Źródło · {lingua.LANGS[self.source]}    /    {len(rows)} wypowiedzi. Sprawdź słowa i tłumaczenie.")
            self.sync_text()
            self.line.setEnabled(bool(rows))
            if not rows:
                self.line.clear()
                self.status.setText("Dodaj zdjęcie, tekst lub napis. Na osi przeciągnij krawędź, aby zmienić czas.")
            self.tick.start(35)
        except ValueError as exc:
            self.strip.rows=[]
            self.starts=[]
            self.strip.update()
            self.status.setText(str(exc))

    def expand_languages(self,*_):
        for box in list(self.choices.values())[4:]:
            box.setVisible(self.more_lang.isChecked() or box.isChecked())

    def begin(self,dub):
        self.dub=dub
        self.with_text.setChecked(dub and "napis" in self.request and "bez napis" not in self.request)
        self.generate()

    def manual(self):
        if not self.path:self.pick()
        if not self.path:return
        self.pause()
        if self.modified and not confirm(self,"Rozpocząć nowy tekst zamiast bieżącej korekty?"):return
        key=next((k for k,v in self.choices.items() if v.isChecked()),None) or "pl"
        if self.as_is.isChecked() and self.lang.currentIndex()>0:
            key=list(lingua.LANGS)[self.lang.currentIndex()-1]
        text,ok=QInputDialog.getText(self,"Wpisz pierwszy napis",lingua.LANGS[key]+" · tekst napisu lub lektora")
        if not ok or not text.strip():return
        t=self.slider.value()
        if t>=self.slider.maximum()-100:t=0
        rows=[dict(a=t,b=min(t+3000,self.slider.maximum()),**{key:text.strip()})]
        tracks.validate(rows,[key],self.slider.maximum())
        self.dub=False
        self.review(key,rows,[key])

    def dub_changed(self,enabled):
        self.pause()
        self.preset.setEnabled(enabled)
        self.engine.setEnabled(enabled)
        self.background.setEnabled(enabled and getattr(self,"has_audio",False))
        if self.keys:
            self.voice.setCurrentIndex(self.preview.currentIndex()+1 if enabled else 0)
            if not enabled:self.batch.setChecked(False)
            self.movie.setChecked(bool(enabled and self.video))
            self.with_text.setChecked(bool(enabled and self.show_subs.isChecked()))
            self.refresh()

    def language_changed(self,*_):
        if not self.keys:return
        self.pause()
        if self.dubbing.isChecked():self.voice.setCurrentIndex(self.preview.currentIndex()+1)
        self.update_engines()
        self.sync_text()
        self.tick.start(1)

    def sync_text(self):
        i=self.table.currentRow()
        item=self.table.item(i,2+self.preview.currentIndex()) if i>=0 else None
        if item and item.text()!=self.line.text():self.line.setText(item.text())

    def focus_caption(self):
        self.pause()
        if self.active>=0:self.select_row(self.active)
        self.line.setFocus()
        self.line.selectAll()

    def write_caption(self,text):
        self.pause()
        i=self.table.currentRow()
        if i>=0:
            item=self.table.item(i,2+self.preview.currentIndex())
            if not item:return
            # The editor changes only text. Previously checked neighbouring timestamps
            # cannot change here. Validate the whole table again on save/export.
            if i>=len(self.strip.rows):
                item.setText(text)
                return
            cue=dict(self.strip.rows[i])
            key=self.preview.currentData()
            cue[key]=text.strip()
            try:
                warnings=tracks.validate([cue],self.keys,self.slider.maximum())
            except ValueError:
                item.setText(text)
                return
            from PySide6.QtCore import QSignalBlocker
            with QSignalBlocker(self.table):item.setText(text)
            self.strip.rows[i]=cue
            self.modified=True
            self.voice_cache=None
            self.history_timer.start(350)
            self.status.setText(("Sprawdź tempo czytania · " if warnings else "Edycja napisu · ")+str(i+1))
            self.tick.start(35)

    def add_caption(self):
        self.pause()
        rows=self.read()
        at=self.slider.value()
        i=bisect_right([r["a"] for r in rows],at)
        if i:at=max(at,rows[i-1]["b"])
        end=min(at+3000,rows[i]["a"] if i<len(rows) else self.slider.maximum())
        if end-at<100:raise ValueError("Brakuje miejsca. Wybierz przerwę lub podziel bieżący napis.")
        new={"a":at,"b":end}
        for key in self.keys:
            text,ok=QInputDialog.getText(self,"Dodaj napis",lingua.LANGS[key]+" · tekst")
            if not ok:return
            new[key]=text.strip()
        rows.insert(i,new)
        tracks.validate(rows,self.keys,self.slider.maximum())
        self.populate(rows,i)

    def remove_caption(self):
        self.pause()
        rows=self.read()
        if len(rows)<2 and not self.video:raise ValueError("Zmień treść ostatniego napisu w polu tekstowym.")
        i=self.table.currentRow()
        if i>=0 and confirm(self,"Usunąć tę wypowiedź we wszystkich językach?"):
            rows.pop(i)
            if not rows:self.dubbing.setChecked(False)
            self.populate(rows,min(i,len(rows)-1))

    def reset_positions(self,*_):
        if not self.keys:return
        self.remember_cues()
        self.table.blockSignals(True)
        for i in range(self.table.rowCount()):
            self.table.item(i,0).setData(Qt.UserRole,None)
        self.table.blockSignals(False)
        self.updated()

    def move_caption(self,x,y):
        if not 0<=self.active<len(self.strip.rows):return
        self.pause()
        pos=[round(x,5),round(y,5)]
        if not self.strip.rows[self.active].get("xy"):self.remember_cues()
        self.strip.rows[self.active]["xy"]=pos
        self.history_timer.start(350)
        self.table.blockSignals(True)
        self.table.item(self.active,0).setData(Qt.UserRole,pos)
        self.table.blockSignals(False)
        self.modified=True
        self.redraw()

    def refresh(self,*_):
        self.pause()
        if self.keys and self.tabs.currentIndex()==1:
            self.modified=True
            self.with_text.setChecked(self.show_subs.isChecked() and self.dubbing.isChecked())
            self.tick.start(15)

    def jump(self,delta):
        self.pause()
        self.seek(self.slider.value()+delta)

    def scrub(self,*_):
        self.pause()
        self.tick.start(35)

    def pause(self):
        self.preview_end=None
        self.player.stop()
        self.tick.stop()
        self.sound.halt()
        self.play.setText("Odtwórz")

    def voice_preview(self,clip=None):
        from ...office import voice
        rows,_=self.checked()
        key=self.preview.currentData()
        rows=film.voice_rows(rows,key,self.slider.maximum())
        args=self.voice_args()
        origin=0
        length=self.seconds
        if clip:
            origin,end=clip
            rows=voice.sample_rows(rows,origin,end)
            length=(end-origin)/1000
            if not rows:raise ValueError("W tych 10 sekundach nie ma wypowiedzi. Wybierz wiersz z tekstem.")
        cache=(key,args,clip)
        if self.voice_cache!=cache:
            if not self.ensure_voices([key],args[-1]):return None
            if not self.samples.isValid():raise ValueError("Brak folderu do odsłuchu.")
            path=Path(self.samples.path())/("voice-"+os.urandom(6).hex()+".wav")
            def create(cancel,progress):
                voice.narrate(rows,key,path,length,cancel.is_set,progress,*args)
                return True
            ready=False
            try:
                ready=work(self,"Przygotowuję głos do podglądu",create)
                if not ready:return None
            finally:
                if not ready:path.unlink(missing_ok=True)
            self.narration=path
            self.voice_cache=cache
            for old in path.parent.glob("voice-*.wav"):
                if old!=path:
                    try:old.unlink()
                    except OSError:pass
        cues=[(round(r["a"]*voice.RATE/1000),round(r["b"]*voice.RATE/1000)) for r in rows] if self.duck.isChecked() else []
        return preview_sound(self.path,self.has_audio,self.narration,self.background.value(),cues,origin/1000,self.tools.gain.value())

    def toggle(self,limit=0):
        if self.player.isActive() and not limit:return self.pause()
        if not self.path:return self.pick()
        if self.identity()!=self.stamp:raise ValueError("Nagranie się zmieniło. Wybierz je ponownie.")
        self.pause()
        preview=None
        self.at=self.slider.value()
        if self.at>=self.slider.maximum()-30:self.at=0
        end=min(self.slider.maximum(),self.at+1000*limit) if limit else None
        if self.tabs.currentIndex()==1 and self.dubbing.isChecked():
            preview=self.voice_preview((self.at,end)) if limit else self.voice_preview()
            if preview is None:return
        if self.tabs.currentIndex()==1 and (self.tools.extra or self.tools.gain.value()!=100):
            preview=film.audition(self.path,self.has_audio,self.tools.sound(),self.tools.gain.value(),preview,self.seconds)
        self.preview_end=end
        self.seek(self.at)
        if self.has_audio or preview:
            self.sound.start(self.path,self.at/1000,1,(0,0,0),movie=True,preview=preview)
        self.clock.restart()
        self.player.start(33)
        self.play.setText("Pauza")

    def advance(self):
        ms=self.at+self.clock.elapsed()
        stop=self.preview_end or self.slider.maximum()
        if ms>=stop:ms=stop;self.pause()
        self.seek(ms)
        while not self.sound.done.empty():
            token,error=self.sound.done.get()
            if token==self.sound.token and error:
                self.status.setText("Brak dźwięku podglądu · "+error)

    def select_row(self,i):
        if self.table.currentRow()!=i:
            self.table.blockSignals(True)
            self.table.setCurrentCell(i,2+self.preview.currentIndex())
            self.table.blockSignals(False)
            self.sync_text()
            self.strip.update()

    def seek_row(self,*_):
        i=self.table.currentRow()
        if i>=0 and self.keys:
            self.pause()
            self.sync_text()
            try:
                self.slider.setValue(subtitles.millis(self.table.item(i,0).text()))
                self.tick.start(15)
            except ValueError:pass

    def seek(self,ms):
        if not self.path:return
        ms=max(0,min(self.slider.maximum(),ms))
        self.slider.setValue(ms)
        self.current.setText(fala.times(ms/1000)+f".{ms//100%10} / "+fala.times(self.seconds))
        i=bisect_right(self.starts,ms)-1 if self.tabs.currentIndex()==1 else -1
        self.active=i if i>=0 and ms<self.strip.rows[i]["b"] else -1
        if self.active>=0:self.select_row(self.active)
        try:
            self.original=self.decoder.read(self.path,ms, max(360,min(720,self.frame.height()*2)) if self.player.isActive() else 720) if self.video else None
            self.redraw()
        except Exception as exc:
            self.frame.display(None,message="Podgląd niedostępny · "+str(exc))

    def redraw(self):
        cue=self.strip.rows[self.active] if 0<=self.active<len(self.strip.rows) else {}
        key=self.preview.currentData()
        text=cue.get(key,"") if self.show_subs.isChecked() else ""
        if self.original is None:
            self.frame.display(None,message=text or "Nagranie dźwiękowe")
        elif key in ("zh","ja","ko","ar") and text:
            self.frame.display(self.original)
            self.status.setText("W tym języku wybierz MKV lub oddzielny plik napisów.")
        else:
            image=self.original
            if self.tabs.currentIndex()==1:
                opts=self.tools.options()
                image=film.compose(film.viewport(image,opts['aspect'],opts['crop']),opts['layers'],self.slider.value())
            self.frame.display(image,text,dict(self.style_options(),**film.style(cue.get('style',{}))),cue.get("xy"))

    def split(self):
        rows,_ = self.checked()
        i = self.table.currentRow()
        r = rows[i]
        mid=self.slider.value()
        if not r["a"]+120<=mid<=r["b"]-120:mid=(r["a"]+r["b"])//2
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
        if "dub_time" in r:
            x,y=r["dub_time"]
            if y-x<20:raise ValueError("Wydłuż fragment lektora.")
            a["dub_time"]=[x,(x+y)//2];b["dub_time"]=[(x+y)//2,y]
        if r.get("spoken"):
            a["spoken"]={};b["spoken"]={}
            for key,t in r["spoken"].items():
                parts=t.split()
                if len(parts)<2:raise ValueError("Najpierw podziel tekst lektora na co najmniej dwa słowa.")
                a["spoken"][key]=" ".join(parts[:len(parts)//2])
                b["spoken"][key]=" ".join(parts[len(parts)//2:])
        rows[i:i+1] = [a,b]
        self.populate(rows,i)

    def join(self):
        rows = self.read()
        i = self.table.currentRow()
        if i+1>=len(rows) or i<0:
            raise ValueError("Wybierz wcześniejszy wiersz.")
        a,b = rows[i:i+2]
        if "dub_time" in a or "dub_time" in b:
            a["dub_time"]=[a.get("dub_time",[a["a"]])[0],b.get("dub_time",[0,b["b"]])[1]]
        if a.get('spoken') or b.get('spoken'):
            a['spoken']={k:a.get('spoken',{}).get(k,a[k])+' '+b.get('spoken',{}).get(k,b[k]) for k in self.keys}
        a["b"] = b["b"]
        for k in self.keys:
            a[k] += " "+b[k]
        rows.pop(i+1)
        tracks.validate(rows,self.keys,self.slider.maximum())
        self.populate(rows,i)

    def shift(self):
        rows = self.read()
        for r in rows:
            r["a"] += self.offset.value()
            r["b"] += self.offset.value()
            if "dub_time" in r:r["dub_time"]=[v+self.offset.value() for v in r["dub_time"]]
        film.voice_rows(rows,self.preview.currentData(),self.slider.maximum())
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

    def proceed(self,internal=None):
        rows,warnings = self.checked() if self.table.rowCount() else ([],[])
        if not rows and not self.video:raise ValueError("Dodaj tekst.")
        self.pause()
        quick=self.tabs.currentIndex()==1
        if self.identity()!=self.stamp:
            raise ValueError("Nagranie się zmieniło. Wybierz je ponownie.")
        if warnings and not confirm(self,"Niektóre napisy są długie lub zbyt szybkie. Zapisać mimo to?"):
            return
        opts = dict(formats=[k for k,v in self.formats.items() if v.isChecked()],
            docs=self.docs.isChecked(),learn=self.learn.isChecked(),soft=self.soft.isChecked(),burn=self.burn.isChecked(),
            voice=self.voice.currentData() or "", movie=self.movie.isChecked(),
            speed=self.speed.value(),pitch=self.pitch.value(),volume=self.volume.value(),
            background=self.background.value(),variant=self.voice_args(not quick)[-1],
            style=dict(self.style_options(),**self.tools.options()),project=self.tools.snapshot(),all_voices=self.batch.isChecked(),duck=self.duck.isChecked(),
            voice_captions=self.movie.isChecked() and self.with_text.isChecked())
        selected=self.selected
        if quick:
            key=self.preview.currentData()
            use_voice=self.dubbing.isChecked()
            show=self.show_subs.isChecked()
            if use_voice and not rows:raise ValueError("Dodaj tekst dla lektora.")
            if not show and not use_voice:opts["style"]["hide_text"]=True
            selected=list(dict.fromkeys([key,*self.selected]))
            opts.update(formats=["srt"],docs=False,learn=False,soft=False,burn=False,
                        voice=key if use_voice else "",movie=bool(use_voice and self.video),
                        all_voices=False,voice_captions=bool(use_voice and self.video and show),
                        quick_video=key if self.video and not use_voice else "")
        keys=selected if opts["all_voices"] else ([opts["voice"]] if opts["voice"] else [])
        if self.voice_cache and self.voice_cache[2] is None and self.voice_cache[0] in keys and self.voice_cache[1]==self.voice_args(not quick):
            opts["preview_audio"]=(self.voice_cache[0],self.narration)
            keys=[key for key in keys if key!=self.voice_cache[0]]
        if not self.ensure_voices(keys,opts["variant"]):return
        folder = internal or QFileDialog.getExistingDirectory(self,"Gdzie zapisać osobny folder wyników?",str(self.path.parent))
        if folder:
            result = work(self,"Zapis i kontrola plików",lambda c,p:tracks.export(
                self.path,folder,rows,self.source,selected,self.seconds,c.is_set,p,**opts))
            if result:
                self.remember_cues()
                if internal:return next(result.glob("*.mp4"),None)
                self.result = result
                self.modified = False
                output=next(result.glob("*.mp4"),None)
                self.status.setText("Zapisano "+(output.name if output else "wyniki")+" w folderze „"+result.name+"”.")
                self.open_final.show()
                from ...office.project_links import export_files
                from ..saved_notice import show
                files=export_files(result)
                if files:show(self,output or files[0],paths=([output]+[x for x in files if x!=output] if output else files))

    def show_folder(self):
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.result)))

    def hideEvent(self,event):
        self.pause()
        self.decoder.close()
        super().hideEvent(event)

    def reject(self):
        self.pause()
        if not self.modified or self.remember_cues() or confirm(self,"Zamknąć bez zapisywania ostatnich zmian?"):
            if os.name=="nt" and (Path(self.samples.path())/"glos.wav").exists():
                import winsound
                winsound.PlaySound(None,0)
            super().reject()
