from .dom_widgets import *
from ..office.portrait import Crop
from .design.theme import bind as bind_theme
from PySide6.QtCore import QTimer,QRectF,QPointF
from PySide6.QtGui import QPen,QPainter,QColor
from PySide6.QtWidgets import QSlider,QCheckBox,QInputDialog
import threading,queue,sys,time

def camera(parent):
    import av
    win=sys.platform=='win32'
    fmt='dshow' if win else 'v4l2'
    try:devices=[d for d in av.enumerate_input_devices(fmt) if not d.media_types or 'video' in d.media_types]
    except Exception:devices=[]
    if not devices:raise ValueError('Nie znaleziono aparatu. Sprawdź dostęp do kamery w ustawieniach systemu albo wczytaj plik.')
    names=[d.description or d.name for d in devices]
    item,ok=QInputDialog.getItem(parent,'Wybierz aparat','Podgląd tylko na tym urządzeniu',names,0,False)
    if not ok:return
    src='video='+item if win else devices[names.index(item)].name
    dlg=QDialog(parent);dlg.setWindowTitle('Aparat');lay=QVBoxLayout(dlg)
    view=label('Otwieram aparat…');view.setFixedSize(600,380);view.setAlignment(Qt.AlignCenter);lay.addWidget(view)
    current=[None];end=[None];photo=[None]
    stream=queue.Queue(1);stop=threading.Event()
    def capture():
        for opts in ({'video_size':'1920x1080'},{'video_size':'1280x720'},{}):
            if stop.is_set():return
            try:
                with av.open(src,'r',format=fmt,options=opts) as video:
                    for frame in video.decode(video=0):
                        if stop.is_set():return
                        if not stream.full():stream.put_nowait(frame.to_image())
                break
            except Exception:
                if not opts:break
        if not stop.is_set():
            try:stream.put(None,timeout=.5)
            except queue.Full:pass
    def take():
        end[0]=time.monotonic()+(3 if delay.isChecked() else 0);snap.setEnabled(False)
    def tick():
        if not stream.empty():
            im=stream.get_nowait();current[0]=im
            if im is None:
                view.setText('Utracono dostęp do aparatu. Zamknij podgląd i spróbuj ponownie.');snap.setEnabled(False);return
            small=im.copy();small.thumbnail((600,380));view.setPixmap(pixmap(small));snap.setEnabled(end[0] is None)
        if end[0] and current[0]:
            remaining=end[0]-time.monotonic()
            if remaining<=0:photo[0]=current[0];dlg.accept()
            else:snap.setText(f'Zdjęcie za {int(remaining)+1} s')
    delay=QCheckBox('Samowyzwalacz 3 s');delay.setChecked(True)
    snap=btn('Zrób zdjęcie',take,'Scan','go');snap.setEnabled(False)
    lay.addLayout(row(delay,None,btn('Anuluj',dlg.reject),snap))
    timer=QTimer(dlg);timer.timeout.connect(tick);timer.start(60)
    threading.Thread(target=capture,daemon=True).start()
    try:dlg.exec()
    finally:stop.set();timer.stop();dlg.deleteLater()
    return photo[0]

