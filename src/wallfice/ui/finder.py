"""Local, opt-in content index. Reuse unchanged entries. Only replace an index on success."""
from pathlib import Path
import json,re,datetime
from collections import Counter
from .design.theme import bind as bind_theme
from PySide6.QtCore import Qt,QTimer
from PySide6.QtWidgets import (QWidget,QVBoxLayout,QHBoxLayout,QComboBox,QLineEdit,QListWidget,QListWidgetItem,
    QCheckBox,QFileDialog,QSplitter,QTextBrowser,QPlainTextEdit)
from wallfice.office import quick,personal,organizer,intent
from wallfice.readers.files import file_bytes,read_bytes,SUPPORTED
from .dom_widgets import STYLE,btn,row,label,guarded,confirm,reveal
from . import comparison

def picture_key(path):
    im=quick.pic(path).convert("L").resize((9,8))
    return sum(int(im.getpixel((x,y))>im.getpixel((x+1,y)))<<(y*8+x) for x in range(8) for y in range(8))

def similar(rows):
    # 8 disjoint bands. A pair with Hamming distance <= 6 shares at least one band.
    buckets={};ids=set()
    for i,r in enumerate(rows):
        if not r[4]:continue
        x=int(r[4]);seen=set()
        for j in range(8):
            group=buckets.setdefault((j,(x>>(8*j))&255),[])
            for k in group[-100:]:
                if k not in seen and (x^int(rows[k][4])).bit_count()<=6:ids.update((i,k))
                seen.add(k)
            group.append(i)
    return ids

def collect(root,deep,ocr,cache,cancel,progress,excluded=()):
    data=[];missed=0;limit=0
    for p in personal.files(root,deep):
        if any(p.is_relative_to(Path(root)/rel) for rel in excluded):continue
        if cancel():raise InterruptedError("Anulowano. Poprzedni indeks pozostaje dostępny.")
        if len(data)>=6000 or limit>48_000_000:raise ValueError("Wybierz mniejszy folder lub wyłącz podfoldery.")
        try:stat=p.stat()
        except OSError:missed+=1;continue
        path=str(p);key=(stat.st_size,stat.st_mtime_ns)
        ext=p.suffix.lower()
        if path in cache and tuple(cache[path][1:3])==key and cache[path][5]==int(ocr) and not cache[path][6]:
            item=cache[path]
        else:
            body=[];ph='';err=0
            progress(f"Plik {len(data)+1}   ·   "+p.name)
            try:
                if ext in quick.PHOTOS:ph=str(picture_key(p))
                if ext in SUPPORTED and (ext not in quick.PHOTOS or ocr):
                    raw=read_bytes(p.name,file_bytes(p),attachments=False,ocr=ocr,cancel=cancel)
                    size=0
                    for part in raw['parts']:
                        text=part['text'].strip()[:max(0,250000-size)]
                        if text:body.append([part['label'],text]);size+=len(text)
                        if size>=250000:break
            except InterruptedError:raise
            except Exception:err=1
            item=(path,*key,json.dumps(body,ensure_ascii=False),ph,int(ocr),err)
        data.append(item);limit+=len(item[3]);missed+=item[6]
    return data,missed

def matches(rows,query,mode):
    window=None
    plain=intent.clean(query)
    today=datetime.date.today()
    if re.search(r'(zeszl|poprzedni)\w* tygod',plain):
        end=today-datetime.timedelta(days=today.weekday())
        window=(end-datetime.timedelta(days=7),end)
    elif re.search(r'(ostatni\w* (7|siedmiu) dni|ostatni\w* tygod)',plain):
        window=(today-datetime.timedelta(days=6),today+datetime.timedelta(days=1))
    elif 'wczoraj' in plain:window=(today-datetime.timedelta(days=1),today)
    elif re.search(r'\bdzis(iaj)?\b',plain):window=(today,today+datetime.timedelta(days=1))
    plain=re.sub(r'\b(gdzie|zapisal\w*|ten|plik|zeszl\w*|poprzedni\w*|tygod\w*|ostatni\w*|wczoraj|dzisiaj|dzis|siedmiu dni|7 dni)\b',' ',plain)
    terms=intent.terms(plain)
    if mode==2:images=similar(rows)
    result=[]
    for i,(path,size,stamp,parts,photo,ocr,error) in enumerate(rows):
        if mode==2 and i not in images:continue
        p=Path(path);mt=datetime.datetime.fromtimestamp(stamp/1e9).date()
        if window and not window[0]<=mt<window[1]:continue
        head=f'{p.name} {mt} '+['styczeń','luty','marzec','kwiecień','maj','czerwiec','lipiec','sierpień','wrzesień','październik','listopad','grudzień'][mt.month-1]
        name_score=personal.score(head,terms)
        chunks=json.loads(parts)
        score,where,body=max(((personal.score(t,terms),label,t) for label,t in chunks),default=(0,'',''),key=lambda x:x[0])
        if terms and not score and not name_score:continue
        idx=max([0]+[intent.clean(body).find(v[:max(4,len(v)-2)]) for v in terms.split() if len(v)>3])
        excerpt=body[max(0,idx-80):idx+420]
        result.append((size if mode==1 else score+2*name_score,path,size,where,excerpt,str(mt),error,photo))
    return sorted(result,key=lambda r:-r[0] if mode!=2 else int(r[-1]))

