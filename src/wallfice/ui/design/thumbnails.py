"""Small previews for the dashboard. No network, macros, document layout engine or disk cache."""
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile
from PySide6.QtCore import Qt, QObject, Signal, QRunnable, QBuffer, QIODevice, QSize, QRect
from PySide6.QtGui import QImage, QImageReader, QIcon, QPixmap, QPainter, QColor, QFont

MAX_FILE = 8 * 1024 * 1024
MAX_PART = 512 * 1024
KINDS = {'jpg','jpeg','png','webp','docx','pptx','xlsx','txt','md'}


def picture(raw):
    buf=QBuffer()
    buf.setData(raw)
    buf.open(QIODevice.ReadOnly)
    reader=QImageReader(buf)
    if bytes(reader.format()) not in (b'png',b'jpeg',b'webp'):
        return QImage()
    size=reader.size()
    if size.isEmpty() or max(size.width(),size.height())>10000 or size.width()*size.height()>12000000:
        return QImage()
    reader.setAutoTransform(True)
    reader.setScaledSize(size.scaled(112,72,Qt.KeepAspectRatio))
    return reader.read()


def excerpt(raw,kind):
    if kind in ('txt','md'):
        return raw[:500].decode('utf-8-sig',errors='replace')
    from lxml import etree
    part={'docx':'word/document.xml','xlsx':'xl/sharedStrings.xml','pptx':'ppt/slides/slide1.xml'}[kind]
    with ZipFile(BytesIO(raw)) as z:
        if part not in z.namelist() and kind=='xlsx':
            part='xl/worksheets/sheet1.xml'
        info=z.getinfo(part)
        if info.file_size>MAX_PART or info.flag_bits & 1:
            return ''
        root=etree.fromstring(z.read(info),etree.XMLParser(resolve_entities=False,no_network=True,load_dtd=False))
        return ' '.join((node.text or '')[:60] for node in root.iter('{*}t','{*}v'))[:450]


class Result(QObject):
    ready=Signal(int,int,object)


class Read(QRunnable):
    def __init__(self,result,revision,index,kind,source):
        super().__init__()
        self.result,self.revision,self.index,self.kind,self.source=result,revision,index,kind,source

    def run(self):
        try:
            raw=self.source
            if isinstance(raw,Path):
                if raw.is_symlink() or not raw.is_file() or raw.stat().st_size>MAX_FILE:
                    return
                with raw.open('rb') as f:
                    raw=f.read(MAX_FILE+1)
            if not raw or len(raw)>MAX_FILE:
                return
            value=picture(raw) if self.kind in ('jpg','jpeg','png','webp') else excerpt(raw,self.kind)
            self.result.ready.emit(self.revision,self.index,value)
        except Exception:
            # Missing, encrypted, unsupported or damaged files retain their type icon.
            return


def page(text,kind):
    pm=QPixmap(112,72)
    pm.fill(QColor('#ffffff'))
    painter=QPainter(pm)
    try:
        painter.setPen(QColor('#c0cddd'))
        painter.drawRect(0,0,111,71)
        painter.fillRect(1,1,110,5,QColor({'xlsx':'#168664','pptx':'#ce572d'}.get(kind,'#2464d8')))
        painter.setPen(QColor('#172c49'))
        font=QFont('Segoe UI')
        font.setPixelSize(13)
        painter.setFont(font)
        painter.drawText(QRect(6,9,100,58),Qt.TextWordWrap|Qt.TextWrapAnywhere,text)
    finally:
        painter.end()
    return pm


def site_preview(studio):
    import base64
    from wallfice.office import hub
    payload=''
    if not studio.manual_change:
        canvas=studio.designer.canvas
        region=QRect(0,0,canvas.width(),min(canvas.height(),int(canvas.width()*.6)))
        thumb=canvas.grab(region).scaled(168,100,Qt.KeepAspectRatio,Qt.SmoothTransformation)
        buffer=QBuffer()
        buffer.open(QIODevice.WriteOnly)
        if thumb.save(buffer,'PNG'):
            payload=base64.b64encode(buffer.data()).decode('ascii')
    hub.put(studio.s.store,studio.workspace_id,'site_last_preview',payload)


def site_icon(store,button,project=0):
    import base64
    from wallfice.office import hub
    from .icons import paper
    raw=hub.get(store,project,'site_last_preview','')
    pm=QPixmap()
    try:
        if raw and len(raw)<140000:
            pm.loadFromData(base64.b64decode(raw,validate=True),'PNG')
    except ValueError:
        pass
    button.setIcon(QIcon(pm) if not pm.isNull() else paper('docx'))
    button.setIconSize(QSize(62,37) if not pm.isNull() else QSize(20,20))