class Frame(QWidget):
    def __init__(self,parent):
        super().__init__(parent);self.p=parent;self.drag=None;self.mark=None;self.mode=False
        self.setMinimumSize(250,300);self.setCursor(Qt.OpenHandCursor);self.setFocusPolicy(Qt.StrongFocus)
        self.setAccessibleName('Kadr zdjęcia. Przesuń obraz strzałkami, przybliż plusem.')
        self.key=None
    def bounds(self):
        scale=min((self.width()-24)/self.p.width_px.value(),(self.height()-24)/self.p.height_px.value())
        w,h=self.p.width_px.value()*scale,self.p.height_px.value()*scale
        return QRectF((self.width()-w)/2,(self.height()-h)/2,w,h)
    def paintEvent(self,event):
        qp=QPainter(self);qp.setRenderHint(QPainter.Antialiasing)
        r=self.bounds();qp.fillRect(self.rect(),QColor('#e4efef'));qp.fillRect(r,QColor('#294554'))
        c=self.p.c
        if c:
            key=(id(c),c.rect(),c.light,r.size())
            if key!=self.key:
                self.px=pixmap(c.render((max(1,round(r.width())),max(1,round(r.height())))));self.key=key
            qp.drawPixmap(r.toRect(),self.px)
        if self.p.guides.isChecked() or self.mode:
            qp.setPen(QPen(QColor('#0b877c' if c else '#92e7d0'),2,Qt.DashLine))
            qp.drawEllipse(QRectF(r.x()+r.width()*.18,r.y()+r.height()*.095,r.width()*.64,r.height()*.75))
            for v in (.095,.845):qp.drawLine(r.left(),r.y()+v*r.height(),r.right(),r.y()+v*r.height())
        if self.mark:
            qp.setPen(QPen(QColor('#ec6a35'),8));qp.drawPoint(self.mark)
        if not c:
            qp.setPen(Qt.white);qp.drawText(r,Qt.AlignCenter,'Dodaj zdjęcie\nlub użyj aparatu')
        qp.end()
    def mousePressEvent(self,e):
        c=self.p.c;p=e.position();r=self.bounds()
        if not c or not r.contains(p):return
        if self.mode:
            if self.mark is None:
                self.mark=p;self.p.msg.setText('Teraz kliknij środek brody.');self.update();return
            x,y,w,h=c.rect()
            def pt(pos):return x+(pos.x()-r.x())*w/r.width(),y+(pos.y()-r.y())*h/r.height()
            try:
                result=c.frame(pt(self.mark),pt(p));self.p.zoom.setValue(round(c.zoom*100));self.p.refresh()
                self.p.msg.setText(result)
            except ValueError as ex:self.p.msg.setText(str(ex))
            self.cancel()
        else:self.drag=p
    def cancel(self):
        self.mark=None;self.mode=False;self.drag=None;self.setCursor(Qt.OpenHandCursor);self.update()
    def mouseReleaseEvent(self,e):self.drag=None
    def shift(self,dx,dy):
        c=self.p.c;r=self.bounds();x,y,w,h=c.rect()
        c.x-=dx*w/r.width();c.y-=dy*h/r.height();self.p.refresh()
    def mouseMoveEvent(self,e):
        if self.drag is not None:
            move=e.position()-self.drag;self.drag=e.position();self.shift(move.x(),move.y())
    def keyPressEvent(self,e):
        if e.key()==Qt.Key_Escape:return self.cancel()
        if not self.p.c:return
        action={Qt.Key_Up:(0,-2),Qt.Key_Left:(-2,0),Qt.Key_Down:(0,2),Qt.Key_Right:(2,0)}
        if e.key() in action:self.shift(*action[e.key()])
        elif e.key() in (Qt.Key_Plus,Qt.Key_Minus):self.p.zoom.setValue(self.p.zoom.value()+(5 if e.key()==Qt.Key_Plus else -5))
        else:super().keyPressEvent(e)

