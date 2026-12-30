"""One native project window, reusing the existing profile, dashboard and file tools."""
from datetime import datetime
import json,re,threading,os
from pathlib import Path
from PySide6.QtWidgets import (QDialog,QWidget,QVBoxLayout,QHBoxLayout,QGridLayout,QFormLayout,
    QLineEdit,QPlainTextEdit,QComboBox,QSpinBox,QListWidget,QLabel,QScrollArea,QStackedWidget,
    QCheckBox,QFileDialog,QColorDialog,QSizePolicy,QAbstractItemView,QApplication,QPushButton,QFrame)
from PySide6.QtGui import QPixmap,QDesktopServices,QShortcut,QKeySequence,QColor,QIcon
from PySide6.QtCore import Qt,QTimer,QUrl,QSize,QThread,Signal
from .dom_widgets import row,label,btn,edit,combo,num,guarded,card,STYLE
from ..office import workshop as a,hub,launch_kit

HINTS=('Nazwa i krótki opis wystarczą. Wybierz znak po prawej stronie.',
'Przeciągnij zdjęcie lub wpisz nagłówek. Zmieniaj układ warstw i format.',
'Cena netto za jednostkę. Zmieniaj ilość i opcje, a kwota przeliczy się sama.',
'Zlecenia i kontakty zostają w projekcie. Koszty i wynik widzisz tylko Ty.',
'Wybierz zastosowanie. Program dobierze pola i statusy. Gotowy plik index.html działa lokalnie.',
'Wczytaj własne zdjęcia. Położenie nadruku jest wspólne dla całej serii.',
'Arkusze A4 w RGB, 300 dpi. Przy drukowaniu ustaw skalę 100%.',
'Dodaj filmy lub zdjęcia w kolejności montażu. Napisy wpisz w osobnych wierszach.',
'Wpisz tekst. Program zapisze nagranie WAV i zsynchronizowane napisy SRT.',
'Wybierz HTML lub osobny folder strony. Analiza nie uruchamia skryptów i nie zmienia oryginału.')
FILTER='Zdjęcia (*.png *.jpg *.jpeg *.webp *.bmp)'
class Task(QThread):
    message=Signal(str)
    def __init__(self,parent,job):
        super().__init__(parent);self.job=job;self.answer=None;self.error='';self.cancel=threading.Event()
    def check(self):
        if self.cancel.is_set():raise InterruptedError('Anulowano. Oryginały są bez zmian.')
        return False
    def run(self):
        try:self.answer=self.job(self.check,self.message.emit)
        except Exception as e:self.error=str(e) or type(e).__name__
def preview(i,d,p,stop,tell):
    from ..office import atelier_art as art
    if i==0:return [art.raw(art.mark(d,j,100)[0]) for j in range(12)]
    if i==1:return art.raw(art.design(d,p,d['format'],True))
    if i==5 and d['paths']:return art.raw(art.product(d['paths'][0],d,p,True))
    if i==6:return art.raw(art.print_card(d,p,True))
    if i in (2,3):return a.status(d,i)
    if i==4:
        from ..office.atelier_web import fields
        purpose,keys,kinds=fields(d)
        return (d.get('title') or purpose)+'\n\n'+'\n'.join('•   '+x+('    /    '+{'date':'data','time':'godzina','number':'liczba'}[k] if k!='text' else '') for x,k in zip(keys,kinds))+'\n•   Status\n\nSzukaj, filtruj i edytuj wpisy. Zapisuj kopie JSON i eksportuj dane do CSV.'
    if i==7 and d['paths']:
        from ..office.atelier_media import moments
        size=[(243,432),(480,270),(370,370)][d['aspect']]
        frame=next(moments(d['paths'][0],0,[0],size,stop,d['fit']))
        return art.raw(frame)
    if i==8:
        from ..office.atelier_media import pronounce
        return pronounce(d['text'],d['dictionary']) or 'Tutaj sprawdzisz, jak lektor przeczyta liczby, kwoty i skróty.'
    if i==9 and d['paths']:
        from ..office.atelier_web import site
        return site(None,d,stop,tell)
    return 'Przeciągnij pliki do tego okna lub użyj przycisku po lewej.'

