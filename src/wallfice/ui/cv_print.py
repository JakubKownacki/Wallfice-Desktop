"""One A4 layout for screen and searchable PDF. Independent, paginated columns."""
from PySide6.QtCore import Qt, QRectF, QPointF, QBuffer, QIODevice, QMarginsF
from PySide6.QtGui import (QColor, QFont, QPainter, QPolygonF, QImage, QPdfWriter, QPageSize,
                          QPainterPath, QTextLayout, QTextOption)
from wallfice.office.atelier import THEMES, CV, typeset
from .word_icons import glyph

ICONS=dict(contact='ContactRound',bio='FileText',skills='ListChecks',languages='MessagesSquare',
           jobs='BriefcaseBusiness',school='BookOpen',projects='PanelsTopLeft',consent='Check')

def font(size,bold=False,face='Segoe UI'):
    f=QFont(face)
    f.setBold(bold)
    f.setPixelSize(size)
    return f

def wrap(text,w,f):
    for line in text.splitlines():
        obj=QTextLayout(line.strip(),f)
        opt=QTextOption()
        opt.setWrapMode(QTextOption.WrapAtWordBoundaryOrAnywhere)
        obj.setTextOption(opt)
        obj.beginLayout()
        while True:
            l=obj.createLine()
            if not l.isValid():break
            l.setLineWidth(w)
            yield obj.text()[l.textStart():l.textStart()+l.textLength()]
        obj.endLayout()

