"""Non-executable local representation of a generated website."""
from PySide6.QtCore import Qt, QRect, QRectF, QTimer
from PySide6.QtGui import QPainter, QFont, QColor, QFontMetrics, QPainterPath
from wallfice.office.site_art import design
from wallfice.office.site_composer import entries, headline


def paint(canvas):
    d = canvas.data
    v = design(d,canvas.palette)
    p = QPainter(canvas)
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    w = canvas.width()
    mobile = w<580
    gutter = max(18,int(w*.06),(w-1260)//2)
    inner = w-2*gutter
    gap = max(14,int(inner*.045))
    pics = canvas.images
    stack = mobile or v['stack'] or not pics
    shop = v['sale'] and 'offer' in d['_order']
    fg, bg, tone = v['fg'], v['bg'], v['highlight']
    pad = max(25,int(inner*.05))

    def rect(x,y,width,height,color,radius=0):
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(color))
        p.drawRoundedRect(int(x),int(y),int(width),int(height),radius,radius)

    def label(value,x,y,space,sz=15,color=fg,bold=False,display=False,center=False):
        if not value:
            return y
        font = QFont('Georgia' if v['serif'] and display else 'Segoe UI')
        font.setPixelSize(int(sz))
        font.setBold(bold or display)
        font.setItalic(bool(display and v['editorial'] and sz>=30))
        p.setFont(font)
        p.setPen(QColor(color))
        flags = Qt.TextWordWrap | Qt.AlignTop
        if any(QFontMetrics(font).horizontalAdvance(word)>space for word in value.split()):
            flags |= Qt.TextWrapAnywhere
        flags |= Qt.AlignHCenter if center else Qt.AlignLeft
        space = max(10,int(space))
        size = QFontMetrics(font).boundingRect(QRect(0,0,space-3,6000),flags,value)
        p.drawText(QRect(int(x),int(y),space,size.height()+3),flags,value)
        return y+size.height()

    def photo(index,x,y,width,height,arch=False):
        if index>=len(pics) or pics[index].isNull():
            return
        pix = pics[index]
        p.save()
        path = QPainterPath()
        if arch:
            path.moveTo(x,y+height)
            path.lineTo(x,y+height*.24)
            path.cubicTo(x,y-height*.075,x+width,y-height*.075,x+width,y+height*.24)
            path.lineTo(x+width,y+height)
            path.closeSubpath()
        else:
            path.addRoundedRect(QRectF(x,y,width,height),v['radius'],v['radius'])
        p.setClipPath(path)
        scale = max(width/pix.width(),height/pix.height())
        sw,sh = width/scale,height/scale
        p.drawPixmap(QRectF(x,y,width,height),pix,QRectF((pix.width()-sw)/2,(pix.height()-sh)/2,sw,sh))
        p.restore()
        if arch:
            p.setBrush(Qt.NoBrush)
            p.setPen(QColor(tone))
            p.drawPath(path)

    def button(text,x,y,width,center=False):
        length=min(int(width),max(132,9*len(text)+28))
        if center:
            x+=(width-length)//2
        rect(x,y,length,41,v['accent'],9)
        label(text,x+3,y+11,length-6,13,v['button'],True,center=True)
        return y+41

    p.fillRect(canvas.rect(),QColor(bg))
    header = label('✽  '+d['brand'],gutter,17,inner-(103 if shop else 0),19 if mobile else 23,fg,display=True)
    if shop:
        rect(w-gutter-90,13,90,35,v['panel'],9)
        label('Koszyk   0',w-gutter-90,22,90,13,fg,True,center=True)
    header = max(header+19,62)
    rect(0,header,w,1,v['rule'])
    lead = inner if stack else int(inner*v['ratio']/100)
    width = inner if stack else inner-gap-lead
    ih = int(width*(.66 if mobile else .34 if stack else .96 if v['editorial'] else .77))
    mirror = not stack and v['mirror']
    x = w-gutter-lead if mirror else gutter
    center = v['center'] and stack
    scale = min(v['size'],max(29,round(w*(.088 if mobile else .051))))
    def intro(y):
        if d['tag']:
            y = label('✳   '+d['tag'].upper(),x,y,lead,12,tone,True,center=center)+15
        for i,line in enumerate(headline(d['line'])):
            y = label(line,x,y,lead,scale,tone if i else fg,display=True,center=center)
        y = label(d['intro'],x,y+14,lead,15 if w<930 else 18,center=center)
        if 'offer' in d['_order'] or d['weburl'] or d['usburl'] or canvas.mail or d['phone']:
            call = 'Pobierz' if d['weburl'] else 'Zobacz produkty' if shop else 'Zobacz więcej'
            y = button(call+'   ↓',x,y+22,lead,center)
        return y
    start=header+pad
    p.save()
    p.setClipRect(0,0,0,0)
    th=intro(start)-start
    p.restore()
    end=intro(start if stack else start+max(0,(ih-th)//2))
    if pics:
        top=end+22 if stack else start+max(0,(th-ih)//2)
        photo(0,gutter if mirror or stack else w-gutter-width,top,width,ih,v['arch'] and not v['stack'])
        end=max(end,top+ih)
    y=end+pad
    cards = entries(d)
    if shop and cards and not mobile:
        rect(0,y,w,54,v['panel'])
        cw=inner//min(3,len(cards))
        for i,(name,_,_) in enumerate(cards[:3]):
            label('✦  '+name[:27],gutter+cw*i,y+15,cw,13,tone,True,center=True)
        y+=54

    for key in d['_order']:
        if key=='offer' and cards:
            y=label(d['heading'],gutter,y+pad,inner,min(46,max(28,scale*.64)),display=True)+23
            count=1 if mobile or (not shop and (v['editorial'] or v['seed']%2==1)) else min(len(cards),3)
            cw=(inner-18*(count-1))//count
            for row in range(0,len(cards),count):
                bottom=y
                for shift,(name,desc,price) in enumerate(cards[row:row+count]):
                    i=row+shift
                    cx=gutter+shift*(cw+18)
                    cy=y
                    if i+1<len(pics) and (shop or not d['_photos']):
                        photo(i+1,cx,cy,cw,int(cw*.7))
                        cy+=int(cw*.7)+14
                    else:
                        rect(cx,cy,cw,1,v['rule'])
                        cy=label(f'{i+1:02d}',cx,cy+10,cw,13,tone,True)+10
                    cy=label(name,cx,cy,cw,22,display=True)
                    if desc: cy=label(desc,cx,cy+8,cw,14)
                    if price: cy=label(price,cx,cy+8,cw,15,tone,True)
                    if shop: cy=button('Dodaj do koszyka',cx,cy+15,cw)
                    bottom=max(bottom,cy)
                y=bottom+22
        if key=='story' and d['about']:
            y=label(d['storytitle'],gutter,y+pad,inner,27,display=True)
            y=label(d['about'],gutter,y+10,inner)
        if key=='gallery' and len(pics)>1:
            cw=inner//(len(pics)-1)
            for i in range(1,len(pics)):
                photo(i,gutter+(i-1)*cw,y+18,cw-8,int(.66*cw))
            y+=int(.66*cw)+30
        if key=='questions':
            for i in ('1','2'):
                if d['faq'+i]:
                    y=label(d['faq'+i],gutter,y+22,inner,16,fg,True)+10
    rect(0,y+14,w,1,v['rule'])
    y=label('  ·  '.join(v for v in (d['brand'],canvas.mail,d['phone'],d['location'],d['hours']) if v),
            gutter,y+42,inner,15,fg,True)+32
    p.end()
    if canvas.minimumHeight()!=y:
        QTimer.singleShot(0,canvas,lambda:canvas.setMinimumHeight(y))
