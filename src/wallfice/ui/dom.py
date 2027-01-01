"""The home desktop is a sibling of the existing workspace, never an import target."""
from pathlib import Path
import tempfile,datetime,hashlib,json
from wallfice import DISPLAY_NAME
from PySide6.QtCore import QTimer,Qt,QBuffer,QIODevice,QEvent
from PySide6.QtWidgets import (QStackedWidget,QVBoxLayout,QHBoxLayout,QApplication,QLineEdit,QPlainTextEdit,
    QScrollArea,QWidget,QLabel,QFrame,QFileDialog,QAbstractSpinBox,QTextEdit)
from PySide6.QtGui import QPixmap,QKeySequence
from .dom_widgets import *
from . import dom_tools as tools, comparison
from .dom_files import Files
from .design import dashboard,theme,icons,motion
from wallfice.office import hub,personal,quick,guard

TABS=[("Szybkie pliki","Files","Przygotuj pliki do wysłania"),("Tekst i nauka","BookOpen","Czytaj, tłumacz i powtarzaj"),
      ("Wzory pism","FilePenLine","Przygotuj dokument"),("Archiwum","Calendar","Dokumenty, wydatki i terminy"),
      ("Porządki","FileSearch","Znajdź i uporządkuj pliki"),("Schowek","ClipboardPaste","Historia schowka"),("Start","Grid2X2","Twój pulpit")]

class PageStack(QStackedWidget):
    """Inactive desktop pages must not determine scroll limits for the active page."""
    def __init__(self):
        super().__init__()
        self.currentChanged.connect(self.remeasure)

    def remeasure(self,*_):
        from PySide6.QtWidgets import QSizePolicy
        for i in range(self.count()):
            node=self.widget(i)
            if not hasattr(node,"active_policy"):node.active_policy=node.sizePolicy()
            policy=node.active_policy if i==self.currentIndex() else QSizePolicy(QSizePolicy.Ignored,QSizePolicy.Ignored)
            if node.sizePolicy()!=policy:node.setSizePolicy(policy)
        self.updateGeometry()

    def heightForWidth(self,width):
        if self.currentWidget() and self.currentWidget().objectName()=="completeCatalog":return self.minimumSizeHint().height()
        page=self.currentWidget()
        if page and (page.hasHeightForWidth() or hasattr(page,"_catalog")):return page.heightForWidth(width)
        return self.minimumSizeHint().height()

    def minimumSizeHint(self):
        page=self.currentWidget()
        return page.minimumSizeHint() if page else super().minimumSizeHint()

    def sizeHint(self):
        page=self.currentWidget()
        return page.sizeHint() if page else super().sizeHint()


class _PageField:
    """Expose the existing cross-page API and initialise its page on first use."""
    def __init__(self,index):
        self.index=index
    def __set_name__(self,owner,name):
        self.name=name
    def __get__(self,obj,owner):
        if obj is None:return self
        obj.ensure_page(self.index)
        return vars(obj)[self.name]

