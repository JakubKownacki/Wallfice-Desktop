from dataclasses import replace
from io import BytesIO
from pathlib import Path
import tempfile,shutil,json
from PySide6.QtCore import Qt,QSize
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (QCheckBox,QFileDialog,QFormLayout,QInputDialog,QListWidget,QListWidgetItem,
    QPlainTextEdit,QVBoxLayout,QWidget,QStackedWidget,QHBoxLayout,QApplication)
from .dom_widgets import *
from wallfice.office import quick as q, personal
from . import comparison

ACTIONS={'pdf':'Jeden PDF','jpg':'Zdjęcia JPG','png':'Zdjęcia PNG','webp':'Zdjęcia WebP','cut':'Usuń jednolite tło',
         'rename':'Ponumeruj w ZIP','zip':'Spakuj oryginały w ZIP','unzip':'Rozpakuj ZIP','doc':'Dokumenty w jeden PDF',
         'merge':'Połącz tekst w DOCX','ocr':'Odczytaj tekst / OCR','mp4':'Przytnij lub zmniejsz film','mp3':'Wyciągnij MP3'}
PHOTO={'jpg','png','webp','cut'}

class Files(QWidget):
    def __init__(self,home):
        super().__init__();self.home=home;self.paths=[];self.rows=[];self.outputs=[];self.destination=None
        self.setObjectName("domPage")
        lay=QVBoxLayout(self);lay.setContentsMargins(0,0,0,0);lay.setSpacing(13)
        left,l=card();right,r=card()
        lay.addLayout(row((left,6),(right,5)),1)
        l.addLayout(row(label("Twoje pliki","title"),None,btn("Wyczyść",self.clear,"Trash2")))
        self.drop,d=card("dropDom",13);l.addWidget(self.drop)
        self.invite=label("Przeciągnij pliki tutaj","title");self.invite.setAlignment(Qt.AlignCenter)
        d.addWidget(self.invite)
        d.addLayout(row(None,btn("Dodaj pliki",self.browse,"FolderOpen","go"),btn("Wklej",home.paste,"ClipboardPaste"),None))
        self.help=label("PDF, zdjęcia, dokumenty, nagrania i ZIP","mini",True);self.help.setAlignment(Qt.AlignCenter);d.addWidget(self.help)
        self.items=QListWidget();self.items.setIconSize(QSize(46,54));self.items.setMinimumHeight(174)
        self.items.itemDoubleClicked.connect(guarded(self,self.inspect))
        l.addWidget(self.items,1)
        self.empty=label("Wybierz zdjęcia lub dokumenty. Zaznacz pozycję i wybierz Podgląd, aby sprawdzić zawartość.","mini",True)
        l.addWidget(self.empty)
        self.stats=label('','accent',True);l.addWidget(self.stats)
        self.rot=btn("",self.rotate,'RotateCw')
        self.controls=[btn('',lambda:self.move(-1),'ChevronLeft'),btn('',lambda:self.move(1),'ChevronRight'),self.rot,
                       btn('',self.remove,'Trash2'),btn("Podgląd",self.inspect,"Eye")]
        for b,t in zip(self.controls,["Przesuń wyżej","Przesuń niżej","Obróć w prawo","Usuń z listy","Pokaż zaznaczoną stronę"]):
            b.setToolTip(t);b.setAccessibleName(t)
        self.controls[0].setText("↑");self.controls[0].setIcon(QIcon())
        self.controls[1].setText("↓");self.controls[1].setIcon(QIcon())
        l.addLayout(row(*self.controls,None))
        self.orderbtn=btn('Sortuj A–Z',self.sort);self.openbtn=btn('Otwórz w edytorze',self.editor,'FilePenLine')
        l.addLayout(row(self.orderbtn,self.openbtn,None))
        self.startcard,box=card("parameters",0)
        box.addWidget(label("Zacznij od pustego pliku","title"))
        box.addLayout(row((btn('Dokument',lambda:home.new_doc('docx'),'FileText'),1),(btn('Arkusz',lambda:home.new_doc('xlsx'),'Table2'),1)))
        box.addLayout(row((btn('Prezentacja',lambda:home.new_doc('pptx'),'PanelsTopLeft'),1),(btn('PDF',lambda:home.new_doc('pdf'),'FileOutput'),1)))
        l.addWidget(self.startcard)
        l.addStretch()
        l.addWidget(label("Oryginały pozostają bez zmian. Szybkie operacje nie dodają plików do projektu firmy.","mini",True))
        self.action=combo(list(ACTIONS.values()));self.action.setMinimumHeight(40)
        r.addWidget(label("Co chcesz zrobić?","title"));r.addWidget(self.action)
        self.prefix=edit("Nazwa kopii");self.prefix.setText("Dokumenty")
        r.addWidget(self.prefix)
        self.previous='pdf';self.locked=False
        self.photo,self.pbox=card('parameters',0)
        self.want=edit("Format, rozmiar i wymiary")
        self.pbox.addLayout(row((self.want,1),btn("Dopasuj",self.parse)))
        self.limit=num(0,100000,2000,' KB');self.limit.setSpecialValueText('Bez limitu')
        self.pbox.addLayout(row("Limit",(self.limit,1),btn("Bez limitu",lambda:self.limit.setValue(0))))
        self.fast=[btn(k,lambda n=n:self.preset(n),role='tag') for n,k in [(500,'Do 500 KB'),(2000,'Do 2 MB'),(5000,'Do 5 MB')]]
        self.pbox.addLayout(row(*self.fast))
        self.raster=QCheckBox("Zezwól na PDF bez warstwy tekstowej")
        self.pbox.addWidget(self.raster)
        self.dims,dim=card('parameters',0)
        self.widthval=num(0,8192);self.heightval=num(0,8192)
        for v in (self.widthval,self.heightval):v.setSpecialValueText('Auto')
        dim.addLayout(row("Wymiary",(self.widthval,1),"×",(self.heightval,1),"px"))
        self.fit=combo(['Zmieść w granicach','Dokładnie • przytnij środek','Dokładnie • dodaj marginesy'])
        dim.addWidget(self.fit)
        self.tol=num(2,120,36);self.tol.setPrefix("Tolerancja tła   ");dim.addWidget(self.tol)
        self.pbox.addWidget(self.dims)
        self.extra=btn('Więcej opcji',lambda:None)
        self.extra.setCheckable(True)
        self.extra.toggled.connect(self.options)
        r.addWidget(self.extra)
        r.addWidget(self.photo)
        self.media,m=card('parameters',0)
        self.start=num(0,86400,0,' s',2);self.end=num(0,86400,0,' s',2);self.end.setSpecialValueText("Do końca")
        m.addLayout(row("Od",(self.start,1),"do",(self.end,1)))
        self.video,v=card("parameters",0)
        self.heightbox=combo(['720p','1080p','480p','360p','2160p']);self.quality=combo(['Standard','Wyższa jakość','Mniejszy rozmiar'])
        v.addLayout(row((self.heightbox,1),(self.quality,2)))
        self.subs=QPlainTextEdit();self.subs.setPlaceholderText("Opcjonalne napisy w czasie oryginału\n0 --> 3\nWprowadzenie")
        self.subs.setMaximumHeight(100);v.addWidget(self.subs);v.addWidget(btn("Wczytaj napisy SRT",self.loadsub))
        m.addWidget(self.video);r.addWidget(self.media)
        self.sorted=QCheckBox("Pogrupuj pliki według typu");self.sorted.setChecked(True);r.addWidget(self.sorted)
        self.note=label('','mini',True);r.addWidget(self.note)
        self.destlabel=label('','mini',True)
        r.addLayout(row(btn("Zmień folder",self.choose_folder,'FolderOpen'),(self.destlabel,1)))
        self.go=btn("Przygotuj kopię",self.generate,'FileOutput','go');r.addWidget(self.go)
        self.recipes=combo(['Moje skróty']);self.recipes.activated.connect(guarded(self,self.load_recipe))
        r.addLayout(row((self.recipes,1),btn("Zapisz skrót",self.recipe)))
        self.result,z=card("resultDom",12);self.message=label('','accent',True);z.addWidget(self.message)
        self.peek=btn("Sprawdź wynik",self.inspect_result,"Eye")
        from .continue_work import file_menu
        self.further=btn("Użyj dalej",lambda:file_menu(self.further,self.home.start,self.result_project,self.outputs))
        z.addLayout(row(self.peek,self.further))
        z.addLayout(row(btn("Folder",lambda:reveal(self.outputs[0]),"FolderOpen"),btn("Kopiuj",lambda:copyfiles(self.outputs),"Copy")))
        r.addWidget(self.result);self.result.hide()
        r.addStretch()
        self.action.currentIndexChanged.connect(guarded(self,self.changed_action))
        for sig in [self.limit.valueChanged,self.raster.toggled,self.prefix.textChanged,self.want.textChanged,self.widthval.valueChanged,self.heightval.valueChanged,self.fit.currentIndexChanged,self.tol.valueChanged,self.start.valueChanged,self.end.valueChanged,self.heightbox.currentIndexChanged,self.quality.currentIndexChanged,self.subs.textChanged,self.sorted.toggled]:
            sig.connect(self.invalidate)
        self.refresh_recipes();self.switch()

    @property
    def key(self):return list(ACTIONS)[self.action.currentIndex()]

    def options(self,on=False):
        k=list(ACTIONS)[self.action.currentIndex()]
        self.photo.setVisible(on and k in PHOTO|{'pdf'})
        self.media.setVisible(on and k in ('mp4','mp3'))
        self.extra.setText('Mniej opcji' if on else 'Więcej opcji')

    def changed_action(self):
        requested=self.key
        if not self.setmode(requested):
            self.action.blockSignals(True);self.action.setCurrentIndex(list(ACTIONS).index(self.previous));self.action.blockSignals(False)

    def setmode(self,key):
        if self.previous==key:return True
        if self.rows and self.rows!=getattr(self,'original',[]) and (any(p.ext=='.pdf' for p in self.rows) or (key not in PHOTO|{'pdf'} and any(p.rotation for p in self.rows))):
            if not confirm(self,"Zmiana zadania wczyta całe pliki od nowa, łącznie z usuniętymi stronami. Kontynuować?"):return False
        self.action.blockSignals(True);self.action.setCurrentIndex(list(ACTIONS).index(key));self.action.blockSignals(False)
        self.switch();return True

    def invalidate(self,*_):
        self.result.hide();self.outputs=[]

    def choose_folder(self):
        path=QFileDialog.getExistingDirectory(self,'Wybierz folder kopii',str(self.output_folder()))
        if path:self.destination=Path(path);self.draw()

    def output_folder(self):
        if self.destination:return self.destination
        if self.paths and not self.paths[0].is_relative_to(self.home.temp):return self.paths[0].parent
        return folder()

    def demo(self):
        from PIL import Image,ImageDraw,ImageFont
        import os
        paths=[]
        for i,col in enumerate(('#007968','#194567','#8b5933'),1):
            im=Image.new("RGB",(1120,1540),"white")
            draw=ImageDraw.Draw(im);draw.rectangle((0,0,1120,315),fill=col)
            fontpath=str(Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts/arial.ttf') if os.name=='nt' else 'DejaVuSans.ttf'
            def font(size):
                try:return ImageFont.truetype(fontpath,size)
                except OSError:return ImageFont.load_default(size=size)
            draw.text((75,70),f"WALLFICE     /     0{i}",fill="white",font=font(30))
            draw.text((75,170),['Zgłoszenie','Wykaz dokumentów','Potwierdzenie'][i-1],fill="white",font=font(64))
            for n,line in enumerate(["Przykładowy dokument","Jan Przykładowy","Numer sprawy   WF-2026-03",f"Strona {i} z 3"]):
                draw.text((75,445+210*n),line,fill=col,font=font(43))
                draw.line((75,545+210*n,1045,545+210*n),fill="#aac9c2",width=3)
            path=q.free_path(self.home.temp,f"Przykład {i}",'.jpg');im.save(path,quality=95);paths.append(path)
        self.setmode('pdf');self.add(paths,True)

    def browse(self):
        paths,_=QFileDialog.getOpenFileNames(self,"Dodaj pliki")
        if paths:self.add([Path(s) for s in paths])

    def add(self,paths,replace_all=False):
        if replace_all:
            self.start.setValue(0);self.end.setValue(0);self.subs.clear()
        if not paths:return
        if not all(p.is_file() for p in paths):raise ValueError("Dodaj pliki. Do folderów służy sekcja Porządki.")
        seq=[] if replace_all else list(self.paths)
        if seq and not replace_all and self.key=='pdf' and self.rows!=self.original:
            raise ValueError("Lista stron była edytowana. Przygotuj wynik albo wyczyść listę przed dodaniem następnych plików.")
        seq=list(dict.fromkeys(seq+list(paths)))
        if len(seq)>500:raise ValueError("Wybierz do 500 plików.")
        formats={p.suffix.lower() for p in seq}
        key='rename'
        if formats<=q.PHOTOS|{'.pdf'}:key=self.key if formats<=q.PHOTOS and self.key in PHOTO else 'pdf'
        elif formats<=q.PHOTOS|{'.pdf','.docx'}:key='doc'
        elif len(seq)==1 and formats=={'.zip'}:key='unzip'
        elif len(seq)==1 and formats<=q.MEDIA:key='mp4' if not formats&{'.mp3','.m4a','.aac','.ogg','.flac','.wav'} else 'mp3'
        elif formats<={'.txt','.csv','.xlsx','.xlsm','.eml','.pptx'}:key='ocr'
        if not self.paths and not replace_all:
            if self.key in ('rename','zip','ocr','merge'):key=self.key
            if self.key in ('mp4','mp3') and formats<=q.MEDIA:key=self.key
        if key=='pdf' and sum(f.stat().st_size for f in seq)>160_000_000:raise ValueError("Podziel materiały do PDF na części poniżej 160 MB.")
        keep={} if replace_all else {r.path:r.rotation for r in self.rows if r.ext in q.PHOTOS}
        rows=q.pages(seq) if key=='pdf' else [q.Page(p) for p in seq]
        rows=[replace(r,rotation=keep.get(r.path,0)) for r in rows]
        self.paths=seq;self.rows=rows;self.original=rows[:]
        self.prefix.setText(seq[0].stem+' - kopia' if len(seq)==1 else 'Dokumenty')
        self.action.blockSignals(True);self.action.setCurrentIndex(list(ACTIONS).index(key));self.action.blockSignals(False)
        self.switch(False)

    def switch(self,reload=True):
        k=self.key;self.previous=k
        self.pdf_valid=True
        if reload:
            if k=='pdf':
                keep={r.path:r.rotation for r in self.rows if r.ext in q.PHOTOS}
                try:
                    if sum(p.stat().st_size for p in self.paths)>160_000_000:raise ValueError("Ponad 160 MB.")
                    self.rows=[replace(r,rotation=keep.get(r.path,0)) for r in q.pages(self.paths)]
                except Exception:
                    self.pdf_valid=False
                    self.rows=[q.Page(p) for p in self.paths]
            elif k in PHOTO and self.rows and all(p.ext in q.PHOTOS for p in self.rows):pass
            else:self.rows=[q.Page(p) for p in self.paths]
            self.original=self.rows[:]
        self.raster.setChecked(False)
        self.limit.setValue(0)
        self.photo.setVisible(k in PHOTO|{'pdf'})
        self.dims.setVisible(k in PHOTO);self.tol.setVisible(k=='cut')
        self.raster.setVisible(k=='pdf' and any(r.ext=='.pdf' for r in self.rows))
        self.sorted.setVisible(k=='unzip');self.media.setVisible(k in ('mp4','mp3'));self.video.setVisible(k=='mp4')
        self.extra.setVisible(k in PHOTO|{'pdf','mp4','mp3'})
        self.options(self.extra.isChecked())
        self.note.setText({'pdf':'Obróć lub usuń strony przed zapisem. Konwersja do obrazu wyłącza wyszukiwanie tekstu. Sprawdź czytelność kopii.',
           'doc':'PDF, DOCX i zdjęcia. Układ dokumentu DOCX może się różnić. Wersja końcowa bez skreśleń.',
           'merge':'Nowy DOCX z tekstem kolejnych plików. Bez układu źródłowego.',
           'rename':'Kopie z kolejnymi numerami w ZIP. Zawartość bez zmian.',
           'ocr':'Zdjęcia i dokumenty trafią do zakładki Tekst i nauka. Tam sprawdzisz wynik i zapiszesz DOCX.',
           'cut':'Wynik PNG. Najlepiej działa na jednolitym tle połączonym z krawędzią.',
           'mp4':'MP4 z dźwiękiem, jeżeli jest w źródle. Napisy zostaną wtopione na stałe.',
           'mp3':'Ścieżka audio MP3, 192 kb/s. Czas w sekundach.',
           'zip':'Kopie plików w ZIP z oryginalnymi nazwami.',
           'unzip':'Nowy folder obok archiwum. Bez nadpisywania zawartości.'}.get(k,'Limit dotyczy każdego obrazu. Kopie nie zachowują oryginalnych metadanych.'))
        if k=='pdf' and not self.pdf_valid:self.note.setText('Wybierz tylko zdjęcia i zwykłe PDF-y do 160 MB. Przy innych plikach wybierz odpowiednią czynność.')
        self.go.setText({'ocr':'Odczytaj tekst','mp4':'Przygotuj MP4','unzip':'Rozpakuj do folderu'}.get(k,'Przygotuj kopię'))
        self.draw()

    def draw(self,n=0):
        self.invalidate()
        self.items.clear()
        for i,p in enumerate(self.rows):
            it=QListWidgetItem(f"{i+1:02}    {p.label}");it.setToolTip(str(p.path))
            if i<12 and p.ext in q.PHOTOS|{'.pdf'} and self.key in PHOTO|{'pdf'}:
                try:
                    if not hasattr(self,'thumbs'):self.thumbs={}
                    key=(p,p.path.stat().st_mtime_ns)
                    if key not in self.thumbs:self.thumbs[key]=QIcon(pixmap(q.page_image(p,86)))
                    it.setIcon(self.thumbs[key])
                except Exception:it.setIcon(glyph("Image","#517080"))
            self.items.addItem(it)
        have=bool(self.rows)
        if have:self.items.setCurrentRow(min(max(0,n),len(self.rows)-1))
        self.empty.setVisible(not have);self.items.setVisible(have)
        self.help.setVisible(not have);self.invite.setVisible(not have)
        self.startcard.setVisible(not have);self.stats.setVisible(have)
        self.openbtn.setVisible(have);self.orderbtn.setVisible(have)
        for b in self.controls:b.setVisible(have)
        self.rot.setEnabled(have and self.key in PHOTO|{'pdf'})
        self.go.setEnabled(have)
        total=sum(p.stat().st_size for p in self.paths if p.exists())
        unit="str." if self.key=="pdf" else "poz."
        self.stats.setText(f"{len(self.rows)} {unit}   ·   {total/1e6:.2f} MB wejścia" if have else "Lista jest pusta")
        self.stats.setToolTip("Kolejność od góry do dołu. Po połączeniu rozmiar może się zmienić. Sprawdź gotowy plik przed wysyłką." if self.key=="pdf" else "Łączna wielkość wybranych źródeł.")
        self.destlabel.setText(self.output_folder().name or str(self.output_folder()))
        self.destlabel.setToolTip(str(self.output_folder()))

    def clear(self):
        self.paths=[];self.rows=[];self.original=[];self.thumbs={};self.start.setValue(0);self.end.setValue(0);self.raster.setChecked(False);self.subs.clear();self.want.clear()
        self.prefix.setText("Dokumenty");self.draw()

    def selected(self):
        n=self.items.currentRow()
        if n<0:raise ValueError("Zaznacz plik.")
        return n

    def sort(self):
        self.rows.sort(key=lambda p:(p.path.name.casefold(),p.number));self.sync()

    def sync(self,n=0):
        self.paths=list(dict.fromkeys(p.path for p in self.rows));self.draw(n)

    def remove(self):
        n=self.selected();self.rows.pop(n);self.sync(n)

    def move(self,by):
        n=self.selected();j=max(0,min(n+by,len(self.rows)-1))
        self.rows.insert(j,self.rows.pop(n));self.sync(j)

    def rotate(self):
        n=self.selected();p=self.rows[n];self.rows[n]=replace(p,rotation=(p.rotation+90)%360);self.draw(n)

    def inspect(self):
        n=self.selected()
        if self.rows[n].ext not in q.PHOTOS|{'.pdf'}:return self.editor()
        if all(r.ext in q.PHOTOS|{'.pdf'} for r in self.rows):preview(self,self.rows,n)
        else:preview(self,[self.rows[n]])

    def inspect_result(self):
        if self.outputs[0].suffix.lower() in q.PHOTOS|{'.pdf'}:preview(self,q.pages(self.outputs))
        else:reveal(self.outputs[0])

    def editor(self):
        path=self.rows[self.selected()].path
        if path.suffix.lower() in q.DOCUMENTS:self.home.editor(path)
        elif path.suffix.lower() in q.PHOTOS:preview(self,[q.Page(path)])
        elif path.suffix.lower() in ('.txt','.csv','.eml'):self.home.read([path])
        else:reveal(path)

    def parse(self):
        fmt,kb,dims=q.requirements(self.want.text())
        if fmt and fmt!=self.key and not self.setmode(fmt):return
        if dims and self.key=='pdf':raise ValueError("Wybierz format zdjęcia dla wymiarów w pikselach.")
        if kb is not None:self.limit.setValue(int(kb))
        if dims:
            self.widthval.setValue(dims[0]);self.heightval.setValue(dims[1]);self.fit.setCurrentIndex(2)
        self.home.status.setText("Wymagania odczytane. Sprawdź ustawienia i przygotuj kopię.")

    def preset(self,kb):
        self.limit.setValue(kb)
        if self.rows:self.generate()

    def loadsub(self):
        p,_=QFileDialog.getOpenFileName(self,"Napisy","","Napisy (*.srt *.txt)")
        if p:self.subs.setPlainText(Path(p).read_text('utf-8-sig'))

    def refresh_recipes(self):
        self.recipes.clear();self.recipes.addItem('Moje skróty')
        for s, in self.home.db.execute('SELECT name FROM dom_recipes ORDER BY name'):self.recipes.addItem(s)

    def recipe(self):
        name,ok=QInputDialog.getText(self,"Własny skrót","Nazwa ustawień")
        if not ok or not name.strip():return
        vals=[self.key,self.limit.value(),self.widthval.value(),self.heightval.value(),self.fit.currentIndex(),self.tol.value(),self.quality.currentIndex(),self.heightbox.currentIndex(),self.sorted.isChecked()]
        with self.home.db:self.home.db.execute('INSERT OR REPLACE INTO dom_recipes VALUES(?,?)',(name.strip(),json.dumps(vals)))
        self.refresh_recipes()

    def load_recipe(self):
        if not self.recipes.currentIndex():return
        k,lim,w,h,fit,tol,qual,height,sort=json.loads(self.home.db.execute("SELECT params FROM dom_recipes WHERE name=?",(self.recipes.currentText(),)).fetchone()[0])
        if k!=self.key and not self.setmode(k):return
        self.limit.setValue(lim);self.widthval.setValue(w);self.heightval.setValue(h);self.fit.setCurrentIndex(fit);self.tol.setValue(tol)
        self.quality.setCurrentIndex(qual);self.heightbox.setCurrentIndex(height);self.sorted.setChecked(sort)
        self.home.status.setText("Wczytano skrót. Sprawdź pliki i wybierz przygotowanie kopii.")


    def generate(self):
        if not self.rows:raise ValueError("Dodaj pliki.")
        paths=self.paths[:];rows=self.rows[:];k=self.key
        if k=='ocr':return self.home.read(paths)
        if k in ('pdf','doc','merge') and sum(p.stat().st_size for p in paths)>160_000_000:raise ValueError("Podziel materiały na części do 160 MB.")
        if k in ('mp4','mp3','unzip') and len(paths)!=1:raise ValueError("Wybierz jeden plik.")
        if k in PHOTO and any(r.ext not in q.PHOTOS for r in rows):raise ValueError("Wybierz tylko zdjęcia.")
        if k=='pdf' and any(r.ext not in q.PHOTOS|{'.pdf'} for r in rows):raise ValueError("Wybierz zdjęcia lub PDF.")
        if k in ('mp4','mp3') and rows[0].ext not in q.MEDIA:raise ValueError("Wybierz nagranie.")
        if k=='unzip' and rows[0].ext!='.zip':raise ValueError("Wybierz ZIP.")
        if k=='pdf' and not getattr(self,'pdf_valid',True):raise ValueError("Wyczyść listę, wybierz Jeden PDF i dodaj pliki ponownie.")
        base=q.clean(self.prefix.text());dest=self.output_folder()
        dest.mkdir(exist_ok=True,parents=True)
        raster=self.raster.isChecked();limit=round(self.limit.value()*1000)
        bounds=self.widthval.value(),self.heightval.value()
        fit=['max','crop','pad'][self.fit.currentIndex()]
        if k in PHOTO and fit!='max' and min(bounds)==0:raise ValueError("Określ oba wymiary lub wybierz tryb dopasowania w granicach.")
        if k in PHOTO and bounds[0]*bounds[1]>30000000:raise ValueError("Maksymalnie 30 megapikseli wyniku.")
        tol=self.tol.value();sort=self.sorted.isChecked()
        opts=(self.start.value(),self.end.value(),int(self.heightbox.currentText()[:-1]),[24,18,30][self.quality.currentIndex()],self.subs.toPlainText() if k=='mp4' else '')
        documents={}
        if k=='doc':
            from .word_paper import pdf_bytes
            from wallfice.editors.word import load
            for p in paths:
                if p.suffix.lower()=='.docx':documents[p]=pdf_bytes(load(p.read_bytes()))
                elif p.suffix.lower() not in q.PHOTOS|{'.pdf'}:raise ValueError("Wybierz DOCX, PDF lub zdjęcia.")
        self.invalidate()
        def job(cancel,progress):
            note=''
            outs=[]
            with tempfile.TemporaryDirectory(dir=dest,prefix='Wallfice-') as name:
                stage=Path(name)
                if k in PHOTO:
                    for idx,r in enumerate(rows,1):
                        if cancel.is_set():raise InterruptedError("Anulowano.")
                        progress(f"Zdjęcie {idx} z {len(rows)}")
                        ext='png' if k=='cut' else k
                        im=q.pic(r.path)
                        if r.rotation:im=im.rotate(-r.rotation,expand=True)
                        raw=q.photo_bytes(im,k,limit,bounds,fit,tol)
                        if idx==1:
                            with q.Image.open(BytesIO(raw)) as im2:note=f"   ·   {im2.width} × {im2.height} px" if len(rows)==1 else ""
                        (stage/(base+(f"_{idx:02}" if len(rows)>1 else '')+'.'+ext)).write_bytes(raw)
                elif k=='pdf':
                    raw,flat=q.pdf_job(rows,limit,raster,cancel.is_set,progress)
                    (stage/(base+'.pdf')).write_bytes(raw)
                    note=f"   ·   {len(rows)} str." + ("   ·   bez warstwy tekstowej" if flat else "")
                elif k=='doc':
                    tmp=stage/'src';tmp.mkdir();inputs=[]
                    for i,p in enumerate(paths):
                        if p in documents:
                            path=tmp/f'{i}.pdf';path.write_bytes(documents[p]);inputs.append(path)
                        else:inputs.append(p)
                    data,_=q.pdf_bundle(q.pages(inputs),cancel=cancel.is_set,progress=progress)
                    (stage/(base+'.pdf')).write_bytes(data)
                elif k=='merge':
                    text=[]
                    for i,p in enumerate(paths):
                        if cancel.is_set():raise InterruptedError("Anulowano.")
                        progress(f"Odczyt {i+1} z {len(paths)}")
                        body=personal.text_from(p,cancel.is_set)
                        if not body:raise ValueError(f'Nie udało się odczytać {p.name}.')
                        text.append('# '+p.stem+'\n'+body)
                    (stage/(base+'.docx')).write_bytes(personal.document(base,'\n\n'.join(text)))
                elif k in ('mp4','mp3'):
                    from wallfice.office.dom_media import convert
                    convert(paths[0],stage/(base+'.'+k),k,*opts,cancel.is_set,progress)
                elif k=='unzip':
                    target=q.free_path(dest,base,'')
                    count=q.unpack(paths[0],target,sort,cancel.is_set)
                    return [target],f"Rozpakowano pliki · {count}"
                elif k in ('zip','rename'):
                    q.pack(paths,stage/(base+'.zip'),base if k=='rename' else '',cancel.is_set)
                if cancel.is_set():raise InterruptedError('Anulowano.')
                for file in sorted(stage.iterdir()):
                    if file.is_file():
                        path=q.free_path(dest,file.stem,file.suffix)
                        q.write_new(path,file);outs.append(path)
            if not outs:raise ValueError('Nie ukończono operacji.')
            size=max(f.stat().st_size for f in outs)
            intro=outs[0].name if len(outs)==1 else f"Kopii · {len(outs)}   ·   największa"
            return outs,f"{intro}   ·   {size/1000:.1f} KB"+note
        project=self.home.w.project
        def done(result):
            from .continue_work import remember
            from ..office.project_links import ACCEPT
            if project!=self.home.w.project:return
            self.result_project=project
            remember(self.home.start,project,result[0])
            self.further.setVisible(any(p.suffix.lower() in ACCEPT for p in result[0]))
            self.outputs,msg=result;self.message.setText(msg)
            self.peek.setVisible(self.outputs[0].suffix.lower() in q.PHOTOS|{'.pdf'})
            self.result.show()
            self.home.status.setText("Gotowe   ·   "+msg[:110])
            self.home.scroll.ensureWidgetVisible(self.result)
        comparison.run_job(self.home.w,self,"Przygotowanie kopii",job,done)