class Finder(QWidget):
    def __init__(self,start):
        super().__init__(start.h.w,Qt.Window);self.setObjectName('dom');bind_theme(self,STYLE)
        self.s=start;self.db=start.h.db;self.root=None;self.data=[];self.rev=0
        with self.db:self.db.execute("CREATE TABLE IF NOT EXISTS find_prefs(root TEXT PRIMARY KEY, excluded TEXT, stamp TEXT)")
        with self.db:self.db.execute('''CREATE TABLE IF NOT EXISTS local_find(root TEXT,path TEXT,size INTEGER,
            modified INTEGER,fragments TEXT,photo TEXT,ocr INTEGER,err INTEGER,PRIMARY KEY(root,path))''')
        self.resize(990,650);self.setWindowTitle("Wallfice   /   Znajdź plik")
        box=QVBoxLayout(self);box.setContentsMargins(18,16,18,16);box.setSpacing(12)
        self.roots=QComboBox();self.roots.setMinimumWidth(210);self.roots.setAccessibleName("Folder z indeksem")
        self.roots.addItems([r[0] for r in self.db.execute('SELECT DISTINCT root FROM local_find ORDER BY root')])
        self.roots.currentTextChanged.connect(self.load)
        box.addLayout(row(label("Znajdź plik","heading"),None,btn('Wybierz folder',self.choose,'FolderOpen'),(self.roots,1)))
        self.deep=QCheckBox('Podfoldery');self.deep.setChecked(True);self.ocr=QCheckBox('OCR skanów i zdjęć')
        box.addLayout(row(self.deep,self.ocr,btn('Pomiń folder',self.exclude),None,btn('Odczytaj folder',self.scan,'Search','go'),btn('Usuń indeks',self.forget,'Trash2')))
        box.addWidget(label("Wyszukiwanie obejmuje tylko wybrany folder. Indeks zapisuje w profilu ścieżki, tekst i skróty zdjęć. Po zmianie plików odczytaj folder ponownie.","mini",True))
        self.q=QLineEdit();self.q.setPlaceholderText("Co pamiętasz? Na przykład faktura za monitor z czerwca")
        self.mode=QComboBox();self.mode.addItems(['Pasujące pliki','Największe pliki','Podobne zdjęcia'])
        box.addLayout(row((self.q,1),self.mode))
        self.list=QListWidget();self.preview=QPlainTextEdit();self.preview.setReadOnly(True)
        split=QSplitter();split.addWidget(self.list);split.addWidget(self.preview);box.addWidget(split,1)
        self.list.currentRowChanged.connect(self.detail);self.list.itemActivated.connect(guarded(self,self.open))
        self.note=label('Wskaż folder, następnie wybierz Odczytaj folder.','mini',True)
        box.addLayout(row((self.note,1),btn("Pokaż folder",lambda:reveal(self.path()),"FolderOpen"),
                          btn("Otwórz",self.open,"Eye","go")))
        self.timer=QTimer(self);self.timer.setSingleShot(True);self.timer.timeout.connect(self.refresh)
        self.q.textChanged.connect(lambda *_:self.timer.start(250));self.mode.currentIndexChanged.connect(self.refresh)
        self.load(self.roots.currentText())
    def choose(self):
        path=QFileDialog.getExistingDirectory(self,'Wskaż folder do przeszukania')
        if path:self.select_root(Path(path))
    def select_root(self,p):
        root=str(organizer.check_root(self.s.store,p))
        if self.roots.findText(root)<0:self.roots.addItem(root)
        self.roots.setCurrentText(root);self.load(root)
    def load(self,name):
        self.root=Path(name) if name else None;self.rev+=1
        self.data=[tuple(r) for r in self.db.execute("SELECT path,size,modified,fragments,photo,ocr,err FROM local_find WHERE root=?",(name,))]
        self.refresh()
    def exclusions(self):
        v=self.db.execute('SELECT excluded FROM find_prefs WHERE root=?',(str(self.root),)).fetchone()
        return json.loads(v[0]) if v else []
    def exclude(self):
        if not self.root:raise ValueError('Wybierz folder z indeksem.')
        rels=self.exclusions()
        if rels and confirm(self,'Wyczyścić wykluczenia zamiast dodawać nowe?\n'+'\n'.join(rels)):rels=[]
        else:
            p=QFileDialog.getExistingDirectory(self,'Pomiń podfolder',str(self.root))
            if not p:return
            rel=Path(p).resolve().relative_to(self.root.resolve())
            if not rel.parts:raise ValueError('Wskaż podfolder.')
            rels=list(dict.fromkeys([*rels,str(rel)]))
        self.rev+=1
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO find_prefs VALUES(?,?,?)",(str(self.root),json.dumps(rels),''))
            for v in self.data:
                if any(Path(v[0]).is_relative_to(self.root/x) for x in rels):self.db.execute('DELETE FROM local_find WHERE root=? AND path=?',(str(self.root),v[0]))
        self.load(str(self.root))
    def forget(self):
        if self.root and confirm(self,"Usunąć zapisany indeks tego folderu? Pliki pozostaną bez zmian."):
            self.rev+=1
            with self.db:
                self.db.execute("DELETE FROM local_find WHERE root=?",(str(self.root),))
                self.db.execute("UPDATE find_prefs SET stamp='' WHERE root=?",(str(self.root),))
            self.roots.removeItem(self.roots.currentIndex());self.load(self.roots.currentText())
    def scan(self):
        if not self.root:self.choose()
        if not self.root:return
        root=organizer.check_root(self.s.store,self.root);cache={r[0]:r for r in self.data}
        deep,ocr=self.deep.isChecked(),self.ocr.isChecked()
        rev=self.rev;excluded=self.exclusions()
        def done(pair):
            if self.s.windows.get('find') is not self or self.root!=root or rev!=self.rev:return
            data,errors=pair
            with self.db:
                self.db.execute('INSERT OR REPLACE INTO find_prefs VALUES(?,?,?)',(str(root),json.dumps(excluded),datetime.datetime.now().strftime('%Y-%m-%d %H:%M')))
                self.db.execute("DELETE FROM local_find WHERE root=?",(str(root),))
                self.db.executemany("INSERT INTO local_find VALUES(?,?,?,?,?,?,?,?)",((str(root),*v) for v in data))
            self.data=data;self.refresh()
        comparison.run_job(self.s.h.w,self.s.h,'Odczyt folderu',lambda c,p:collect(root,deep,ocr,cache,c.is_set,p,excluded),done)
    def lookup(self,text):
        x=intent.clean(text)
        self.q.setText(text);self.mode.setCurrentIndex(2 if 'podobne' in x else 1 if 'najwieksz' in x else 0)
        self.refresh()
    def refresh(self,*_):
        self.list.clear();self.preview.clear()
        self.result=matches(self.data,self.q.text(),self.mode.currentIndex())
        for _,path,size,where,_,day,err,_ in self.result[:500]:
            item=QListWidgetItem(Path(path).name+f"\n{size/1000000:.2f} MB   ·   {day}   {where[:40]}");item.setToolTip(path);self.list.addItem(item)
        self.list.setCurrentRow(0)
        self.note.setText((f"Pasujące pliki · {len(self.result)}   /   {len(self.data)}    Błędy odczytu · {sum(x[6] for x in self.data)}"+("   ·   pierwsze 500" if len(self.result)>500 else '')) if self.data else "Wybierz folder i kliknij Odczytaj folder.")
    def detail(self,i):
        if i<0:return
        _,path,_,where,body,_,err,_=self.result[i]
        self.preview.setPlainText(path+'\n\n'+where+'\n\n'+body+('\nNie udało się odczytać całej treści.' if err else ''))
    def path(self):
        i=self.list.currentRow()
        if i<0:raise ValueError("Wskaż plik z listy.")
        p=Path(self.result[i][1])
        if not organizer.regular(p) or not p.exists():raise ValueError("Plik przeniesiono. Odśwież indeks.")
        return p
    def open(self):
        path=self.path()
        if path.suffix.lower() in quick.DOCUMENTS:self.s.h.editor(path)
        elif path.suffix.lower() in ('.md','.txt','.epub'):self.s.run('reader').open(path)
        else:self.s.assign([path]);self.s.run('actions')

