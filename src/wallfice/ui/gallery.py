"""Read-only local photo and comic browser with bounded, single-frame decoding."""
from io import BytesIO
from pathlib import Path
import re
from zipfile import ZipFile
from PIL import Image,ImageOps
from PySide6.QtCore import Qt,QTimer,QSize
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QFileDialog,QLabel,QListWidget,
    QPlainTextEdit,QScrollArea,QApplication,QLineEdit,QDialogButtonBox)
from PySide6.QtGui import QKeySequence,QShortcut,QPixmap
from wallfice.office import quick
from .dom_widgets import row,label,btn,combo,num,guarded,save,STYLE
from .design.theme import bind,fit

SUFFIXES=quick.PHOTOS|{'.gif','.ico','.ppm','.pgm','.tga','.pcx'}

def natural(v):
    return [int(a) if i%2 else a.casefold() for i,a in enumerate(re.split('([0-9]{1,14})',v))]

def members(path):
    if path.stat().st_size>1024**3:raise ValueError('Limit archiwum wynosi 1 GB.')
    with ZipFile(path) as z:
        if len(z.filelist)>10000:raise ValueError('Zbyt wiele wpisów w archiwum.')
        return [(path,a.filename,a.file_size) for a in z.infolist()
                if not a.is_dir() and Path(a.filename).suffix.lower() in SUFFIXES and
                0<a.file_size<=64<<20 and not a.flag_bits&1]

def decode(entry,index=0):
    path,name,length=entry
    if length>64<<20:raise ValueError('Maksymalnie 64 MB na obraz.')
    src=path
    if name:
        with ZipFile(path) as z,z.open(name) as f:
            src=BytesIO(f.read((64<<20)+1))
            if src.getbuffer().nbytes!=length:raise ValueError('Zmienione archiwum.')
    if Path(name or path).suffix.lower() in ('.heic','.heif'):
        import pillow_heif
        pillow_heif.register_heif_opener(thumbnails=False)
    with Image.open(src,formats=['JPEG','PNG','GIF','WEBP','TIFF','BMP','AVIF','HEIF','ICO','PPM','PCX','TGA']) as im:
        if im.width*im.height>55000000:raise ValueError('Limit wynosi 55 megapikseli.')
        if not 0<=index<500:raise ValueError('Limit podglądu to 500 klatek.')
        im.seek(index)
        if im.width*im.height>55000000:raise ValueError('Zbyt duża klatka.')
        ex=im.getexif()
        details=[f'{im.format}   ·   {im.width} × {im.height} px',f'{length:,} B   ·   {im.mode}']
        for k,t in [(271,'Producent'),(272,'Aparat'),(306,'Data'),(315,'Autor'),(274,'Orientacja'),(305,'Program')]:
            if k in ex:details.append(t+'   '+str(ex[k])[:180])
        if 34665 in ex:
            meta=ex.get_ifd(34665)
            for k,t in [(36867,'Wykonano'),(33434,'Czas'),(33437,'Przysłona'),(34855,'ISO'),(37386,'Ogniskowa')]:
                if k in meta:details.append(t+'   '+str(meta[k])[:80])
        if 34853 in ex:
            gps=ex.get_ifd(34853)
            for k in (2,4):
                if k in gps:
                    d,m,s=gps[k]
                    details.append(f'GPS   {float(d)+float(m)/60+float(s)/3600:.6f} {gps.get(k-1,"")}')
        info='\n'.join(details)
        im.thumbnail((3000,3000))
        out=ImageOps.exif_transpose(im).convert('RGBA')
        out.info.clear()
        return out,info

