"""The home desktop is a sibling of the existing workspace, never an import target."""
from pathlib import Path
import tempfile,datetime,hashlib,json
from PySide6.QtCore import QTimer,Qt,QBuffer,QIODevice,QEvent
from PySide6.QtWidgets import (QStackedWidget,QVBoxLayout,QHBoxLayout,QApplication,QLineEdit,QPlainTextEdit,
    QScrollArea,QWidget,QLabel,QFrame,QFileDialog,QAbstractSpinBox,QTextEdit)
from PySide6.QtGui import QPixmap,QKeySequence
from .dom_widgets import *
from . import dom_tools as tools, comparison
from .dom_files import Files
from wallfice.office import hub,personal,quick,guard

TABS=[("Szybkie pliki","Files","Przygotuj pliki do wysłania"),("Tekst i nauka","BookOpen","Czytaj, tłumacz i powtarzaj"),
      ("Wzory pism","FilePenLine","Przygotuj dokument"),("Archiwum","Calendar","Dokumenty, wydatki i terminy"),
      ("Porządki","FileSearch","Znajdź i uporządkuj pliki"),("Schowek","ClipboardPaste","Historia schowka"),("Start","Grid2X2","Twój pulpit")]

class PageStack(QStackedWidget):
    """Inactive desktop pages must not determine scroll limits for the active page."""
    def minimumSizeHint(self):
        page=self.currentWidget()
        return page.minimumSizeHint() if page else super().minimumSizeHint()

    def sizeHint(self):
        page=self.currentWidget()
        return page.sizeHint() if page else super().sizeHint()


