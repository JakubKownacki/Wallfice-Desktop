"""Visual controls for offline projects. No browser, script execution or network reads."""
import base64,copy
from pathlib import Path
from PySide6.QtCore import Qt,QRect,QTimer
from PySide6.QtGui import QPainter,QColor,QFont,QFontMetrics,QPixmap
from PySide6.QtWidgets import (QWidget,QVBoxLayout,QListWidget,QListWidgetItem,QPlainTextEdit,QInputDialog,QCheckBox,QTabWidget,
    QSplitter,QDialog,QFormLayout,QComboBox,QLineEdit,QScrollArea,QFileDialog,QSizePolicy)
from wallfice.office import webcraft as craft,sites_local as sites,site_layouts as variants
from .dom_widgets import row,label,btn,edit,card,combo,num,guarded,notice,confirm,save,STYLE
def cover(style,palette):
    """Native preview for combinations without a packaged PNG or SVG plugin."""
    ink,paper,accent=map(QColor,sites.PALETTES[palette])
    image=QPixmap(520,420)
    image.fill(Qt.transparent)
    paint=QPainter(image)
    paint.setRenderHint(QPainter.Antialiasing)
    paint.setPen(Qt.NoPen)
    paint.setBrush(accent)
    paint.drawRoundedRect(0,0,520,420,190,190)
    if style=='Aplikacja':
        paint.setBrush(ink)
        paint.drawRoundedRect(72,84,376,253,20,20)
        paint.setBrush(paper)
        paint.drawRoundedRect(80,92,360,237,14,14)
        paint.setBrush(ink)
        paint.drawEllipse(100,109,20,20)
        paint.drawRect(79,142,362,9)
        paint.drawRect(170,146,9,184)
        for i,width in enumerate((177,144,112)):paint.drawRect(219,190+42*i,width,9)
    else:
        paint.setBrush(ink)
        paint.drawEllipse(106,56,308,308)
        paint.setPen(paper)
        font=QFont('Georgia')
        font.setPixelSize(150)
        paint.setFont(font)
        paint.drawText(image.rect(),Qt.AlignCenter,style[:1].upper())
    paint.end()
    return image


