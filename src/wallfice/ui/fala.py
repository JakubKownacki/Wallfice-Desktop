"""Fala, an optional native music player. Local playlists only."""
from pathlib import Path
import math,json,random,time,queue,os
from .design.theme import bind as bind_theme
from PySide6.QtWidgets import (QApplication,QWidget,QVBoxLayout,QHBoxLayout,QFrame,QSlider,
    QListWidget,QListWidgetItem,QFileDialog,QAbstractItemView,QInputDialog,QCheckBox,QSizePolicy)
from PySide6.QtCore import Qt,QTimer,QRectF,QPointF,QEvent,QSize
from PySide6.QtGui import (QFont,QColor,QPainter,QLinearGradient,QPen,QPixmap,QIcon,QPolygonF,QKeySequence,QShortcut)
from .dom_widgets import row,label,btn,edit,combo,save,guarded,notice,confirm,STYLE,reveal
from ..office import fala as core,hub
from . import comparison

COLORS=[('#ddffff','#79c7ef','#3f88ba','#123e62'),('#ffe5f3','#f498c5','#ac5784','#74224d'),('#efffc9','#acde78','#5b995b','#29533d'),('#d4e4f6','#8c9fbe','#424e6b','#253451')]
def grad(y,h,cs,x=0,dx=0):
    g=QLinearGradient(x,y,x+dx,h)
    for i,c in enumerate(cs):g.setColorAt(i/(len(cs)-1),QColor(c))
    return g

def artwork(i):
    pm=QPixmap(100,100)
    p=QPainter(pm);p.setRenderHint(QPainter.Antialiasing);p.setPen(Qt.NoPen)
    a,b,c,d,e=[('#2151d4','#99ecff','#fffdaf','#287bb4','#172c64'),('#532499','#ffb9cf','#ffecae','#d45783','#482657'),('#205679','#51dce3','#effd93','#168b92','#11314d')][i%3]
    p.fillRect(pm.rect(),grad(0,100,[a,b,e]));p.setBrush(QColor(c));p.drawEllipse(QPointF(67-i%3*13,36),21,21)
    p.setBrush(QColor(d))
    if i%3==1:
        for j in range(15):p.drawRect(j*7,58-(13*j+i)%31,8,50)
    else:p.drawPolygon(QPolygonF([QPointF(x,y) for x,y in [(0,48),(21,34),(46,56),(59,59),(90,49),(100,38),(100,66),(0,66)]]))
    p.fillRect(0,70,100,30,QColor(e));p.setPen(QPen(QColor(c),1.6))
    for k in range(6):p.drawLine(23+k*6,63+k*5,83-k*4,63+k*5)
    p.drawLine(9,24,31,24);p.drawLine(20,13,20,35);p.end()
    return pm