class Home(QWidget):
    source,output,summarize,translate_text=(_PageField(1) for _ in range(4))
    form,form_title,choose_form,form_template=(_PageField(2) for _ in range(4))
    atitle,apath,atext,archive_fields,archive_query,reload_archive=(_PageField(3) for _ in range(6))
    stop_history=_PageField(5)

    def ensure_page(self,index):
        if index not in self.pending_pages:return
        builder,empty=self.pending_pages.pop(index)
        try:
            page=builder(self)
        except Exception:
            self.pending_pages[index]=(builder,empty)
            raise
        from .text_drafts import restore
        restore(self,index)
        self.tabs.removeWidget(empty)
        self.tabs.insertWidget(index,page)
        empty.deleteLater()
        self.tabs.remeasure()

    def __init__(self,w):
        super().__init__();self.w=w;self.db=w.store.db;personal.init(self.db)
        from wallfice.office import planner
        planner.init(self.db)
        self.tmp=tempfile.TemporaryDirectory(prefix='wallfice-dom-');self.temp=Path(self.tmp.name)
        self.setObjectName("dom");self.setAttribute(Qt.WA_StyledBackground)
        self.setAcceptDrops(True)
        root=QHBoxLayout(self);root.setSpacing(0);root.setContentsMargins(0,0,0,0)
        dashboard.navigation(self,root)
        view=self.view
        self.shortcuts=QWidget();bar=QHBoxLayout(self.shortcuts);bar.setContentsMargins(0,0,0,0)
        for k,name,art in [('pdf','Jeden PDF','FileStack'),('jpg','Zdjęcia','Image'),('rename','Nazwy i ZIP','Files'),('mp4','Film i audio','Scissors')]:
            bar.addWidget(btn(name,lambda k=k:self.files.setmode(k),art))
        bar.addStretch();bar.addWidget(btn('Zasłoń dane',self.redact,'PenLine'))
        view.addWidget(self.shortcuts)
        self.status=label("Pliki są przetwarzane na tym komputerze.","mini",True)
        self.scroll=QScrollArea();self.scroll.setObjectName("domScroll");self.scroll.setWidgetResizable(True);self.scroll.viewport().setObjectName("clearPane")
        view.addWidget(self.scroll,1);view.addWidget(self.status)
        self.tabs=PageStack();self.tabs.setObjectName('domPage');self.scroll.setWidget(self.tabs)
        self.files=Files(self)
        self.tabs.addWidget(self.files)
        self.text_project=w.project
        self.text_state={}
        self.pending_pages={}
        for fn in (tools.text_page,tools.forms_page,tools.archive_page,tools.cleanup_page,tools.clipboard_page):
            slot=QWidget()
            self.pending_pages[self.tabs.addWidget(slot)]=(fn,slot)
        from .launchpad import Start
        self.start=Start(self);self.tabs.addWidget(self.start)
        self.open_shortcut=dashboard.QShortcut(QKeySequence('Ctrl+O'),self)
        self.open_shortcut.setContext(Qt.WidgetWithChildrenShortcut)
        self.open_shortcut.activated.connect(guarded(self,self.openfile))
        self.active=0
        self.select(6)
        theme.apply(self,hub.get(w.store,0,'theme10','Jasny'))
        self.timer=QTimer(self);self.timer.timeout.connect(self.deadlines);self.timer.start(60000)
        QApplication.instance().installEventFilter(self)

    def paintEvent(self,e):
        dashboard.backdrop(self)

    def resizeEvent(self,event):
        super().resizeEvent(event)
        self.resize_rail()

    def resize_rail(self):
        compact=self.w.width()<1000 or self.w.mode_stack.currentIndex()==0
        screen_compact=self.w.height()<610
        self.rail.widget().layout().setSpacing(1 if screen_compact else 5)
        self.logo.setVisible(self.w.mode_stack.currentIndex()!=0)
        if getattr(self,"_low",None)!=screen_compact:
            self._low=screen_compact
            for b,_,_ in self.routes.values():
                b.setStyleSheet("QPushButton[role=nav] {padding-top:4px;padding-bottom:4px}" if screen_compact else "")
        if self.compact==compact:return
        self.compact=compact
        logo = icons.brand(dark=True, compact=compact)
        self.logo.setPixmap(logo.scaledToWidth(80 if compact else 382, Qt.SmoothTransformation))
        for b,name,_ in self.routes.values():
            b.setText('' if compact else '  '+name)
        self.rail.setFixedWidth(74 if compact else max(219,max(b.sizeHint().width() for b,_,_ in self.routes.values())+37))
        self.view.setContentsMargins(*((8,5,4,4) if compact else (16,8,7,7)))

    def refresh_theme(self):
        c=self.colours
        self.motion=c!=theme.HIGH and hub.get(self.w.store,0,'motion3','1')=='1'
        self.show_lake=c!=theme.HIGH and hub.get(self.w.store,0,'lake3','0')=='1'
        motion.set_enabled(self.motion)
        self.start.dashboard.hero.update()
        if hasattr(self.start,"settings_options"):
            options=self.start.settings_options
            for i in range(options.count()):
                item=options.item(i)
                item.setIcon(dashboard.glyph(item.data(Qt.UserRole),c.accent))
        self.rail.setStyleSheet(theme.dashboard(c))
        self.start.dashboard.shortcuts()
        self.start.dashboard.refresh()
        self.compact=None
        for b,_,_ in self.routes.values():b.ink_colour=None
        self.sync();self.resize_rail();self.update()

    def system_theme(self,*_):
        if hub.get(self.w.store,0,'theme10')=='Systemowy':theme.apply(self,'Systemowy')

    def switch_theme(self):
        mode='Jasny' if self.colours!=theme.LIGHT else 'Nocny'
        hub.put(self.w.store,0,'theme10',mode);theme.apply(self,mode)

    def project_space(self):
        self.change(False,False)
        self.w.views.setCurrentIndex(0)
        self.w.office.pages.setCurrentIndex(0)
        self.active=2;self.sync()

    def sync(self):
        for i,(b,name,art) in self.routes.items():
            b.setChecked(i==self.active if i!=10 else self.colours!=theme.LIGHT)
            ink = icons.INK if b.isChecked() and self.colours != theme.HIGH else "#ffffff"
            if getattr(b,'ink_colour',None)!=ink:
                b.ink_colour=ink
                b.setIcon(dashboard.glyph(art, ink))
        if getattr(self,'_offline',None)==guard.offline:return
        self._offline=guard.offline
        self.connection.setText('  Offline  ' if guard.offline else '  Sieć włączona  ')
        self.connection.setToolTip('Pliki zostają na komputerze. Otwórz ustawienia prywatności.' if guard.offline else 'Zmień dostęp do sieci w ustawieniach prywatności.')
        self.connection.setIcon(dashboard.glyph('CircleDot','#0fa66a' if guard.offline else '#dd932c'))

    def eventFilter(self,obj,e):
        if e.type()!=QEvent.KeyPress:return False
        if obj in (self.search,self.matches):
            if e.key()==Qt.Key_Escape:
                self.search.clear();self.matches.hide();self.search.setFocus();return True
            if e.key() in (Qt.Key_Down,Qt.Key_Up) and self.matches.isVisible():
                pos=self.matches.currentRow()+(1 if e.key()==Qt.Key_Down else -1)
                self.matches.setCurrentRow(max(0,min(self.matches.count()-1,pos)));return True
        if self.isVisible() and self.w.isActiveWindow() and e.matches(QKeySequence.Paste):
            if not isinstance(QApplication.focusWidget(),(QLineEdit,QAbstractSpinBox,QPlainTextEdit,QTextEdit)):
                guarded(self,self.start.paste if self.tabs.currentIndex()==6 else self.paste)();return True
        return False

    def select(self,i):
        self.ensure_page(i)
        self.tabs.setCurrentIndex(i);self.tabs.remeasure();self.start.pages.remeasure();self.tabs.updateGeometry()
        self.title.setText(TABS[i][2]);self.title.setVisible(i!=6)
        self.status.setVisible(i!=6);self.shortcuts.setVisible(i==0)
        self.active=0 if i==6 else 1
        if i==6:
            self.start.pages.setCurrentWidget(self.start.dashboard)
            self.start.dashboard.refresh()
        if i==3:self.reload_archive()
        self.scroll.verticalScrollBar().setValue(0)
        self.sync();self.update()

    def change(self,home,remember=True):
        # No global key filter is needed while the user is in the editors.
        app=QApplication.instance()
        if home:app.installEventFilter(self)
        else:app.removeEventFilter(self)
        self.w.mode_stack.setCurrentIndex(1 if home else 0)
        for shortcut in self.w.shell_keys:shortcut.setEnabled(not home and self.w.views.currentIndex()<2)
        self.open_shortcut.setEnabled(home)
        self.w.setWindowTitle(DISPLAY_NAME)
        self.resize_rail()
        if home:
            self.deadlines()
            if remember:self.select(6)
        else:
            if 5 not in self.pending_pages:self.stop_history()
            self.active=2
        self.sync()

    def deadlines(self):
        if not hasattr(self,'start'):return
        from .agenda import tick
        tick(self);self.sync()
        if self.tabs.currentIndex()==6:self.start.dashboard.refresh()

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
        return True

    def new_doc(self,kind):
        self.status.setText('Zmiany zapisują się w Wallfice. Ctrl+S zapisuje plik na dysku.')
        self.change(False,False)
        if kind=="pdf":
            from .document_editor import show
            from wallfice.editors import pdf
            return show(self.w.office,"pdf",pdf.blank(),"Nowy PDF")
        return self.w.office.simple.launch(kind)

    def editor(self,path,*,pdf_mode=None):
        path=Path(path)
        if not path.is_file():raise ValueError('Nie znaleziono pliku.')
        if not self.ready_to_open():return
        return self.w.office.simple.open_path(path,pdf_mode=pdf_mode)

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
        from .file_choices import FLAGS,dispatch
        if action in FLAGS:
            self.change(True,False)
            self.select(6)
            return dispatch(self.start,paths,FLAGS[action])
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
        if not paths:return
        if self.tabs.currentIndex()!=0:
            def dropped():
                if len(paths)==1 and paths[0].is_dir():
                    return self.start.use_folder(paths[0])
                self.start.assign(paths)
                from ..office.lingua import MEDIA, intent
                if len(paths)==1 and paths[0].suffix.casefold() in MEDIA and intent(self.search.text()):
                    self.search.setFocus()
                    from .design.dashboard import suggest
                    suggest(self)
                else:
                    if any(p.suffix.lower()==".pdf" for p in paths) or not any(not b.isHidden() for b in self.choices):self.start.run("actions")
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
    w.mode_stack=QStackedWidget();w.mode_stack.addWidget(office)
    outer=QWidget();layout=QHBoxLayout(outer);layout.setContentsMargins(0,0,0,0);layout.setSpacing(0)
    layout.addWidget(w.mode_stack,1);w.setCentralWidget(outer)
    w.setMinimumSize(620,320)
    screen=w.screen().availableGeometry()
    w.resize(min(w.width(),screen.width()),min(w.height(),max(320,screen.height()-50)))
    home=w.dom=Home(w);w.mode_stack.addWidget(home)
    layout.insertWidget(0,home.rail)
    w.rail.hide()
    # The shared rail owns navigation. The comparison pane retains its files
    # and result, with project switching and calendar available in the catalog.
    nav=w.home_btn.parentWidget()
    for control in nav.findChildren(QPushButton,options=Qt.FindDirectChildrenOnly):
        if control is not w.report_btn:control.hide()
    header.insertWidget(1,btn('Zmień projekt',w.projects_dialog,'Files'))
    header.setContentsMargins(10,4,10,4)
    header.setSpacing(6)
    from PySide6.QtCore import QObject
    class AdaptiveProjectBar(QObject):
        narrow=None
        def eventFilter(self,obj,e):
            if e.type()==QEvent.Resize:
                small=e.size().width()<1010
                if small!=self.narrow:
                    self.narrow=small
                    meta=obj.findChild(QLabel,"brandMeta")
                    if meta:meta.setVisible(not small)
                    w.brand_label.setFixedSize(114 if small else 151,29 if small else 36)
            return False
    w.project_bar_fit=AdaptiveProjectBar(w)
    header.parentWidget().installEventFilter(w.project_bar_fit)
    home.change(initial,False)
    QApplication.styleHints().colorSchemeChanged.connect(home.system_theme)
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
                from .file_choices import FLAGS
                if action not in (*FLAGS,"--quick","--pdf2","--jpg500","--actions","--read","--code","--write","--fala","--portrait","--ask",""):continue
                if not isinstance(paths,list) or len(paths)>500 or not all(isinstance(s,str) and Path(s).is_absolute() for s in paths):continue
                pending.append((action,list(dict.fromkeys(map(Path,paths)))))
        except (ValueError,TypeError):return
    timer.timeout.connect(accept);timer.start(350)
    def stop():
        timer.stop()
        if channel.isAttached():channel.detach()
    QApplication.instance().aboutToQuit.connect(stop)

