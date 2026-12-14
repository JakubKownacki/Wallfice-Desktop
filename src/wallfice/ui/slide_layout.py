"""PowerPoint drawing coordinates are EMUs. The editor uses points."""
import math
from PySide6.QtCore import Qt,QRectF,QPointF
from PySide6.QtGui import QPen,QColor,QFont
from PySide6.QtWidgets import QInputDialog
from pptx.enum.chart import XL_CHART_TYPE as Types
from pptx.enum.shapes import MSO_SHAPE_TYPE as Kind
from pptx.util import Pt
from pptx.oxml.ns import qn
from wallfice.office import decks

COLORS=['#097565','#4366c0','#cb6228','#9360bd','#208eb5','#ba4268','#966928','#4b5c77']
def label(p,r,t,flags=Qt.AlignLeft|Qt.AlignVCenter):
    p.setPen(QColor('#193444'));p.drawText(r,flags,p.fontMetrics().elidedText(str(t),Qt.ElideRight,max(1,int(r.width()-3))))
def numeric(v):return f'{v:,.2f}'.replace(',',' ').replace('.',',')

def pies(p,r,chart,rows,cats):
    if len(rows)>1:raise ValueError("Koło wymaga jednej serii.")
    from .slides import fill_color
    vals=[abs(v or 0) for v in rows[0][1]]
    total=sum(vals)
    if not total:raise ValueError("Suma wartości wykresu jest zerowa.")
    d=min(r.width()*.56,r.height()*.91)
    disk=QRectF(r.x()+4,r.center().y()-d/2,d,d)
    step=min(34,r.height()/len(cats))
    font=QFont('Arial');font.setPixelSize(max(7,min(15,int(step*.58))));p.setFont(font)
    angle=90*16
    for i,(cat,v) in enumerate(zip(cats,vals)):
        color=fill_color(chart.series[0].points[i].format.fill,COLORS[i%len(COLORS)])
        span=round(360*16*v/total)
        p.setPen(QPen(Qt.white,1));p.setBrush(color)
        if span:p.drawPie(disk,angle,-span)
        angle-=span
        x=disk.right()+14;y=r.center().y()-step*len(cats)/2+step*i
        p.fillRect(QRectF(x,y+step*.3,step*.4,step*.4),color)
        label(p,QRectF(x+step*.65,y,r.right()-x-step*.65,step),f"{cat}   {v:g}   {v/total:.0%}")
    if chart.chart_type==Types.DOUGHNUT:
        p.setBrush(Qt.white);p.setPen(Qt.NoPen);p.drawEllipse(disk.center(),d*.26,d*.26)

def bars(p,r,chart,rows,cats):
    from .slides import fill_color
    values=[v for title,vs in rows for v in vs if v is not None]+[0]
    lo,hi=min(values),max(values)
    gap=min(120,r.width()*.23)
    step=(r.height()-26)/len(cats)
    col=step/max(1,len(rows))
    f=QFont('Arial');f.setPixelSize(max(6,min(13,int(col*.63))));p.setFont(f)
    unit=(r.width()-gap-78)/max(1e-8,hi-lo)
    x=r.left()+gap+35-lo*unit
    for i,cat in enumerate(cats):
        top=r.top()+25+i*step
        label(p,QRectF(r.x(),top,gap-2,step),cat)
        for j,(name,vs) in enumerate(rows):
            color=fill_color(chart.series[j].format.fill,COLORS[j%len(COLORS)])
            v=vs[i]
            if i==0:
                w=r.width()/len(rows);left=r.x()+w*j
                p.fillRect(QRectF(left,r.top()+6,10,10),color)
                label(p,QRectF(left+15,r.top(),w-18,22),name)
            if v is None:continue
            y=top+j*col;delta=v*unit
            p.fillRect(QRectF(x+min(0,delta),y+col*.15,abs(delta),col*.7),color)
            label(p,QRectF(x+delta+(3 if v>=0 else -53),y,52,col),f'{v:g}')

def table_view(p,r,table):
    from .slides import fill_color
    xs=[r.left()];ys=[r.top()]
    widths=[col.width for col in table.columns];heights=[row.height for row in table.rows]
    for v in widths:xs.append(xs[-1]+v*r.width()/max(1,sum(widths)))
    for v in heights:ys.append(ys[-1]+v*r.height()/max(1,sum(heights)))
    for a,row in enumerate(table.rows):
        for b,cell in enumerate(row.cells):
            if cell.is_spanned:continue
            rect=QRectF(QPointF(xs[b],ys[a]),QPointF(xs[b+cell.span_width],ys[a+cell.span_height]))
            header=table.first_row and a==0
            bg=fill_color(cell.fill,'#145e66' if header else '#eff6f6' if a%2 else '#ffffff')
            p.fillRect(rect,bg);p.setBrush(Qt.NoBrush);p.setPen(QPen(QColor('#c6d6d9'),.8));p.drawRect(rect)
            text=rect.adjusted(6,2,-6,-2)
            f=QFont("Arial");size=min(18,max(7,int(text.height()*.55)));f.setBold(header);f.setPixelSize(size);p.setFont(f)
            while size>7 and p.fontMetrics().boundingRect(text.toRect(),Qt.TextWordWrap,cell.text).height()>text.height():
                size-=1;f.setPixelSize(size);p.setFont(f)
            p.setPen(Qt.white if bg.lightness()<127 else QColor('#153946'))
            p.drawText(text,Qt.AlignVCenter|Qt.TextWordWrap,cell.text)