class Deck(QWidget):
    def __init__(self,f):
        super().__init__();self.f=f;self.setFixedSize(317,513);self.anchor=None;self.motion=0
        self.setAccessibleName('Fala. Zakręć kółkiem, aby zmienić głośność.')
        self.seek=QSlider(Qt.Horizontal,self);self.seek.setGeometry(49,191,219,16);self.seek.setAccessibleName('Pozycja nagrania')
        self.seek.setStyleSheet('QSlider::groove:horizontal{height:4px;background:#a5c3cb} QSlider::sub-page:horizontal{background:#127180} QSlider::handle:horizontal{background:#164359;width:12px;border-radius:6px;margin:-4px 0}')
        self.seek.sliderReleased.connect(lambda:f.seek(self.seek.value()/10))
        self.seek.valueChanged.connect(lambda _:self.update())
        self.seek.actionTriggered.connect(lambda _ :QTimer.singleShot(0,self.seeking))
    def seeking(self):
        if not self.seek.isSliderDown() and abs(self.seek.value()/10-self.f.engine.position)>.3:self.f.seek(self.seek.value()/10)
    def paintEvent(self,ev):
        f=self.f;p=QPainter(self);p.setRenderHint(QPainter.Antialiasing);a,b,c,d=COLORS[f.color.currentIndex()]
        def box(x,y,w,h,r,fill,border):
            p.setPen(QPen(QColor(border),1.3));p.setBrush(fill if not isinstance(fill,str) else QColor(fill));p.drawRoundedRect(QRectF(x,y,w,h),r,r)
        def txt(x,y,w,h,t,size=13,color='#204261',bold=True,left=False):
            p.setPen(QColor(color));font=QFont('Segoe UI');font.setPixelSize(size);font.setBold(bold);p.setFont(font)
            p.drawText(QRectF(x,y,w,h),Qt.AlignVCenter|(Qt.AlignLeft if left else Qt.AlignHCenter),p.fontMetrics().elidedText(str(t),Qt.ElideRight,int(w)))
        box(10,11,297,495,39,c,d);box(10,5,297,495,39,grad(0,25,[c,a,b,a,b,c],10,300),c)
        box(14,8,289,484,36,grad(0,495,['#85ffffff','#03ffffff','#4affffff']),'#94ffffff')
        txt(30,10,75,31,'fala ✧',21,d)
        p.setPen(Qt.NoPen);p.setBrush(QColor(d))
        for i in range(8):
            for j in range(2):p.drawEllipse(QPointF(231+i*6,22+j*6),1.25,1.25)
        box(29,45,259,199,18,grad(40,170,['#4a6179','#14263b','#2d4357']),'#152a3a')
        box(38,54,241,179,11,grad(55,225,['#fbfdf8','#dfefef','#b6dadd']),'#112e42')
        txt(52,62,146,20,'ODTWARZANIE' if f.engine.running else 'PAUZA' if f.engine.position else 'GOTOWY',11,left=True)
        txt(190,62,82,20,f'{f.index+1} / {len(f.tracks)}',11)
        p.drawPixmap(51,92,86,86,f.cover)
        title=f.item()['title']
        txt(146,93,123,24,title,15,left=True)
        txt(146,118,123,20,f.item()['artist'],12,bold=False,left=True)
        for k,r in enumerate(f.engine.levels):
            for n in range(1+round(6*r) if f.engine.running else 2):p.fillRect(147+k*5,172-4*n,4,3,QColor('#146971'))
        txt(50,205,64,18,core.times(self.seek.value()/10),11,left=True)
        txt(207,205,52,18,core.times(f.item()['length']),11)
        box(53,263,211,211,106,grad(264,476,['#dae4ee','#ffffff','#eef3fa','#c9d4db']),'#7a97ad')
        box(57,266,203,202,101,grad(268,473,['#ffffff','#eef3f6','#ffffff']),'#ffffff')
        box(117,327,83,83,42,grad(324,411,['#ffffff',a,b,c]),c)
        p.setPen(Qt.NoPen);p.setBrush(QColor('#19394a'))
        if f.engine.running:
            for x in (149,162):p.drawRoundedRect(QRectF(x,355,7,26),2,2)
        else:p.drawPolygon(QPolygonF([QPointF(151,354),QPointF(174,368),QPointF(151,382)]))
        for x,m in [(84,-1),(231,1)]:
            for j in (0,10):
                u=x+(j-10)*m
                p.drawPolygon(QPolygonF([QPointF(u,359),QPointF(u+11*m,368),QPointF(u,377)]))
        txt(134,269,48,50,'+',25);txt(134,419,48,50,'−',25)
        txt(60,475,196,18,'W A L L F I C E    /    S T E R E O',9,d)
        p.end()
    def angle(self,e):
        pos=e.position();return math.atan2(pos.y()-368,pos.x()-159)
    def mousePressEvent(self,e):
        q=e.position()-QPointF(159,368);r=math.hypot(q.x(),q.y())
        if r<43:self.f.toggle()
        elif r<=108:self.anchor=self.angle(e);self.motion=0;self.level=self.f.engine.volume
    def mouseMoveEvent(self,e):
        if self.anchor is None:return
        a=self.angle(e);dx=a-self.anchor;dx=math.atan2(math.sin(dx),math.cos(dx));self.motion+=abs(dx);self.anchor=a
        self.level=min(100,max(0,self.level+dx*16))
        if self.motion>.13:self.f.vol.setValue(round(self.level))
    def mouseReleaseEvent(self,e):
        if self.anchor is None:return
        a=self.anchor;self.anchor=None
        if self.motion>.13:return
        if abs(math.sin(a))>.7:self.f.vol.setValue(self.f.vol.value()+(5 if a<0 else -5))
        else:self.f.step(1 if math.cos(a)>0 else -1)
    def wheelEvent(self,e):self.f.vol.setValue(self.f.vol.value()+(4 if e.angleDelta().y()>0 else -4))

