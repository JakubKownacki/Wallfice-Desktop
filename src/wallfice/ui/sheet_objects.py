"""Worksheet drawing display, pointer interaction and native size controls."""
import math
from PySide6.QtCore import Qt,QPoint,QPointF,QRectF
from PySide6.QtGui import QImage,QPainter,QPen,QColor,QFont
from PySide6.QtWidgets import (QCheckBox,QDialog,QDialogButtonBox,QDoubleSpinBox,QFileDialog,QFormLayout)
from openpyxl.utils.cell import range_boundaries
from wallfice.sheets import drawing
from wallfice.sheets.book import parse,valid_addr
from wallfice.sheets.grid_actions import coord
from . import sheet_ribbon

EMU=drawing.EMU
CH='{'+drawing.C+'}'
COLORS=['#287950','#367cb1','#d18b36','#8061a5','#c2575e','#348d91']

def numbers(book,node,name):
    if node is None:
        return []
    ref=node.find('.//'+CH+'f')
    if ref is not None and ref.text and '!' in ref.text:
        sheet,area=ref.text.rsplit('!',1)
        sheet=sheet.strip("'").replace("''","'")
        if sheet in book.sheets:
            try:
                c,r,cc,rr=range_boundaries(area.replace('$',''))
                values=[]
                for i in range(r,rr+1):
                    for j in range(c,cc+1):
                        try:
                            values.append(book.value(sheet,coord(i,j)))
                        except (ValueError,ArithmeticError):
                            values.append(None)
                        if len(values)>=200:
                            return values
                return values
            except (TypeError,ValueError):
                pass
    return [v.text for v in node.findall('.//'+CH+'pt/'+CH+'v')[:200]]

def chart_image(item,book,name,width,height):
    root=parse(item.data)
    image=QImage(width,height,QImage.Format_ARGB32_Premultiplied)
    image.fill(Qt.white)
    p=QPainter(image)
    try:
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QColor('#d2dcd6'))
        p.drawRect(0,0,width-1,height-1)
        title=''.join(root.xpath('.//c:title//a:t/text()',namespaces={'c':drawing.C,'a':drawing.A}))
        plot=root.find('.//'+CH+'plotArea')
        chart=next((v for v in plot if v.tag in (CH+'barChart',CH+'lineChart',CH+'pieChart')),None) if plot is not None else None
        p.setPen(QColor('#263b33'))
        p.setFont(QFont('Calibri',10))
        p.drawText(QRectF(5,2,width-10,23),Qt.AlignCenter,title or 'Wykres')
        if chart is None:
            p.drawText(image.rect(),Qt.AlignCenter,'Brak podglądu tego typu wykresu')
            return image
        series=[]
        cats=[]
        legends=[]
        for ser in chart.findall(CH+'ser')[:12]:
            vals=[]
            for n in numbers(book,ser.find(CH+'val'),name):
                try:
                    v=float(n)
                    vals.append(v if math.isfinite(v) else None)
                except (TypeError,ValueError,OverflowError):
                    vals.append(None)
            if vals:
                series.append(vals)
                legends.append(str(next(iter(numbers(book,ser.find(CH+'tx'),name)), '') or ''))
                if not cats:
                    cats=numbers(book,ser.find(CH+'cat'),name)
        sampled=[n for s in series for n in s if n is not None]
        if not sampled:return image
        if chart.tag==CH+'pieChart':
            vals=[abs(n or 0) for n in series[0]]
            total=sum(vals)
            if total:
                start=0
                size=max(1,min(width-15,height-48))
                for i,v in enumerate(vals):
                    end=start+v*5760/total
                    p.setBrush(QColor(COLORS[i%len(COLORS)]));p.setPen(Qt.white)
                    p.drawPie(QRectF((width-size)/2,26,size,size),round(start),round(end)-round(start))
                    start=end
            return image
        left,right,top,bottom=44,max(45,width-10),30,max(32,height-33)
        lo,hi=min(0,min(sampled)),max(0,max(sampled))
        span=hi-lo or 1
        direction=chart.find(CH+'barDir')
        horizontal=direction is not None and direction.get('val')=='bar'
        count=max(map(len,series))
        scale=lambda v:(v-lo)/span
        step=(bottom-top if horizontal else right-left)/count
        zero=left+(right-left)*scale(0) if horizontal else bottom-(bottom-top)*scale(0)
        p.setPen(QColor('#d0d8d2'))
        p.drawLine(QPointF(zero,top),QPointF(zero,bottom)) if horizontal else p.drawLine(QPointF(left,zero),QPointF(right,zero))
        for j,vals in enumerate(series):
            color=QColor(COLORS[j%len(COLORS)])
            prev=None
            for i,v in enumerate(vals):
                if v is None:
                    prev=None
                    continue
                x=left+(i+.5)*step
                y=bottom-(bottom-top)*scale(v)
                if chart.tag==CH+'lineChart':
                    p.setPen(QPen(color,2))
                    if prev is not None:p.drawLine(prev,QPointF(x,y))
                    p.setBrush(color);p.drawEllipse(QPointF(x,y),2,2)
                    prev=QPointF(x,y)
                elif horizontal:
                    xx=left+(right-left)*scale(v)
                    p.fillRect(QRectF(min(xx,zero),top+(i+.1+j*.8/len(series))*step,abs(xx-zero),max(.5,step*.8/len(series))),color)
                else:
                    p.fillRect(QRectF(left+(i+.1+j*.8/len(series))*step,min(y,zero),max(.5,step*.8/len(series)),abs(y-zero)),color)
        p.setPen(QColor('#43554a'))
        p.setFont(QFont('Calibri',8))
        for i in range(0,min(count,len(cats)),max(1,math.ceil(count/6))):
            if horizontal:
                p.drawText(QRectF(0,top+i*step,42,step),Qt.AlignVCenter|Qt.AlignRight,str(cats[i] or '')[:9])
            else:
                p.drawText(QRectF(left+(i+.5)*step-32,bottom+1,64,15),Qt.AlignCenter,str(cats[i] or '')[:12])
        if hi!=lo and not horizontal:
            for v in (hi,lo):
                tick=f'{v:g}'.replace('.',',')
                p.drawText(QRectF(1,bottom-(bottom-top)*scale(v)-7,38,14),Qt.AlignRight,tick)
        if any(legends):
            names=[(i,v[:24]) for i,v in enumerate(legends) if v]
            metrics=p.fontMetrics()
            x=max(5,(width-sum(metrics.horizontalAdvance(v)+24 for _,v in names))/2)
            for i,v in names:
                length=metrics.horizontalAdvance(v)
                p.fillRect(QRectF(x,height-10,8,7),QColor(COLORS[i%len(COLORS)]))
                p.drawText(QRectF(x+11,height-15,length+3,15),Qt.AlignVCenter,v)
                x+=length+24
        return image
    finally:
        p.end()

