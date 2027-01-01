from pathlib import Path
from copy import deepcopy
from .design.theme import bind as bind_theme, fit
from PySide6.QtWidgets import (QWidget,QScrollArea,QListWidget,QFileDialog,QLabel,QHBoxLayout,QVBoxLayout,
    QProgressBar,QSlider,QComboBox,QSpinBox,QFormLayout,QFrame,QProgressDialog,QApplication,QPushButton,QMessageBox)
from PySide6.QtCore import Qt,QTimer,QPoint,Signal
from PySide6.QtGui import QPainter,QColor,QPen,QPixmap,QShortcut,QKeySequence
from .dom_widgets import row,label,btn,edit,combo,num,guarded,notice,confirm,save,card,STYLE,pixmap
from .rescue import Task
from wallfice.office import quick,retouch as rt,photo_plan
from wallfice.office.rescue import fingerprint

class Surface(QLabel):
    def __init__(self,parent):
        super().__init__();self.owner=parent;self.pts=[];self.corners=[]
        self.setCursor(Qt.CrossCursor);self.setAccessibleName('Zdjęcie do kadrowania i korekty maski')
    def coords(self,e):
        return [min(1,max(0,a/max(1,n-1))) for a,n in zip((e.position().x(),e.position().y()),(self.width(),self.height()))]
    def mousePressEvent(self,e):
        if not self.owner.path or self.owner.pair.isChecked():return
        self.pts=[self.coords(e)]
        self.update()
    def mouseMoveEvent(self,e):
        if self.pts:
            self.pts.append(self.coords(e));self.update()
    def paintEvent(self,e):
        super().paintEvent(e)
        if not self.pts and not self.corners:return
        painter=QPainter(self)
        def move(pair):return QPoint(*rt.point(pair,self.width(),self.height()))
        painter.setPen(QPen(QColor('#00a998'),3))
        pts=list(map(move,self.pts));mode=self.owner.tool.currentIndex()
        if pts and mode==0:painter.drawRect(pts[0].x(),pts[0].y(),pts[-1].x()-pts[0].x(),pts[-1].y()-pts[0].y())
        elif pts and mode in (1,2,3,6):
            painter.setPen(QPen(QColor(231,97,54,170) if mode==1 else QColor(10,159,131,160),max(1,int(self.owner.sizepx.value()/100*min(self.width(),self.height()))),Qt.SolidLine,Qt.RoundCap,Qt.RoundJoin))
            painter.drawPolyline(pts)
        for i,p in enumerate(self.corners):
            painter.setBrush(QColor('#ffffff'));painter.drawEllipse(move(p),7,7)
            if i:painter.drawLine(move(self.corners[i-1]),move(p))
        painter.end()
    def mouseReleaseEvent(self,e):
        if not self.pts:return
        pts=self.pts+[self.coords(e)];self.pts=[];w=self.owner;k=w.tool.currentIndex()
        if k==0:op=('crop',[pts[0],pts[-1]])
        elif k in (1,2,3):op=('stroke',[['','remove','keep','soft'][k],w.sizepx.value()/100,pts])
        elif k==6:op=('mend',[w.sizepx.value()/100,pts])
        elif k==4:op=('cut',['color',w.tolerance.value(),pts[-1]])
        else:
            self.corners.append(pts[-1]);self.update()
            if len(self.corners)<4:return
            op=('scan',self.corners);self.corners=[]
        guarded(self,lambda:w.apply(op))()
        self.update()