class Player(QWidget):
    def __init__(self,start):
        super().__init__(start.h.w,Qt.Window);self.setObjectName('dom')
        self.setWindowTitle('Wallfice   /   Fala');bind_theme(self,STYLE);self.resize(994,708)
        self.start=start;self.project=start.h.w.project;self.engine=core.Stream()
        self.index=0;self.stop_at=None;self.broken=0;self.last=0;self.cover=artwork(0)
        self.setAcceptDrops(True)
        try:data=json.loads(hub.get(start.store,self.project,'fala_11','{}'))
        except ValueError:data={}
        self.tracks=[t if 'demo' not in t else core.demos()[t['demo']] for t in data.get('list',[]) if t.get('path') and 'length' in t and 'title' in t] or core.demos()
        self.liked=set(data.get('stars',[]));self.positions=data.get('positions',{})
        self.index=max(0,min(data.get('index',0),len(self.tracks)-1));self.engine.position=self.positions.get(self.key(),0.)
        full=QHBoxLayout(self);full.setContentsMargins(15,15,15,15);full.setSpacing(14)
        panel=QFrame();panel.setObjectName('ice');panel.setStyleSheet('QFrame#ice{border-radius:24px;background:qlineargradient(x1:0,y1:0,x2:0.6,y2:1,stop:0 #edfcff,stop:0.5 #bddcfa,stop:1 #ddd0f1)}')
        left=QVBoxLayout(panel);left.addStretch();self.deck=Deck(self)
        left.addWidget(self.deck,0,Qt.AlignHCenter)
        self.color=combo(['Lodowy błękit','Guma balonowa','Zielone jabłko','Grafit']);self.color.setMinimumWidth(167);self.color.setCurrentIndex(data.get('color',0));self.color.currentIndexChanged.connect(lambda *_:self.deck.update())
        left.addLayout(row(None,'Obudowa',self.color,None));left.addStretch();full.addWidget(panel)
        sub=QFrame();sub.setObjectName('card');v=QVBoxLayout(sub);v.setContentsMargins(21,16,21,16);v.setSpacing(10);full.addWidget(sub,1)
        self.play=btn('Odtwórz',self.toggle,'','go')
        v.addLayout(row(label('Moja składanka','heading'),None,btn('Mini',self.mini),btn('USB',self.tape)))
        v.addWidget(label('FALA    /    Pliki lokalne   •   kolejka i pozycja w tym projekcie','mini',True))
        v.addLayout(row(btn('Dodaj muzykę',self.choose,'FolderOpen','go'),btn('Folder',self.folder),btn('Zapisz M3U8',lambda:save(self,'Składanka','.m3u8',core.playlist(self.tracks))),None))
        self.query=edit('Tytuł, wykonawca lub album');self.stars=QCheckBox('Ulubione')
        self.query.textChanged.connect(self.draw);self.stars.toggled.connect(self.draw)
        v.addLayout(row((self.query,1),self.stars))
        self.list=QListWidget();self.list.setAccessibleName('Kolejka muzyczna');self.list.setUniformItemSizes(True);self.list.setIconSize(QSize(36,36))
        self.list.itemActivated.connect(lambda item:self.select(item.data(Qt.UserRole),True))
        self.list.setContextMenuPolicy(Qt.DefaultContextMenu)
        self.list.setDragDropMode(QAbstractItemView.InternalMove);self.list.model().rowsMoved.connect(self.reorder)
        v.addWidget(self.list,1)
        v.addLayout(row(btn('♥ Ulubione',self.star),btn('Usuń',self.remove),btn('Wyczyść',self.clear),None,btn('Wskaż plik…',self.replace),btn('Nowy folder…',self.relink)))
        self.random=QCheckBox('Losowo');self.repeat=combo(['Bez pętli','Cała lista','Ten utwór'])
        self.speed=combo(['0,75×','1×','1,25×','1,5×','2×']);self.speed.setCurrentIndex(data.get('speed',1))
        self.eq=combo(list(core.EQ));self.eq.setCurrentIndex(data.get('eq',0))
        for obj in [self.speed,self.eq]:obj.currentIndexChanged.connect(lambda *_:self.replay())
        self.sleep=combo(['Bez timera','5 min','15 min','30 min','60 min']);self.sleep.currentIndexChanged.connect(self.set_sleep)
        v.addLayout(row(self.random,(self.repeat,1),(self.sleep,1)))
        v.addLayout(row('Korektor',(self.eq,1),'Tempo',(self.speed,1)))
        self.vol=QSlider(Qt.Horizontal);self.vol.setAccessibleName('Głośność');self.vol.setRange(0,100)
        self.voln=label('');self.vol.valueChanged.connect(self.volume);self.vol.setValue(data.get('volume',55));self.volume(self.vol.value())
        v.addLayout(row('Głośność',(self.vol,1),self.voln))
        v.addLayout(row(btn('Wstecz',lambda:self.step(-1)),(self.play,1),btn('Dalej',lambda:self.step(1))))
        self.status=label('Przeciągaj utwory na liście. Kręć kółkiem, aby zmienić głośność.','mini',True);v.addWidget(self.status)
        self.bar=QWidget(None,Qt.Tool|Qt.WindowStaysOnTopHint);self.bar.setWindowTitle('Fala');self.bar.setStyleSheet(STYLE)
        mini=QVBoxLayout(self.bar);self.mini_label=label('');mini.addWidget(self.mini_label)
        self.smallplay=btn('Graj',self.toggle)
        mini.addLayout(row(btn('◀',lambda:self.step(-1)),self.smallplay,btn('▶',lambda:self.step(1)),btn('Fala',self.expand)))
        self.bar.setFixedSize(302,106)
        self.timer=QTimer(self);self.timer.timeout.connect(self.tick);self.timer.start(140)
        QApplication.instance().installEventFilter(self)
        self.draw();self.show_song()
    def item(self):return self.tracks[self.index]
    def key(self):return 'demo'+str(self.item()['demo']) if 'demo' in self.item() else self.item()['path']
    def bookmark(self):self.positions[self.key()]=self.engine.position
    def persist(self):
        self.bookmark()
        data=dict(list=self.tracks,stars=sorted(self.liked),positions=self.positions,index=self.index,volume=self.engine.volume,speed=self.speed.currentIndex(),eq=self.eq.currentIndex(),color=self.color.currentIndex())
        hub.put(self.start.store,self.project,'fala_11',json.dumps(data,ensure_ascii=False))
    def draw(self,*_):
        self.list.clear();q=self.query.text().casefold();self.visible=[]
        self.list.setDragDropMode(QAbstractItemView.NoDragDrop if q or self.stars.isChecked() else QAbstractItemView.InternalMove)
        icons=[QIcon(artwork(i)) for i in range(3)]
        for i,t in enumerate(self.tracks):
            fav=t['path'] in self.liked
            if (self.stars.isChecked() and not fav) or q not in ' '.join((t['title'],t['artist'],t.get('album',''))).casefold():continue
            self.visible.append(i)
            name=('♥  ' if fav else '')+t['title']+'  ·  '+core.times(t['length'])+'\n'+t['artist']+('   /   '+t['album'] if t.get('album') else '')
            it=QListWidgetItem(icons[i%3],name,self.list);it.setData(Qt.UserRole,i);it.setToolTip(t['path'])
            if self.index==i:self.list.setCurrentItem(it)
    def reorder(self,*_):
        if self.list.count()!=len(self.tracks):return
        t=self.item();self.tracks=[self.tracks[self.list.item(i).data(Qt.UserRole)] for i in range(self.list.count())]
        self.index=self.tracks.index(t)
        for i in range(len(self.tracks)):self.list.item(i).setData(Qt.UserRole,i)
        self.deck.update()
    def selected(self):
        if not self.list.currentItem():raise ValueError('Zaznacz utwór na liście.')
        return self.list.currentItem().data(Qt.UserRole)
    def star(self):
        k=self.tracks[self.selected()]['path'];self.liked.symmetric_difference_update([k]);self.draw()
    def remove(self):
        j=self.selected();active=self.item();old=self.tracks.pop(j);self.liked.discard(old['path']);self.positions.pop(old['path'],None)
        if not self.tracks:self.tracks=core.demos()
        if active is old:self.engine.halt();self.engine.position=0;self.index=min(j,len(self.tracks)-1)
        else:self.index=self.tracks.index(active)
        self.draw();self.show_song();self.persist()
    def clear(self):
        if confirm(self,'Usunąć kolejkę, ulubione i zapisane pozycje w tym projekcie? Pliki pozostaną na dysku. Wrócą trzy nagrania demo.'):
            self.engine.halt();self.engine.position=0;self.index=0;self.liked.clear();self.positions.clear();self.tracks=core.demos();self.query.clear();self.stars.setChecked(False);self.draw();self.show_song();self.persist()
    def show_song(self):
        t=self.item();self.deck.seek.setRange(0,max(1,round(t['length']*10)));self.deck.seek.setValue(round(self.engine.position*10))
        self.cover=artwork(self.index)
        try:
            raw=core.info(t['path'],True)
            if raw:self.cover.loadFromData(raw)
        except Exception:pass
        self.deck.update();self.buttons()
    def buttons(self):
        self.play.setText('Pauza' if self.engine.running else 'Odtwórz');self.smallplay.setText('Pauza' if self.engine.running else 'Graj')
        self.mini_label.setText(self.item()['title'][:28]+'   ·   '+core.times(self.engine.position))
    def select(self,i,play=True):
        self.bookmark();self.engine.halt();self.index=i
        self.engine.position=self.positions.get(self.key(),0.)
        if self.engine.position>=self.item()['length']-.3:self.engine.position=0
        if i in self.visible:self.list.setCurrentRow(self.visible.index(i))
        self.show_song()
        if play:self.start_audio()
    def start_audio(self):
        self.default_device=core.output_id();self.last_device=time.monotonic()
        self.status.setText(self.item()['title'][:65])
        self.engine.start(self.item()['path'],self.engine.position,[.75,1,1.25,1.5,2][self.speed.currentIndex()],core.EQ[self.eq.currentText()])
        self.buttons()
    def replay(self):
        if self.engine.running:self.start_audio()
    def seek(self,at):
        self.engine.position=at;self.replay()
    def toggle(self):
        if self.engine.running:self.engine.halt();self.bookmark()
        elif self.list.currentItem() and self.selected()!=self.index:self.select(self.selected())
        else:self.start_audio()
        self.buttons()
    def volume(self,n):
        self.engine.volume=n;self.voln.setText(str(n)+'%')
    def step(self,n,auto=False):
        a=self.visible or list(range(len(self.tracks)))
        j=a.index(self.index) if self.index in a else -1
        if auto:
            self.engine.position=0
            if self.repeat.currentIndex()==2:return self.start_audio()
            if j==len(a)-1 and not self.repeat.currentIndex() and not self.random.isChecked():self.buttons();self.deck.seek.setValue(0);return
        i=a[(j+n)%len(a)]
        if self.random.isChecked() and len(a)>1:i=random.choice([k for k in a if k!=self.index])
        self.select(i)
    def tick(self):
        if self.stop_at and time.monotonic()>=self.stop_at:self.engine.halt();self.sleep.setCurrentIndex(0);self.buttons()
        if self.start.h.w.project!=self.project:self.close();return
        if self.engine.running and time.monotonic()-self.last_device>1:
            self.last_device=time.monotonic()
            if self.default_device and core.output_id()!=self.default_device:
                self.engine.halt();self.bookmark();self.buttons()
                self.status.setText('Zmiana wyjścia audio. Naciśnij Odtwórz, by wznowić.')
        while not self.engine.done.empty():
            token,msg=self.engine.done.get()
            if token is not self.engine.token or token.is_set():continue
            self.engine.running=False
            if msg:
                self.status.setText('Nie odtworzono • '+msg[:115]);self.buttons()
                if not Path(self.item()['path']).is_file() and len(self.visible)>1 and self.broken<len(self.visible)-1:
                    self.broken+=1;self.step(1)
            else:self.broken=0;self.step(1,True)
        if self.engine.running:
            if not self.deck.seek.isSliderDown():self.deck.seek.setValue(int(self.engine.position*10))
            self.deck.update();self.buttons()
            if time.monotonic()-self.last>12:
                self.last=time.monotonic()
                if not self.start.store.db.in_transaction:self.persist()
    def set_sleep(self,i):
        self.stop_at=time.monotonic()+[0,5,15,30,60][i]*60 if i else None
    def mini(self):self.bar.show();self.showMinimized();self.bar.showNormal();self.bar.raise_()
    def expand(self):self.bar.hide();self.showNormal();self.raise_();self.activateWindow()
    def eventFilter(self,obj,e):
        if obj is self.bar and e.type()==QEvent.Close:
            if self.isMinimized():QTimer.singleShot(0,self.expand)
        if e.type()==QEvent.KeyPress:
            action={Qt.Key_MediaPlay:self.toggle,Qt.Key_MediaTogglePlayPause:self.toggle,Qt.Key_MediaPause:lambda:self.engine.halt(),Qt.Key_MediaNext:lambda:self.step(1),Qt.Key_MediaPrevious:lambda:self.step(-1)}.get(e.key())
            if action and not e.isAutoRepeat():action();return True
        return False
    def closeEvent(self,e):
        self.timer.stop();self.engine.halt();self.bar.hide();self.bar.deleteLater();QApplication.instance().removeEventFilter(self);self.persist();super().closeEvent(e)
    def choose(self):
        f=QFileDialog.getOpenFileNames(self,'Muzyka i playlisty','','Muzyka (*.mp3 *.m4a *.aac *.wav *.flac *.ogg *.opus *.m3u8 *.m3u)')[0]
        if f:self.add(f)
    def folder(self):
        p=QFileDialog.getExistingDirectory(self,'Biblioteka muzyki')
        if p:self.add([p])
    def add(self,files,play=False):
        known={os.path.normcase(t['path']):i for i,t in enumerate(self.tracks)}
        def job(cancel,report):
            result=[];bad=0;first=None
            for i,p in enumerate(core.sources(files)):
                if cancel.is_set():raise InterruptedError('Przerwano odczyt.')
                if i%30==0:report(f'Odczytano {i} nazw')
                if i>=20000:raise ValueError('Dodaj mniejsze foldery, do 20 tys. pozycji jednocześnie.')
                name=os.path.normcase(str(p))
                if name in known:
                    if first is None:first=name
                    continue
                try:t=core.info(p)
                except Exception:bad+=1;continue
                if first is None:first=os.path.normcase(t['path'])
                known[os.path.normcase(t['path'])]=1;result.append(t)
            return result,bad,first
        def done(data):
            if self.start.windows.get('fala') is not self:return
            tracks,bad,first=data;self.tracks.extend(tracks)
            self.query.clear();self.stars.setChecked(False);self.draw()
            if first and (play or not self.engine.running):
                idx=next((i for i,t in enumerate(self.tracks) if os.path.normcase(t['path'])==first),None)
                if idx is not None:self.select(idx,play)
            self.status.setText(f'Dodano {len(tracks)}   •   Pominięto {bad} uszkodzonych lub niedostępnych plików.');self.persist()
        comparison.run_job(self.start.h.w,self,'Biblioteka muzyki',job,done)
    def relink(self):
        i=self.selected();old=Path(self.tracks[i]['path']).parent
        folder=QFileDialog.getExistingDirectory(self,'Wskaż nowe miejsce folderu '+old.name)
        if not folder:return
        pairs=[(j,Path(t['path']),Path(folder)/Path(t['path']).name) for j,t in enumerate(self.tracks)
               if 'demo' not in t and Path(t['path']).parent==old and not Path(t['path']).is_file()]
        pairs=[(j,p,q) for j,p,q in pairs if q.is_file() and not q.is_symlink()]
        if not pairs:raise ValueError('Nie znaleziono brakujących utworów o zgodnych nazwach w tym folderze.')
        if not confirm(self,f'Zaktualizować {len(pairs)} brakujących wpisów w kolejce? Zmienią się tylko ścieżki z tego folderu.'):return
        for j,p,q in pairs:
            self.tracks[j]['path']=str(q)
            if str(p) in self.positions:self.positions[str(q)]=self.positions.pop(str(p))
            if str(p) in self.liked:self.liked.remove(str(p));self.liked.add(str(q))
        self.draw();self.show_song();self.persist()
    def replace(self):
        i=self.selected();path=QFileDialog.getOpenFileName(self,'Wskaż utwór ponownie')[0]
        if not path:return
        track=core.info(path);old=self.tracks[i]['path']
        if i==self.index:self.engine.halt();self.bookmark()
        position=min(self.positions.pop(old,0),track['length'])
        self.positions[track['path']]=position
        if i==self.index:self.engine.position=position
        self.tracks[i]=track
        if old in self.liked:self.liked.discard(old);self.liked.add(track['path'])
        self.draw();self.show_song();self.persist()
    def tape(self):
        chosen=[self.tracks[i] for i in self.visible]
        if not chosen:raise ValueError('Brak utworów na liście.')
        total=sum(Path(t['path']).stat().st_size for t in chosen)
        limit,ok=QInputDialog.getInt(self,'Składanka na USB',f'Widoczne utwory • {len(chosen)}   /   {total/1e6:.2f} MB\nLimit rozmiaru utworów w MB',max(1,math.ceil(total/1e6)),1,1000000)
        if not ok:return
        out=QFileDialog.getExistingDirectory(self,'Wybierz folder lub pendrive na kopie z playlistą')
        if out:comparison.run_job(self.start.h.w,self,'Tworzenie składanki',lambda c,r:core.tape(chosen,out,limit*1000000,c.is_set,r),reveal)
    def dragEnterEvent(self,e):
        if e.mimeData().hasUrls():e.acceptProposedAction()
    def dropEvent(self,e):self.add([Path(u.toLocalFile()) for u in e.mimeData().urls() if u.isLocalFile()])