class ObjectSurface:
    def init_objects(self):
        self.items=self.editor.book.sheets[self.model().name].drawings
        self.object_id=None
        self.object_drag=None
        self.preview_box=None
        self.images={}
        for obj in self.items:
            if obj.start or obj.end:
                col,row,*_=obj.end or obj.start
                if 0<=col<16384 and 0<=row<1048576:self.model().ensure(row+1,col+1)

    def geometry_for(self,obj):
        def point(mark):
            c,r,dx,dy=mark
            return QPointF(self.columnViewportPosition(c)+dx/EMU,self.rowViewportPosition(r)+dy/EMU)
        if obj.start:
            a=point(obj.start)
        else:
            a=QPointF(obj.position[0]/EMU-self.horizontalHeader().offset(),obj.position[1]/EMU-self.verticalHeader().offset())
        b=point(obj.end) if obj.end else a+QPointF(obj.size[0]/EMU,obj.size[1]/EMU)
        return QRectF(a,b).normalized()

    def object_image(self,obj,rect):
        key=(obj.ordinal,0,0) if obj.kind=='image' else (obj.ordinal,max(64,min(1200,int(rect.width()))),max(64,min(800,int(rect.height()))))
        if key not in self.images:
            image=QImage.fromData(obj.data) if obj.kind=='image' else chart_image(obj,self.editor.book,self.model().name,*key[1:])
            self.images[key]=image
        return self.images[key]

    def paintEvent(self,event):
        super().paintEvent(event)
        if not getattr(self,'items',None):
            return
        painter=QPainter(self.viewport())
        try:
            painter.setRenderHint(QPainter.SmoothPixmapTransform)
            for obj in self.items:
                rect=self.preview_box if obj.ordinal==self.object_id and self.preview_box is not None else self.geometry_for(obj)
                if not rect.intersects(QRectF(event.rect())):continue
                img=self.object_image(obj,rect)
                if not img.isNull():painter.drawImage(rect,img)
                if obj.ordinal==self.object_id:
                    painter.setPen(QPen(QColor('#168353'),2))
                    painter.setBrush(Qt.NoBrush)
                    painter.drawRect(rect)
                    for pt in (rect.topLeft(),rect.topRight(),rect.bottomLeft(),rect.bottomRight()):
                        painter.fillRect(QRectF(pt.x()-4,pt.y()-4,8,8),QColor('#167748'))
        finally:
            painter.end()

    def mousePressEvent(self,event):
        if event.button()==Qt.LeftButton:
            pos=event.position()
            selected=next((a for a in self.items if a.ordinal==self.object_id),None)
            for obj in ([selected] if selected else [])+list(reversed(self.items)):
                box=self.geometry_for(obj)
                corners=[('tl',box.topLeft()),('tr',box.topRight()),('bl',box.bottomLeft()),('br',box.bottomRight())]
                grip=next((k for k,pt in corners if obj==selected and (pos-pt).manhattanLength()<11),None)
                if grip or box.contains(pos):
                    self.object_id=obj.ordinal
                    self.object_drag=(obj,grip,pos,box)
                    self.preview_box=QRectF(box)
                    self.setFocus()
                    self.viewport().update()
                    event.accept();return
            self.object_id=None
            self.viewport().update()
        super().mousePressEvent(event)

    def mouseMoveEvent(self,event):
        if not self.object_drag:
            return super().mouseMoveEvent(event)
        obj,grip,start,box=self.object_drag
        delta=event.position()-start
        if grip:
            left=grip in ('tl','bl')
            top=grip in ('tl','tr')
            w=max(12,box.width()+delta.x()*(-1 if left else 1))
            h=max(12,box.height()+delta.y()*(-1 if top else 1))
            if obj.kind=='image' and not event.modifiers()&Qt.ShiftModifier:
                h=max(12,w*box.height()/max(1,box.width()))
            self.preview_box=QRectF(box.right()-w if left else box.left(),box.bottom()-h if top else box.top(),w,h)
        else:
            self.preview_box=box.translated(delta)
        self.viewport().update()

    def mouseReleaseEvent(self,event):
        if not self.object_drag:
            return super().mouseReleaseEvent(event)
        obj,_,_,old=self.object_drag
        new=self.preview_box
        self.object_drag=self.preview_box=None
        if old!=new:
            self.editor.perform(lambda:self.change_object(obj,new))
        event.accept()

    def change_object(self,obj,rect):
        h,v=self.horizontalHeader(),self.verticalHeader()
        box=QRectF(rect)
        box.moveLeft(max(-h.offset(),box.left()))
        box.moveTop(max(-v.offset(),box.top()))
        def mark(point):
            col=h.logicalIndexAt(int(point.x()))
            row=v.logicalIndexAt(int(point.y()))
            if col<0 or row<0:
                raise ValueError('Przesuń obiekt w obrębie siatki arkusza.')
            return col,row,round((point.x()-self.columnViewportPosition(col))*EMU),round((point.y()-self.rowViewportPosition(row))*EMU)
        start=mark(box.topLeft()) if obj.start else None
        end=mark(box.bottomRight()) if obj.end else None
        origin=round((box.x()+h.offset())*EMU),round((box.y()+v.offset())*EMU)
        size=round(box.width()*EMU),round(box.height()*EMU)
        name=self.model().name
        obj_data=drawing.update(self.editor.book,name,obj,start,end,origin,size)
        self.editor.replace_drawing(obj_data,obj.ordinal)

    def mouseDoubleClickEvent(self,event):
        obj=next((o for o in reversed(self.items) if self.geometry_for(o).contains(event.position())),None)
        if obj:
            self.object_id=obj.ordinal
            self.object_drag=self.preview_box=None
            self.editor.perform(lambda:dimensions(self.editor))
            return
        super().mouseDoubleClickEvent(event)