class Home(QWidget):
    def __init__(self,w):
        super().__init__();self.w=w;self.db=w.store.db;personal.init(self.db)
        from wallfice.office import planner
        planner.init(self.db)
        self.tmp=tempfile.TemporaryDirectory(prefix='wallfice-dom-');self.temp=Path(self.tmp.name)
        self.setObjectName("dom");self.setStyleSheet(STYLE);self.setAttribute(Qt.WA_StyledBackground)
        self.setAcceptDrops(True)
        root=QHBoxLayout(self);root.setSpacing(0);root.setContentsMargins(0,0,0,0)
        rail,side=card('rail',12);side.setSpacing(5)
        self.rail=QScrollArea()
        self.rail.setWidgetResizable(True)
        self.rail.setFrameShape(QFrame.NoFrame)
        self.rail.setWidget(rail)
        root.addWidget(self.rail)
        logo=QLabel();logo.setPixmap(QPixmap(str(Path(__file__).parents[1]/'resources'/'wallfice-logo.png')).scaled(150,39,Qt.KeepAspectRatio,Qt.SmoothTransformation))
        side.addWidget(logo);side.addSpacing(14);side.addWidget(label("   MOJE BIURO","accent"))
        self.nav=[None]*len(TABS)
        for i in [6,0,1,2,3,4,5]:
            name,icon,_=TABS[i]
            b=btn('  '+name,lambda i=i:self.select(i),icon,'nav');b.setCheckable(True)
            self.nav[i]=b;side.addWidget(b)
        from .documents import choose
        side.addSpacing(8)
        side.addWidget(btn("  Dokumenty",lambda:choose(self,w,lambda:self.change(False,False)),"FolderOpen","nav"))
        side.addWidget(btn('  Umowy i slajdy',lambda:self.start.run('brief'),'ListChecks','nav'))
        side.addWidget(btn('  Znajdź plik',lambda:self.start.run('find'),'Search','nav'))
        side.addWidget(btn('  Wszystkie narzędzia',lambda:self.start.show_catalog(),'Grid2X2','nav'))
        side.addStretch()
        from PySide6.QtWidgets import QMenu
        more=btn('  Więcej',lambda:None,'ChevronDown','nav');menu=QMenu(more);more.setMenu(menu)
        for t,k in [('Czytelnia','reader'),('Napisz książkę','writer'),('Studio WWW','code'),('Odzyskaj pliki – Ratunek','rescue'),('Muzyka MP3 – Fala','fala'),('Poczta','mail'),('Historia działań','history'),('Telefon • QR','phone'),('Dane lokalne','storage')]:
            menu.addAction(t,guarded(more,lambda k=k:self.start.run(k)))
        menu.addSeparator();menu.addAction('Lokalne AI',guarded(more,lambda:(comparison.settings(w),self.start.side.refresh())))
        def privacy():
            from .guard import settings
            settings(self,w.office)
            self.status.setText('Praca lokalna   ·   '+('Tryb offline' if guard.offline else 'Połączenia sieciowe dozwolone'))
        menu.addAction('Tryb offline i kopie',guarded(more,privacy))
        side.addWidget(more)
        side.addWidget(btn("Przejdź do firmy",lambda:self.change(False),"BriefcaseBusiness"))
        self.nav_names={b:b.text().strip() for b in rail.findChildren(QPushButton)}
        for b,name in self.nav_names.items():
            b.setAccessibleName(name)
            b.setToolTip(name)
        self.nav_labels=rail.findChildren(QLabel)
        self.compact=None
        view=self.view=QVBoxLayout();view.setSpacing(11);view.setContentsMargins(22,16,22,12);root.addLayout(view,1)
        self.title=label('','heading',True)
        self.due=btn("Kalendarz",lambda:self.start.run("agenda"),"Calendar","tag")
        self.look=btn('Wygląd',lambda:self.start.run('appearance'),'Palette','tag')
        view.addLayout(row((self.title,1),self.look,self.due,btn("Otwórz dokument",self.openfile,"FolderOpen")))
        self.shortcuts=QWidget();bar=QHBoxLayout(self.shortcuts);bar.setContentsMargins(0,0,0,0)
        for k,name,art in [('pdf','Jeden PDF','FileStack'),('jpg','Zdjęcia','Image'),('rename','Nazwy i ZIP','Files'),('mp4','Film i audio','Scissors')]:
            bar.addWidget(btn(name,lambda k=k:self.files.setmode(k),art))
        bar.addStretch();bar.addWidget(btn('Zasłoń dane',self.redact,'PenLine'))
        view.addWidget(self.shortcuts)
        self.status=label("Pliki są przetwarzane na tym komputerze.","mini",True)
        self.scroll=QScrollArea();self.scroll.setObjectName("domScroll");self.scroll.setWidgetResizable(True)
        view.addWidget(self.scroll,1);view.addWidget(self.status)
        self.tabs=PageStack();self.tabs.setObjectName('domPage');self.scroll.setWidget(self.tabs)
        self.files=Files(self)
        self.tabs.addWidget(self.files)
        for fn in (tools.text_page,tools.forms_page,tools.archive_page,tools.cleanup_page,tools.clipboard_page):
            self.tabs.addWidget(fn(self))
        from .launchpad import Start
        self.start=Start(self);self.tabs.addWidget(self.start)
        self.select(6)
        from .assist_home import theme
        theme(self,hub.get(w.store,0,'theme10','Jasny'))
        self.timer=QTimer(self);self.timer.timeout.connect(self.deadlines);self.timer.start(60000)
        QApplication.instance().installEventFilter(self)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        compact=self.width()<1040
        if compact==self.compact:
            return
        self.compact=compact
        for label_widget in self.nav_labels:
            label_widget.setVisible(not compact)
        for button,name in self.nav_names.items():
            button.setText('' if compact else name)
        gutter=self.style().pixelMetric(self.style().PixelMetric.PM_ScrollBarExtent)
        self.rail.setFixedWidth(max(b.sizeHint().width() for b in self.nav_names)+28+gutter)
        self.view.setContentsMargins(*((10,8,10,8) if compact else (22,16,22,12)))

    def eventFilter(self,obj,e):
        if e.type()==QEvent.KeyPress and self.isVisible() and self.w.isActiveWindow() and e.matches(QKeySequence.Paste):
            if not isinstance(QApplication.focusWidget(),(QLineEdit,QAbstractSpinBox,QPlainTextEdit,QTextEdit)):
                guarded(self,self.start.paste if self.tabs.currentIndex()==6 else self.paste)();return True
        return False

    def select(self,i):
        if i==6:self.start.input.setFocus();self.start.side.refresh()
        self.tabs.setCurrentIndex(i);self.tabs.updateGeometry();self.title.setText(TABS[i][2]);self.shortcuts.setVisible(i==0)
        for n,b in enumerate(self.nav):b.setChecked(n==i)
        if i==3:self.reload_archive()
        self.scroll.verticalScrollBar().setValue(0)
        self.status.setText("Praca lokalna   ·   "+("Tryb offline" if guard.offline else "Połączenia sieciowe dozwolone"))

    def change(self,home,remember=True):
        if remember:hub.put(self.w.store,0,"desktop_mode","home" if home else "office")
        self.w.mode_stack.setCurrentIndex(1 if home else 0)
        self.w.setWindowTitle("Wallfice 1.2.1   ·   "+("Dom" if home else "Firma"))
        if home:self.deadlines()
        else:self.stop_history()

    def deadlines(self):
        from .agenda import tick
        tick(self)

    def put_text(self,value):
        if (self.source.toPlainText() or self.output.toPlainText()) and not confirm(self,"Zastąpić tekst i poprzedni wynik?"):return
        self.select(1);self.source.setPlainText(value);self.output.clear();return True

    def toarchive(self,value):
        if self.atext.toPlainText() and not confirm(self,"Zastąpić roboczą notatkę?"):return
        self.select(3);self.atext.setPlainText(value);self.apath.clear();self.atitle.setText('Notatki')

    def read(self,paths):
        def job(c,progress):
            parts=[]
            for n,p in enumerate(paths):
                if c.is_set():raise InterruptedError("Anulowano.")
                progress(f"Odczyt {n+1} z {len(paths)}")
                raw=personal.text_from(p,c.is_set)
                if not raw:raise ValueError("Brak czytelnej treści w "+p.name)
                parts.append(raw)
            return "\n\n".join(parts)
        comparison.run_job(self.w,self,'Tekst i OCR',job,self.put_text)

    def ready_to_open(self):
        name=next((r['name'] for r in self.w.store.projects() if r['id']==self.w.project),'')
        if name in ('Moje dokumenty',''):return True
        return confirm(self,'Kopia robocza trafi do projektu „'+name+'”. Czy to właściwe miejsce dla tego pliku?')

    def new_doc(self,kind):
        self.status.setText('Nowa wersja robocza. Użyj Zapisz jako, aby wybrać folder.')
        self.change(False,False)
        self.w.office.simple.launch(kind)

    def editor(self,path):
        path=Path(path)
        if not path.is_file():raise ValueError('Nie znaleziono pliku.')
        if not self.ready_to_open():return
        self.change(False,False)
        self.w.office.simple.open_path(path)
        self.start.side.remember(path)
        if self.start.paths==[path]:self.start.assign([])

    def openfile(self):
        p,_=QFileDialog.getOpenFileName(self,"Otwórz plik")
        if p:
            path=Path(p)
            if path.suffix.lower() in quick.DOCUMENTS:self.editor(path)
            elif path.suffix.lower() in ('.epub','.md','.html','.htm','.py','.css','.js','.json'):
                self.start.assign([path]);self.start.run('open')
            elif path.suffix.lower() in ('.mp3','.wav','.flac','.m4a','.aac','.ogg','.opus','.m3u8','.m3u'):self.start.assign([path]);self.start.run('fala')
            elif path.suffix.lower() in ('.txt','.csv','.eml'):self.read([path])
            else:self.receive([path])

    def external(self,paths,action):
        if not paths and action not in ("--code","--read","--write","--fala","--portrait","--ask"):return self.change(True,False)
        if any(str(p).startswith(('\\\\','//')) for p in paths):
            raise ValueError("Skopiuj pliki na dysk lokalny.")
        if action in ('--actions','--read','--code','--write','--fala','--portrait','--ask'):
            self.change(True,False);self.select(6);self.start.assign(paths)
            if action in ('--fala','--portrait'):self.start.run(action[2:])
            if action=='--write':self.start.run('writer')
            if action=='--ask':self.start.focus_command()
            if action=='--actions':self.start.run('actions')
            if action in ('--read','--code'):self.start.run('reader' if action=='--read' else 'code')
            return
        from ..office.fala import AUDIO
        if not action and paths and all(p.suffix.lower() in AUDIO|{'.m3u8','.m3u'} for p in paths):
            self.start.assign(paths);self.start.run('fala');return
        if not action and len(paths)==1 and paths[0].suffix.lower() in set(quick.DOCUMENTS)|set(('.epub','.md','.html','.htm','.py','.css','.js','.json')):
            self.start.assign(paths);self.start.run('open');return
        if not self.receive(paths,True):return
        if action in ('--pdf2','--jpg500'):
            k,kb=('pdf',2000) if action=='--pdf2' else ('jpg',500)
            allowed=quick.PHOTOS|{'.pdf'} if k=='pdf' else quick.PHOTOS
            if any(p.suffix.lower() not in allowed for p in paths):
                raise ValueError("Skrót obsługuje zdjęcia"+(" i pliki PDF." if k=='pdf' else "."))
            f=self.files
            f.destination=None
            f.setmode(k);f.widthval.setValue(0);f.heightval.setValue(0);f.fit.setCurrentIndex(0)
            f.prefix.setText((paths[0].stem if len(paths)==1 else "Dokumenty")+(" - 2 MB" if k=='pdf' else " - 500 KB"))
            f.draw();f.preset(kb)

    def receive(self,paths,external=False):
        if not paths:return
        if getattr(self.w,"ai_worker",None):raise ValueError("Poczekaj na ukończenie bieżącej operacji.")
        self.change(True,False);self.select(0)
        if external and self.files.paths and not confirm(self,"Zastąpić bieżącą listę plikami z Eksploratora?"):return
        self.files.add(paths,external)
        return True

    def dragEnterEvent(self,event):
        if event.mimeData().hasUrls():event.acceptProposedAction()
    def dropEvent(self,event):
        paths=[Path(u.toLocalFile()) for u in event.mimeData().urls() if u.isLocalFile()]
        if self.tabs.currentIndex()==6:
            def dropped():
                if len(paths)==1 and paths[0].is_dir():
                    return self.start.use_folder(paths[0])
                self.start.assign(paths)
                if self.start.input.text().strip():self.start.go()
                elif len(paths)==1 and paths[0].suffix.lower() in set(quick.DOCUMENTS)|{".epub",".md",".html"}:self.start.run("open")
                else:self.start.run("actions")
            guarded(self,dropped)()
        else:guarded(self,lambda:self.receive(paths))()
        event.acceptProposedAction()

    def from_image(self,image):
        if image.isNull() or image.width()*image.height()>55000000:raise ValueError("Nieobsługiwany rozmiar obrazu.")
        path=quick.free_path(self.temp,"Schowek",".png")
        if not image.save(str(path),"PNG"):raise ValueError("Nie można odczytać obrazu.")
        self.receive([path])

    def paste(self):
        clip=QApplication.clipboard();data=clip.mimeData()
        if data and data.hasUrls() and any(u.isLocalFile() for u in data.urls()):
            self.receive([Path(u.toLocalFile()) for u in data.urls() if u.isLocalFile()])
        elif data and data.hasImage():self.from_image(clip.image())
        elif data and data.hasText():self.put_text(data.text())
        else:raise ValueError("Skopiuj tekst, zdjęcie albo pliki.")

    def redact(self):
        from .dom_mask import mask
        p=self.files.rows[self.files.selected()]
        if p.ext not in quick.PHOTOS|{'.pdf'}:raise ValueError("Wybierz zdjęcie lub stronę PDF.")
        mask(self,p)