class Portrait(QWidget):
    def __init__(self,parent):
        super().__init__(parent,Qt.Window);self.setWindowTitle("Wallfice  •  Zdjęcie do dokumentu")
        self.setObjectName('dom');bind_theme(self,STYLE);self.resize(1000,690);self.c=None
        lay=QHBoxLayout(self);lay.setSpacing(14);left,a=card();right,b=card()
        lay.addWidget(left,5);scroll=QScrollArea();scroll.setWidget(right);scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame);scroll.setMinimumWidth(420);lay.addWidget(scroll,6)
        self.guides=QCheckBox('Prowadnice');self.guides.setChecked(True)
        self.dims=label('35 × 45 mm','accent');a.addLayout(row(self.dims,None,self.guides))
        self.view=Frame(self);self.guides.toggled.connect(self.view.update);a.addWidget(self.view,1)
        a.addWidget(label('Przesuń zdjęcie myszą lub strzałkami. Linie znikną w gotowej kopii.','mini',True))
        b.addWidget(label('Zdjęcie do dokumentu','heading',True))
        self.kind=combo(['Dowód osobisty w Polsce','Legitymacja • rozmiar placówki']);b.addWidget(self.kind)
        self.width_px=num(100,3000,700,' px');self.height_px=num(100,3000,900,' px');self.limit=num(20,20000,2500,' kB')
        b.addLayout(row(self.width_px,'×',self.height_px,None,'Limit',self.limit))
        b.addLayout(row((btn('Wczytaj zdjęcie',self.pick,'Image','go'),1),btn('Aparat',lambda:self.set_image(camera(self)),'Scan')))
        b.addWidget(label('Ustaw kadr','title'))
        b.addLayout(row((btn('Wskaż czubek głowy i brodę',self.start),1),btn('Od nowa',self.reset)))
        self.zoom=QSlider(Qt.Horizontal);self.zoom.setRange(100,800);self.zoom.setAccessibleName('Zbliżenie')
        self.light=num(90,110,100,' %');self.scale=label('1×','mini')
        b.addLayout(row('Zbliżenie',(self.zoom,1),self.scale))
        b.addLayout(row('Jasność',self.light,None,btn('Sprawdź ujęcie',self.check)))
        self.msg=label('Ustaw się przodem do obiektywu na jasnym, jednolitym tle.','accent',True);b.addWidget(self.msg)
        self.advice=label('','mini',True);b.addWidget(self.advice)
        b.addStretch()
        self.pdf=btn('6 odbitek PDF',self.export_pdf,'Printer');b.addLayout(row((btn('Zapisz JPG',self.export_jpg,'Save','go'),1),self.pdf))
        b.addWidget(label('Kopia bez EXIF i GPS. Ten kreator nie zapisuje zdjęcia w historii.','mini',True))
        self.kind.currentIndexChanged.connect(self.change)
        for obj in [self.width_px,self.height_px,self.zoom,self.light]:obj.valueChanged.connect(self.refresh)
        self.change()
    def change(self):
        school=bool(self.kind.currentIndex());self.pdf.setVisible(not school)
        for obj,v in [(self.width_px,700),(self.height_px,900),(self.limit,2500)]:
            obj.setEnabled(school or obj is self.limit)
            if obj is self.limit:obj.setMaximum(20000 if school else 2500)
            if not school:obj.setValue(v)
        self.advice.setText('Wpisz dokładne wymiary i limit z instrukcji szkoły lub uczelni.' if school else
              'Użyj zdjęcia z ostatnich 6 miesięcy. Sprawdź całą głowę, widoczne barki, otwarte oczy i naturalny wygląd. Cel to 70–80% wysokości. Ocena należy do urzędu. Odbitki drukuj na 10 × 15 cm w skali 100%.')
        self.refresh()
    def command(self,text):
        from ..office.intent import clean
        import re,math
        q=clean(text);school='legitymac' in q
        self.kind.setCurrentIndex(int(school))
        spec=re.sub(r'(?i)\d+(?:[.,]\d+)?\s*(?:cm|mm)?\s*[x×]\s*\d+(?:[.,]\d+)?\s*(?:cm|mm)\b','',text)
        notes=[]
        if re.search(r'(?i)\d\s*(?:[km]b\b|(?:px)?\s*[×x]\s*\d)',spec):
            _,kb,dim=quick.requirements(spec)
            if dim and school:
                if min(dim)<100 or max(dim)>3000:raise ValueError('Wymiary legitymacji muszą mieścić się w zakresie 100–3000 px.')
                self.width_px.setValue(dim[0]);self.height_px.setValue(dim[1])
            elif dim and dim!=(700,900):notes.append('Dla dowodu zachowano format 700 × 900 px.')
            if kb is not None:
                if not 20<=kb<=20000:raise ValueError('Ustaw limit od 20 do 20 000 kB.')
                self.limit.setValue(min(20000 if school else 2500,math.floor(kb)))
        if self.c:
            if not re.search(r'\bnie (?:rozjas|przyciem|popraw|zmien)',q):
                if 'rozjas' in q:self.light.setValue(105)
                elif 'przyciem' in q:self.light.setValue(95)
                elif re.search('skoryguj|popraw swiat|auto.*jasn',q):
                    self.light.setValue(100);self.light.setValue(self.c.inspect()[0])
            notes.extend(self.c.inspect()[1][:2])
            if not school and (self.c.rect()[2]<492 or self.c.rect()[3]<633):notes.insert(0,'Za mała rozdzielczość kadru.')
            if re.search('tlo|retusz|wygladz',q):notes.append('Oryginalne tło i rysy zostały zachowane.')
            self.msg.setText(' '.join(notes+['Wskaż czubek głowy i brodę, aby dopasować kadr.']))
    def pick(self):
        name,_=QFileDialog.getOpenFileName(self,'Wczytaj zdjęcie','','Zdjęcia (*.png *.jpg *.jpeg *.webp *.avif *.heic *.heif *.bmp *.tiff)')
        if name:self.load_path(name)
    def load_path(self,path):self.set_image(quick.pic(path))
    def set_image(self,im):
        if im is not None:
            self.c=Crop(im);self.view.key=None;self.reset()
    def reset(self):
        self.need();self.view.cancel();self.zoom.setValue(100);self.light.setValue(100)
        self.c.x=self.c.im.width/2;self.c.y=self.c.im.height/2;self.refresh()
    def need(self):
        if not self.c:raise ValueError('Najpierw wybierz zdjęcie.')
    def start(self):
        self.need();self.view.cancel();self.view.mode=True;self.view.setCursor(Qt.CrossCursor)
        self.msg.setText('Kliknij czubek głowy. Klawisz Esc anuluje wskazywanie.')
    def refresh(self,*_):
        if self.c:
            c=self.c;c.w=self.width_px.value();c.h=self.height_px.value();c.zoom=self.zoom.value()/100;c.light=self.light.value()
            _,_,w,h=c.rect();self.scale.setText(f'{c.zoom:.2f}×')
            self.msg.setText('Za mała rozdzielczość. Zmniejsz zbliżenie lub wybierz większy plik.' if (not self.kind.currentIndex() and (w<492 or h<633)) else f'Kadr źródłowy {round(w)} × {round(h)} px. Sprawdź położenie głowy.')
        self.dims.setText('35 × 45 mm' if not self.kind.currentIndex() else 'Legitymacja')
        self.view.update()
    def check(self):
        self.need();value,warn=self.c.inspect()
        note=' '.join(warn) or 'Sprawdź ręcznie oczy, kontury i cienie.'
        if self.light.value()==100 and abs(value-100)>2 and confirm(self,note+f'\n\nUstawić jasność na {value}%?'):
            self.light.setValue(value)
        self.msg.setText('Ocena orientacyjna. '+note)
    def export_jpg(self):
        self.need();p=save(self,'Zdjęcie do dokumentu','.jpg',self.c.jpg(not self.kind.currentIndex(),self.limit.value()*1000))
        if p:self.msg.setText('Zapisano JPG • '+str(p))
    def export_pdf(self):
        self.need();p=save(self,'Odbitki 10x15','.pdf',self.c.sheet())
        if p:self.msg.setText('Zapisano PDF • '+str(p))
    def closeEvent(self,event):
        self.c=None;self.view.key=None;self.view.px=None;super().closeEvent(event)