def variants(parent):
    d=QDialog(parent)
    d.setWindowTitle('Seria do internetu')
    lay=QVBoxLayout(d)
    lay.addWidget(label('Dłuższy bok w pikselach · do 7 wersji na zdjęcie','title'))
    widths=QLineEdit('320, 640, 960, 1280, 1920')
    lay.addWidget(widths)
    fmt=combo(['WEBP','JPEG','PNG'])
    quality=num(15,100,86,'%')
    aspect=combo(['Pełny kadr','1:1','4:5','3:2','16:9','9:16','4:3'])
    lay.addLayout(row(fmt,quality,aspect))
    lay.addWidget(label('Kadr od środka, bez powiększania i bez metadanych. Jakość dotyczy JPEG i WebP.','mini',True))
    buttons=QDialogButtonBox(QDialogButtonBox.Ok|QDialogButtonBox.Cancel)
    buttons.accepted.connect(d.accept)
    buttons.rejected.connect(d.reject)
    lay.addWidget(buttons)
    if not d.exec():return
    sizes=sorted(set(int(v) for v in re.split(r'[,;\s]+',widths.text().strip()) if v))
    if not 1<=len(sizes)<=7 or min(sizes)<32 or max(sizes)>8192:raise ValueError('Wpisz od 1 do 7 rozmiarów z zakresu 32–8192.')
    ratio=None if not aspect.currentIndex() else tuple(map(int,aspect.currentText().split(':')))
    return fmt.currentText(),quality.value(),sizes,ratio

def copies(im,settings):
    fmt,q,sizes,ratio=settings
    if ratio:im=crop(im,ratio)
    if fmt=='JPEG':im=quick.white(im)
    prev=None
    for edge in sizes:
        if prev==max(im.size):break
        variant=im.copy()
        variant.thumbnail((edge,edge),Image.Resampling.LANCZOS)
        prev=max(variant.size)
        yield prev,quick.encode(variant,fmt,**({} if fmt=='PNG' else {'quality':q}))

def crop(im,ratio):
    x,y=ratio
    scale=min(im.width/x,im.height/y)
    return ImageOps.fit(im,(max(1,round(scale*x)),max(1,round(scale*y))),method=Image.Resampling.LANCZOS)