class Retouch(QWidget):
    exported=Signal(int)
    def __init__(self,parent,task='',command=''):
        self.task=task
        self.send_to_cv=photo_plan.to_cv(command)
        self.initial,self.format_hint=photo_plan.plan(task,command) if task else ([], 'PNG')
        self.ready_paths=set()
        self.preview_cache={}
        super().__init__(parent,Qt.Window);self.setObjectName('dom');self.setWindowTitle('Wallfice   /   Zdjęcia')
        fit(self,1170,790);bind_theme(self,STYLE);self.setAcceptDrops(True)
        self.states={};self.path=None;self.job=None;self.redo=[];self.display=None
        body=QVBoxLayout(self);body.setContentsMargins(10,9,10,9)
        name=photo_plan.LABELS.get(task,'Zdjęcia')
        self.setWindowTitle('Wallfice   /   '+name)
        from .edit_actions import project_buttons,setup_project
        setup_project(self)
        self.redo_by_path={}
        self.links={}
        self.saved_ops={}
        buttons=project_buttons(self,self.store,lambda:self.store(True),self.undo,self.again)
        from .easy_start import BarTitle
        self.primary=btn('Zapisz kopię',self.export,'Image','go')
        self.primary.setEnabled(False)
        self.load_project=btn('Wczytaj projekt',self.load)
        self.load_project.setVisible(not task)
        body.addLayout(row((BarTitle(name),1),btn('Dodaj…',self.choose,'FolderOpen'),
                           *(buttons[2:] if task else (*buttons,self.load_project)),self.primary))
        main=QHBoxLayout();body.addLayout(main,1)
        self.files=QListWidget();self.files.setMinimumWidth(84);self.files.setMaximumWidth(151);self.files.setAccessibleName('Zdjęcia i stan eksportu');main.addWidget(self.files)
        self.files.hide()
        self.files.currentRowChanged.connect(lambda i:guarded(self,lambda:self.select(i))())
        stage=QVBoxLayout();main.addLayout(stage,1)
        self.screen=Surface(self);self.area=QScrollArea();self.area.setWidget(self.screen);self.area.setAlignment(Qt.AlignCenter)
        self.area.setStyleSheet('QScrollArea{background:#dce4e9;border:1px solid #d2dbe3;border-radius:12px}')
        self.screen.setText('Przeciągnij zdjęcie tutaj\nlub kliknij „Dodaj…”')
        self.screen.setAlignment(Qt.AlignCenter)
        self.screen.setMinimumSize(205,96)
        self.zoom=combo(['Dopasuj','50%','100%','150%','200%','300%'])
        self.background=combo(['Siatka','Biel','Czerń','Jasny błękit'])
        self.compare=btn('Oryginał',lambda:None);self.compare.setCheckable(True)
        self.compare.toggled.connect(self.draw)
        self.compare.setToolTip('Pokaż oryginał. Kliknij ponownie, żeby wrócić do edycji.')
        self.pair=btn('Przed i po',lambda:None)
        self.pair.setCheckable(True)
        self.pair.setToolTip('Porównaj zdjęcie przed zmianami i po nich.')
        self.pair.toggled.connect(self.comparison)
        self.compare.toggled.connect(lambda on:self.pair.setChecked(False) if on else None)
        self.zoom.currentIndexChanged.connect(self.draw);self.background.currentIndexChanged.connect(self.draw)
        stage.addLayout(row(self.zoom,self.background,None,self.compare));stage.addWidget(self.area,1)
        self.help=label('Dodaj zdjęcia lub przeciągnij je tutaj. Każdy plik ma własną historię zmian.','mini',True);stage.addLayout(row((self.help,1),self.pair))
        opt=QScrollArea();opt.setWidgetResizable(True);opt.setFrameShape(QFrame.NoFrame);opt.setMinimumWidth(225);opt.setMaximumWidth(273);main.addWidget(opt)
        panel,v=card(margin=12);opt.setWidget(panel)
        self.tools_panel=opt
        if task:opt.hide()
        self.summary=label('Wybierz zdjęcie','title',True)
        v.addWidget(self.summary)
        self.summary.setVisible(bool(task))
        self.simple_cut=btn('Usuń tło',lambda:self.apply(('cut',['auto',32,None])),'Scissors')
        self.simple_auto=btn('Popraw zdjęcie',lambda:self.apply(('auto_photo',None)))
        if not task:
            v.addWidget(self.simple_auto);v.addWidget(self.simple_cut)
        if task=='photo_cut' or any(op[0]=='cut' for op in self.initial):
            v.addWidget(label('Popraw krawędzie','mini'))
            v.addLayout(row(btn('Przywróć',lambda:self.tool.setCurrentIndex(2)),btn('Wymaż',lambda:self.tool.setCurrentIndex(1))))
            v.addWidget(btn('Wytnij dokładniej',lambda:self.apply(('cut',['detail',32,None]))))
        if task!='photo_pan' and task:
            v.addWidget(btn('Zmień tło',lambda:self.back.setCurrentIndex((self.back.currentIndex()+1)%4)))
        self.batch_btn=btn('Zapisz wszystkie kopie',self.batch)
        self.batch_btn.hide();v.addWidget(self.batch_btn)
        self.more=btn('Więcej opcji',lambda:None)
        self.more.setCheckable(True)
        v.addWidget(self.more)
        self.advanced=QWidget()
        v.addWidget(self.advanced);v.addStretch()
        self.more.toggled.connect(self.advanced.setVisible)
        self.more.toggled.connect(lambda on:self.more.setText('Mniej opcji' if on else 'Więcej opcji'))
        self.advanced.hide()
        v=QVBoxLayout(self.advanced);v.setContentsMargins(0,2,0,0)
        if task:
            buttons[0].setText('Zapisz projekt')
            v.addLayout(row(*buttons[:2]))
            v.addWidget(self.load_project)
            self.load_project.setVisible(True)
        else:
            buttons[0].setText('Projekt')
            buttons[0].setToolTip('Zapisz projekt do dalszej pracy  ·  Ctrl+S')
        v.addWidget(label('Napraw zdjęcie','title'))
        v.addWidget(btn('Usuń obiekt pędzlem',lambda:self.tool.setCurrentIndex(6)))
        if task:v.addWidget(self.simple_auto)
        v.addWidget(btn('Popraw i eksportuj całą listę',lambda:self.batch(auto=True)))
        v.addWidget(btn('Zmniejsz szum',lambda:self.apply(('denoise',None))))
        v.addWidget(btn('Negatyw → pozytyw',lambda:self.apply(('negative',None))))
        v.addWidget(btn('Połącz zdjęcia w panoramę…',self.stitch))
        v.addWidget(btn('Odnów stare zdjęcie',lambda:self.apply(('restore',None))))
        self.tint=combo(['Ciepłe kolory','Chłodne kolory','Sepia'])
        self.tint.setToolTip('Barwienie według jasności zdjęcia. Oryginalnych kolorów nie da się ustalić.')
        v.addWidget(self.tint)
        v.addLayout(row(btn('Koloryzuj',lambda:self.apply(('tint',self.tint.currentIndex()))),btn('Powiększ 2×',lambda:self.apply(('upscale',None)))))
        v.addWidget(btn('Galeria i komiksy',self.gallery,'Image'))
        v.addWidget(btn('Do dokumentu',self.portrait,'FileText'))
        v.addWidget(btn('Wstaw do CV',self.cv,'ContactRound'))
        v.addWidget(label('Tło i krawędzie','title'));v.addWidget(btn('Wytnij tło lokalnie',lambda:self.apply(('cut',['auto',self.tolerance.value(),None])),'Scissors','go'))
        self.tolerance=num(3,150,30);v.addLayout(row('Tolerancja',None,self.tolerance))
        v.addWidget(btn('Usuń tło od brzegu',lambda:self.apply(('cut',['edge',self.tolerance.value(),None]))))
        self.tool=combo(['Przeciągnij kadr','Pędzel • usuń','Pędzel • zachowaj','Pędzel • wygładź','Wskaż kolor tła','Skan • 4 narożniki','Usuń obiekt'])
        self.tool.currentIndexChanged.connect(self.guide);v.addWidget(self.tool)
        self.sizepx=num(1,35,5,'%');v.addLayout(row('Średnica',None,self.sizepx))
        v.addLayout(row(btn('Obróć',lambda:self.apply(('turn',1))),btn('Odbij',lambda:self.apply(('flip',1)))))
        v.addWidget(label('Światło i kolor','title'))
        self.action=combo(['Jasność','Kontrast','Ostrość','Nasycenie','Ciepło','Miękkość maski','Cienie','Jasne partie'])
        v.addWidget(self.action);self.value=QSlider(Qt.Horizontal);self.value.setRange(-70,100);self.value.setValue(15)
        self.value.setAccessibleName('Siła korekty');self.amount=label('+15');self.value.valueChanged.connect(lambda n:self.amount.setText(f'{n:+d}'))
        v.addLayout(row((self.value,1),self.amount));v.addWidget(btn('Zastosuj korektę',self.enhance))
        v.addWidget(label('Grafika reklamowa','title'))
        v.addLayout(row(btn('Podpis…',self.caption),btn('Cień',self.shadow)))
        v.addWidget(label('Gotowe zdjęcie','title'));self.fmt=combo(['PNG','JPEG','WEBP','PDF','SVG'])
        self.back=combo(['Bez tła','Białe','Czarne','Błękit'])
        self.preset=combo(['Rozmiar po edycji','Ogłoszenie • 1600 × 1600','Pion • 1200 × 1500','Ekran • 1920 × 1080','CV • 700 × 900','Relacja • 1080 × 1920','Miniatura • 1280 × 720','Post • 1080 × 1080'])
        self.fmt.setCurrentText(self.format_hint)
        self.back.currentIndexChanged.connect(self.background.setCurrentIndex)
        self.background.currentIndexChanged.connect(self.back.setCurrentIndex)
        self.background.setToolTip('Wybierz tło zapisywanej kopii. Siatka oznacza przezroczystość.')
        v.addLayout(row(self.fmt,self.back));v.addWidget(self.preset)
        self.quality=num(35,100,95,'%')
        self.quality.setAccessibleName('Jakość JPEG i WebP')
        self.quality.setPrefix('Jakość ')
        self.fmt.currentTextChanged.connect(lambda t:self.quality.setVisible(t in ('JPEG','WEBP')))
        self.quality.setVisible(self.fmt.currentText() in ('JPEG','WEBP'));v.addWidget(self.quality)
        if task:v.addWidget(btn('Wczytaj projekt',self.load))
        v.addWidget(label('JPEG i PDF użyją bieli zamiast przezroczystości. SVG zachowa edytowalny podpis i zdjęcie jako bitmapę w rozmiarze po edycji.','mini',True))
        v.addWidget(btn('Projekt ze zdjęciem…',self.portable))
        v.addWidget(btn('Seria w kilku rozmiarach…',self.web_sizes))
        v.addWidget(btn('Eksportuj serię…',self.batch))
        v.addWidget(btn('Seria do ogłoszenia…',lambda:self.batch(True)))
        v.addStretch()
        self.note=label('Bez wysyłania zdjęć  ·  oryginał pozostaje bez zmian','mini',True)
        self.stop=btn('Zatrzymaj',lambda:self.job.stop.set());self.stop.hide()
        self.progress=QProgressBar()
        self.progress.setMaximumWidth(110)
        self.exported.connect(self.progress.setValue)
        self.progress.setAccessibleName('Postęp zapisu zdjęć')
        self.progress.hide()
        body.addLayout(row((self.note,1),self.progress,self.stop))
        QShortcut(QKeySequence('Ctrl+O'),self,activated=guarded(self,self.choose))
        self.throttle=QTimer(self);self.throttle.setSingleShot(True);self.throttle.timeout.connect(self.draw)
    def guide(self,i):
        self.screen.corners=[];self.screen.update()
        self.help.setText(['Przeciągnij od jednego rogu kadru do przeciwległego.','Zamaluj tło do usunięcia.','Odzyskaj fragment oryginału.','Przeciągnij po krawędzi.','Kliknij kolor do usunięcia, również w otworach.','Kliknij kolejno lewy górny, prawy górny, prawy dolny i lewy dolny narożnik.','Zamaluj cały obiekt i puść mysz. Wypełnię zaznaczenie z otoczenia.'][i])
    def choose(self):
        if self.task=='photo_pan':return self.stitch()
        self.add(QFileDialog.getOpenFileNames(self,'Dodaj zdjęcia','','Zdjęcia (*.png *.jpg *.jpeg *.webp *.bmp *.heic *.heif *.avif *.tiff *.tif *.nef *.cr2 *.raf)')[0])
    def dragEnterEvent(self,e):
        if e.mimeData().hasUrls():e.acceptProposedAction()
    def dropEvent(self,e):
        paths=[u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()]
        guarded(self,lambda:self.stitch(paths) if self.task=='photo_pan' else self.add(paths))()
    def cv(self):
        if not self.path or self.display is None:
            raise ValueError('Najpierw wybierz zdjęcie.')
        from .atelier import launch
        start=self.parentWidget().dom.start
        image=rt.backdrop(self.display,self.settings()[1]).copy()
        image.thumbnail((1200,1200))
        data=quick.encode(image,'PNG')
        win=launch(start,True)
        if win.photo and not confirm(win,'Zastąpić poprzednie zdjęcie w otwartym CV?'):
            return
        win.begin(False)
        win.render()
        win.set_photo(data)
        win.render()
        return win
    def portrait(self):
        if not self.path:raise ValueError('Wybierz zdjęcie.')
        win=self.parentWidget().dom.start.run('portrait')
        win.load_path(self.path)
    def add(self,paths):
        first=None
        for p in map(Path,paths):
            if p.suffix.lower() not in quick.PHOTOS or not p.is_file():continue
            if p not in self.states:
                self.states[p]=[[],None];self.files.addItem(p.name);self.files.item(self.files.count()-1).setToolTip(str(p))
            if first is None:first=list(self.states).index(p)
        self.files.setVisible(len(self.states)>1)
        self.batch_btn.setVisible(len(self.states)>1)
        if first is not None:
            if self.files.currentRow()==first and not self.path:self.select(first)
            else:self.files.setCurrentRow(first)
        elif paths:raise ValueError('Wybierz zdjęcia.')
    def select(self,i):
        if i<0:return
        self.path=None;self.screen.clear();self.display=None;self.screen.corners=[];self.redo=[]
        p=list(self.states)[i];ops,stamp=self.states[p]
        self.redo=self.redo_by_path.setdefault(p,[])
        if stamp and fingerprint(p)!=stamp:raise ValueError('Zdjęcie źródłowe zmieniło się.')
        from .caption_studio import work
        self.primary.setEnabled(False);self.preview_cache={}
        def preview(cancel,notify):
            notify('Otwieram '+p.name)
            im=quick.pic(p)
            dim=im.size
            im.thumbnail((1400,1400))
            return dim,im
        slow=p.suffix.lower() in quick.RAW or p.stat().st_size>4_000_000
        result=work(self,'Otwieram zdjęcie',preview) if slow else preview(None,lambda _:None)
        if result is None:return
        self.dim,self.source=result
        self.states[p][1]=fingerprint(p);self.ops=ops
        self.path=p;self.display=self.source;self.tools_panel.show()
        self.summary.setText(f'{self.dim[0]} × {self.dim[1]} px')
        self.primary.setEnabled(True);self.draw();self.guide(self.tool.currentIndex())
        if self.initial and not ops and p not in self.ready_paths:
            self.primary.setEnabled(False)
            try:self.change(deepcopy(self.initial))
            finally:self.primary.setEnabled(True)
            self.ready_paths.add(p)
        elif ops:self.change(ops)
        if any(o[0]=='cut' for o in self.ops):
            self.tool.setCurrentIndex(2)
            self.help.setText('Siatka oznacza przezroczystość. Przywróć lub wymaż fragment pędzlem.')
        self.note.setText('Sprawdź podgląd i zapisz kopię. Oryginał pozostanie bez zmian.')
        if self.send_to_cv and len(self.states)==1:
            self.send_to_cv=False
            self.cv()
    def change(self,ops):
        if not self.path:raise ValueError('Najpierw wybierz zdjęcie.')
        def render(cancel,progress):
            progress('Przygotowuję podgląd…')
            return rt.render(self.source,ops,self.preview_cache,cancel=cancel.is_set if cancel else None)
        slow=any(k in ('cut','auto_photo','restore','upscale','denoise') for k,_ in ops)
        if slow and (not ops or ops[-1][0]!='stroke' or not self.preview_cache):
            from .caption_studio import work
            im=work(self,'Poprawiam zdjęcie',render)
            if im is None:raise InterruptedError('Zatrzymano. Poprzedni wygląd zdjęcia jest zachowany.')
        else:im=render(None,lambda _:None)
        self.display=im;self.ops[:]=ops
        self.compare.setChecked(False);self.draw()
    def caption(self):
        if not self.path:raise ValueError('Wybierz zdjęcie.')
        from PySide6.QtWidgets import QInputDialog
        value,ok=QInputDialog.getText(self,'Podpis na zdjęciu','Podaj napis lub wyczyść pole, aby go usunąć.',text=rt.last_title(self.ops))
        if ok:self.apply(('caption',value.strip()))
    def shadow(self):
        if not self.path:raise ValueError('Wybierz zdjęcie.')
        if self.display.getchannel('A').getextrema()[0]==255:
            raise ValueError('Najpierw wytnij tło, aby było widać cień.')
        self.apply(('shadow',not next((v for k,v in reversed(self.ops) if k=='shadow'),False)))
    def enhance(self):
        k=self.action.currentIndex();n=self.value.value()
        self.apply((['brightness','contrast','sharp','color','balance','feather','shadows','lights'][k],n if k in (4,6,7) else abs(n)/12 if k==5 else 1+n/100))
    def apply(self,op):
        if not self.path:raise ValueError('Wybierz zdjęcie.')
        if self.compare.isChecked():raise ValueError('Wyłącz podgląd oryginału przed zmianą.')
        self.change(self.ops+[op]);self.redo.clear()
    def undo(self):
        if self.path and self.ops:
            item=self.ops[-1];self.change(self.ops[:-1]);self.redo.append(item)
    def again(self):
        if self.path and self.redo:self.change(self.ops+[self.redo[-1]]);self.redo.pop()
    def resizeEvent(self,e):
        super().resizeEvent(e)
        if hasattr(self,'throttle'):self.throttle.start(110)
    def comparison(self,on):
        if on:self.compare.setChecked(False)
        self.screen.pts.clear()
        self.screen.corners.clear()
        self.screen.setCursor(Qt.ArrowCursor if on else Qt.CrossCursor)
        self.draw()
    def draw(self,*_):
        if self.display is None:return
        im=self.source if self.compare.isChecked() else self.display
        if self.pair.isChecked():
            from PIL import Image,ImageOps
            width=max(124,self.area.viewport().width()-24)
            height=max(124,self.area.viewport().height()-26)
            # Stack broad landscape photos when the inspector leaves a narrow viewport.
            vertical=width/height < self.source.width/self.source.height
            bounds=(width,(height-4)//2) if vertical else ((width-4)//2,height)
            photos=[ImageOps.contain(pic.convert('RGBA'),bounds) for pic in (self.source,self.display)]
            w,h=max(p.width for p in photos),max(p.height for p in photos)
            im=Image.new('RGBA',(w,2*h+4) if vertical else (2*w+4,h),'#c5d2dc')
            for n,pic in enumerate(photos):
                x,y=(0,n*(h+4)) if vertical else (n*(w+4),0)
                im.paste(pic,(x+(w-pic.width)//2,y+(h-pic.height)//2))
        index=self.zoom.currentIndex()
        factor=[1,.5,1,1.5,2,3][index] if index else min(1,(self.area.viewport().width()-14)/im.width,(self.area.viewport().height()-14)/im.height)
        im=rt.backdrop(im,['checker','white','black','#d9edfb'][self.background.currentIndex()])
        pm=pixmap(im).scaled(max(1,round(im.width*factor)),max(1,round(im.height*factor)),Qt.KeepAspectRatio,Qt.SmoothTransformation)
        self.screen.setPixmap(pm);self.screen.resize(pm.size())
        if self.pair.isChecked():
            order='U góry oryginał, na dole wynik.' if vertical else 'Po lewej oryginał, po prawej wynik.'
            self.note.setText(order+' Wyłącz porównanie, aby użyć pędzla.')
            return
        self.note.setText(f'Oryginał {self.dim[0]} × {self.dim[1]}   ·   podgląd {im.width} × {im.height}   ·   zmian {len(self.ops)}')
    def portable(self):
        if not self.path:raise ValueError("Najpierw otwórz zdjęcie.")
        if fingerprint(self.path)!=self.states[self.path][1]:raise ValueError("Otwórz ponownie zmienione zdjęcie.")
        if not confirm(self,'ZIP będzie zawierał historię i zdjęcie sprzed edycji, razem z metadanymi. Mogą być w nim widoczne prywatne dane. Zapisać kopię do dalszej pracy?'):return
        if save(self,'Projekt zdjęcia','.zip',rt.portable(self.path,self.ops)):
            self.saved_ops[self.path]=deepcopy(self.ops)

    def store(self,choose=False):
        from .edit_actions import project_file
        if not self.path:raise ValueError("Najpierw otwórz zdjęcie.")
        if fingerprint(self.path)!=self.states[self.path][1]:raise ValueError("Zdjęcie źródłowe zmieniło się.")
        link=project_file(self,self.links.get(self.path),"Projekt zdjęcia",".wfoto",
                          rt.project(self.path,self.ops),choose)
        if link:
            self.saved_ops[self.path]=deepcopy(self.ops)
            self.links[self.path]=link
            self.note.setText("Zapisano projekt · "+link[0].name)
        else:self.note.setText("Anulowano zapis projektu.")
    def load(self):
        if not self.path:raise ValueError('Najpierw otwórz oryginał.')
        x=QFileDialog.getOpenFileName(self,'Historia zmian dla bieżącego zdjęcia','','Projekt (*.wfoto)')[0]
        if x and (not self.ops or confirm(self,'Zastąpić bieżącą historię?')):
            if Path(x).stat().st_size>6000000:raise ValueError('Projekt jest za duży.')
            from hashlib import sha256
            data=Path(x).read_bytes()
            self.change(rt.load(self.path,data))
            self.redo.clear()
            self.saved_ops[self.path]=deepcopy(self.ops)
            self.links.pop(self.path,None)
            if Path(x).suffix.lower()==".wfoto":
                self.links[self.path]=(Path(x).absolute(),sha256(data).digest())
    def settings(self):return self.fmt.currentText(),['transparent','white','black','#d9edfb'][self.back.currentIndex()],self.preset.currentIndex()
    def export(self):
        if not self.path:raise ValueError('Najpierw otwórz zdjęcie.')
        fmt,bg,idx=self.settings();ext={'JPEG':'.jpg','PNG':'.png','WEBP':'.webp','SVG':'.svg','PDF':'.pdf'}[fmt]
        p=QFileDialog.getSaveFileName(self,'Zapisz nową kopię',str(quick.free_path(self.path.parent,self.path.stem+'-kopia',ext)),f'Zdjęcie (*{ext})')[0]
        if p:
            if not p.lower().endswith(ext):p+=ext
            self.execute([(self.path,Path(p),deepcopy(self.ops),self.states[self.path][1])],(fmt,bg,idx))
    def gallery(self):
        from .gallery import Gallery
        dlg=Gallery(self)
        dlg.exec()
        dlg.timer.stop()
        dlg.deleteLater()

    def web_sizes(self):
        from .gallery import variants
        if not self.states:raise ValueError('Dodaj zdjęcia.')
        settings=variants(self)
        if settings:self.batch(variants=settings)

    def stitch(self,paths=None):
        from wallfice.office.photo_lab import panorama
        if self.job:raise ValueError('Trwa eksport.')
        if not paths:paths,_=QFileDialog.getOpenFileNames(self,'Wybierz 2–10 oryginałów • do 2200 px na ujęcie','',
            'Zdjęcia ('+' '.join('*'+s for s in sorted(quick.PHOTOS))+')')
        if not paths:return
        if not 2<=len(paths)<=10:raise ValueError('Wybierz od 2 do 10 zdjęć.')
        folder=QFileDialog.getExistingDirectory(self,'Gdzie zapisać panoramę PNG?')
        if not folder:return
        dest=quick.free_path(Path(folder),'Panorama','.png')
        def job(stop,msg):
            from io import BytesIO
            result=panorama(list(map(Path,paths)),stop,msg)
            data=BytesIO()
            result.save(data,'PNG')
            if stop():raise InterruptedError
            quick.write_new(dest,data.getvalue())
        worker=self.job=Task(self,job)
        self.stop.show()
        worker.message.connect(self.note.setText)
        def done():
            self.job=None
            self.stop.hide()
            worker.deleteLater()
            if worker.error:
                self.note.setText(worker.error)
                return
            if not dest.exists():
                self.note.setText('Przerwano łączenie zdjęć.')
                return
            guarded(self,lambda:self.add([dest]))()
            self.note.setText('Zapisano panoramę • '+str(dest))
        worker.finished.connect(done)
        worker.start()

    def batch(self,market=False,variants=None,auto=False):
        if not self.states:raise ValueError('Dodaj zdjęcia.')
        folder=QFileDialog.getExistingDirectory(self,'Folder nowych kopii')
        if not folder:return
        work=[]
        for p,(ops,stamp) in self.states.items():
            items=deepcopy(self.initial if not ops and p not in self.ready_paths else ops)
            if auto and not any(op[0]=='auto_photo' for op in items):
                items.append(('auto_photo',None))
            if market and not any(op[0]=='cut' for op in items):items.append(('cut',['auto',self.tolerance.value(),None]))
            work.append((p,Path(folder),items,stamp or fingerprint(p)))
        if market and not confirm(self,'Wyciąć tło automatycznie tam, gdzie nie ma już maski, i utworzyć białe kopie 1600 × 1600? Sprawdź każdy wynik przed publikacją.'):return
        self.execute(work,variants or (('JPEG','white',1) if market else self.settings()))
    def execute(self,work,settings):
        if self.job:raise ValueError('Trwa eksport.')
        quality=self.quality.value()
        def job(stop,msg):
            results=[]
            for number,(p,dst,ops,stamp) in enumerate(work,1):
                if stop():break
                self.exported.emit(number-1)
                msg(f'Zapisuję {number} z {len(work)}  ·  {p.name}')
                try:
                    if fingerprint(p)!=stamp:raise ValueError('Oryginał zmienił się.')
                    src=quick.pic(p)
                    if len(settings)==3 and settings[0]=='SVG':
                        data=rt.advertisement(src,ops)
                        if stop():break
                        if dst.is_dir():dst=quick.free_path(dst,p.stem+'-kopia','.svg')
                        quick.write_new(dst,data);results.append((p,dst,''))
                        continue
                    im=rt.render(src,ops,cancel=stop)
                    if stop():break
                    if len(settings)==4:
                        from .gallery import copies
                        ext={'JPEG':'.jpg','PNG':'.png','WEBP':'.webp','SVG':'.svg','PDF':'.pdf'}[settings[0]]
                        for edge,data in copies(im,settings):
                            if stop():break
                            file=quick.free_path(dst,p.stem+'-'+str(edge),ext)
                            quick.write_new(file,data)
                            results.append((p,file,''))
                        continue
                    data=rt.output(im,*settings,quality=quality)
                    if settings[0] in ('JPEG','PNG','WEBP'):
                        from PIL import Image
                        from io import BytesIO
                        with Image.open(BytesIO(data)) as check:
                            if check.format!=settings[0] or not min(check.size):raise ValueError('Nieprawidłowy wynik.')
                            check.verify()
                    if stop():break
                    ext={'JPEG':'.jpg','PNG':'.png','WEBP':'.webp','SVG':'.svg','PDF':'.pdf'}[settings[0]]
                    if dst.is_dir():dst=quick.free_path(dst,p.stem+'-kopia',ext)
                    quick.write_new(dst,data);results.append((p,dst,''))
                except InterruptedError:
                    if stop():break
                    raise
                except Exception as exc:results.append((p,None,str(exc) or 'Brak pamięci'))
            return results
        from .continue_work import source
        start=source(self)
        pid=start.h.w.project if start else None
        self.progress.setRange(0,len(work))
        self.progress.setValue(0)
        self.progress.setFormat('%v / %m')
        self.progress.setVisible(len(work)>1)
        worker=self.job=Task(self,job);self.stop.show();worker.message.connect(self.note.setText)
        def done():
            self.progress.hide()
            self.job=None;self.stop.hide();ok=0;bad=[]
            for p,dst,error in getattr(worker,'result',[]):
                item=self.files.item(list(self.states).index(p));item.setToolTip(error or str(dst))
                item.setText(('⚠ ' if error else '✓ ')+p.name)
                if dst:ok+=1
                else:bad.append(p.name+' · '+error)
            self.note.setText(worker.error or ('Zatrzymano. ' if worker.stop.is_set() else '')+f'Zapisane kopie · {ok}   ·   '+('  /  '.join(bad[:2]) or str(work[0][1])))
            from .saved_notice import show
            files=[f for _,f,err in getattr(worker,'result',[]) if f and not err]
            if files:show(self,files[0],paths=files,start=start,project=pid)
            worker.deleteLater()
        worker.finished.connect(done);worker.start()
    def closeEvent(self,event):
        if self.job:
            self.job.stop.set();event.ignore()
        elif any(v[0]!=self.saved_ops.get(p,[]) for p,v in self.states.items()) and not confirm(self,'Zamknąć edytor? Zapisane kopie pozostaną na dysku. Niezapisana historia zmian zniknie.'):event.ignore()


def open_photo(start,key,command,paths):
    paths=list(map(Path,paths))
    if len(paths)==1 and paths[0].is_dir():
        paths=sorted(p for p in paths[0].iterdir() if p.is_file() and not p.is_symlink() and p.suffix.lower() in quick.PHOTOS)
        if not paths:raise ValueError('W folderze nie ma obsługiwanych zdjęć.')
    if any(p.suffix.lower() not in quick.PHOTOS or not p.is_file() for p in paths):
        raise ValueError('Dodaj pliki ze zdjęciami, bez dokumentów lub filmów.')
    # Never replace unsaved edits if the user repeats the command.
    existing=start.windows.get(key)
    if existing is not None and (paths or existing.states):
        key_id=key+'_'+str(id(existing))+'_'+str(id(paths))
    else:key_id=key
    window=start.open_window(key_id,lambda:Retouch(start.h.w,key,command))
    if key=='photo_pan':window.stitch(paths)
    elif paths:window.add(paths)
    else:window.choose()
    if window.path and start.paths:start.assign([])
    return window
