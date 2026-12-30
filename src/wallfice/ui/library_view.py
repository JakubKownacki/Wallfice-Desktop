"""Reflowable reading, local notes and a lightweight PDF viewer."""
import hashlib,zipfile,posixpath,re,json,html
from pathlib import Path
from urllib.parse import unquote
from lxml import etree
import pypdfium2 as pdfium
from contextlib import closing
from .design.theme import bind as bind_theme, fit
from PySide6.QtCore import Qt,QTimer,QUrl
from PySide6.QtGui import QKeySequence,QShortcut,QPixmap,QTextCursor,QFont
from PySide6.QtWidgets import (QWidget,QVBoxLayout,QHBoxLayout,QLabel,QLineEdit,QTextBrowser,QListWidget,
    QSplitter,QFileDialog,QInputDialog,QStackedWidget,QScrollArea,QSlider,QComboBox,QSpinBox,QListWidgetItem)
from wallfice.office import hub
from wallfice.domain.language import fold
from .dom_widgets import STYLE,btn,row,label,guarded,notice
from .pdf_studio import bitmap

def split_text(text):
    text=text.replace('\r\n','\n').strip()
    while text:
        end=min(len(text),3600)
        if end<len(text):end=max(text.rfind('\n',2400,end),text.rfind(' ',3200,end),0) or end
        yield text[:end].strip()
        text=text[end:].lstrip()

def epub(path,illustrations=None):
    def xml(data):
        return etree.fromstring(data,parser=etree.XMLParser(no_network=True,resolve_entities=False,load_dtd=False,recover=True))
    with zipfile.ZipFile(path) as z:
        if len(z.infolist())>12000 or sum(i.file_size for i in z.infolist())>300_000_000:raise ValueError("Książka jest zbyt duża.")
        def get(name):
            if z.getinfo(name).file_size>8_000_000:raise ValueError("Zbyt długi rozdział.")
            return xml(z.read(name))
        container=get('META-INF/container.xml')
        opf=container.find('.//{*}rootfile').get('full-path')
        root=get(opf)
        manifest={e.get('id'):e.get('href') for e in root.findall('.//{*}manifest/{*}item')}
        parts=[];seen=set();size=0
        for e in root.findall('.//{*}spine/{*}itemref'):
            ref=manifest.get(e.get('idref'))
            if not ref or ref in seen:continue
            seen.add(ref);name=posixpath.normpath(posixpath.join(posixpath.dirname(opf),unquote(ref.split('#')[0])))
            if name not in z.namelist():continue
            doc=get(name)
            if doc is None:continue
            body=doc.find('.//{*}body')
            if body is None:continue
            lines=[];title='';pictures=[]
            if illustrations is not None:
                for img in body.findall('.//{*}img')[:5]:
                    href=unquote(img.get('src') or '')
                    if not href or ':' in href or href.startswith('/'):continue
                    internal=posixpath.normpath(posixpath.join(posixpath.dirname(name),href))
                    if internal in z.namelist() and internal.lower().endswith(('.jpg','.jpeg','.png','.webp')) and z.getinfo(internal).file_size<=5000000:
                        pictures.append(internal)
            for el in list(body.iter()):
                if not isinstance(el.tag,str):continue
                tag=etree.QName(el).localname.lower()
                if tag in ('script','style','iframe','object','svg','form'):el.clear()
                if tag in ('h1','h2','h3') and not title:title=' '.join(' '.join(el.itertext()).split())[:70]
                if tag in ('p','h1','h2','h3','li','div','br','blockquote','tr'):el.tail='\n\n'+(el.tail or '')
            content='\n'.join(' '.join(line.split()) for line in ''.join(body.itertext()).splitlines())
            size+=len(content)
            if size>12_000_000:raise ValueError('Zbyt długi tekst książki.')
            if pictures:
                illustrations[len(parts)]=pictures
                if not content.strip():content=title or 'Okładka'
            for j,chunk in enumerate(split_text(content),1):
                parts.append(((title or f'Rozdział {len(seen)}')+(f' · {j}' if j>1 else ''),chunk))
        return parts