class Studio(QDialog):
    def __init__(self,start,page=0,text=''):
        super().__init__(start.h.w)
        self.start=start;self.pid=start.h.w.project;self.p=launch_kit.load(start.store,self.pid)
        self.state=json.loads(hub.get(start.store,self.pid,'atelier13','{}'))
        self.state.setdefault('orders',[]);self.i=-1;self.inputs={};self.jobs=set();self.rev=0
        self.busy=None;self.last=None;self.loading=False;self.setAcceptDrops(True)
        self.setWindowTitle('Wallfice 1.3   /   Pracownia')
        self.setObjectName('dom')
        self.setStyleSheet(STYLE+'''QLabel[role="heading"]{font-size:20px}QScrollArea{border:0;background:white}
        QWidget#form{background:white}QListWidget#studioNav{background:#122d43;color:#ecf4fa;border:0;border-radius:6px;padding:5px}
        QListWidget#studioNav::item{border:0;padding:10px 6px}QListWidget#studioNav::item:selected{background:#216158;color:white}
        QPushButton:checked{background:#dcf4eb;border:2px solid #097660}QLabel#art{background:#edf1f3;border-radius:4px}''')
        g=self.screen().availableGeometry();self.resize(min(1120,g.width()-32),min(700,g.height()-66))
        layout=QVBoxLayout(self);layout.setContentsMargins(14,12,14,12)
        self.title=label('','heading');self.info=label('','mini',True)
        self.old=btn('Materiały dla firmy',self.kit,'BriefcaseBusiness')
        layout.addLayout(row(self.title,None,self.old,btn('Zamknij',self.reject)))
        layout.addWidget(self.info)
        main=QHBoxLayout();layout.addLayout(main,1)
        self.nav=QListWidget();self.nav.setObjectName('studioNav');self.nav.setAccessibleName('Pracownia')
        self.nav.addItems(a.NAMES);self.nav.setFixedWidth(185 if g.width()>950 else 158)
        main.addWidget(self.nav)
        self.scroll=QScrollArea();self.scroll.setWidgetResizable(True);self.scroll.setMinimumWidth(276)
        main.addWidget(self.scroll,5)
        self.right,box=card('card',12);main.addWidget(self.right,6)
        self.subtitle=label('Podgląd','title');box.addWidget(self.subtitle)
        self.stack=QStackedWidget();box.addWidget(self.stack,1)
        self.image=label('');self.image.setObjectName('art');self.image.setAlignment(Qt.AlignCenter)
        self.image.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Ignored)
        self.summary=QPlainTextEdit();self.summary.setReadOnly(True);self.summary.setAccessibleName('Wynik')
        signs=QWidget();grid=QGridLayout(signs);grid.setContentsMargins(0,0,0,0);self.signs=[];self.grid=grid
        for j in range(12):
            b=btn('',lambda j=j:self.pick(j));b.setCheckable(True);b.setToolTip('Znak '+str(j+1));b.setAccessibleName(b.toolTip())
            b.setIconSize(QSize(62,62));b.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Expanding)
            grid.addWidget(b,j//3,j%3);self.signs.append(b)
        orders=QWidget();ov=QVBoxLayout(orders);ov.setContentsMargins(0,0,0,0)
        self.filter=edit('Szukaj klienta lub zlecenia');self.filter.setAccessibleName('Filtr zleceń');self.filter.textChanged.connect(self.orders)
        self.list=QListWidget();self.list.setAccessibleName('Zlecenia');self.list.itemActivated.connect(self.load_order);self.list.itemClicked.connect(self.load_order)
        self.sums=label('','mini',True)
        ov.addLayout(row((self.filter,1),btn('Nowe',self.new_order)));ov.addWidget(self.list,1);ov.addWidget(self.sums)
        quote=QWidget();qv=QVBoxLayout(quote);self.figures=[]
        for j,k in enumerate(('Przed rabatem','Rabat','Netto','VAT','Do zapłaty')):
            amount=label('','title' if j==4 else '');amount.setAlignment(Qt.AlignRight)
            amount.setTextInteractionFlags(Qt.TextSelectableByMouse);self.figures.append(amount)
            qv.addLayout(row(label(k,'accent' if j==4 else ''),None,amount))
            line=QFrame();line.setFrameShape(QFrame.HLine);line.setStyleSheet('color:#dfebec');qv.addWidget(line)
        qv.addStretch()
        self.quote_note=label('Zapis obejmuje ofertę PDF i kalkulator HTML. Po akceptacji przenieś wycenę do Centrum firmy.','mini',True)
        qv.addWidget(self.quote_note)
        for part in (self.summary,self.image,signs,orders,quote):self.stack.addWidget(part)
        self.aux=btn('',self.extra);self.second=btn('',self.secondary);box.addLayout(row(self.aux,self.second))
        self.status=label('','mini',True);self.status.setMinimumWidth(42);self.status.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred);self.status.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.folder=btn('Otwórz folder',self.reveal,'FolderOpen');self.folder.hide()
        self.run=btn('Zapisz',self.export,'Save','go')
        self.cancel=btn('Anuluj',self.abort);self.cancel.hide()
        layout.addLayout(row((self.status,1),self.folder,self.cancel,self.run))
        self.timer=QTimer(self);self.timer.setSingleShot(True);self.timer.timeout.connect(guarded(self,self.refresh))
        self.nav.currentRowChanged.connect(self.open)
        initial=self.state.setdefault(str(page),{})
        initial.update(a.from_prompt(page,text))
        if start.paths and page in (1,3,5,6,7,9):
            files=list(map(str,start.paths))
            initial['paths']=list(dict.fromkeys(initial.get('paths',[])+files)) if page==3 else files[:1] if page in (1,9) else files
        self.nav.setCurrentRow(page)
        QShortcut(QKeySequence('Ctrl+S'),self,activated=guarded(self,self.export))

    def kit(self):
        if self.busy:return
        self.persist()
        from .launch_kit import open_kit
        open_kit(self.start)
        self.p=launch_kit.load(self.start.store,self.pid);self.changed()
    def open(self,i):
        if i<0:return
        if self.i>=0:self.persist()
        self.i=i;self.loading=True;self.rev+=1;self.inputs={};self.last=None;self.folder.hide()
        self.title.setText(a.NAMES[i]);self.info.setText(HINTS[i]);self.run.setText(a.ACTIONS[i])
        self.status.setText('');self.summary.clear();self.image.clear();self.pixmap=QPixmap()
        self.subtitle.setText({0:'Wybierz znak',2:'Podsumowanie wyceny',3:'Twoje zlecenia',4:'Pola aplikacji',7:'Pierwsze ujęcie',8:'Wymowa',9:'Wyniki analizy'}.get(i,'Podgląd'))
        self.stack.setCurrentIndex({0:2,3:3}.get(i,0))
        for button,labels in [(self.aux,{0:'Używaj tej marki',1:'Przywróć układ',2:'Przyjmij zlecenie',3:'Zapisz zlecenie',5:'Pokaż oryginał',7:'Zmień kolejność',8:'Posłuchaj',9:'Otwórz oryginał'}),(self.second,{0:'Dobierz kolor',2:'Zapisz jako ofertę',3:'Otwórz dokument',5:'Po zmianach',9:'Otwórz kopię'})]:
            button.setText(labels.get(i,''));button.setVisible(i in labels)
        self.second.setEnabled(i!=9)
        self.form=QWidget();self.form.setObjectName('form')
        self.v=QVBoxLayout(self.form);self.v.setSpacing(9)
        self.scroll.setWidget(self.form)
        self.s=self.state.setdefault(str(i),{})
        self.paths=list(self.s.get('paths',[]));self.links=self.s.get('links',[])
        self.layers=None
        if i in (1,3,5,6,7,9):
            b=btn({3:'Dołącz dokumenty',9:'Wybierz HTML',7:'Wybierz ujęcia'}.get(i,'Wybierz zdjęcia'),self.browse,'FolderOpen')
            self.files=label('','mini',True)
            self.v.addLayout(row(b,*([btn('Folder',self.directory)] if i==9 else []),btn('Wyczyść',lambda:self.attach([]))))
            self.v.addWidget(self.files);self.filenames()
        self.build()
        self.v.addStretch(1);self.loading=False
        if i==3:self.orders()
        self.changed()
    def field(self,k,l,default='',kind=None):
        value=self.s.get(k,default)
        if isinstance(default,bool):
            obj=QCheckBox(l);obj.setChecked(value);signal=obj.toggled;self.v.addWidget(obj)
        else:
            if isinstance(kind,list):
                obj=combo(kind);obj.setCurrentIndex(value);signal=obj.currentIndexChanged
            elif isinstance(kind,tuple):
                obj=num(*kind[:2],value,kind[2]);signal=obj.valueChanged
            elif type(kind)==int:
                obj=QPlainTextEdit();obj.setPlainText(str(value));obj.setFixedHeight(kind);signal=obj.textChanged
            else:
                obj=edit();obj.setMaxLength(240);obj.setText(str(value));signal=obj.textChanged
            obj.setAccessibleName(l)
            if type(kind)==int:
                self.v.addWidget(label(l,'mini'));self.v.addWidget(obj)
            else:
                lab=label(l,'mini',True);lab.setFixedWidth(108);self.v.addLayout(row(lab,(obj,1)))
        signal.connect(self.changed);self.inputs[k]=obj;return obj
    def build(self):
        f=self.field;i=self.i
        if i==0:
            f('brand','Nazwa marki',self.p.get('brand',''));f('line','Opis lub hasło',self.p.get('line',''),70)
            self.selected=self.s.get('logo',self.p.get('variant',0));self.pick(self.selected)
            f('color','Kolor',self.p.get('accent','')).setPlaceholderText('Automatycznie')
            for k,l in [('phone','Telefon'),('_mail','E-mail'),('location','Miejscowość')]:f(k,l,self.p.get(k,''))
            self.v.addWidget(label('Zestaw zawiera logo PNG i SVG, wizytówkę, papier firmowy, podpis, baner, avatar, stronę, ofertę i prezentację.','mini',True))
        if i==1:
            f('title','Nagłówek');f('price','Cena lub hasło');f('detail','Dopisek')
            f('format','Format',0,a.FORMATS);f('all','Zapisz wszystkie 7 formatów',False)
            f('layout','Układ',0,['Jasny','Ciemny','Odwrócony'])
            f('cut','Usuń tło zdjęcia',False);f('shadow','Cień pod zdjęciem',False);f('fit','Zmieść całe zdjęcie',True)
            self.v.addWidget(label('Przeciągaj warstwy. Ostatnia jest na wierzchu.','mini',True))
            self.layers=QListWidget();self.layers.setAccessibleName('Warstwy')
            self.layers.addItems(self.s.get('layers',['Zdjęcie','Marka','Nagłówek','Cena i opis']))
            self.layers.setFixedHeight(161);self.layers.setDragDropMode(QAbstractItemView.InternalMove)
            self.layers.model().rowsMoved.connect(self.changed);self.v.addWidget(self.layers)
            for k,l,mn,mx,v in [('alpha','Krycie zdjęcia',0,100,100),('scale','Skala zdjęcia',10,170,100),('dx','Przesuń w bok',-70,70,0),('dy','Przesuń w dół',-70,70,0),('textsize','Rozmiar tytułu',45,150,100),('ty','Pozycja tytułu',-20,20,0)]:f(k,l,v,(mn,mx,' %'))
        if i==2:
            f('title','Nazwa usługi');f('area','Ilość','1');f('unit','Jednostka','m²');f('rate','Cena netto')
            f('option','Nazwa dodatku','Dodatek');f('extra','Za jednostkę','0');f('include','Uwzględnij dodatek',True)
            f('fee','Opłata stała','0');f('discount','Rabat (%)','0');f('vat','VAT (%)','0');f('client','Klient')
        if i==3:
            f('client','Klient');f('contact','Kontakt');f('title','Zlecenie');f('status','Stan',0,a.STATUSES)
            f('deadline','Termin').setPlaceholderText('RRRR-MM-DD')
            for k,l in [('value','Wartość (zł)'),('deposit','Zaliczka'),('paid','Dalsze wpłaty'),('cost','Koszty')]:f(k,l,'0')
            f('history','Historia kontaktów','',92);self.v.addWidget(btn('Dodaj datę kontaktu',lambda:self.inputs['history'].appendPlainText(datetime.now().strftime('%Y-%m-%d %H:%M  '))))
        if i==4:
            f('purpose','Zastosowanie',0,list(a.PURPOSES));f('title','Nazwa')
            f('fields','Własne pola po przecinku lub wierszami','',100)
            self.v.addWidget(label('Puste pole zachowuje automatyczne ustawienia. Wpisy są prywatne dla tej przeglądarki. Instalacja jako aplikacja wymaga HTTPS lub localhost.','mini',True))
        if i==5:
            f('surface','Nadruk',0,['Bez nadruku','Kubek','Koszulka','Pudełko'])
            f('light','Wyrównaj oświetlenie',True);f('cut','Usuń tło',False);f('white','Dodaj białe tło po wycięciu',True)
            f('shadow','Cień na białym tle',True)
            for k,l,default in [('x','W poziomie',50),('y','W pionie',50),('size','Wielkość',30),('alpha','Krycie',92)]:f(k,l,default,(1,100,' %'))
            f('title','Produkt');f('price','Cena');f('detail','Cechy produktu','',80)
        if i==6:
            f('paper','Rodzaj',0,list(a.PRINTS));f('title','Tytuł');f('detail','Treść • oddziel kolejne strony przez ---','',115)
            f('qr','Link do QR');f('bleed','Spad 3 mm',True);f('marks','Znaczniki cięcia',True)
        if i==7:
            f('aspect','Format',0,['Pionowy 9:16','Poziomy 16:9','Kwadrat 1:1']);f('seconds','Długość',30,(2,60,' s'))
            f('title','Napisy • jeden wiersz na podpis','',110)
            f('read','Przeczytaj napisy po polsku',False);f('trim','Pomiń dłuższe przerwy w dźwięku',True);f('fit','Zmieść cały obraz bez kadrowania',False)
        if i==8:
            f('text','Tekst do przeczytania','',144)
            f('engine','Głos',0,['Wbudowany','Gosia • Piper','Darkman • Piper'])
            f('speed','Tempo',160,(95,250,' sł./min'));f('pause','Pauza',260,(0,1800,' ms'))
            f('dictionary','Słownik • słowo = wymowa','',84)
            self.voice_note=label('','mini',True);self.v.addWidget(self.voice_note)
            self.voice_pack=btn('Pobierz głos',self.download)
            self.v.addWidget(self.voice_pack);self.inputs['engine'].currentIndexChanged.connect(self.voice_state);self.voice_state()

        if i==9:
            f('lang','Język HTML','pl');f('opt','Twórz mniejsze wersje dużych zdjęć',True)
            self.v.addWidget(label('Otwieraj w przeglądarce tylko własne, zaufane strony. Kopia zachowuje skrypty oryginału. Analiza nie uruchamia strony.','mini',True))
    def voice_state(self,*_):
        from ..office import natural
        name=['','gosia','darkman'][self.inputs['engine'].currentIndex()]
        missing=natural.missing([name]) if name else []
        self.voice_pack.setVisible(bool(missing))
        self.voice_note.setText(('Do pobrania • '+str((sum(x[1] for x in missing)+999999)//1000000)+' MB') if missing else 'Głos jest dostępny na tym komputerze.')
    def download(self):
        from ..office import natural
        from .dom_widgets import confirm
        from .caption_studio import work
        name=['','gosia','darkman'][self.inputs['engine'].currentIndex()]
        if not name or not confirm(self,'Pobrać głos '+natural.NAMES[name]+' i potrzebne składniki z PyPI i Hugging Face? To jednorazowe połączenie z internetem. Twój tekst pozostanie na komputerze.'):return
        if work(self,'Pobieranie głosu',lambda c,t:natural.install([name],c.is_set,t,consent=True)):
            self.voice_state()
    def pick(self,j):
        self.selected=j
        for k,b in enumerate(self.signs):b.setChecked(k==j)
        self.changed()
    def data(self):
        d=dict(self.s,paths=self.paths[:])
        for k,w in self.inputs.items():
            d[k]=(w.isChecked() if isinstance(w,QCheckBox) else w.currentIndex() if isinstance(w,QComboBox) else w.value() if isinstance(w,QSpinBox) else w.toPlainText().strip() if isinstance(w,QPlainTextEdit) else w.text().strip())
        if self.i==0:d['logo']=self.selected
        if self.layers:d['layers']=[self.layers.item(j).text() for j in range(self.layers.count())]
        if self.i==7:d.update({k:v for k,v in self.state.get('8',{}).items() if k in ('speed','engine','pause','dictionary')})
        return d
    def persist(self):
        if self.start.h.w.project!=self.pid:raise ValueError('Aktywny projekt się zmienił. Otwórz ponownie Pracownię.')
        self.s.update(self.data());hub.put(self.start.store,self.pid,'atelier13',json.dumps(self.state,ensure_ascii=False))
    def changed(self,*_):
        if not self.loading:
            self.rev+=1;self.timer.start(175 if self.i!=9 else 400)
    def refresh(self):
        self.persist()
        if self.busy:return
        if self.jobs:self.timer.start(130);return
        d=self.data();p=self.p;i=self.i
        if i==2:
            try:
                for w,(_,n) in zip(self.figures,a.quote(d)):w.setText(a.cash(n))
                self.stack.setCurrentIndex(4)
            except ValueError as e:self.render(str(e))
            return
        if i==3:
            try:self.sums.setText(a.status(d,i).replace('\n','   •   '))
            except ValueError as e:self.sums.setText(str(e))
            return
        self.launch(lambda c,t:preview(i,d,p,c,t))
    def launch(self,job,output=False):
        key=self.rev;w=Task(self,job);self.jobs.add(w)
        if output:
            self.busy=w;self.lock(True);w.message.connect(self.status.setText)
        def done():
            self.jobs.discard(w);w.deleteLater()
            if output:
                self.lock(False);self.busy=None
                if w.error:self.status.setText(w.error[:220]);return
                if isinstance(w.answer,bytes):
                    if os.name=='nt':
                        import winsound
                        self.status.setText('Odsłuch • do 15 sekund')
                        self.launch(lambda c,t:winsound.PlaySound(w.answer,winsound.SND_MEMORY),True)
                    else:self.status.setText('Odsłuch jest dostępny na Windows.')
                    return
                if w.answer is None:self.status.setText('Odsłuch zakończony.');return
                self.last=w.answer;self.folder.show()
                self.status.setText('Zapisano • '+self.last.name);self.status.setToolTip(str(self.last))
                if self.i==9:
                    self.second.setEnabled(True);self.render((self.last/'Raport.txt').read_text('utf8'))
                if self.i==3:
                    self.paths+=list(map(str,self.last.glob('*.pdf')));self.filenames();self.save_order();self.status.setText('Zapisano • '+self.last.name)
                if self.i==2:self.s['pdf']=str(self.last/'Wycena.pdf');self.s['quote_hash']=self.fingerprint()
                self.persist()
            elif key==self.rev and not self.busy:
                if w.error:self.render(w.error)
                else:self.render(w.answer)
        w.finished.connect(guarded(self,done));w.start()
    def lock(self,b):
        for obj in [self.nav,self.old,self.scroll,self.right,self.run]:obj.setDisabled(b)
        self.cancel.setVisible(b)
    def render(self,v):
        if isinstance(v,list):
            self.stack.setCurrentIndex(2)
            for b,data in zip(self.signs,v):
                pic=QPixmap();pic.loadFromData(data);b.setIcon(QIcon(pic))
        elif isinstance(v,bytes):
            pic=QPixmap();pic.loadFromData(v);self.stack.setCurrentIndex(1);self.pixmap=pic;self.fit()
        else:self.stack.setCurrentIndex(0);self.summary.setPlainText(str(v)[:32000])
    def fit(self):
        if hasattr(self,'pixmap') and not self.pixmap.isNull() and self.image.width()>8:self.image.setPixmap(self.pixmap.scaled(self.image.size(),Qt.KeepAspectRatio,Qt.SmoothTransformation))
    def resizeEvent(self,event):
        super().resizeEvent(event);self.fit()
        if hasattr(self,'quote_note'):
            compact=self.height()<535
            self.quote_note.setVisible(not compact)
            cols=4 if compact else 3
            for j,b in enumerate(self.signs):
                self.grid.removeWidget(b)
                self.grid.addWidget(b,j//cols,j%cols)
                side=38 if compact else 54 if self.height()<610 else 62
                b.setIconSize(QSize(side,side))

    def browse(self):
        filt={3:'Dokumenty (*.pdf *.docx *.xlsx *.pptx *.jpg *.png *.txt)',7:'Ujęcia (*.mp4 *.mov *.avi *.mkv *.webm *.jpg *.jpeg *.png *.webp)',9:'Strona HTML (*.html *.htm)'}.get(self.i,FILTER)
        paths,_=QFileDialog.getOpenFileNames(self,'Wybierz pliki','',filt)
        if paths:self.attach(paths)
    def directory(self):
        path=QFileDialog.getExistingDirectory(self,'Wybierz folder strony')
        if path:self.attach([path])
    def filenames(self):
        self.files.setText((str(len(self.paths))+' • '+Path(self.paths[0]).name[:40]) if self.paths else 'Brak plików')
        self.files.setToolTip('\n'.join(self.paths))
    def attach(self,paths):
        if self.i in (1,9):paths=paths[:1]
        if self.i==3 and paths:paths=list(dict.fromkeys(self.paths+paths))
        if self.i==6 and len(paths)>60:raise ValueError('Podziel nakład na serie po 60 zdjęć.')
        self.paths=paths;self.filenames();self.changed()
        if self.i==9:self.second.setDisabled(True)
    def dragEnterEvent(self,e):
        if not self.busy and self.i in (1,3,5,6,7,9) and e.mimeData().hasUrls():e.acceptProposedAction()
    def dropEvent(self,e):
        if self.busy or self.i not in (1,3,5,6,7,9):return
        files=[u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()]
        if files:self.attach(files);e.acceptProposedAction()
    def orders(self,*_):
        self.list.clear()
        q=self.filter.text().casefold()
        ordered=sorted(self.state['orders'],key=lambda item:(not a.due(item),item.get('deadline') or '9999'))
        pending=sum(bool(a.due(item)) for item in ordered)
        self.subtitle.setText('Twoje zlecenia'+('   •   pilne '+str(pending) if pending else ''))
        for d in ordered:
            if q not in ' '.join(d.get(k,'') for k in ('client','title','contact','deadline')).casefold():continue
            self.list.addItem(d['client']+'   /   '+d['title']+'\n'+a.STATUSES[d['status']]+'  '+d.get('deadline','')+'  '+a.due(d))
            self.list.item(self.list.count()-1).setData(Qt.UserRole,d['id'])
    def fill_order(self,d):
        self.i=-1;self.state['3']=dict(d)
        if self.nav.currentRow()!=3:self.nav.setCurrentRow(3)
        else:self.open(3)
    def load_order(self,item):
        key=item.data(Qt.UserRole)
        if self.i==3 and self.data().get('client') and self.data().get('title'):
            try:self.save_order()
            except ValueError as e:self.status.setText(str(e));return
        self.fill_order(next(d for d in self.state['orders'] if d['id']==key))
    def new_order(self):
        if self.i==3 and self.data().get('client') and self.data().get('title'):self.save_order()
        self.fill_order({})
    def save_order(self):
        d=a.order(self.data());self.s.update(d)
        self.state['orders']=[d]+[x for x in self.state['orders'] if x['id']!=d['id']]
        self.persist();self.orders();self.status.setText('Zapisano w projekcie • '+d['client'])
    def fingerprint(self):
        import hashlib
        d=self.data()
        return hashlib.sha256(json.dumps({k:v for k,v in d.items() if k not in ('pdf','quote_hash')},sort_keys=True).encode()).hexdigest()
    def to_order(self,accepted):
        d=self.data();amount=a.quote(d)[-1][1];self.persist()
        order=dict(title=d.get('title') or 'Wycena',client=d.get('client',''),value=str(amount),status=int(accepted),
                   quotation=d,history=datetime.now().strftime('%Y-%m-%d')+' • '+('Przyjęto wycenę' if accepted else 'Oferta')+'\n'+a.status(d,2))
        if d.get('pdf') and d.get('quote_hash')==self.fingerprint():order['paths']=[d['pdf']]
        self.fill_order(order)
        if order['client']:self.save_order()
        else:self.inputs['client'].setFocus();self.status.setText('Podaj nazwę klienta i zapisz zlecenie.')
    def remember(self):
        from ..office.atelier_art import profile
        self.p=profile(self.data(),self.p);hub.put(self.start.store,self.pid,'brand_local',json.dumps(self.p,ensure_ascii=False))
        self.status.setText('Zapisano markę w tym projekcie. Użyję jej w nowych materiałach.')
    def extra(self):
        if self.i==0:self.remember()
        if self.i==1:
            self.layers.clear();self.layers.addItems(['Zdjęcie','Marka','Nagłówek','Cena i opis'])
            for k,v in dict(scale=100,dx=0,dy=0,textsize=100,ty=0,alpha=100).items():self.inputs[k].setValue(v)
            self.inputs['layout'].setCurrentIndex(0);self.changed()
        if self.i==2:self.to_order(True)
        if self.i==3:self.save_order()
        if self.i==5 and not self.paths:self.browse();return
        if self.i==5 and self.paths:
            from ..office.atelier_art import raw,picture
            self.timer.stop();self.rev+=1;path=self.paths[0];self.launch(lambda c,t:raw(picture(path,720)))
        if self.i==7:self.choose_files(True)
        if self.i==8:
            from ..office.atelier_media import narration
            from io import BytesIO
            import wave
            d=self.data();d['text']=d['text'][:250]
            def sample(c,t):
                data,cues=narration(d,c,t);buf=BytesIO()
                with wave.open(buf,'wb') as out:
                    out.setparams((1,2,44100,0,'NONE',''));out.writeframes(data[:44100*15].tobytes())
                return buf.getvalue()
            self.launch(sample,True)
        if self.i==9 and not self.paths:self.browse();return
        if self.i==9 and self.paths:self.open_site(Path(self.paths[0]))
    def choose_files(self,sort=False):
        if not self.paths:self.browse();return
        dlg=QDialog(self);dlg.setWindowTitle('Przeciągaj ujęcia' if sort else 'Dokumenty zlecenia')
        v=QVBoxLayout(dlg);ls=QListWidget();v.addWidget(ls);ls.addItems(self.paths);ls.setCurrentRow(0)
        if sort:ls.setDragDropMode(QAbstractItemView.InternalMove)
        v.addWidget(btn('Zastosuj' if sort else 'Otwórz',dlg.accept));dlg.resize(500,350)
        if dlg.exec():
            if sort:self.attach([ls.item(j).text() for j in range(ls.count())])
            else:
                file=Path(ls.currentItem().text())
                if file.suffix.lower() not in ('.pdf','.pptx','.xlsx','.docx','.png','.jpg','.txt'):raise ValueError('Otwórz dokument w jego folderze.')
                self.reveal(file)
    def secondary(self):
        if self.i==0:
            c=QColorDialog.getColor(QColor(self.inputs['color'].text() or '#086956'),self,'Kolor marki')
            if c.isValid():self.inputs['color'].setText(c.name())
        if self.i==2:self.to_order(False)
        if self.i==3:self.choose_files()
        if self.i==5:self.changed()
        if self.i==9 and self.last:self.open_site(self.last/'Strona')
    def open_site(self,path):
        if path.is_dir():path=next((x for x in (path/'index.html',path/'index.htm') if x.exists()),path)
        if path.is_file() and path.suffix.lower() not in ('.htm','.html'):raise ValueError('Wskaż stronę HTML.')
        self.reveal(path)
    def reveal(self,path=None):
        target=path or self.last
        if not target or not target.exists() or not QDesktopServices.openUrl(QUrl.fromLocalFile(str(target))):raise ValueError('Nie można otworzyć pliku. Sprawdź jego lokalizację.')
    def export(self,folder=None):
        if self.busy:return
        i=self.i;d=self.data()
        if i in (5,7,9) and not d['paths']:
            self.browse();d=self.data()
            if not d['paths']:return
        if i==2:a.quote(d)
        if i==3:a.order(d)
        self.persist()
        if not folder:folder=QFileDialog.getExistingDirectory(self,'Gdzie zapisać rezultat?',self.state.get('folder',''))
        if not folder:return
        self.state['folder']=str(folder)
        if i==0:self.remember()
        self.timer.stop();self.rev+=1;self.folder.hide();self.status.setText('Przygotowuję pliki…')
        p=dict(self.p)
        self.launch(lambda c,t:a.export(folder,i,d,p,c,t),True)
    def abort(self):
        if self.busy and self.i==8 and os.name=='nt':
            import winsound
            try:winsound.PlaySound(None,0)
            except RuntimeError:pass
        if self.busy:self.busy.cancel.set();self.status.setText('Anuluję…')
    def done(self,result):
        if self.busy:
            self.status.setText('Poczekaj na zapis lub wybierz Anuluj.');return
        self.timer.stop();self.rev+=1
        for task in tuple(self.jobs):task.cancel.set()
        if any(w.isRunning() for w in self.jobs):
            QTimer.singleShot(60,lambda:self.done(result));return
        self.persist();super().done(result)
def open_studio(start,page=0,text=''):
    dlg=Studio(start,page,text)
    start.input.clear()
    try:dlg.exec()
    finally:dlg.deleteLater()
