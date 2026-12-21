"""Find visible changes in a local video. Do not invent actions for the author."""
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
import math
import tempfile
import shutil
import json


@dataclass
class Step:
    stamp: int
    picture: bytes
    text: str = ''

    @property
    def time(self):
        minutes,ms=divmod(self.stamp,60000)
        return f'{minutes:02}:{ms//1000:02}.{ms%1000:03}'


def detect(path,stop,progress,limit=12,read_text=False,narration=False):
    import av
    import numpy as np
    from . import personal, speech
    if not 2<=limit<=30:raise ValueError('Wybierz od 2 do 30 kadrów.')
    path=Path(path)
    def stamp():
        s=path.stat()
        return s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns
    initial=stamp()
    selected=[]
    with path.open('rb') as f,av.open(f,options={'protocol_whitelist':'none'}) as src:
        if not src.streams.video or not src.duration or not 0<src.duration<=av.time_base*3600:
            raise ValueError('Wybierz film o znanym czasie do jednej godziny.')
        seconds=src.duration/av.time_base
        video=src.streams.video[0]
        if video.codec_context.width*video.codec_context.height>16777216:raise ValueError('Zmniejsz obraz do rozdzielczości 4K.')
        if narration and not src.streams.audio:
            raise ValueError('Ten film nie ma ścieżki audio. Wyłącz korzystanie z wypowiedzi.')
        last=None
        first=None
        sample=0
        bucket=max(0.65,seconds/(limit*3))
        previous=-1
        for frame in src.decode(video=0):
            speech.check(stop)
            if frame.time is None:continue
            if first is None:first=frame.time
            t=frame.time-first
            if t<sample:continue
            sample=t+max(0.30,seconds/2400)
            percent=min(100,int(100*t/seconds))
            if previous!=percent:
                progress(f'Porównuję klatki  ·  {percent}%')
                previous=percent
            small=frame.reformat(width=96,height=54,format='gray').to_ndarray().astype(np.int16)
            score=float(np.mean(np.abs(small-last))) if last is not None else 999.
            last=small
            if score<1.6:continue
            slot=math.floor(t/bucket)
            if selected and selected[-1][1]==slot and selected[-1][0]>=score:continue
            img=frame.to_image()
            img.thumbnail((1440,900))
            buf=BytesIO()
            img.save(buf,format="JPEG",quality=89)
            if selected and selected[-1][1]==slot:selected.pop()
            selected.append((score,slot,Step(round(t*1000),buf.getvalue())))
            if len(selected)>limit:
                selected.pop(min(range(len(selected)),key=lambda i:selected[i][0]))
    steps=[x[2] for x in selected]
    if not steps:raise ValueError('Nie odczytano żadnej klatki.')
    if narration:
        lang,cues=speech.recognize(path,0,seconds,'auto',stop,progress)
        for i,step in enumerate(steps):
            end=steps[i+1].stamp if i+1<len(steps) else seconds*1000
            step.text=' '.join(c[lang] for c in cues if step.stamp<=c['a']<end)[:150]
    if read_text:
        with tempfile.TemporaryDirectory() as work:
            for i,step in enumerate(steps,1):
                speech.check(stop)
                progress(f'Odczyt tekstu z ekranu  ·  {i} z {len(steps)}')
                image=Path(work)/'Kadr.jpg'
                image.write_bytes(step.picture)
                text=' '.join(personal.text_from(image,stop).split())
                if text:step.text=(step.text+' '+text).strip()[:150]
    if initial!=stamp():raise ValueError('Nagranie zmieniło się podczas odczytu. Wskaż je ponownie.')
    return steps


def publish(steps,folder):
    """Produce matching PDF and editable slides. Reopen both before publishing."""
    from pptx import Presentation
    from pptx.util import Inches, Pt
    from pptx.dml.color import RGBColor
    from PySide6.QtGui import QPdfWriter,QPageSize,QPageLayout,QImage,QPainter,QFont,QColor
    from PySide6.QtCore import QRect,Qt
    from pypdf import PdfReader
    if not steps or len(steps)>30 or any(not x.text.strip() or len(x.text)>150 for x in steps):
        raise ValueError('Uzupełnij opis każdego wybranego kroku, maksymalnie 150 znaków.')
    path=Path(tempfile.mkdtemp(prefix='.kadry-',dir=folder))
    try:
        slides=Presentation()
        slides.slide_width=Inches(12)
        slides.slide_height=Inches(8)
        out=path/'Instrukcja.pdf'
        pdf=QPdfWriter(str(out))
        pdf.setPageSize(QPageSize(QPageSize.A4))
        pdf.setPageOrientation(QPageLayout.Landscape)
        pdf.setResolution(120)
        painter=QPainter(pdf)
        if not painter.isActive():raise ValueError('Brak dostępu do pliku PDF.')
        try:
            for i,step in enumerate(steps,1):
                title=f'KROK  {i:02} / {len(steps):02}      ·      {step.time}'
                slide=slides.slides.add_slide(slides.slide_layouts[6])
                for top,txt,size,color in [(.2,title,14,'006970'),(.60,step.text.strip(),17,'142338')]:
                    box=slide.shapes.add_textbox(Inches(.55),Inches(top),Inches(10.9),Inches(.38 if top<.5 else 1.05))
                    box.text_frame.word_wrap=True
                    para=box.text_frame.paragraphs[0]
                    para.text=txt
                    para.font.size=Pt(size)
                    para.font.bold=top<.5
                    para.font.color.rgb=RGBColor.from_string(color)
                img=QImage.fromData(step.picture)
                if img.isNull():raise ValueError('Nie można odczytać obrazu kroku.')
                scale=min(10.7/img.width(),6/img.height())
                w,h=img.width()*scale,img.height()*scale
                slide.shapes.add_picture(BytesIO(step.picture), Inches((12-w)/2), Inches(1.7+(6-h)/2),Inches(w),Inches(h))
                (path/f'Krok-{i:02}.jpg').write_bytes(step.picture)
                if i>1 and not pdf.newPage():raise ValueError('Nie można dodać strony PDF.')
                width,height=pdf.width(),pdf.height()
                painter.setPen(QColor('#006970'));painter.setFont(QFont('Segoe UI',12,600))
                painter.drawText(36,38,title)
                painter.setPen(QColor('#142338'));painter.setFont(QFont('Segoe UI',15))
                painter.drawText(QRect(36,54,width-72,118),Qt.TextWordWrap,step.text.strip())
                image=img.scaled(width-72,height-190,Qt.KeepAspectRatio,Qt.SmoothTransformation)
                painter.drawImage((width-image.width())//2,170,image)
        finally:
            painter.end()
            del painter,pdf
        deck=path/'Instrukcja.pptx'
        slides.save(deck)
        if len(Presentation(deck).slides)!=len(steps) or len(PdfReader(BytesIO(out.read_bytes())).pages)!=len(steps):
            raise ValueError('Liczba stron nie zgadza się z liczbą kroków.')
        (path/'Kroki.json').write_text(json.dumps([dict(czas_ms=s.stamp,opis=s.text) for s in steps],ensure_ascii=False,indent=2),'utf8')
        dest=path.with_name('Instrukcja-'+path.name.split('-',1)[1])
        if dest.exists():raise ValueError('Nazwa zajęta. Ponów zapis.')
        path.rename(dest)
        return dest
    except Exception:
        shutil.rmtree(path,ignore_errors=True)
        raise