def pages(path):
    if path.stat().st_size>100_000_000:raise ValueError("Rozmiar książki przekracza 100 MB.")
    ext=path.suffix.lower()
    if ext=='.epub':return epub(path)
    if ext=='.pdf':
        with pdfium.PdfDocument(str(path)) as doc:
            if len(doc)>5000:raise ValueError("Limit czytelni to 5000 stron.")
            return [(f"Strona {i+1}",None) for i in range(len(doc))]
    if ext=='.docx':
        from wallfice.office.personal import text_from
        data=text_from(path,ocr=False)
    elif ext in ('.md','.txt'):
        if path.stat().st_size>12_000_000:raise ValueError('Plik tekstowy jest za duży.')
        try:data=path.read_text('utf-8-sig')
        except UnicodeDecodeError:data=path.read_text('cp1250')
    else:raise ValueError('Wybierz EPUB bez DRM, PDF, DOCX, Markdown lub TXT.')
    return [(f"{i}   {s.splitlines()[0][:45]}",s) for i,s in enumerate(split_text(data),1)]

class Reader(QWidget):
    def __init__(self,start):
        super().__init__(start.h.w,Qt.Window)
        self.s=start;self.store=start.store;self.db=self.store.db
        self.setWindowTitle("Wallfice   /   Czytelnia");fit(self,1120,778)
        bind_theme(self,STYLE+" QWidget#reading{background:#edf1f3} QListWidget::item{padding:9px} QTextBrowser{border:none}")
        self.setObjectName('reading')
        with self.db:
            self.db.execute('CREATE TABLE IF NOT EXISTS reading(id TEXT PRIMARY KEY,path TEXT,page INTEGER,scroll INTEGER,notes TEXT,stamp INTEGER)')
        self.parts=[];self.index=0;self.uid=None;self.notes={};self.pdf=None;self.find_state=None
        box=QVBoxLayout(self);box.setContentsMargins(15,14,15,12);box.setSpacing(11)
        self.title=label('Czytelnia','title');self.title.setMinimumWidth(60)
        from PySide6.QtWidgets import QSizePolicy
        self.title.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        self.theme=QComboBox();self.theme.addItems(['Papier','Jasny','Noc'])
        self.theme.setCurrentText(hub.get(self.store,0,'reading_theme','Papier'))
        self.font=QSpinBox();self.font.setRange(12,46);self.font.setValue(int(hub.get(self.store,0,'reading_font','21')));self.font.setSuffix(' px')
        self.font.setAccessibleName("Rozmiar tekstu");self.theme.setAccessibleName("Kolor strony")
        self.zoom=QSpinBox();self.zoom.setRange(40,240);self.zoom.setSingleStep(10);self.zoom.setValue(100);self.zoom.setSuffix('%');self.zoom.hide()
        box.addLayout(row(btn('Otwórz',self.choose,'FolderOpen','go'),(self.title,1),self.theme,self.font,self.zoom,
                          btn('Zakładka',self.mark,'BookOpen'),btn('Skupienie',self.focus_view,'Expand')))
        split=QSplitter();box.addWidget(split,1)
        self.rail=panel=QWidget();left=QVBoxLayout(panel);left.setContentsMargins(0,0,9,0)
        self.menu=QComboBox();self.menu.addItems(['Moje książki','Spis treści','Zakładki i notatki'])
        self.rows=QListWidget();left.addWidget(self.menu);left.addWidget(self.rows)
        from .listen_book import listen
        left.addWidget(btn('Czytaj głosowo',lambda:listen(self),'BookOpen'))
        left.addWidget(btn('Fiszki z zaznaczenia',self.flashcards,'ListChecks'))
        left.addWidget(btn('Zaplanuj powtórkę',self.schedule,'Calendar'))
        left.addWidget(btn('Notatki do DOCX',self.save_notes,'FileText'))
        left.addWidget(btn('Usuń z listy',self.remove,'Trash2'));split.addWidget(panel)
        self.stack=QStackedWidget();split.addWidget(self.stack);split.setSizes([255,820]);split.setStretchFactor(1,1)
        self.text=QTextBrowser();self.stack.addWidget(self.text)
        self.area=QScrollArea();self.area.setWidgetResizable(True);self.img=QLabel();self.img.setAlignment(Qt.AlignHCenter|Qt.AlignTop)
        self.area.setWidget(self.img);self.stack.addWidget(self.area)
        self.query=QLineEdit();self.query.setPlaceholderText('Znajdź w książce')
        self.num=QSpinBox();self.num.setKeyboardTracking(False);self.num.setMinimum(1)
        self.num.setAccessibleName('Numer strony')
        self.info=label('','mini');self.num.valueChanged.connect(lambda n:self.goto(n-1))
        box.addLayout(row((self.query,1),btn("Szukaj",self.search,"Search"),btn("Kopiuj tekst",self.copy_text,"Copy"),None,
                          btn("Wstecz",lambda:self.step(-1),"ChevronLeft"),self.num,self.info,btn("Dalej",lambda:self.step(1),"ChevronRight")))
        self.menu.currentIndexChanged.connect(self.refresh);self.rows.itemActivated.connect(guarded(self,self.activate))
        self.rows.itemClicked.connect(guarded(self,self.activate))
        self.theme.currentIndexChanged.connect(self.style_page);self.font.valueChanged.connect(self.style_page)
        self.zoom.valueChanged.connect(self.draw_pdf)
        self.query.returnPressed.connect(guarded(self,self.search))
        for key,fn in [('Ctrl+O',self.choose),('Ctrl+F',self.query.setFocus),('F3',self.search),('Ctrl+D',self.mark),
                       ('F11',self.focus_view),('PgDown',lambda:self.step(1)),('PgUp',lambda:self.step(-1)),('Esc',self.exit_focus)]:
            QShortcut(QKeySequence(key),self,activated=guarded(self,fn))
        self.text.setHtml('<h1>Twoja czytelnia</h1><p>Otwórz EPUB, PDF, DOCX lub TXT. Po powrocie do książki odtworzę miejsce, w którym skończyłeś czytać.</p><p>W EPUB i DOCX pokazuję tekst. PDF wyświetlam w oryginalnym układzie.</p><p>Ctrl+D zapisuje zakładkę, a F11 ukrywa panel boczny.</p>')
        self.style_page();self.refresh();self.setAcceptDrops(True)
        self.timer=QTimer(self);self.timer.timeout.connect(self.remember);self.timer.start(12000)
        self.resize_timer=QTimer(self);self.resize_timer.setSingleShot(True);self.resize_timer.timeout.connect(self.draw_pdf)
    def dragEnterEvent(self,ev):
        if ev.mimeData().hasUrls():ev.acceptProposedAction()
    def dropEvent(self,ev):
        guarded(self,lambda:self.open(Path(ev.mimeData().urls()[0].toLocalFile())))()
    def style_page(self,*_):
        from PySide6.QtCore import QPoint
        top=self.text.cursorForPosition(QPoint(2,2))
        bg,ink=[('#fff9ec','#392f26'),('#ffffff','#132b43'),('#182433','#e8eef5')][self.theme.currentIndex()]
        self.text.setStyleSheet(f"QTextBrowser{{font-family:Georgia,serif;font-size:{self.font.value()}px;background:{bg};color:{ink};padding:30px;border:0}}")
        if self.uid and not self.pdf:
            self.text.document().documentLayout().documentSize()
            self.bar().setValue(self.bar().value()+self.text.cursorRect(top).y())
        hub.put(self.store,0,'reading_font',str(self.font.value()));hub.put(self.store,0,'reading_theme',self.theme.currentText())
    def choose(self):
        path=QFileDialog.getOpenFileName(self,"Wybierz książkę","","Książki (*.epub *.txt *.pdf *.docx *.md)")[0]
        if path:self.open(Path(path))
    def bar(self):return (self.area if self.pdf else self.text).verticalScrollBar()
    def remember(self):
        if not self.uid:return
        if not self.pdf:
            from PySide6.QtCore import QPoint
            top=self.text.cursorForPosition(QPoint(2,2))
            hub.put(self.store,0,'reading_pos_'+self.uid,json.dumps([self.index,top.position(),self.text.cursorRect(top).y()]))
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO reading VALUES(?,?,?,?,?,coalesce((SELECT max(stamp)+1 FROM reading),1))",
                            (self.uid,str(self.path),self.index,self.bar().value(),json.dumps(self.notes,ensure_ascii=False)))
    def open(self,path):
        path=Path(path).absolute()
        if not path.is_file():raise ValueError("Nie znaleziono książki. Wskaż jej nową lokalizację.")
        pics={}
        parts=epub(path,pics) if path.suffix.lower()=='.epub' and path.stat().st_size<=100000000 else pages(path)
        if not parts:raise ValueError("Nie znaleziono tekstu w pliku. Dla skanów wybierz OCR.")
        with path.open('rb') as f:uid=hashlib.file_digest(f,'sha256').hexdigest()
        pdf=pdfium.PdfDocument(str(path)) if path.suffix.lower()=='.pdf' else None
        self.remember()
        if self.pdf:self.pdf.close()
        self.pics=pics
        self.path,self.uid,self.pdf,self.parts=path,uid,pdf,parts
        if hasattr(self.s,'side'):self.s.side.remember(path)
        rec=self.db.execute('SELECT * FROM reading WHERE id=?',(uid,)).fetchone()
        self.notes=json.loads(rec['notes']) if rec else {}
        self.title.setText(path.stem);self.title.setToolTip(str(path));self.num.setMaximum(len(parts));self.find_state=None
        self.stack.setCurrentIndex(int(bool(pdf)));self.font.setVisible(not pdf);self.zoom.setVisible(bool(pdf));self.theme.setVisible(not pdf)
        self.goto(rec['page'] if rec else 0)
        self.remember();self.menu.setCurrentIndex(1);self.refresh()
        if hub.get(self.store,0,'reading_focus')=='1' and not self.isFullScreen():self.focus_view()
        if rec:
            target=self.index
            def return_to_text():
                if uid!=self.uid or target!=self.index:return
                pos=json.loads(hub.get(self.store,0,'reading_pos_'+uid,'[]'))
                if not self.pdf and pos and pos[0]==target:
                    cursor=QTextCursor(self.text.document())
                    cursor.setPosition(min(pos[1],self.text.document().characterCount()-1))
                    self.bar().setValue(self.bar().value()+self.text.cursorRect(cursor).y()-pos[2])
                else:self.bar().setValue(rec['scroll'])
            QTimer.singleShot(60,return_to_text)
    def refresh(self,*_):
        self.rows.clear();mode=self.menu.currentIndex()
        if mode==0:entries=[(r['path'],Path(r['path']).stem) for r in self.db.execute("SELECT * FROM reading ORDER BY stamp DESC")]
        elif mode==1:entries=[(i,item[0]) for i,item in enumerate(self.parts)]
        else:entries=[(int(i),str(int(i)+1)+'   '+self.notes[i]) for i in sorted(self.notes,key=int)]
        for key,title in entries:
            item=QListWidgetItem(title);item.setData(Qt.UserRole,key);item.setToolTip(title);self.rows.addItem(item)
        if mode==1 and self.parts:self.rows.setCurrentRow(self.index)
    def activate(self):
        if not self.rows.currentItem():return
        key=self.rows.currentItem().data(Qt.UserRole)
        if isinstance(key,int):self.goto(key)
        else:self.open(Path(key))
    def mark(self):
        if not self.parts:raise ValueError('Najpierw otwórz książkę.')
        key=str(self.index)
        val,ok=QInputDialog.getText(self,"Zapisz zakładkę","Notatka do strony",text=self.notes.get(key,self.text.textCursor().selectedText()[:240] if not self.pdf else ''))
        if ok:self.notes[key]=val or self.parts[self.index][0];self.remember();self.menu.setCurrentIndex(2);self.refresh()
    def remove(self):
        from .dom_widgets import confirm
        if not self.rows.currentItem():return
        key=self.rows.currentItem().data(Qt.UserRole);mode=self.menu.currentIndex()
        if mode==0 and confirm(self,"Usunąć wpis i notatki z czytelni? Plik pozostanie na dysku."):
            if self.uid and str(self.path)==key:self.uid=None;self.notes={}
            with self.db:self.db.execute('DELETE FROM reading WHERE path=?',(key,))
        elif mode==2 and confirm(self,'Usunąć zakładkę z notatką?'):
            self.notes.pop(str(key),None);self.remember()
        elif mode==1:raise ValueError('Przejdź do Moje książki albo Zakładki i notatki.')
        self.refresh()
    def flashcards(self):
        from .school import study
        if not self.uid:raise ValueError('Otwórz książkę lub dokument.')
        if self.pdf:
            from .edu import open_edu
            body=self.content(self.index)
            if not body.strip():return open_edu(self.s).import_files([self.path])
            return study(self.s,body,source=self.path.name+'  ·  '+str(self.index+1))
        text=self.text.textCursor().selectedText().replace(chr(8233),chr(10))
        if not text.strip():raise ValueError('Zaznacz fragment książki do powtórki.')
        study(self.s,text,source=self.path.name+'  ·  '+self.parts[self.index][0])

    def schedule(self):
        from datetime import date,timedelta
        from ..office import planner
        if not self.parts:raise ValueError('Najpierw otwórz książkę.')
        days,ok=QInputDialog.getInt(self,'Powtórka w kalendarzu domowym',f'Po ilu dniach wrócić do strony {self.index+1}?',1,1,365)
        if not ok:return
        day=(date.today()+timedelta(days=days)).isoformat()
        text=self.notes.get(str(self.index),'') or (self.text.textCursor().selectedText()[:700] if not self.pdf else '')
        planner.put(self.db,f'Powtórka · {self.path.stem} · {self.index+1}','Termin',day,lead=0,body=self.parts[self.index][0]+'\n'+text,path=str(self.path))
        self.info.setText('Zaplanowano powtórkę · '+day)
        if 'agenda' in self.s.windows:self.s.windows['agenda'].refresh()
    def save_notes(self):
        if not self.notes:raise ValueError('Zaznacz cytat i użyj Ctrl+D, aby dodać notatkę.')
        from docx import Document
        import io
        from .dom_widgets import save
        doc=Document();doc.add_heading(self.path.stem,0)
        for key in sorted(self.notes,key=int):
            i=int(key);doc.add_heading(str(i+1)+' · '+self.parts[i][0],1)
            doc.add_paragraph(self.notes[key] or 'Zakładka')
            doc.add_paragraph(self.path.name+'  ·  '+str(i+1),'Caption')
        out=io.BytesIO();doc.save(out);save(self,'Notatki','.docx',out.getvalue())
    def focus_view(self):
        if self.isFullScreen():self.exit_focus()
        else:
            hub.put(self.store,0,'reading_focus','1');self.rail.hide();self.showFullScreen()
    def exit_focus(self):hub.put(self.store,0,'reading_focus','0');self.rail.show();self.showNormal()
    def step(self,d):self.goto(self.index+d)
    def goto(self,i):
        if not self.parts or not 0<=i<len(self.parts):return
        self.index=i;self.num.blockSignals(True);self.num.setValue(i+1);self.num.blockSignals(False)
        self.info.setText(f"z {len(self.parts)}   ·   {round(100*(i+1)/len(self.parts))}%")
        if self.menu.currentIndex()==1:self.rows.setCurrentRow(i)
        if self.pdf:self.draw_pdf()
        else:
            title,txt=self.parts[i]
            self.text.setHtml('<div style="line-height:150%">'+html.escape(txt).replace('\n','<br>')+'</div>')
            if i in self.pics:
                with zipfile.ZipFile(self.path) as z:
                    import io
                    from PIL import Image
                    from PySide6.QtGui import QTextDocument,QImage
                    for j,p in enumerate(self.pics[i]):
                        if z.getinfo(p).file_size>5000000:continue
                        try:
                            with Image.open(io.BytesIO(z.read(p))) as src:
                                if src.width*src.height>18000000:continue
                                im=src.convert('RGB');im.thumbnail((560,530))
                                q=QImage(im.tobytes(),im.width,im.height,im.width*3,QImage.Format_RGB888).copy()
                                self.text.document().addResource(QTextDocument.ImageResource,QUrl('wallficepic:'+str(j)),q)
                                cur=self.text.textCursor();cur.movePosition(QTextCursor.Start);cur.insertImage('wallficepic:'+str(j));cur.insertBlock()
                        except (OSError,ValueError):continue
        self.bar().setValue(0)
    def resizeEvent(self,ev):
        super().resizeEvent(ev)
        if hasattr(self,'resize_timer'):self.resize_timer.start(150)
    def draw_pdf(self,*_):
        if not self.pdf:return
        try:
            with closing(self.pdf[self.index]) as page:
                w,h=page.get_size()
                scale=min(3500/max(w,h,1),max(self.area.viewport().width()-16,200)*self.zoom.value()/(100*max(1,w)))
                self.img.setPixmap(QPixmap.fromImage(bitmap(page,scale)))
        except Exception as exc:self.img.setText('Nie można pokazać strony. '+str(exc)[:70])
    def content(self,i):
        if self.parts[i][1] is None:
            with closing(self.pdf[i]) as page,closing(page.get_textpage()) as txt:self.parts[i]=(self.parts[i][0],txt.get_text_bounded())
        return self.parts[i][1]
    def copy_text(self):
        if self.parts:
            text=self.content(self.index) if self.pdf else self.text.textCursor().selectedText() or self.content(self.index)
            if not text.strip():raise ValueError("Brak warstwy tekstowej. Otwórz skan w narzędziu OCR.")
            from PySide6.QtWidgets import QApplication
            QApplication.clipboard().setText(text)
    def search(self):
        query=self.query.text().strip()
        if not self.parts or not query:return
        last=self.find_state;pos=last[2] if last and last[:2]==(query,self.index) else 0
        for j in range(len(self.parts)+1):
            i=(self.index+j)%len(self.parts);body=self.content(i)
            m=re.compile(re.escape(query),re.I).search(body,pos if j==0 else 0)
            if m:
                self.goto(i);self.find_state=(query,i,m.end())
                if self.pdf:self.info.setText(f'Znaleziono na str. {i+1}')
                else:
                    cur=self.text.document().find(query,len(body[:m.start()].encode('utf-16-le'))//2)
                    if cur.isNull():cur=self.text.document().find(query)
                    self.text.setTextCursor(cur);self.text.ensureCursorVisible()
                return
        self.info.setText('Nie znaleziono')
    def closeEvent(self,ev):
        self.timer.stop();self.resize_timer.stop();self.remember()
        if self.pdf:self.pdf.close();self.pdf=None
        super().closeEvent(ev)

