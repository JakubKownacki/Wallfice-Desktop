"""One local decoder for the preview. All picture coordinates exclude letterboxing."""
from contextlib import ExitStack
from PySide6.QtCore import Qt, QRectF, Signal
from PySide6.QtGui import QImage, QPainter, QColor
from PySide6.QtWidgets import QWidget, QSizePolicy
from ...office import dom_media


class Frames:
    def __init__(self):
        self.stack = ExitStack()
        self.path = None

    def close(self):
        self.stack.close()
        self.path = self.frame = self.iterator = self.picture = None
        self.key = None

    def read(self, path, ms, max_height=720):
        import av
        if path != self.path:
            self.close()
            handle = self.stack.enter_context(path.open('rb'))
            self.container = c = self.stack.enter_context(av.open(handle, options={'protocol_whitelist':'none'}))
            stream = c.streams.video[0]
            self.turn = dom_media.orientation(stream)
            self.base = c.start_time or 0
            self.path = path
            self.previous = -10000
        # Sequential playback does not reopen or seek the file for each frame.
        if self.iterator is None or ms < self.previous or ms-self.previous > 750:
            self.container.seek(self.base+int(ms*1000), backward=True)
            self.iterator = self.container.decode(video=0)
            self.frame = self.key = None
            self.when = -1
        self.previous = ms
        while self.frame is None or self.when < ms-0.1:
            f = next(self.iterator, None)
            if f is None:break
            self.frame = f
            self.when = (f.time-self.base/av.time_base)*1000 if f.pts is not None else ms
        f = self.frame
        if f is None:
            raise ValueError("Brak klatki w wybranym miejscu.")
        key=(id(f),self.when,max_height)
        if key==self.key:return self.picture
        flip = self.turn in (90,270)
        factor = min(1,max_height/(f.width if flip else f.height),1600/(f.height if flip else f.width))
        w,h = [max(2,int(n*factor)//2*2) for n in (f.width,f.height)]
        image = f.reformat(width=w,height=h,format='rgb24').to_image()
        self.picture=image.rotate(self.turn,expand=True) if self.turn else image
        self.key=key
        return self.picture


class Canvas(QWidget):
    moved = Signal(float,float)
    edit_requested = Signal()
    toggle_requested = Signal()
    drag_started = Signal()

    def __init__(self):
        super().__init__()
        self.setMinimumSize(265,170)
        self.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Expanding)
        self.setMouseTracking(True)
        self.setAccessibleName("Podgląd filmu. Przeciągnij napis lub kliknij obraz, aby odtworzyć.")
        self.image = self.bounds = self.drag = None
        self.message = ""
        self.picture = QRectF()

    def display(self, image, text="", style=None, position=None, message=""):
        self.bounds = self.image = None
        self.message = message
        if image is not None:
            if text:
                image=image.copy()
                self.bounds=dom_media.stamp(image,text,style,position)
            self.image=QImage(image.tobytes(),image.width,image.height,image.width*3,QImage.Format_RGB888).copy()
        self.update()

    def paintEvent(self, event):
        p=QPainter(self)
        p.fillRect(self.rect(),QColor("#0c1e30"))
        if self.image is not None:
            w,h=self.image.width(),self.image.height()
            self.scale=min(self.width()/w,self.height()/h)
            a,b=w*self.scale,h*self.scale
            self.picture=QRectF((self.width()-a)/2,(self.height()-b)/2,a,b)
            p.setRenderHint(QPainter.SmoothPixmapTransform)
            p.drawImage(self.picture,self.image)
        elif self.message:
            p.setPen(QColor("#f5fbff"))
            p.drawText(self.rect().adjusted(14,8,-14,-8),Qt.AlignCenter|Qt.TextWordWrap,self.message)
        p.end()

    def hit(self, point):
        if not self.bounds or self.picture.isEmpty():return False
        x,y,r,b=self.bounds
        box=QRectF(self.picture.x()+x*self.scale,self.picture.y()+y*self.scale,
                   (r-x)*self.scale,(b-y)*self.scale)
        return box.adjusted(-8,-9,8,9).contains(point)

    def mousePressEvent(self,e):
        if e.button()!=Qt.LeftButton:return
        if self.hit(e.position()):
            self.drag_started.emit()
            x,y,r,b=self.bounds
            self.drag=(e.position(),(x+r)/2/self.image.width(),(y+b)/2/self.image.height())
            self.setCursor(Qt.ClosedHandCursor)
        else:self.toggle_requested.emit()

    def mouseMoveEvent(self,e):
        if self.drag is not None and not self.picture.isEmpty():
            origin,x,y=self.drag
            diff=e.position()-origin
            self.moved.emit(max(0,min(1,x+diff.x()/self.picture.width())),
                            max(0,min(1,y+diff.y()/self.picture.height())))
        else:
            self.setCursor(Qt.OpenHandCursor if self.hit(e.position()) else Qt.PointingHandCursor)

    def mouseReleaseEvent(self,e):
        if self.drag is not None:
            self.mouseMoveEvent(e)
            self.drag=None
            self.setCursor(Qt.OpenHandCursor)

    def mouseDoubleClickEvent(self,e):
        if self.hit(e.position()):
            self.drag=None
            self.edit_requested.emit()


def preview_sound(path, original, wav_path, background, cues, origin=0,gain=100):
    """Use the export mix and its ducking envelope without encoding video for playback."""
    from ...office import fala, voice
    import wave
    import numpy as np
    def stream(offset, stop):
        with wave.open(str(wav_path),'rb') as wav:
            if cues:
                wav.duck_cues=cues
                wav.duck_ends=[b for a,b in cues]
            pos=max(0,round((offset-origin)*voice.RATE))
            source=iter(fala.pcm(path,offset,volume=lambda:100,stop=stop,movie=True)) if original and background else iter(())
            while pos<wav.getnframes() and not stop():
                raw=next(source,None)
                if raw is None:raw=bytes(4*min(2048,wav.getnframes()-pos))
                samples=np.frombuffer(raw,'<i2').reshape(-1,2).astype('<f4')/32768
                if gain!=100:samples=(samples*(gain/100)).clip(-1,1)
                for ch in range(2):
                    data=voice.mix(samples[:,ch].tobytes(),wav,pos,background)
                    samples[:,ch]=np.frombuffer(data,'<f4')
                pos+=len(samples)
                yield (samples*32767).astype('<i2').tobytes()
    return stream