def install(w,initial):
    workspace=w.takeCentralWidget()
    header=workspace.findChild(QFrame,'brandBar').layout()
    # Allow scrolling the full office workspace on small high-DPI displays.
    office=QScrollArea()
    office.setFrameShape(QFrame.NoFrame)
    office.setWidgetResizable(True)
    office.setWidget(workspace)
    w.mode_stack=QStackedWidget();w.mode_stack.addWidget(office);w.setCentralWidget(w.mode_stack)
    w.setMinimumSize(620,320)
    screen=w.screen().availableGeometry()
    w.resize(min(w.width(),screen.width()),min(w.height(),max(320,screen.height()-50)))
    home=w.dom=Home(w);w.mode_stack.addWidget(home)
    shortcut=btn("Dom",lambda:home.change(True),"Files")
    header.insertWidget(1,shortcut)
    header.insertWidget(2,btn('Narzędzia',lambda:(home.change(True),home.start.show_catalog()),'Grid2X2'))
    home.change(initial,False)
    return home

def pipe_name(root):
    return 'Wallfice-Dom-'+hashlib.sha256(str(root.resolve()).casefold().encode()).hexdigest()[:24]

# Shared session buffer for Explorer. No network listener or path history on disk.
from PySide6.QtCore import QSharedMemory,QLockFile
BUFFER = 262144