class Book:
    def __init__(self,data,theme,photo=None,order=False):
        self.data,self.photo=data,photo
        self.ink,self.paper,self.accent,self.face,self.layout=THEMES[theme]
        self.pages=[[]]
        self.hits=[]
        self.top=(292,340,271,309)[self.layout]
        swapped=self.layout==2
        a,b=((696,241),(64,571)) if swapped else ((58,247),(365,566))
        self.column(*a,['bio','contact','skills','languages'],True)
        career=['school','jobs'] if order else ['jobs','school']
        self.column(*b,career+['projects','consent'],False)
        if len(self.pages)>20:raise ValueError('Skróć dokument do 20 stron.')

    def column(self,x,width,keys,side):
        page,y=0,self.top
        fg='FFFFFF' if side and self.layout==3 else self.ink
        def emit(*args):
            self.pages[page].append(args)
            if args[0]=='text':
                self.hits.append((page,QRectF(x,args[2]-4,width,36),key))
        def space(h):
            nonlocal page,y
            if y+h<=1340:return
            page+=1
            if page>=len(self.pages):self.pages.append([])
            y=144
        for key in keys:
            value=self.data.get(key,'').strip()
            if not value:continue
            space(123)
            emit('icon',x,y+3,key,fg)
            emit('text',x+41,y,CV[key],font(24,True,self.face),fg)
            y+=54
            dates=key in ('school','jobs')
            for entry in value.split('\n\n'):
                lines=entry.strip().splitlines()
                if not lines:continue
                dx=32 if dates else 0
                w=width-dx
                if dates:
                    space(74)
                    emit('dot',x+7,y+14,fg)
                    first=lines.pop(0).split('|')
                    for j,part in enumerate(first):
                        style=font(20 if j==1 else 19,j<2)
                        for line in wrap(part.strip(),w,style):
                            space(28)
                            emit('text',x+dx,y,line,style,fg)
                            y+=28
                    y+=7
                for item in lines:
                    style=font(15 if key=='consent' else 20)
                    for line in wrap(item,w,style):
                        space(30)
                        if dates:emit('bar',x+6,y,fg)
                        emit('text',x+dx,y,line,style,fg)
                        y+=30
                    y+=7 if side else 3
                y+=17 if dates else 6
            y+=34 if side else 28

    def draw(self,p,page):
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        ink,paper,accent,layout=self.ink,self.paper,self.accent,self.layout
        c=lambda a:QColor('#'+a)
        def rect(x,y,w,h,tint):p.fillRect(QRectF(x,y,w,h),c(tint))
        def poly(coords,tint):
            p.setBrush(c(tint));p.setPen(Qt.NoPen)
            p.drawPolygon(QPolygonF([QPointF(x,y) for x,y in coords]))
        def fitted(v,x,y,w,h,size,tint,bold=False,center=False):
            if not v:return
            p.setFont(typeset(v,self.face,size,w,h,bold,minimum=12))
            p.setPen(c(tint))
            p.drawText(QRectF(x,y,w,h),Qt.TextWordWrap|Qt.AlignVCenter|(Qt.AlignHCenter if center else Qt.AlignLeft),v)
        rect(0,0,1000,1414,'FFFFFF')
        name=self.data.get('name') or 'Imię i nazwisko'
        role=self.data.get('role','')
        if layout==3:rect(0,0,335,1414,ink)
        if layout==2:rect(668,0,332,1414,paper)
        if layout==1:
            rect(0,39,1000,10,accent)
            rect(0,1388,1000,26,accent)
            poly([(780,125),(855,0),(1000,0),(1000,125)],accent)
            poly([(873,110),(936,0),(1000,0),(1000,110)],ink)
            poly([(0,1414),(0,1338),(211,1338),(164,1414)],ink)
        else:rect(0,1395,1000,19,accent)
        if page:
            if layout!=3:fitted(name,57,25,760,77,32,'FFFFFF' if layout==3 else ink,True)
            if layout==3:fitted(name,57,22,248,82,27,'FFFFFF',True)
            rect(55,109,882,3,accent)
        else:
            if layout==0:
                rect(0,0,1000,249,ink);rect(63,244,183,10,accent)
            if layout==1:
                rect(0,100,1000,201,'E3E4E6')
                poly([(873,110),(936,0),(1000,0),(1000,110)],ink)
            if layout==2:rect(65,218,533,6,ink)
            if layout==3:rect(365,248,558,7,accent)
            px,py,d,tx,ty,tw=[(54,24,201,309,39,632),(39,68,263,360,104,550),
                              (703,28,220,63,29,559),(52,40,230,364,55,563)][layout]
            fg=paper if layout==0 else ink
            avatar=QRectF(px,py,d,d)
            self.avatar=avatar;self.role_y=ty+124
            p.save()
            clip=QPainterPath()
            if layout in (0,1):clip.addEllipse(avatar)
            else:clip.addRoundedRect(avatar,14,14)
            p.setClipPath(clip)
            rect(px,py,d,d,accent)
            if self.photo and not self.photo.isNull():
                pic=self.photo
                q=min(pic.width(),pic.height())
                p.drawImage(avatar,pic,QRectF((pic.width()-q)/2,(pic.height()-q)/2,q,q))
            else:
                initials=''.join(k[0] for k in name.split()[:2]).upper()
                fitted(initials,px,py,d,d,78,ink,True,True)
            p.restore()
            fitted(name,tx,ty,tw,124,62,fg,True)
            fitted(role,tx,ty+124,tw,60,27,fg)
        for obj in self.pages[page]:
            kind,x,y,*args=obj
            if kind=='text':
                line,f,fg=args
                p.setPen(c(fg));p.setFont(f)
                p.drawText(QPointF(x,y+p.fontMetrics().ascent()),line)
            elif kind=='icon':
                key,fg=args
                p.drawPixmap(QRectF(x,y,27,27),glyph(ICONS[key],'#'+fg).pixmap(64,64),QRectF())
            elif kind=='dot':
                p.setBrush(c(args[0]));p.setPen(Qt.NoPen)
                p.drawEllipse(QPointF(x,y),6,6)
            else:rect(x,y,2,30,args[0])
        fitted(f'{page+1:02}  /  {len(self.pages):02}',862,1344,89,40,15,ink,True)

    def image(self,page=0):
        out=QImage(1000,1414,QImage.Format_RGB32)
        p=QPainter(out)
        try:self.draw(p,page)
        finally:p.end()
        return out

    def pdf(self):
        buffer=QBuffer()
        buffer.open(QIODevice.WriteOnly)
        pdf=QPdfWriter(buffer)
        pdf.setPageSize(QPageSize(QPageSize.A4))
        pdf.setResolution(300)
        pdf.setPageMargins(QMarginsF(0,0,0,0))
        painter=QPainter(pdf)
        try:
            painter.scale(pdf.width()/1000,pdf.height()/1414)
            for i in range(len(self.pages)):
                if i and not pdf.newPage():raise ValueError('Błąd zapisu strony.')
                self.draw(painter,i)
        finally:painter.end()
        del pdf
        return bytes(buffer.data())