def dimensions(e):
    view=e.current()[0]
    obj=next((o for o in view.items if o.ordinal==view.object_id),None)
    if not obj:raise ValueError('Kliknij zdjęcie lub wykres w arkuszu.')
    rect=view.geometry_for(obj)
    dlg=QDialog(e);dlg.setWindowTitle('Rozmiar obiektu')
    form=QFormLayout(dlg)
    def spin(label,x):
        box=QDoubleSpinBox()
        box.setRange(.1,250)
        box.setDecimals(2);box.setSuffix(' cm');box.setValue(x*2.54/96)
        form.addRow(label,box)
        return box
    w=spin('Szerokość',rect.width());h=spin('Wysokość',rect.height())
    lock=QCheckBox('Zachowaj proporcje');lock.setChecked(obj.kind=='image')
    form.addRow(lock)
    def update(box,value):
        if lock.isChecked():
            box.blockSignals(True);box.setValue(value);box.blockSignals(False)
    w.valueChanged.connect(lambda n:update(h,n*rect.height()/max(1,rect.width())))
    h.valueChanged.connect(lambda n:update(w,n*rect.width()/max(1,rect.height())))
    buttons=QDialogButtonBox(QDialogButtonBox.Ok|QDialogButtonBox.Cancel)
    buttons.accepted.connect(dlg.accept);buttons.rejected.connect(dlg.reject);form.addRow(buttons)
    if dlg.exec()==QDialog.Accepted:
        rect.setWidth(w.value()*96/2.54);rect.setHeight(h.value()*96/2.54)
        view.change_object(obj,rect)

def insert(e,kind):
    e.flush()
    view,name,addr=e.current()
    if kind=='image':
        path,_=QFileDialog.getOpenFileName(e,'Wstaw obraz','','Obrazy (*.png *.jpg *.jpeg)')
        if not path:return
        data,index=drawing.add(e.book,name,addr,image=path)
    else:
        rect=sheet_ribbon.bounds(e)
        addr=coord(rect[0],min(16384,rect[3]+2))
        data,index=drawing.add(e.book,name,addr,chart_kind=kind,bounds=rect)
    e.replace_drawing(data,index,addr)