def handoff(root,paths,action="--quick"):
    if not root.is_dir():return False
    channel=QSharedMemory(pipe_name(root))
    if not channel.attach():return False
    try:
        if channel.size()!=BUFFER:return False
        lock=QLockFile(str(root/'quick-queue.lock'))
        if not lock.tryLock(500):return False
        try:
            view=channel.data()
            n=int.from_bytes(view[:4],'little')
            if n>BUFFER-4:return False
            queue=json.loads(bytes(view[4:4+n])) if n else []
            queue.append([action,[str(p) for p in paths]])
            payload=json.dumps(queue,ensure_ascii=False).encode()
            if len(payload)>BUFFER-4 or len(queue)>16:return False
            view[4:4+len(payload)]=payload
            view[:4]=len(payload).to_bytes(4,'little')
            return True
        finally:lock.unlock()
    finally:channel.detach()

def listen(home,root):
    channel=home.channel=QSharedMemory(pipe_name(root),home)
    if not channel.create(BUFFER):return
    channel.data()[:4]=bytes(4)
    timer=home.intake=QTimer(home)
    pending=[]
    def accept():
        if not channel.isAttached() or QApplication.activeModalWidget() or getattr(home.w,'ai_worker',None):return
        if pending:
            action,paths=pending.pop(0)
            if home.w.isMinimized() or not home.w.isVisible():home.w.showNormal()
            home.w.raise_();home.w.activateWindow()
            guarded(home,lambda:home.external(paths,action))()
            return
        if not any(channel.data()[:4]):return
        lock=QLockFile(str(root/'quick-queue.lock'))
        if not lock.tryLock(0):return
        try:
            view=channel.data()
            n=int.from_bytes(view[:4],'little')
            data=bytes(view[4:4+n])
            view[:4+n]=bytes(min(4+n,BUFFER))
        finally:lock.unlock()
        try:
            batches=json.loads(data)
            if not isinstance(batches,list) or len(batches)>16:return
            for action,paths in batches:
                if action not in ("--quick","--pdf2","--jpg500","--actions","--read","--code","--write","--fala","--portrait","--ask",""):continue
                if not isinstance(paths,list) or len(paths)>500 or not all(isinstance(s,str) and Path(s).is_absolute() for s in paths):continue
                pending.append((action,list(dict.fromkeys(map(Path,paths)))))
        except (ValueError,TypeError):return
    timer.timeout.connect(accept);timer.start(350)
    def stop():
        timer.stop()
        if channel.isAttached():channel.detach()
    QApplication.instance().aboutToQuit.connect(stop)

