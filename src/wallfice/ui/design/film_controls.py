"""Film inspector and synchronized tracks for the existing Wallfice media editor."""
import json
from pathlib import Path
from PySide6.QtCore import Qt, QSignalBlocker
from PySide6.QtGui import QColor,QPainter
from PySide6.QtWidgets import (QCheckBox,QFileDialog,QInputDialog,QColorDialog,QWidget,
                               QVBoxLayout,QScrollArea,QTabWidget,QFrame)
from ...office import film_layers as film,media_tracks as tracks,dom_media,lingua,hub
from ..dom_widgets import row,label,btn,num,combo,confirm,guarded
from ..caption_studio import work

LANES=('Napisy','Lektor','Film','Dźwięk','Grafiki','Nagranie')
H=26
ASPECT=('original','wide','portrait','square')


class Strips(QWidget):
    def __init__(self,o):
        super().__init__()
        self.owner=o
        self.rows=[]
        self.drag=None
        self.zoom=1
        self.start=0
        self.snap=QCheckBox('Przyciągaj')
        self.snap.setChecked(True)
        self.setFixedHeight(H*len(LANES))
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.snap.setToolTip('Wyrównuj do wskaźnika i granic wypowiedzi. Przytrzymaj Alt, aby wyłączyć przyciąganie.')
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip('Przeciągnij środek lub krawędź. Alt wyłącza przyciąganie. Strzałki przesuwają kursor o 0,1 s. Ctrl i kółko myszy zmieniają powiększenie.')
        self.setAccessibleName('Oś czasu · napisy, lektor, film, dźwięk, grafiki i nagranie')
        self.legend=QWidget()
        v=QVBoxLayout(self.legend)
        v.setContentsMargins(0,0,0,0);v.setSpacing(0)
        for text in LANES:
            l=label(text);l.setFixedHeight(H);v.addWidget(l)
        self.legend.setFixedHeight(H*len(LANES))
        self.counter=label('1×')
        o.slider.valueChanged.connect(self.follow)

    def span(self):
        return max(1,self.owner.slider.maximum()//self.zoom)

    def change_zoom(self,n):
        self.zoom=int(max(1,min(64,self.zoom*n)))
        self.counter.setText(f'{self.zoom}×')
        self.center(self.owner.slider.value())

    def center(self,ms):
        self.start=max(0,min(self.owner.slider.maximum()-self.span(),ms-self.span()//2))
        self.update()

    def follow(self,ms):
        if not self.drag and not self.start<=ms<self.start+self.span():self.center(ms)
        else:self.update()

    def intervals(self,lane):
        o=self.owner
        if lane==1 and not o.dubbing.isChecked():return []
        return o.tools.layers if lane==4 else self.rows if lane in (0,1) else [o.tools.extra] if lane==5 and o.tools.extra else []

    @staticmethod
    def times(r,lane):
        return r['dub_time'] if lane==1 and 'dub_time' in r else (r['a'],r['b'])

    def paintEvent(self,event):
        o=self.owner
        p=QPainter(self)
        try:
            w=self.width()
            p.fillRect(self.rect(),QColor('#122a3d'))
            scale=w/self.span()
            key=o.preview.currentData()
            for lane,color in enumerate(('#296697','#675492','#1d6477','#27685d','#92572b','#38637d')):
                y=lane*H
                p.fillRect(0,y,w,H-1,QColor('#203a50'))
                p.setPen(QColor('#d2e3f0'))
                parts=self.intervals(lane)
                if lane in (2,3) and (o.video if lane==2 else getattr(o,'has_audio',False)):
                    p.fillRect(0,y+1,w,H-3,QColor(color))
                    title=o.path.name if lane==2 else ('Oczyszczony' if o.tools.clean.isChecked() else 'Oryginał')+f'  ·  {o.tools.gain.value()}%'
                    p.drawText(8,y,w-12,H,Qt.AlignVCenter,title)
                elif not parts:
                    p.drawText(8,y,w-12,H,Qt.AlignVCenter,('Dodaj napis','Włącz lektora','Brak obrazu','Brak dźwięku','Dodaj zdjęcie, logo lub tekst','Dodaj nagranie w zakładce Film')[lane])
                for i,r in enumerate(parts):
                    a,b=self.range if self.drag and self.drag[:2]==(lane,i) else self.times(r,lane)
                    if b<=self.start or a>=self.start+self.span():continue
                    x=round((a-self.start)*scale)
                    length=max(2,round((b-a)*scale)-2)
                    selected=i==(o.tools.index if lane==4 else o.table.currentRow())
                    p.fillRect(x,y+1,length,H-3,QColor('#8cdecf' if selected else color))
                    ink=QColor('#103348' if selected else '#ffffff')
                    if length>20:
                        for xx in (x+3,x+length-5):p.fillRect(xx,y+6,2,H-12,ink)
                    if length<34:continue
                    title=f"Dodatkowe nagranie  ·  {r['gain']}%" if lane==5 else r.get('text','Zdjęcie') if lane==4 else r.get('spoken',{}).get(key,r.get(key,'')) if lane==1 else r.get(key,'')
                    left=max(8,x+8);width=min(x+length-7,w)-left
                    if width<8:continue
                    p.setPen(ink)
                    p.drawText(left,y,width,H,Qt.AlignVCenter,p.fontMetrics().elidedText(title,Qt.ElideRight,width))
            p.fillRect(min(w-2,round((o.slider.value()-self.start)*scale)),0,2,self.height(),QColor('#ffce6b'))
        finally:p.end()

    def time_at(self,e):
        return max(0,min(self.owner.slider.maximum(),self.start+round(e.position().x()*self.span()/max(1,self.width()))))

    def keyPressEvent(self,e):
        if e.key() in (Qt.Key_Left,Qt.Key_Right):
            self.owner.pause()
            step=1000 if e.modifiers()&Qt.ShiftModifier else 100
            return self.owner.seek(self.owner.slider.value()+(step if e.key()==Qt.Key_Right else -step))
        super().keyPressEvent(e)

    def wheelEvent(self,e):
        if e.modifiers()&Qt.ControlModifier and e.angleDelta().y():
            ms=self.time_at(e)
            self.change_zoom(2 if e.angleDelta().y()>0 else .5)
            self.start=max(0,min(self.owner.slider.maximum()-self.span(),ms-round(e.position().x()*self.span()/max(1,self.width()))))
            self.update()
            e.accept()
        else:e.ignore()

    def mousePressEvent(self,e):
        if e.button()!=Qt.LeftButton:return
        o=self.owner
        o.pause()
        lane=int(e.position().y()//H)
        self.drag=None
        ms=self.time_at(e)
        self.playhead=o.slider.value()
        o.seek(ms)
        o.inspector.setCurrentIndex(2 if lane==4 else 3 if lane in (2,3,5) else 0)
        if lane==4 and not o.video:return
        parts=self.intervals(lane)
        for i in reversed(range(len(parts))):
            a,b=self.times(parts[i],lane)
            if not a<=ms<=b:continue
            if lane==4:o.tools.select(i)
            elif lane!=5:o.select_row(i)
            self.range=(a,b)
            slop=min((b-a)/4,10*self.span()/self.width())
            edge='a' if ms-a<slop else 'b' if b-ms<slop else 'both'
            self.drag=(lane,i,ms,edge,a,b)
            self.setCursor(Qt.ClosedHandCursor)
            break

    def mouseMoveEvent(self,e):
        self.free=bool(e.modifiers()&Qt.AltModifier)
        if e.buttons()&Qt.LeftButton:
            self.drag_to(self.time_at(e))
            if self.drag:
                a,b=self.range
                self.owner.current.setText(f'{a/1000:.2f} – {b/1000:.2f} s')
            return
        lane=int(e.position().y()//H)
        ms=self.time_at(e)
        for r in reversed(self.intervals(lane)):
            a,b=self.times(r,lane)
            if a<=ms<=b:
                edge=min(ms-a,b-ms)<min((b-a)/4,10*self.span()/max(1,self.width()))
                self.setCursor(Qt.SizeHorCursor if edge else Qt.OpenHandCursor)
                return
        self.setCursor(Qt.PointingHandCursor)

    def drag_to(self,ms):
        o=self.owner
        if not self.drag:
            o.slider.setValue(ms);o.tick.start(30);return
        lane,i,origin,edge,a,b=self.drag
        items=self.intervals(lane)
        left=self.times(items[i-1],lane)[1] if lane!=4 and i else 0
        right=self.times(items[i+1],lane)[0] if lane!=4 and i+1<len(items) else o.slider.maximum()
        delta=ms-origin
        if self.snap.isChecked() and delta and not getattr(self,'free',False):
            points=[left,right,self.playhead]
            if lane in (1,4):
                points.extend(t for r in self.rows for t in (r['a'],r['b']))
            edges=[a,b] if edge=='both' else [a if edge=='a' else b]
            offset=min((t-s-delta for t in points for s in edges),key=abs)
            if abs(offset)<=6*self.span()/self.width():delta+=offset
        if edge=='a':a=max(left,min(b-10,a+delta))
        elif edge=='b':b=min(right,max(a+10,b+delta))
        else:
            delta=max(left-a,min(right-b,delta))
            a,b=a+delta,b+delta
        if lane==5 and b-a>items[0]['length']:
            if edge=='a':a=b-items[0]['length']
            else:b=a+items[0]['length']
        self.range=(a,b)
        self.update()

    def mouseReleaseEvent(self,e):
        if not self.drag:return
        self.free=bool(e.modifiers()&Qt.AltModifier)
        self.drag_to(self.time_at(e))
        self.free=False
        lane,i,_,_,a,b=self.drag
        self.drag=None
        self.setCursor(Qt.PointingHandCursor)
        o=self.owner
        if (a,b)==self.range:return o.seek(o.slider.value())
        if lane==5:
            o.tools.extra.update(a=self.range[0],b=self.range[1])
            o.tools.changed();o.seek(self.range[0]);return
        if lane==4:
            o.tools.layers[i].update(a=self.range[0],b=self.range[1])
            o.tools.changed();o.seek(self.range[0]);return
        rows=[dict(r) for r in self.rows]
        if lane==1:rows[i]['dub_time']=list(self.range)
        else:rows[i].update(a=self.range[0],b=self.range[1])
        try:
            if o.dubbing.isChecked():film.voice_rows(rows,o.preview.currentData(),o.slider.maximum())
        except ValueError as exc:
            o.status.setText(str(exc));self.update();return
        o.populate(rows,i)


def page(tabs,name,widget=None):
    area=QScrollArea()
    area.setWidgetResizable(True)
    area.setFrameShape(QFrame.NoFrame)
    inner=widget or QWidget()
    inner.setObjectName('projectForm')
    area.setWidget(inner)
    tabs.addTab(area,name)
    if not widget:
        v=QVBoxLayout(inner);v.setContentsMargins(6,5,6,4);v.setSpacing(6)
        return v


class Tools:
    def __init__(self,o):
        self.o=o;self.layers=[];self.index=-1;self.busy=True
        self.picker=combo(list(film.STYLES))
        self.face=combo(['Bezszeryfowa','Szeryfowa','Pogrubiona'])
        self.size=num(60,160,100,' %')
        self.stroke=num(0,6,1)
        self.alpha=num(0,100,76,' %')
        self.shadow=QCheckBox('Cień')
        self.fg=btn('Litery',lambda:self.color('color'))
        self.bg=btn('Tło',lambda:self.color('shade'))
        self.picker.currentIndexChanged.connect(self.preset)
        self.preset()
        v=page(o.inspector,'Styl')
        v.addLayout(row('Styl napisów',(self.picker,1)))
        v.addLayout(row((self.face,1),self.size))
        v.addLayout(row((self.fg,1),(self.bg,1),self.shadow))
        v.addLayout(row('Krycie tła',self.alpha,None,'Obrys',self.stroke))
        v.addLayout(row(btn('Tylko ten napis',lambda:self.apply(False)),btn('Wszystkie',lambda:self.apply(True),role='go')))
        v.addWidget(btn('Przywróć ustawienia ogólne',lambda:self.apply(True,True)))
        v.addStretch()
        v=page(o.inspector,'Grafiki')
        v.addLayout(row(btn('+ Zdjęcie lub logo',self.photo),btn('+ Tekst',self.text)))
        self.list=combo([])
        self.list.activated.connect(self.navigate)
        v.addLayout(row((self.list,1),btn('Usuń',self.remove)))
        self.controls={}
        for key,title in [('x','W poziomie'),('y','W pionie'),('width','Szerokość'),('opacity','Krycie')]:
            w=self.controls[key]=num(int(key=='width'),100,50,' %')
            w.valueChanged.connect(self.adjust)
            v.addLayout(row(title,None,w))
        self.anim=combo(['Brak','Przenikanie','Zbliżenie'])
        self.anim.currentIndexChanged.connect(self.adjust)
        v.addLayout(row('Animacja',(self.anim,1)))
        v.addWidget(btn('Popraw zdjęcie lub usuń tło',self.retouch))
        v.addStretch()
        v=page(o.inspector,'Film')
        self.aspect=combo(['Jak w źródle','16:9  •  Poziomo','9:16  •  Pionowo','1:1  •  Kwadrat'])
        self.crop=QCheckBox('Wypełnij kadr i przytnij brzegi')
        self.quality=combo(['Mniejszy plik  •  540p','Standard  •  720p','Wysoka jakość  •  1080p'])
        self.quality.setCurrentIndex(1)
        self.gain=num(0,200,100,' %')
        self.clean=QCheckBox('Usuń szum i wyrównaj głos w filmie')
        v.addLayout(row('Kadr',(self.aspect,1)))
        v.addWidget(self.crop)
        v.addLayout(row('Eksport',(self.quality,1)))
        v.addLayout(row('Głośność filmu',None,self.gain))
        v.addWidget(self.clean)
        v.addWidget(label('Oczyszczanie dźwięku usłyszysz w zapisanym filmie.','mini',True))
        self.level=num(0,200,65,' %')
        self.level.valueChanged.connect(self.track_gain)
        self.extra=None
        v.addLayout(row(btn('+ Nagranie',self.load_audio),self.level,btn('Usuń',lambda:self.set_extra(None))))
        v.addWidget(label('Dodatkowe nagranie zostaje w tym profilu. Przenoś gotowy film jako MP4.','mini',True))
        v.addWidget(o.cut);v.addStretch()
        self.params=dict(aspect=self.aspect,quality=self.quality,gain=self.gain,clean=self.clean,crop=self.crop,
                         size=o.size,top=o.top,box=o.box,color=o.color,font=o.font,speed=o.speed,volume=o.volume,
                         pitch=o.pitch,background=o.background,duck=o.duck,show=o.show_subs,dub=o.dubbing,
                         variant=o.variant)
        for w in self.params.values():
            sig=w.toggled if isinstance(w,QCheckBox) else w.valueChanged if hasattr(w,'value') else w.currentIndexChanged
            sig.connect(self.changed)
        self.resume_btn=btn('Wznów pracę',self.resume)
        self.resume_btn.hide()
        self.reset()
        self.busy=False

    def track_gain(self,n):
        if self.extra:
            self.extra['gain']=n;self.changed()

    def sound(self):
        if self.extra:return film.soundtrack(self.extra,working_folder(self.o,self.o.samples),self.o.slider.maximum())

    def load_audio(self):
        o=self.o
        o.pause()
        path=QFileDialog.getOpenFileName(o,'Dodaj ścieżkę audio','','Nagrania (*.mp3 *.wav *.flac *.m4a *.aac *.ogg *.opus)')[0]
        if not path:return
        folder=working_folder(o,o.samples);limit=o.slider.maximum()
        data=work(o,'Dodaję nagranie',lambda c,p:film.import_sound(path,folder,limit,c.is_set,p))
        if data:
            start=min(o.slider.value(),limit-10)
            data.update(a=start,b=min(limit,start+data['length']))
            self.set_extra(data)

    def set_extra(self,data):
        self.extra=data
        self.level.setEnabled(bool(data))
        if data:
            with QSignalBlocker(self.level):self.level.setValue(data['gain'])
        self.changed()

    def reset(self):
        self.set_extra(None)
        self.gain.setValue(100);self.clean.setChecked(False)
        self.aspect.setCurrentIndex(0);self.crop.setChecked(False)
        self.layers=[];self.index=-1
        self.select(-1)
        self.o.strip.change_zoom(0)
        self.resume_btn.hide()
        o=self.o
        if not o.path:return
        self.clean.setEnabled(o.video and o.has_audio)
        self.gain.setEnabled(o.video and o.has_audio)
        o.inspector.setTabEnabled(2,o.video)
        o.inspector.setTabEnabled(3,o.video)
        o.inspector.setCurrentIndex(0)
        if o.project_store:
            try:
                raw=hub.get(o.project_store,o.project,self.slot())
                self.resume_btn.setVisible(bool(raw and json.loads(raw)['stamp']==list(o.stamp)))
            except Exception:pass

    def slot(self):
        import hashlib
        return 'film_131_'+hashlib.sha256(str(self.o.path.absolute()).encode()).hexdigest()

    def preset(self,*_):
        s=film.STYLES[self.picker.currentText()]
        self.face.setCurrentIndex(s['face'])
        for k in ('size','alpha','stroke'):getattr(self,k).setValue(s[k])
        self.shadow.setChecked(s['shadow'])
        self.colors={k:s[k] for k in ('color','shade')}
        self.swatches()

    def swatches(self):
        for k,b in [('color',self.fg),('shade',self.bg)]:
            v=self.colors[k]
            b.setStyleSheet('border-bottom: 5px solid '+v+';')
            b.setToolTip(v)

    def color(self,k):
        c=QColorDialog.getColor(QColor(self.colors[k]),self.o,'Kolor napisu' if k=='color' else 'Kolor tła')
        if c.isValid():self.colors[k]=c.name();self.swatches()

    def apply(self,all_rows,reset=False):
        o=self.o;rows,_=o.checked();i=o.table.currentRow()
        value=dict(self.colors,face=self.face.currentIndex(),size=self.size.value(),alpha=self.alpha.value(),
                   stroke=self.stroke.value(),shadow=self.shadow.isChecked())
        for n,r in enumerate(rows):
            if all_rows or i==n:
                if reset:r.pop('style',None)
                else:r['style']=value
        o.populate(rows,i)

    def visual(self):
        o=self.o
        if not o.path:o.pick()
        if not o.path:return
        if not o.video:raise ValueError('Wybierz film, aby dodać grafikę.')
        if not o.keys:
            o.dub=False;o.review('pl',[],['pl'])
            o.modified=False
        o.tabs.setCurrentIndex(1);o.inspector.setCurrentIndex(2)

    def photo(self):
        from ...office import quick
        path=QFileDialog.getOpenFileName(self.o,'Zdjęcie lub logo','','Obrazy (*.png *.jpg *.jpeg *.webp *.bmp)')[0]
        if path:self.add_layer(png=film.encode(quick.pic(Path(path))))

    def text(self):
        t,ok=QInputDialog.getText(self.o,'Tekst na filmie','Tekst do 100 znaków')
        if ok and t.strip():self.add_layer(text=t.strip())

    def add_layer(self,**content):
        o=self.o
        o.pause()
        limit=o.slider.maximum()
        start=o.slider.value()
        if start>limit-100:start=0
        layer=dict(a=start,b=min(limit,start+4000),x=9,y=10,width=30,opacity=100,anim=0,**content)
        film.check(self.layers+[layer],limit)
        self.layers.append(layer)
        o.inspector.setCurrentIndex(2)
        self.select(len(self.layers)-1);self.changed();o.seek(start)

    def retouch(self):
        from ..retouch import Retouch
        if self.index<0 or not self.layers[self.index].get('png'):raise ValueError('Zaznacz zdjęcie na osi czasu.')
        w=Retouch(self.o);self.editor=w
        if not self.o.samples.isValid():raise ValueError('Nie można przygotować podglądu.')
        import uuid
        p=Path(self.o.samples.path())/(uuid.uuid4().hex+'.png')
        film.bitmap(self.layers[self.index]['png']).save(p)
        w.add([p])
        def use():
            if w.display is None:raise ValueError('Wybierz zdjęcie.')
            updated=dict(self.layers[self.index],png=film.encode(w.display))
            values=self.layers.copy();values[self.index]=updated
            self.layers=film.check(values,self.o.slider.maximum())
            self.changed()
            w.saved_ops[w.path]=w.ops[:];w.close()
        w.layout().itemAt(0).layout().addWidget(btn('Użyj w filmie',use,role='go'))
        w.setAttribute(Qt.WA_DeleteOnClose)
        w.setWindowModality(Qt.WindowModal)
        w.show()

    def remove(self):
        if self.index<0:return
        self.layers.pop(self.index)
        self.select(min(self.index,len(self.layers)-1));self.changed()

    def navigate(self,i):
        if i>=0:
            self.select(i)
            self.o.pause();self.o.seek(self.layers[i]['a'])

    def select(self,i):
        self.index=i
        with QSignalBlocker(self.list):
            self.list.clear()
            for j,d in enumerate(self.layers):self.list.addItem(f"{j+1}. "+d.get('text','Zdjęcie')[:22])
            self.list.setCurrentIndex(i)
        for k,w in dict(self.controls,anim=self.anim).items():
            w.setEnabled(i>=0)
            if i>=0:
                with QSignalBlocker(w):
                    if k=='anim':w.setCurrentIndex(self.layers[i][k])
                    else:w.setValue(self.layers[i][k])
        self.o.strip.update()

    def adjust(self,*_):
        if self.index<0:return
        self.layers[self.index].update({k:w.value() for k,w in self.controls.items()},anim=self.anim.currentIndex())
        self.changed()

    def changed(self,*_):
        o=self.o
        if self.busy or not o.keys:return
        o.modified=True;o.history_timer.start(380)
        o.strip.update();o.tick.start(20)

    def options(self):
        return dict(aspect=ASPECT[self.aspect.currentIndex()],quality=self.quality.currentIndex(),gain=self.gain.value(),
                    crop=self.crop.isChecked(),clean=self.clean.isChecked(),layers=self.layers,extra=self.sound())

    def snapshot(self):
        prefs={k:w.isChecked() if isinstance(w,QCheckBox) else w.value() if hasattr(w,'value') else w.currentIndex()
               for k,w in self.params.items()}
        return dict(layers=self.layers,prefs=prefs,extra=self.extra,engine=self.o.engine.currentData(),key=self.o.preview.currentData())

    def restore(self,data):
        o=self.o
        self.busy=True
        try:
            extra=data.get('extra')
            if extra:film.soundtrack(extra,working_folder(o,o.samples),o.slider.maximum())
            self.set_extra(extra)
            self.layers=film.check(data.get('layers',[]),o.slider.maximum())
            self.select(len(self.layers)-1)
            key=data.get('key')
            if key in o.keys:o.preview.setCurrentIndex(o.keys.index(key))
            for k,val in data.get('prefs',{}).items():
                w=self.params.get(k)
                if w is None or type(val) not in (int,bool):continue
                if isinstance(w,QCheckBox):w.setChecked(bool(val))
                elif hasattr(w,'value'):w.setValue(max(w.minimum(),min(w.maximum(),val)))
                elif 0<=val<w.count():w.setCurrentIndex(val)
            i=o.engine.findData(data.get('engine'))
            if i>=0:o.engine.setCurrentIndex(i)
        finally:self.busy=False

    def resume(self):
        o=self.o
        data=json.loads(hub.get(o.project_store,o.project,self.slot()))
        if data['stamp']!=list(o.identity()):raise ValueError('Nagranie zostało zmienione.')
        if o.modified and not confirm(o,'Wrócić do zapisanego stanu?'):return
        rows=data['rows']
        if rows:tracks.validate(rows,[data['source'],*data['tracks']],o.slider.maximum())
        o.review(data['source'],rows,data['tracks'],data['film'])
        o.status.setText('Przywrócono projekt z pamięci Wallfice.')

    def speak(self):
        o=self.o;rows,_=o.checked();i=o.table.currentRow()
        r=rows[i];key=o.preview.currentData()
        value,ok=QInputDialog.getText(o,'Tekst lektora','Puste pole przywraca treść napisu.',text=r.get('spoken',{}).get(key,r[key]))
        if not ok:return
        if len(value.strip())>350:raise ValueError('Skróć tekst do 350 znaków.')
        if value.strip():r.setdefault('spoken',{})[key]=value.strip()
        elif r.get('spoken'):r['spoken'].pop(key,None)
        o.dubbing.setChecked(True);o.populate(rows,i)

    def sync(self):
        o=self.o;rows,_=o.checked()
        for r in rows:r.pop('dub_time',None)
        o.populate(rows,o.table.currentRow())

    def srt(self):
        o=self.o
        if not o.path:o.pick()
        if not o.path:return
        path=QFileDialog.getOpenFileName(o,'Wczytaj napisy',str(o.path.parent),'Napisy (*.srt)')[0]
        if not path:return
        if Path(path).stat().st_size>8000000:raise ValueError('Plik napisów jest za duży.')
        if o.modified and o.strip.rows and not confirm(o,'Zastąpić bieżące napisy?'):return
        key=list(lingua.LANGS)[o.lang.currentIndex()-1] if o.lang.currentIndex()>0 else next((k for k,w in o.choices.items() if w.isChecked()),'pl')
        rows=[dict(a=round(a*1000),b=round(b*1000),**{key:t}) for a,b,t in dom_media.captions(Path(path).read_text('utf-8-sig'))]
        tracks.validate(rows,[key],o.slider.maximum())
        o.dub=False;o.review(key,rows,[key])

    def translate(self):
        o=self.o;rows,_=o.checked()
        src=o.preview.currentData()
        codes=[k for k in lingua.LANGS if k not in o.keys]
        from ...office.paper_tools import languages
        codes=[k for k in codes if k in languages()[1]]
        if not codes:raise ValueError('Wszystkie zainstalowane języki są już w projekcie. Dodatkowe pakiety znajdziesz na karcie Nagranie.')
        name,ok=QInputDialog.getItem(o,'Przetłumacz napisy','Dodaj język',[lingua.LANGS[k] for k in codes],0,False)
        if not ok:return
        dst=next(k for k in codes if lingua.LANGS[k]==name)
        out=work(o,'Tłumaczę napisy',lambda c,p:lingua.multi([r[src] for r in rows],src,[dst],c.is_set,p))
        if not out:return
        for r,t in zip(rows,out[dst]):r[dst]=t
        tracks.validate(rows,o.keys+[dst],o.slider.maximum())
        o.keys.append(dst);o.selected=[*o.selected,dst]
        o.preview.addItem(name,dst);o.voice.addItem('WAV  ·  '+name,dst)
        o.preview.setCurrentIndex(len(o.keys)-1)
        o.populate(rows,max(0,o.table.currentRow()))

def working_folder(owner,samples):
    if owner.project_store:
        path=owner.project_store.home/'film-projects'/str(owner.project)
        path.mkdir(parents=True,exist_ok=True)
        return path
    if samples and samples.isValid():return Path(samples.path())
    raise ValueError('Brak miejsca na plik roboczy filmu.')