class Gallery(QDialog):
    def __init__(self,parent):
        super().__init__(parent)
        self.owner=parent
        self.setWindowTitle('Galeria   /   Wallfice')
        fit(self,1100,740)
        bind(self,STYLE)
        self.entries=[]
        self.image=None
        self.frame=0
        self.timer=QTimer(self)
        self.timer.timeout.connect(lambda:self.step(1))
        lay=QVBoxLayout(self)
        self.order=combo(['Nazwa  A–Z','Nazwa  Z–A','Największe','Najnowsze'])
        self.order.currentIndexChanged.connect(self.sort)
        self.play=btn('Pokaz',self.showtime)
        self.speed=num(1,60,4,' s')
        self.speed.valueChanged.connect(lambda n:self.timer.setInterval(n*1000))
        lay.addLayout(row(btn('Folder',self.folder),btn('ZIP / CBZ',self.archive),self.order,
                          None,btn('‹',lambda:self.step(-1)),self.play,self.speed,
                          btn('›',lambda:self.step(1)),btn('Pełny ekran',self.full)))
        base=QHBoxLayout()
        lay.addLayout(base,1)
        self.list=QListWidget()
        self.list.setMaximumWidth(229)
        self.list.currentRowChanged.connect(self.display)
        base.addWidget(self.list)
        self.area=QScrollArea()
        self.area.setAlignment(Qt.AlignCenter)
        self.canvas=QLabel()
        self.area.setWidget(self.canvas)
        self.area.setStyleSheet('background:#151D29;border:0')
        base.addWidget(self.area,1)
        self.info=QPlainTextEdit()
        self.info.setReadOnly(True)
        self.info.setMaximumWidth(228)
        self.info.hide()
        base.addWidget(self.info)
        self.state=label('Otwórz folder lub album. Strzałki zmieniają zdjęcia, F11 przełącza pełny ekran.','mini',True)
        self.state.setTextFormat(Qt.PlainText)
        lay.addWidget(self.state)
        self.zoom=combo(['Dopasuj','Komiks · szerokość','50%','100%','150%','200%'])
        self.zoom.currentIndexChanged.connect(self.draw)
        lay.addLayout(row(self.zoom,btn('EXIF / GPS',self.metadata),btn('Klatka ‹',lambda:self.advance(-1)),
                          btn('Klatka ›',lambda:self.advance(1)),None,btn('Kopiuj',self.copy),
                          btn('Zapisz widok',self.write),btn('Edytuj oryginał',self.edit,role='go')))
        for key,fn in [('F11',self.full),('Space',self.showtime),('Right',lambda:self.step(1)),
                       ('Left',lambda:self.step(-1)),('Ctrl+C',self.copy)]:
            QShortcut(QKeySequence(key),self,activated=guarded(self,fn))
        self.entries=[(p,'',p.stat().st_size) for p in parent.states if p.is_file()]
        self.sort()
        if parent.path:
            for i,(p,_,_) in enumerate(self.entries):
                if p==parent.path:self.list.setCurrentRow(i)

    def metadata(self):
        self.info.setVisible(self.info.isHidden())
        QTimer.singleShot(0,self.draw)

    def folder(self):
        path=QFileDialog.getExistingDirectory(self,'Wybierz folder ze zdjęciami')
        if not path:return
        self.entries=[(p,'',p.stat().st_size) for p in Path(path).iterdir()
                      if p.suffix.lower() in SUFFIXES and not p.is_symlink() and p.is_file()][:10000]
        self.sort()

    def archive(self):
        file=QFileDialog.getOpenFileName(self,'Otwórz album','','Albumy (*.cbz *.zip)')[0]
        if file:
            self.entries=members(Path(file))
            self.sort()

    def sort(self,*_):
        if not hasattr(self,'list'):return
        idx=self.order.currentIndex()
        self.list.clear()
        self.image=None
        self.canvas.clear()
        self.info.clear()
        self.entries.sort(key=lambda t:natural(t[1] or t[0].name) if idx<2 else t[2] if idx==2 else t[0].stat().st_mtime,reverse=idx>0)
        self.list.addItems([n or p.name for p,n,_ in self.entries])
        if self.entries:self.list.setCurrentRow(0)
        else:self.state.setText('Wybierz folder lub archiwum z obsługiwanymi obrazami.')

    def display(self,i,frame=0):
        if i<0:return
        try:image,info=decode(self.entries[i],frame)
        except Exception as exc:
            if not frame:
                self.image=None
                self.canvas.clear()
                self.info.clear()
            self.state.setText('Brak klatki lub nieobsługiwany obraz. '+str(exc)[:155])
            return
        self.image,self.frame=image,frame
        self.info.setPlainText(info)
        self.state.setText(f'{i+1} / {len(self.entries)}    ·    Klatka {frame+1}    ·    '+info.splitlines()[0]+'    ·    Podgląd do 3000 px')
        self.draw()
        self.area.verticalScrollBar().setValue(0)

    def advance(self,n):self.display(self.list.currentRow(),max(0,self.frame+n))
    def step(self,n):
        if self.entries:self.list.setCurrentRow((self.list.currentRow()+n)%len(self.entries))
    def full(self):
        if self.isFullScreen():self.showNormal();self.list.show()
        else:self.list.hide();self.info.hide();self.showFullScreen()
    def showtime(self):
        if self.timer.isActive():self.timer.stop();self.play.setText('Pokaz')
        elif self.entries:self.timer.start(self.speed.value()*1000);self.play.setText('Pauza')
    def draw(self,*_):
        if not self.image:return
        w,h=self.image.size
        area=self.area.viewport()
        scale=min(4000/max(w,h),[min(area.width()/w,area.height()/h),max(1,area.width()-19)/w,.5,1,1.5,2][self.zoom.currentIndex()])
        pix=QPixmap.fromImage(self.image.toqimage())
        pix=pix.scaled(QSize(max(1,round(scale*w)),max(1,round(scale*h))),Qt.KeepAspectRatio,Qt.SmoothTransformation)
        self.canvas.setPixmap(pix)
        self.canvas.setFixedSize(pix.size())
    def resizeEvent(self,ev):
        super().resizeEvent(ev)
        self.draw()
    def copy(self):
        if self.image:QApplication.clipboard().setImage(self.image.toqimage())
    def write(self):
        if self.image:save(self,'Widok','.png',quick.encode(self.image))
    def edit(self):
        if not self.image:return
        p,name,_=self.entries[self.list.currentRow()]
        if name or p.suffix.lower() not in quick.PHOTOS or self.frame:
            raise ValueError('Najpierw zapisz widok jako PNG i otwórz go w edytorze.')
        self.owner.add([p])
        self.accept()
