from pathlib import Path
from copy import deepcopy
from .design.theme import bind as bind_theme, fit
from PySide6.QtWidgets import (QWidget,QScrollArea,QListWidget,QFileDialog,QLabel,QHBoxLayout,QVBoxLayout,
    QSlider,QComboBox,QSpinBox,QFormLayout,QFrame,QProgressDialog,QApplication,QPushButton,QMessageBox)
from PySide6.QtCore import Qt,QTimer,QPoint
from PySide6.QtGui import QPainter,QColor,QPen,QPixmap,QShortcut,QKeySequence
from .dom_widgets import row,label,btn,edit,combo,num,guarded,notice,confirm,save,card,STYLE,pixmap
from .rescue import Task
from wallfice.office import quick,retouch as rt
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
    def __init__(self,parent):
        super().__init__(parent,Qt.Window);self.setObjectName('dom');self.setWindowTitle('Wallfice   /   Zdjęcia')
        fit(self,1170,790);bind_theme(self,STYLE);self.setAcceptDrops(True)
        self.states={};self.path=None;self.job=None;self.redo=[];self.display=None
        body=QVBoxLayout(self);body.setContentsMargins(18,16,18,16)
        from .edit_actions import project_buttons,setup_project
        setup_project(self)
        self.redo_by_path={}
        self.links={}
        self.saved_ops={}
        buttons=project_buttons(self,self.store,lambda:self.store(True),self.undo,self.again)
        from .easy_start import BarTitle
        body.addLayout(row((BarTitle('Zdjęcia'),1),btn('Dodaj…',self.choose,'FolderOpen'),
                           *buttons,btn('Wczytaj projekt',self.load),
                           btn('Zapisz kopię',self.export,'Image','go')))
        main=QHBoxLayout();body.addLayout(main,1)
        self.files=QListWidget();self.files.setMinimumWidth(84);self.files.setMaximumWidth(151);self.files.setAccessibleName('Zdjęcia i stan eksportu');main.addWidget(self.files)
        self.files.currentRowChanged.connect(lambda i:guarded(self,lambda:self.select(i))())
        stage=QVBoxLayout();main.addLayout(stage,1)
        self.screen=Surface(self);self.area=QScrollArea();self.area.setWidget(self.screen);self.area.setAlignment(Qt.AlignCenter)
        self.area.setStyleSheet('QScrollArea{background:#dce4e9;border:1px solid #d2dbe3;border-radius:12px}')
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
        v.addWidget(label('Napraw zdjęcie','title'))
        v.addWidget(btn('Usuń obiekt pędzlem',lambda:self.tool.setCurrentIndex(6)))
        v.addWidget(btn('Odnów stare zdjęcie',lambda:self.apply(('restore',None))))
        self.tint=combo(['Ciepłe kolory','Chłodne kolory','Sepia'])
        self.tint.setToolTip('Barwienie według jasności zdjęcia. Oryginalnych kolorów nie da się ustalić.')
        v.addWidget(self.tint)
        v.addLayout(row(btn('Koloryzuj',lambda:self.apply(('tint',self.tint.currentIndex()))),btn('Powiększ 2×',lambda:self.apply(('upscale',None)))))
        v.addWidget(btn('Galeria i komiksy',self.gallery,'Image'))
        v.addWidget(btn('Do dokumentu',self.portrait,'FileText'))
        v.addWidget(label('Tło i krawędzie','title'));v.addWidget(btn('Wytnij tło lokalnie',lambda:self.apply(('cut',['auto',self.tolerance.value(),None])),'Scissors','go'))
        self.tolerance=num(3,150,30);v.addLayout(row('Tolerancja',None,self.tolerance))
        v.addWidget(btn('Usuń tło od brzegu',lambda:self.apply(('cut',['edge',self.tolerance.value(),None]))))
        self.tool=combo(['Przeciągnij kadr','Pędzel • usuń','Pędzel • zachowaj','Pędzel • wygładź','Wskaż kolor tła','Skan • 4 narożniki','Usuń obiekt'])
        self.tool.currentIndexChanged.connect(self.guide);v.addWidget(self.tool)
        self.sizepx=num(1,35,5,'%');v.addLayout(row('Średnica',None,self.sizepx))
        v.addLayout(row(btn('Obróć',lambda:self.apply(('turn',1))),btn('Odbij',lambda:self.apply(('flip',1)))))
        v.addWidget(label('Światło i kolor','title'))
        self.action=combo(['Jasność','Kontrast','Ostrość','Nasycenie','Ciepło','Miękkość maski'])
        v.addWidget(self.action);self.value=QSlider(Qt.Horizontal);self.value.setRange(-70,100);self.value.setValue(15)
        self.value.setAccessibleName('Siła korekty');self.amount=label('+15');self.value.valueChanged.connect(lambda n:self.amount.setText(f'{n:+d}'))
        v.addLayout(row((self.value,1),self.amount));v.addWidget(btn('Zastosuj korektę',self.enhance))
        v.addWidget(label('Grafika reklamowa','title'))
        v.addLayout(row(btn('Podpis…',self.caption),btn('Cień',self.shadow)))
        v.addWidget(label('Gotowe zdjęcie','title'));self.fmt=combo(['PNG','JPEG','WEBP','PDF','SVG'])
        self.back=combo(['Bez tła','Białe','Czarne','Błękit'])
        self.preset=combo(['Rozmiar po edycji','Ogłoszenie • 1600 × 1600','Pion • 1200 × 1500','Ekran • 1920 × 1080','CV • 700 × 900','Relacja • 1080 × 1920','Miniatura • 1280 × 720','Post • 1080 × 1080'])
        v.addLayout(row(self.fmt,self.back));v.addWidget(self.preset)
        v.addWidget(label('JPEG i PDF użyją bieli zamiast przezroczystości. SVG zachowa edytowalny podpis i zdjęcie jako bitmapę w rozmiarze po edycji.','mini',True))
        v.addWidget(btn('Projekt ze zdjęciem…',self.portable))
        v.addWidget(btn('Seria w kilku rozmiarach…',self.web_sizes))
        v.addWidget(btn('Eksportuj serię…',self.batch))
        v.addWidget(btn('Seria do ogłoszenia…',lambda:self.batch(True)))
        v.addStretch()
        self.note=label('Bez wysyłania zdjęć  ·  oryginał pozostaje bez zmian','mini',True)
        self.stop=btn('Zatrzymaj',lambda:self.job.stop.set());self.stop.hide()
        body.addLayout(row((self.note,1),self.stop))
        QShortcut(QKeySequence('Ctrl+O'),self,activated=guarded(self,self.choose))
        self.throttle=QTimer(self);self.throttle.setSingleShot(True);self.throttle.timeout.connect(self.draw)
    def guide(self,i):
        self.screen.corners=[];self.screen.update()
        self.help.setText(['Przeciągnij od jednego rogu kadru do przeciwległego.','Zamaluj tło do usunięcia.','Odzyskaj fragment oryginału.','Przeciągnij po krawędzi.','Kliknij kolor do usunięcia, również w otworach.','Kliknij kolejno lewy górny, prawy górny, prawy dolny i lewy dolny narożnik.','Zamaluj cały obiekt i puść mysz. Wypełnię zaznaczenie z otoczenia.'][i])
    def choose(self):
        self.add(QFileDialog.getOpenFileNames(self,'Dodaj zdjęcia','','Zdjęcia (*.png *.jpg *.jpeg *.webp *.bmp *.heic *.heif *.avif *.tiff)')[0])
    def dragEnterEvent(self,e):
        if e.mimeData().hasUrls():e.acceptProposedAction()
    def dropEvent(self,e):guarded(self,lambda:self.add([u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()]))()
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
        if first is not None:self.files.setCurrentRow(first)
        elif paths:raise ValueError('Wybierz zdjęcia.')
    def select(self,i):
        if i<0:return
        self.path=None;self.screen.clear();self.display=None;self.screen.corners=[];self.redo=[]
        p=list(self.states)[i];ops,stamp=self.states[p]
        self.redo=self.redo_by_path.setdefault(p,[])
        if stamp and fingerprint(p)!=stamp:raise ValueError('Zdjęcie źródłowe zmieniło się.')
        im=quick.pic(p);self.dim=im.size;im.thumbnail((1500,1500))
        self.states[p][1]=fingerprint(p);self.source=im;self.ops=ops
        self.display=rt.render(im,ops);self.path=p;self.draw();self.guide(self.tool.currentIndex())
    def change(self,ops):
        if not self.path:raise ValueError('Najpierw wybierz zdjęcie.')
        im=rt.render(self.source,ops);self.display=im;self.ops[:]=ops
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
        self.apply((['brightness','contrast','sharp','color','balance','feather'][k],n if k==4 else abs(n)/12 if k==5 else 1+n/100))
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

    def batch(self,market=False,variants=None):
        if not self.states:raise ValueError('Dodaj zdjęcia.')
        folder=QFileDialog.getExistingDirectory(self,'Folder nowych kopii')
        if not folder:return
        work=[]
        for p,(ops,stamp) in self.states.items():
            items=deepcopy(ops)
            if market and not any(op[0]=='cut' for op in items):items.append(('cut',['auto',self.tolerance.value(),None]))
            work.append((p,Path(folder),items,stamp or fingerprint(p)))
        if market and not confirm(self,'Wyciąć tło automatycznie tam, gdzie nie ma już maski, i utworzyć białe kopie 1600 × 1600? Sprawdź każdy wynik przed publikacją.'):return
        self.execute(work,variants or (('JPEG','white',1) if market else self.settings()))
    def execute(self,work,settings):
        if self.job:raise ValueError('Trwa eksport.')
        def job(stop,msg):
            results=[]
            for number,(p,dst,ops,stamp) in enumerate(work,1):
                if stop():break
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
                    im=rt.render(src,ops)
                    if len(settings)==4:
                        from .gallery import copies
                        ext={'JPEG':'.jpg','PNG':'.png','WEBP':'.webp','SVG':'.svg','PDF':'.pdf'}[settings[0]]
                        for edge,data in copies(im,settings):
                            if stop():break
                            file=quick.free_path(dst,p.stem+'-'+str(edge),ext)
                            quick.write_new(file,data)
                            results.append((p,file,''))
                        continue
                    data=rt.output(im,*settings)
                    if stop():break
                    ext={'JPEG':'.jpg','PNG':'.png','WEBP':'.webp','SVG':'.svg','PDF':'.pdf'}[settings[0]]
                    if dst.is_dir():dst=quick.free_path(dst,p.stem+'-kopia',ext)
                    quick.write_new(dst,data);results.append((p,dst,''))
                except Exception as exc:results.append((p,None,str(exc) or 'Brak pamięci'))
            return results
        from .continue_work import source
        start=source(self)
        pid=start.h.w.project if start else None
        worker=self.job=Task(self,job);self.stop.show();worker.message.connect(self.note.setText)
        def done():
            self.job=None;self.stop.hide();ok=0;bad=[]
            for p,dst,error in getattr(worker,'result',[]):
                item=self.files.item(list(self.states).index(p));item.setToolTip(error or str(dst))
                item.setText(('⚠ ' if error else '✓ ')+p.name)
                if dst:ok+=1
                else:bad.append(p.name+' · '+error)
            self.note.setText(worker.error or f'Zapisane kopie · {ok}   ·   '+('  /  '.join(bad[:2]) or str(work[0][1])))
            from .saved_notice import show
            files=[f for _,f,err in getattr(worker,'result',[]) if f and not err]
            if files:show(self,files[0],paths=files,start=start,project=pid)
            worker.deleteLater()
        worker.finished.connect(done);worker.start()
    def closeEvent(self,event):
        if self.job:
            self.job.stop.set();event.ignore()
        elif any(v[0]!=self.saved_ops.get(p,[]) for p,v in self.states.items()) and not confirm(self,'Zamknąć edytor? Zapisane kopie pozostaną na dysku. Niezapisana historia zmian zniknie.'):event.ignore()