def group_transform(group):
    xfrm=group._element.grpSpPr.xfrm
    if xfrm is None or xfrm.chOff is None or xfrm.chExt is None:raise ValueError("Brak współrzędnych grupy.")
    if xfrm.get('flipH') in ('true','1') or xfrm.get('flipV') in ('true','1'):raise ValueError("Grupa ma odbicie lustrzane.")
    sx=group.width/max(1,xfrm.chExt.cx);sy=group.height/max(1,xfrm.chExt.cy)
    return (group.left-xfrm.chOff.x*sx)/12700,(group.top-xfrm.chOff.y*sy)/12700,sx,sy

def group(e,separate=False):
    from .slide_studio import selected
    if separate:
        g=e.shape
        if g is None or g.shape_type!=Kind.GROUP:raise ValueError('Wskaż grupę obiektów.')
        if g.rotation:raise ValueError('Przed rozgrupowaniem ustaw obrót grupy na 0°.')
        dx,dy,sx,sy=group_transform(g);tree=g._element.getparent();idx=tree.index(g._element)
        children=list(g.shapes)
        if not children:raise ValueError("Grupa jest pusta.")
        for n,s in enumerate(children):
            s.left=int(s.left*sx+Pt(dx));s.top=int(s.top*sy+Pt(dy))
            s.width=int(s.width*sx);s.height=int(s.height*sy)
            tree.insert(idx+n,s._element)
        tree.remove(g._element)
        first=e.selected;e.select(first);e.multi=set(range(first,first+len(children)))
    else:
        items=selected(e)
        if len(items)<2:raise ValueError("Zaznacz co najmniej dwa obiekty przytrzymując Ctrl.")
        if any(s.is_placeholder for s in items):raise ValueError("Pola układu nie mogą być grupowane.")
        e.slide.shapes.add_group_shape(items)
        e.select(len(e.slide.shapes)-1)
    e.persist()

def diagram(e,mode):
    value,ok=QInputDialog.getMultiLineText(e,"Schemat","Wpisz 2–6 podpisów, po jednym w wierszu. Pierwszy to tytuł hierarchii." if mode=="tree" else "Wpisz 2–6 etapów, po jednym w wierszu.",
        "Zespół\nProjekt\nRealizacja\nKontrola" if mode=="tree" else "Pomysł\nPlan\nRealizacja\nOcena")
    if not ok:return
    items=[t.strip() for t in value.splitlines() if t.strip()]
    if not 2<=len(items)<=6:raise ValueError("Wpisz od 2 do 6 podpisów.")
    w,h=e.size_pts();sl=e.slide;added=[]
    def box(x,y,a,b,color):
        item=decks.box(sl,x,y,a,b,color.lstrip('#'))
        item.name='Schemat'
        added.append(item)
    def tile(x,y,a,b,t,color):
        box(x,y,a,b,color)
        added.append(decks.label(sl,x+8,y+3,a-16,b-6,t,18,'FFFFFF',True))
    if mode=='tree':
        stride=w*.9/(len(items)-1)
        box(w*.5-1,h*.36,2,h*.14,'629293')
        if len(items)>2:box(w*.05+stride/2,h*.49,stride*(len(items)-2),2,'629293')
        tile(w*.33,h*.24,w*.34,h*.14,items[0],'183950')
        for i,t in enumerate(items[1:]):
            x=w*.05+stride*i
            box(x+stride*.5,h*.49,2,h*.12,'629293')
            tile(x+5,h*.6,stride-10,h*.16,t,COLORS[i])
    else:
        stride=w*.9/len(items);box(w*.06,h*.5,w*.88,3,'7A9C9C')
        for i,t in enumerate(items):
            x=w*.05+stride*i
            tile(x+6,h*.405,stride-12,h*.2,f'{i+1}. {t}',COLORS[i])
    sl.shapes.add_group_shape(added);e.select(len(sl.shapes)-1);e.persist()

def chart_insert(e,kind):
    from .slide_studio import chart
    chart(e,kind)