class Canvas(QWidget):
    def __init__(self):
        super().__init__();self.data=None;self.mobile=False;self.setMinimumWidth(280)
        self.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Preferred)
    def load(self,data,palette,mail):
        d=craft.defaults(data)
        if self.data==d and self.palette==palette and self.mail==mail:
            self.update()
            return
        self.data=d;self.palette=palette;self.mail=mail
        self.images=[]
        from ..office.site_art import visuals
        previous = getattr(self,'_decoded',{})
        self._decoded={}
        from ..office.site_intent import composition
        pictures=d['_photos']
        if d.get('_art') and not composition(d,None)[0]:pictures=visuals(d)
        for val,alt in pictures:
            p=previous.get(val)
            if p is None:
                p=QPixmap()
                p.loadFromData(base64.b64decode(val))
            self._decoded[val]=p
            self.images.append(p)
        if not self.images and not d.get('_art'):
            idx=list(craft.COPY).index(d['_style']);j=list(sites.PALETTES).index(palette)
            pm=QPixmap(str(Path(craft.__file__).parents[1]/'resources'/f'site{idx}-{j}.png'))
            self.images.append(cover(d['_style'],palette) if pm.isNull() else pm)
        self.update()
    def hit(self,ev):
        if not self.data or not hasattr(self,'designer') or getattr(self,'first_use',False) or not self.data.get('_art'):return
        for rect,key in reversed(getattr(self,'hits',())):
            if rect.contains(ev.position().toPoint()):return key
    def mouseMoveEvent(self,ev):
        target=self.hit(ev)
        self.setCursor(Qt.PointingHandCursor if target is not None else Qt.ArrowCursor)
        self.setToolTip('Kliknij, aby zmienić zdjęcie' if isinstance(target,int) else 'Kliknij, aby edytować' if target else '')
    def mousePressEvent(self,ev):
        key=self.hit(ev)
        if key is not None and ev.button()==Qt.LeftButton:
            guarded(self,lambda:self.designer.select_part(key))()
        else:super().mousePressEvent(ev)
    def paintEvent(self,ev):
        if not self.data:return
        if getattr(self,'first_use',False):
            p=QPainter(self)
            p.fillRect(self.rect(),QColor('#f6f9fc'))
            p.setPen(QColor('#0d304b'))
            font=p.font()
            font.setPixelSize(21)
            font.setBold(True)
            p.setFont(font)
            p.drawText(20,90,self.width()-40,60,Qt.AlignCenter|Qt.TextWordWrap,'Tu zobaczysz swoją stronę')
            font.setPixelSize(15)
            font.setBold(False)
            p.setFont(font)
            p.drawText(32,155,self.width()-64,145,Qt.AlignHCenter|Qt.AlignTop|Qt.TextWordWrap,
                'Opisz swój pomysł po lewej i wybierz „Zrób z AI”.\nMożesz też przeciągnąć tutaj własne zdjęcia.')
            p.end()
            return
        if self.data.get('_art'):
            from .site_canvas import paint
            return paint(self)
        d=self.data;ink,paper,accent=sites.PALETTES[self.palette]
        p=QPainter(self);p.setRenderHint(QPainter.Antialiasing);p.setRenderHint(QPainter.SmoothPixmapTransform)
        w=self.width();pad=max(18,int(w*.06));mw=w-2*pad
        small=w<530;style=d['_style'];serif=style in ('Kawiarnia','Pracownia','Restauracja','Książka','Noclegi')
        shape=variants.resolve(d)
        mirror=shape in ('mirror','editorial','atlas') and not small
        poster=shape in ('poster','schedule','catalog','stage')
        mag=shape in ('mag','editorial','menu','press')
        serif|=shape in ('press','atlas')
        small|=shape in ('product','press','stage')
        bg,fg,highlight=(accent,ink,ink) if poster else (paper,ink,ink) if mag else (ink,paper,accent)
        def rect(x,y,width,height,color,r=0):
            p.setPen(Qt.NoPen);p.setBrush(QColor(color));p.drawRoundedRect(x,y,width,height,r,r)
        def txt(t,x,y,width,color,size=14,bold=False,display=False,lim=0):
            f=QFont('Georgia' if serif and display else 'Segoe UI');f.setPixelSize(size)
            f.setBold(bold and not (serif and display));f.setItalic(serif and display and style=='Kawiarnia')
            p.setFont(f);p.setPen(QColor(color));fm=QFontMetrics(f)
            if lim:t=fm.elidedText(t,Qt.ElideRight,width)
            flags=Qt.AlignLeft|Qt.AlignTop|Qt.TextWrapAnywhere if lim else Qt.AlignLeft|Qt.AlignTop|Qt.TextWordWrap
            height=fm.height()+3 if lim else fm.boundingRect(QRect(0,0,width,5000),flags,t).height()+3
            p.drawText(QRect(x,y,width,height),flags,t)
            return y+height
        def pic(pm,x,y,width,height):
            im=pm.scaled(width,height,Qt.KeepAspectRatio,Qt.SmoothTransformation)
            p.drawPixmap(x+(width-im.width())//2,y+(height-im.height())//2,im)
        rect(0,0,w,self.height(),paper)
        rect(pad,17,28,28,ink,9);rect(pad+7,24,14,14,accent,7)
        txt(d['brand'],pad+36,20,mw-(96 if small else 210),ink,16,True,lim=1)
        txt('Menu' if small else 'O nas     Kontakt  ↗',w-pad-(42 if small else 135),22,145,ink,12,True,lim=1)
        lead=mw if small or shape=="catalog" else int(mw*.51)
        x=pad if not mirror or small else w-pad-lead
        def hero():
            y=txt(d['tag'].upper(),x,102,lead,highlight,11,True,lim=1)+10
            y=txt(d['line'][:128],x,y,lead,fg,min(46,max(31,w//17)),True,True)+10
            y=txt(d['intro'][:235],x,y,lead,fg,15)+15
            rect(x,y,min(lead,164),39,ink if poster else accent,11)
            txt((d['heading'] if 'offer' in d['_order'] else 'Kontakt')+'    ↓',x+16,y+10,min(lead-26,137),paper if poster else ink,13,True,lim=1)
            return y+39
        p.save();p.setClipRect(0,0,0,0);end=hero();p.restore()
        iw=mw if small else int(mw*.43);ih=int(iw*(.44 if shape in ('product','press','stage') else .80))
        y=end+ih+59 if small else max(end+44,140+ih)
        if shape=='catalog':y=end+40
        rect(0,62,w,y-62,bg);hero()
        if shape!='catalog':pic(self.images[0],pad if mirror or small else w-pad-iw,end+19 if small else 62+(y-62-ih)//2,iw,ih)
        for key in d['_order']:
            if key=='offer':
                y=txt(d['heading'],pad,y+36,mw,ink,30,True,True)+17;tops=[]
                for j,k in enumerate(('first','second','third')):
                    if not d[k] and not d['desc'+str(j+1)]:continue
                    stacked=small or shape in ('menu','schedule','portfolio','editorial','product','stage')
                    cw=mw if stacked else (mw-32)//3;cx=pad if stacked else pad+j*(cw+16)
                    rect(cx,y,cw,1,ink);z=txt('0'+str(j+1),cx,y+12,cw,ink,12,True)
                    z=txt(d[k],cx,z+9,cw,ink,19,True,True)+5
                    z=txt(d['desc'+str(j+1)],cx,z,cw,ink,13)+19;tops.append(z)
                    if stacked:y=z
                y=max(tops,default=y)+12
                for item,price in list(d.get('_prices',{}).items())[:12]:
                    y=txt(str(item)+'    ·    '+str(price),pad,y,mw,ink,15,True)+10
                if shape=='catalog' and d.get('_prices'):
                    y=txt('Sprawdź kalkulator w podglądzie przeglądarki',pad,y,mw,ink,13)+24
            if key=='story':
                rect(0,y,w,1500,accent)
                y=txt(d['storytitle'],pad,y+32,mw,ink,27,True,True)+8
                y=txt(d['about'],pad,y,mw,ink,16)+32
                rect(0,y,w,self.height(),paper)
            if key=='gallery' and len(self.images)>1:
                iw=mw//(len(self.images)-1)
                for j,img in enumerate(self.images[1:]):pic(img,pad+j*iw,y+17,iw-8,157)
                y+=193
            if key=='questions':
                for i in ('1','2'):
                    if d['faq'+i] and d['answer'+i]:y=txt('＋   '+d['faq'+i],pad,y+18,mw,ink,15,True)+14
        rect(0,y+26,w,1000,ink);y=txt(d['contact'],pad,y+55,mw,paper,26,True,True)+9
        y=txt('  ·  '.join(v for v in (self.mail,d['phone'],d['location'],d['hours']) if v),pad,y,mw,accent,13)+36
        p.end()
        if self.minimumHeight()!=y:QTimer.singleShot(0,self,lambda:self.setMinimumHeight(y))
class Designer(QWidget):
    def __init__(self,studio):
        super().__init__();self.studio=studio
        layout=QVBoxLayout(self);layout.setContentsMargins(0,0,0,0)
        self.tabs=QTabWidget();self.tabs.setMaximumWidth(390);self.tabs.setMinimumWidth(300);self.tabs.setStyleSheet('QTabBar::tab{padding:9px 5px}')
        self.inputs={};self.pause=True
        def panel(title):
            wrap=QScrollArea();wrap.setWidgetResizable(True);wrap.setFrameShape(QScrollArea.NoFrame)
            cardw,v=card('card',12);wrap.setWidget(cardw);self.tabs.addTab(wrap,title)
            return v
        def field(v,k,name,mult=0):
            v.addWidget(label(name,'accent'))
            if mult:
                x=QPlainTextEdit();x.setFixedHeight(mult);x.setTabChangesFocus(True)
            else:x=edit();x.setMaxLength(185)
            x.setAccessibleName(name);x.textChanged.connect(self.dirty);self.inputs[k]=x;v.addWidget(x)
        v=panel('Start')
        v.addWidget(label('Co mam stworzyć?', 'title', True))
        v.addWidget(studio.prompt)
        studio.prompt.setPlaceholderText('Opisz stronę, którą chcesz utworzyć')
        v.addWidget(btn('Zrób z AI',studio.ai,'MessagesSquare','go'))
        self.stop=btn('Zatrzymaj dopracowywanie',studio.stop_design)
        self.stop.hide()
        v.addWidget(self.stop)
        v.addWidget(label('Wpisz temat lub przeciągnij zdjęcia. Dane firmy dodasz na karcie Kontakt.', 'mini', True))
        self.modify_panel=QWidget()
        m=QVBoxLayout(self.modify_panel)
        m.setContentsMargins(0,6,0,6)
        m.addWidget(label('Zmień tę stronę','accent'))
        self.instruction=edit('Opisz stronę, którą chcesz utworzyć')
        self.instruction.setAccessibleName('Polecenie edycji strony')
        self.instruction.setMaxLength(480)
        def run_edit():
            if studio.revise(self.instruction.text()):
                self.instruction.clear()
        self.instruction.returnPressed.connect(guarded(self,run_edit))
        m.addLayout(row((self.instruction,1),btn('Zmień',run_edit,'Check')))
        m.addLayout(row(btn('Galeria',lambda:studio.revise('Dodaj galerię zdjęć'),role='tag'),
                        btn('Uprość',lambda:studio.revise('Uprość projekt'),role='tag'),
                        btn('Na telefon',lambda:studio.revise('Popraw wygląd na telefonie'),role='tag')))
        v.addWidget(self.modify_panel)
        single=btn('Zapisz jako jeden plik HTML',lambda:studio.export(True),'Save')
        single.setToolTip('Strona, style, koszyk i osadzone zdjęcia w jednym pliku do otwarcia w przeglądarce.')
        v.addWidget(single)
        v.addSpacing(15)
        settings=QCheckBox('Więcej ustawień')
        v.addWidget(settings)
        controls=QWidget()
        opts=QVBoxLayout(controls)
        opts.setContentsMargins(0,0,0,0)
        controls.hide()
        settings.toggled.connect(controls.setVisible)
        opts.addWidget(label('Rodzaj strony', 'accent'))
        opts.addWidget(studio.kind)
        opts.addWidget(label('Układ nowej witryny','accent'))
        self.initial=combo(['Automatyczny',*variants.LAYOUTS])
        self.initial.setAccessibleName('Układ nowej witryny')
        opts.addWidget(self.initial)
        opts.addWidget(label('Kolory', 'accent'))
        opts.addWidget(studio.palette)
        opts.addWidget(btn('Utwórz ręcznie',studio.design,'Palette'))
        v.addWidget(controls)
        v.addStretch()
        v=panel('Treść')
        self.offer_button=btn('Produkty i ceny',self.edit_offer,'Table2','go')
        v.addWidget(self.offer_button)
        field(v,'brand','Nazwa');field(v,'line','Główny nagłówek',77);field(v,'intro','Wprowadzenie',116)
        field(v,'tag','Nadtytuł');field(v,'heading','Nazwa oferty')
        for i,k in enumerate(('first','second','third'),1):
            field(v,k,'Pozycja '+str(i));field(v,'desc'+str(i),'Opis',88)
        field(v,'storytitle','Tytuł historii');field(v,'about','Historia',134)
        for k in ('1','2'):
            field(v,'faq'+k,'Pytanie '+k);field(v,'answer'+k,'Odpowiedź',90)
        v.addStretch()
        v=panel('Układ');v.addWidget(label('Układ strony','accent'))
        self.kind=combo(['Automatyczny',*variants.LAYOUTS]);self.kind.setAccessibleName('Układ strony');v.addWidget(self.kind)
        v.addWidget(label('Kalkulator używa stałych cen w złotych. Dodaj je w opisie lub w menu Projekty → Cennik z XLSX.','mini',True))
        self.kind.currentTextChanged.connect(self.dirty)
        v.addWidget(label('Sekcje i kolejność','accent'));self.order=QListWidget();self.order.setMinimumHeight(163)
        self.order.setDragDropMode(QListWidget.InternalMove)
        self.order.setToolTip('Przeciągnij sekcję, aby zmienić kolejność.')
        self.order.model().rowsMoved.connect(self.dirty)
        self.order.itemChanged.connect(self.dirty);v.addWidget(self.order)
        v.addLayout(row(btn('↑ Wyżej',lambda:self.move(-1)),btn('↓ Niżej',lambda:self.move(1))))
        v.addWidget(label('Pierwsze zdjęcie zastąpi ilustrację. Kolejne trafią do galerii. Zdjęcia zostaną osadzone w HTML.','mini',True))
        self.images=QListWidget();self.images.setMinimumHeight(94);v.addWidget(self.images)
        self.images.setDragDropMode(QListWidget.InternalMove)
        self.images.setToolTip('Przeciągnij zdjęcie, żeby zmienić kolejność. Pierwsze będzie okładką.')
        self.images.model().rowsMoved.connect(self.reorder_photos)
        self.images.itemDoubleClicked.connect(lambda *_:self.caption())
        v.addLayout(row(btn('Dodaj zdjęcie',self.add_photo),btn('Opis',self.caption),btn('Usuń',self.drop_photo)))
        v.addStretch()
        v=panel('Kontakt')
        v.addWidget(label('Uzupełnij tylko dane, które chcesz pokazać. Puste pola nie pojawią się na stronie.','mini',True))
        for key,title,hint in [('contact','Nagłówek','Kontakt'),('mail','Publiczny e-mail','Wpisz adres e-mail'),('phone','Telefon','Wpisz numer telefonu'),('location','Adres lub miejsce','Dodaj miasto lub ulicę'),('hours','Godziny lub data wydarzenia','Dodaj godziny otwarcia')]:
            field(v,key,title)
            self.inputs[key].setPlaceholderText(hint)
        v.addWidget(label('E-mail włącza przycisk otwierający pocztę odwiedzającego.','mini',True))
        self.download_option=QCheckBox('Pokaż linki do pobrania aplikacji')
        v.addWidget(self.download_option)
        group=QWidget()
        extra=QVBoxLayout(group)
        extra.setContentsMargins(0,0,0,0)
        field(extra,'weburl','Instalator · link HTTPS')
        field(extra,'usburl','Wersja USB · link HTTPS')
        for key in ('weburl','usburl'):self.inputs[key].setMaxLength(2048)
        self.download_option.toggled.connect(group.setVisible)
        group.hide()
        v.addWidget(group)
        v.addStretch()
        v=panel('Menu')
        v.addWidget(btn('Podgląd na tablecie · 768 px',lambda:studio.browser(768),'Eye'))
        v.addWidget(label('Wyszukiwarki i udostępnianie','accent'))
        v.addWidget(label('Puste pola użyją treści strony.','mini',True))
        field(v,'seo_title','Tytuł w przeglądarce')
        field(v,'seo_description','Opis strony',82)
        v.addWidget(label('Nazwy odnośników w menu','accent'))
        for key,title in {**craft.SECTIONS,'zapytanie':'Formularz','kontakt':'Kontakt'}.items():
            field(v,'nav_'+key,title)
            self.inputs['nav_'+key].setMaxLength(40)
        from .site_actions import multi
        v.addWidget(btn('Zapisz podstrony w ZIP',lambda:multi(studio) if studio.ensure() else None))
        v.addStretch()
        side,holder=card('card',9)
        self.toggle=btn('Telefon',self.mobile,'Scan')
        from .easy_start import BarTitle
        holder.addLayout(row((BarTitle('Podgląd strony','accent'),1),btn('Inny układ',self.another),self.toggle,btn('Pełny widok',studio.browser,'Eye')))
        self.preview=QScrollArea();self.preview.setFrameShape(QScrollArea.NoFrame);self.preview.setWidgetResizable(True);self.preview.setAlignment(Qt.AlignHCenter|Qt.AlignTop)
        self.canvas=Canvas();self.canvas.designer=self;self.canvas.setMouseTracking(True);self.preview.setWidget(self.canvas);holder.addWidget(self.preview,1)
        layout.addLayout(row((self.tabs,4),(side,9)),1)
        self.clock=QTimer(self);self.clock.setSingleShot(True);self.clock.timeout.connect(self.update_page)
        self.pending=False
    def select_part(self,key):
        if not self.studio.ensure():return
        if key=='offer':return self.edit_offer()
        if isinstance(key,int):
            path=QFileDialog.getOpenFileName(self,'Wybierz zdjęcie','','Zdjęcia (*.png *.jpg *.jpeg *.webp)')[0]
            if not path:return
            from ..office.site_art import images
            current=list(images(self.studio.data))
            item=craft.photo(Path(path),'Zdjęcie '+str(key+1))
            if key<len(current):current[key]=item
            else:current.append(item)
            if sum(len(x[0]) for x in current)>2050000:raise ValueError('Zdjęcia są zbyt duże.')
            self.photos=current;self.reload_photos();self.dirty();return self.update_page()
        self.tabs.setCurrentIndex(1)
        field=self.inputs[key]
        self.tabs.currentWidget().ensureWidgetVisible(field)
        field.setFocus();field.selectAll()
    def edit_offer(self):
        if self.update_page():
            from .site_actions import edit_offer
            edit_offer(self.studio)

    def another(self):
        if not self.update_page():return
        st=self.studio
        if st.data.get('_art'):
            self.variation=(st.data.get('_variation',0)+1)%6
            self.kind.setCurrentIndex(0)
            self.dirty()
            if self.update_page():
                self.preview.verticalScrollBar().setValue(0)
            return
        layouts=list(variants.LAYOUTS.values())
        current=variants.resolve(self.studio.data)
        next_index=(layouts.index(current)+1)%len(layouts) if current in layouts else 0
        self.kind.setCurrentIndex(next_index+1)
        if self.update_page():
            self.preview.verticalScrollBar().setValue(0)
            self.studio.info.setText('Układ   ·   '+self.kind.currentText()+'     /     Wybierz „Pełny widok”, aby sprawdzić stronę.')
    def mobile(self):
        self.canvas.mobile=not self.canvas.mobile;self.canvas.setMaximumWidth(375 if self.canvas.mobile else 16777215)
        self.toggle.setText('Komputer' if self.canvas.mobile else 'Telefon')
    def dirty(self,*_):
        if self.pause:return
        self.pending=True;self.clock.start(500)
    def update_page(self):
        if not self.pending:return True
        try:
            d=dict(self.studio.data)
            if getattr(self,'variation',None) is not None:
                d['_variation']=self.variation
                self.variation=None
            for k,x in self.inputs.items():
                if k!='mail':d[k]=(x.text() if isinstance(x,QLineEdit) else x.toPlainText()).strip()
            if d.get('_art'):
                from ..office.site_products import keep_prices
                keep_prices(self.studio.data,d)
            d['_layout']=self.kind.currentText();d['_photos']=self.photos[:]
            d['_order']=[self.order.item(i).data(Qt.UserRole) for i in range(self.order.count()) if self.order.item(i).checkState()==Qt.Checked]
            mail=self.inputs['mail'].text().strip();st=self.studio
            if d.get('_art') and st.palette.currentText()!=d.get('_base_palette'):
                d['_palette_override']=True
            files=sites.render(d,st.palette.currentText(),mail)
            from .site_actions import diff
            base=files
            if st.manual_change:
                st.snapshot();files=diff(st,files)
                if files is None:
                    self.load(st.data,st.mail);return False
                st.backup()
            st.data=d;st.mail=mail;st.base=base;st.manual_change=files!=base
            self.pending=False;self.clock.stop();st.set_files(files);st.dirty=True;st.snapshot()
            return True
        except Exception as exc:
            self.studio.info.setText(str(exc));return False
    def load(self,data,mail):
        self.pause=True;self.pending=False;self.clock.stop();d=craft.defaults(data)
        for k,x in self.inputs.items():
            value=d.get(k,'') if k!='mail' else mail
            if isinstance(x,QLineEdit):x.setText(value)
            else:x.setPlainText(value)
        self.offer_button.setVisible(bool(d.get('_art')))
        self.modify_panel.setVisible(bool(d.get('_art')))
        self.download_option.setChecked(bool(d.get('weburl') or d.get('usburl') or d.get('_style')=='Aplikacja'))
        self.order.clear();self.kind.setCurrentText(d.get('_layout','Automatyczny'))
        for key in dict.fromkeys(d['_order']+list(craft.SECTIONS)):
            it=QListWidgetItem(craft.SECTIONS[key]);it.setData(Qt.UserRole,key)
            it.setCheckState(Qt.Checked if key in d['_order'] else Qt.Unchecked);self.order.addItem(it)
        self.photos=d['_photos'][:];self.reload_photos();self.pause=False
        self.canvas.load(d,self.studio.palette.currentText(),mail)
    def move(self,step):
        i=self.order.currentRow();j=i+step
        if i>=0 and 0<=j<self.order.count():
            self.order.insertItem(j,self.order.takeItem(i));self.order.setCurrentRow(j);self.dirty()
    def reload_photos(self):
        self.images.clear()
        for i,(_,alt) in enumerate(self.photos):self.images.addItem(('Okładka   ·   ' if not i else 'Galeria   ·   ')+alt)
    def add_photo(self):
        if len(self.photos)>=12:raise ValueError('Wybierz do 12 zdjęć.')
        f=QFileDialog.getOpenFileName(self,'Wybierz zdjęcie','','Zdjęcia (*.png *.jpg *.jpeg *.webp)')[0]
        if not f:return
        alt,ok=QInputDialog.getText(self,'Tekst alternatywny','Co przedstawia zdjęcie?')
        if not ok:return
        item=craft.photo(Path(f),alt)
        if sum(len(x[0]) for x in self.photos+[item])>2050000:raise ValueError('Łączny rozmiar zdjęć jest za duży.')
        self.photos.append(item);self.reload_photos();self.dirty()
    def caption(self):
        i=self.images.currentRow()
        if i<0:return notice(self,'Najpierw wybierz zdjęcie z listy.')
        raw,old=self.photos[i]
        value,ok=QInputDialog.getText(self,'Opis zdjęcia','Co przedstawia zdjęcie?',text=old)
        if ok and value.strip():
            self.photos[i]=(raw,value.strip()[:240])
            self.reload_photos();self.images.setCurrentRow(i);self.dirty()
    def reorder_photos(self,parent,first,last,dest,target):
        if self.pause:return
        items=self.photos[first:last+1]
        del self.photos[first:last+1]
        if target>last:target-=len(items)
        self.photos[target:target]=items
        for i,(_,alt) in enumerate(self.photos):
            self.images.item(i).setText(('Galeria   ·   ' if i else 'Okładka   ·   ')+alt)
        self.dirty()

    def drop_photo(self):
        i=self.images.currentRow()
        if i>=0:self.photos.pop(i);self.reload_photos();self.dirty()

