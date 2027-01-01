"""Document tabs, keyboard palette and project sidebar for the desktop."""
from itertools import islice
from uuid import uuid4
from PySide6.QtCore import Qt,QTimer,QMimeData,QPropertyAnimation,QSize
from PySide6.QtGui import QDrag,QShortcut,QKeySequence,QPainter,QColor
from PySide6.QtWidgets import (QApplication,QWidget,QLabel,QFrame,QMainWindow,QTabBar,QTabWidget,
    QDialog,QLineEdit,QPlainTextEdit,QListWidget,QListWidgetItem,QMenu,QMessageBox,
    QVBoxLayout,QHBoxLayout,QToolButton,QCheckBox,QSizePolicy)
from .results import label,btn
from .design.motion import FilmTabs
from .word_icons import glyph
from wallfice.office import hub,memory,versions
from wallfice.domain.language import fold

MIME="application/x-wallfice-tab"
DARK="""
QLabel#brandLogo{background:white;border-radius:4px;padding:2px;}
QTabBar#workspaceTabs::tab{background:#1b3047;color:#c5d5e8}
QTabBar#workspaceTabs::tab:selected{background:#254769;color:white;border-bottom-color:#32cdb2}
QFrame#copilot{background:#182b41;border-color:#435469}
QFrame#copilot QLabel{color:#dfeafa}
QMainWindow,QWidget#simpleHome,QFrame#brandBar,QFrame#status,QWidget#morning,QWidget#desk,QWidget#nav,QWidget#proof{background:#121d2e;color:#eef6fa}
QWidget#simpleHome QLabel, QFrame#brandBar QLabel,QFrame#status QLabel,QWidget#morning QLabel,QWidget#desk QLabel,QWidget#proof QLabel,QWidget#nav QLabel{color:#e1ecf5}
QFrame#daily,QFrame#officeCard,QFrame#historyPanel{background:#1d3046;border-color:#37516b}
QWidget#simpleHome QPushButton,QWidget#simpleHome QPushButton#recentEntry,QWidget#simpleHome QLineEdit,QFrame#daily QComboBox,QFrame#brandBar QPushButton{background:#20364d;color:#dcecff;border:1px solid #3b5870}
QWidget#simpleHome QPushButton:hover,QFrame#brandBar QPushButton:hover{background:#315270}
QWidget#simpleHome QPushButton#primary,QFrame#daily QPushButton#dailyAction{background:#107d72;color:white}
QWidget#simpleHome QPushButton#homeTile[action="docx"]{background:#203e69;color:#c3deff}
QWidget#simpleHome QPushButton#homeTile[action="xlsx"]{background:#143f37;color:#bcf5dc}
QWidget#simpleHome QPushButton#homeTile[action="pptx"]{background:#41305c;color:#eddbff}
QWidget#simpleHome QPushButton#homeTile[action="pdf"]{background:#523237;color:#ffd2bd}
QWidget#simpleHome QLabel#sub{color:#bacde0}
QWidget#morning QListWidget,QWidget#nav QListWidget{color:#f2f7fa;background:#172b3e}
"""
SHELL="""
QFrame#rail{background:#102840;border:0}
QFrame#rail QToolButton{padding:9px 5px;border:none;border-radius:7px;color:#d2e2f3;font-size:12px;}
QFrame#rail QToolButton:hover,QFrame#rail QToolButton:focus{background:#254769;color:white}
QFrame#rail QToolButton:pressed{background:#087f72}
QFrame#rail QLabel{font-weight:600;color:#a6e2d7;font-size:11px;}
QTabWidget#workspace::pane{border:0}
QTabBar#workspaceTabs{background:#e5edf3}
QTabBar#workspaceTabs::tab{background:#e5edf3;color:#4a6078;border:0;border-bottom:3px solid transparent;padding:8px 14px}
QTabBar#workspaceTabs::tab:selected{background:white;color:#0c615e;border-bottom-color:#0d8c7c}
QTabBar#workspaceTabs::tab:hover{background:#e5f4f4}
QFrame#copilot{background:#ecf4f6;border:1px solid #cddce3}
QFrame#copilot QPlainTextEdit{border:1px solid #cad9e2;border-radius:8px;background:white;padding:6px}
QFrame#brandBar QPushButton{background:#f4f7fa;padding:6px 12px;border:1px solid #d5e0e9;border-radius:7px}
"""

def commit(e):
    if hasattr(e,"book"):
        e.finish_cell()
        e.flush()
    else:e.commit()


class TabBar(FilmTabs):
    def __init__(self,tabs):
        super().__init__(tabs)
        self.tabs=tabs
        self.setObjectName("workspaceTabs")
        self.setAcceptDrops(True)
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(self.popup)
        self.start=None

    def popup(self,pos):
        idx=self.tabAt(pos)
        if idx<self.tabs.fixed:return
        from .workpanes import hosts,editors
        t=self.tabs
        e=t.widget(idx)
        t.setCurrentIndex(idx)
        space=t.space
        space.activate(t)
        m=QMenu(self)
        from .continue_work import editor_menu
        if getattr(t.w,'dom',None):editor_menu(m,e,t.w.dom.start)
        beside=m.addMenu("Pokaż obok")
        for label,axis in [('Lewo – prawo',Qt.Horizontal),('Góra – dół',Qt.Vertical)]:
            group=beside.addMenu(label)
            for x in hosts(t.w):
                for other in editors(x):
                    if other is not e:
                        group.addAction(f"{other.draft.title} · {getattr(other,'kind','xlsx').upper()} #{other.draft.id}",
                            lambda checked=False,o=other,a=axis:space.beside(e,o,a))
            group.addAction('Otwórz plik…',lambda checked=False,a=axis:space.from_disk(e,a))
        if space.other.count():
            m.addAction("Zamień strony",space.swap)
            m.addAction("Jeden widok",space.merge)
        m.addAction("Skupienie    Ctrl+Alt+J",lambda:space.focus_mode(t))
        from .workpanes import zoom_menu
        zoom_menu(m,e)
        m.addSeparator()
        m.addAction("Przenieś do nowego okna",lambda:t.move_editor(t.indexOf(e),None))
        dest=m.addMenu("Przenieś do okna…")
        for n,x in enumerate(hosts(t.w)):
            if x is t:continue
            label="Główne" if x.space.root is t.w.views else "Okno "+str(t.w.satellites.index(x.window())+2)
            if x.space.other.count():label+=" · panel "+str(x.space.split.indexOf(x)+1)
            dest.addAction(label,lambda checked=False,target=x:t.move_editor(t.indexOf(e),target))
        dest.setEnabled(bool(dest.actions()))
        if t is not t.w.views:m.addAction("Wróć do głównego okna",lambda:t.move_editor(t.indexOf(e),t.w.views))
        for delta,title in ((-1,"Przesuń w lewo"),(1,"Przesuń w prawo")):
            m.addAction(title,lambda checked=False,d=delta:self.moveTab(idx,idx+d)).setEnabled(t.fixed<=idx+delta<t.count())
        m.addAction("Zamknij kartę",lambda:t.close_at(t.indexOf(e)))
        m.exec(self.mapToGlobal(pos))
        m.deleteLater()

    def mouseDoubleClickEvent(self,event):
        i=self.tabAt(event.position().toPoint())
        if event.button()==Qt.LeftButton and i>=self.tabs.fixed:
            self.start=None
            self.tabs.move_editor(i,None)
            event.accept()
            return
        super().mouseDoubleClickEvent(event)

    def mousePressEvent(self,event):
        self.start=event.position().toPoint() if event.button()==Qt.LeftButton else None
        super().mousePressEvent(event)

    def mouseMoveEvent(self,event):
        if self.start is None or not event.buttons()&Qt.LeftButton:return super().mouseMoveEvent(event)
        if (event.position().toPoint()-self.start).manhattanLength()<QApplication.startDragDistance():return
        idx=self.tabAt(self.start)
        self.start=None
        if idx<self.tabs.fixed:return
        from .workpanes import Drag
        self.gesture=Drag(self,idx)
        self.gesture.preview(event.globalPosition().toPoint())

    def mouseReleaseEvent(self,event):
        self.start=None
        super().mouseReleaseEvent(event)


class Detached(QMainWindow):
    def __init__(self,w):
        super().__init__(w,Qt.Window)
        self.tabs=Tabs(w,0)
        self.w=w
        self.setWindowTitle("Wallfice · Dokumenty")
        from .workpanes import Space
        self.setCentralWidget(Space(self.tabs))
        self.resize(1180,780)
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.setStyleSheet(w.styleSheet())
        w.satellites.append(self)
        self.tabs.tabBarDoubleClicked.connect(lambda i:self.tabs.move_editor(i,w.views) if i>=0 else None)

    def closeEvent(self,event):
        from .workpanes import finish
        if not getattr(self.w,"closing_all",False) and not finish(self.tabs):
            event.ignore()
            return
        lesson=getattr(self.w,'lesson',None)
        if lesson and not lesson.done and lesson.bar.window() is self:
            lesson.screen(lesson.space)
            if self.tabs.count():
                QTimer.singleShot(0,lesson.stop)
        windows=self.tabs.w.satellites
        if self in windows:windows.remove(self)
        super().closeEvent(event)


class Tabs(QTabWidget):
    def __init__(self,w,fixed=2):
        super().__init__()
        self.w,self.fixed=w,fixed
        self.setObjectName("workspace")
        self.setTabBar(TabBar(self))
        self.setDocumentMode(True)
        self.setElideMode(Qt.ElideRight)
        self.currentChanged.connect(self.update_titles)

    def update_titles(self,*_):
        for i in range(self.fixed,self.count()):
            e=self.widget(i)
            name=e.draft.title
            self.setTabText(i,name[:28]+("…" if len(name)>28 else ""))
            self.setTabToolTip(i,name+" · dwuklik otwiera w nowym oknie")

    def add_editor(self,e):
        if self.space.focused:self.space.restore()
        # addTab reparents directly into the internal stack. Avoid styling the entire editor twice.
        if e.isWindow():e.setWindowFlags(Qt.Widget)
        e.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Ignored)
        e.setMinimumSize(0,0)
        e.tabhost=self
        for shortcut in e.findChildren(QShortcut):
            if shortcut.context()==Qt.WindowShortcut:
                shortcut.setContext(Qt.WidgetWithChildrenShortcut)
        color={"pptx":"#bd5e24","docx":"#235caa","pdf":"#b94727","xlsx":"#0d7952"}[getattr(e,"kind","xlsx")]
        from .design.icons import paper
        i=self.addTab(e,paper(getattr(e,"kind","xlsx")),e.draft.title[:28])
        detach=QToolButton(self.tabBar())
        detach.setText("↗")
        detach.setAutoRaise(True)
        detach.setAccessibleName("Otwórz w nowym oknie")
        detach.setToolTip("Otwórz w nowym oknie · również dwuklik na karcie")
        detach.clicked.connect(lambda:self.move_editor(self.indexOf(e),None))
        self.tabBar().setTabButton(i,QTabBar.LeftSide,detach)
        close=QToolButton(self.tabBar())
        close.setText("×")
        close.setToolTip("Zamknij kartę · Ctrl+W")
        close.setAutoRaise(True)
        close.clicked.connect(lambda:self.close_at(self.indexOf(e)))
        self.tabBar().setTabButton(i,QTabBar.RightSide,close)
        self.setCurrentIndex(i)
        e.show()
        self.update_titles()
        self.space.focus_editor(e)

    def move_editor(self,i,target):
        from .workpanes import move
        return move(self,i,target)

    def close_at(self,i):
        if not self.fixed<=i<self.count():return
        e=self.widget(i)
        if self.space.focused:self.space.restore()
        try:commit(e)
        except Exception as exc:
            QMessageBox.warning(self,"Nie można zamknąć pliku",str(exc))
            return
        from .word_save import close_note
        note=close_note(e)
        e.tabhost=None
        self.removeTab(i)
        e.hide()
        e.deleteLater()
        self.space.tidy()
        if note:self.w.notify(note)
        if self.w.tabbed and not getattr(self.w,"closing_all",False):
            from .resume import save
            try:
                save(self.w,final=True)
            except Exception as exc:
                self.w.notify("Nie zapisano układu kart · "+str(exc))

    def finish_all(self):
        try:
            for i in range(self.fixed,self.count()):commit(self.widget(i))
        except Exception as exc:
            QMessageBox.warning(self,"Nie udało się zapisać",str(exc))
            return False
        return True


def present(office,editor):
    w=office.w
    if not getattr(w,"tabbed",False) or QApplication.activeModalWidget():
        editor.exec()
        editor.deleteLater()
        return
    from .workpanes import hosts
    for host in hosts(w):
        for idx in range(host.fixed,host.count()):
            old=host.widget(idx)
            if (old.project,getattr(old,"kind","xlsx"),old.draft.id)==(editor.project,getattr(editor,"kind","xlsx"),editor.draft.id):
                editor.deleteLater()
                host.setCurrentIndex(idx)
                host.window().raise_()
                return
    w.views.add_editor(editor)


def palette(w):
    if hasattr(w,"dom"):return w.dom.start.focus_command()
    from .simple_home import source_view
    p=w.project
    dlg=QDialog(w)
    dlg.setWindowTitle("Szukaj w projekcie")
    dlg.resize(835,500)
    area=QVBoxLayout(dlg)
    field=QLineEdit()
    field.setPlaceholderText("Wpisz fragment dokumentu, nazwę pliku lub czynność…")
    area.addWidget(field)
    row=QHBoxLayout()
    area.addLayout(row,1)
    results=QListWidget()
    results.setMouseTracking(True)
    row.addWidget(results,1)
    preview=QPlainTextEdit()
    preview.setReadOnly(True)
    row.addWidget(preview,1)
    entries=[]
    def select(it,*_):
        if not it:return
        try:preview.setPlainText(entries[results.row(it)][1]()[:3500])
        except Exception as exc:preview.setPlainText(str(exc))
    def run(*_):
        i=results.currentRow()
        if 0<=i<len(entries) and p==w.project:
            dlg.accept()
            entries[i][0]()
    def add(title,action,describe):
        entries.append((action,describe))
        results.addItem(title)
    def read(kind,i):
        if kind=="xlsx":
            from wallfice.sheets.workspace import Draft
            book=Draft.open(w.store,p,i).book
            lines=versions.text_lines(kind,book.data,book.snapshot())
        else:
            from wallfice.editors.files import DocumentDraft
            lines=versions.text_lines(kind,DocumentDraft.open(w.store,p,kind,i).data)
        return "\n".join(islice(lines,55))
    def refresh():
        q=field.text().strip()
        results.clear()
        preview.clear()
        entries.clear()
        for title,_,fn in menu_actions(w):
            if fold(q) in fold(title):add("→  "+title,fn,lambda title=title:"Otwórz · "+title)
        if q and hasattr(w,'dom'):
            from .launchpad import ALL
            from .dom_widgets import guarded
            for key,title in ALL.items():
                if fold(q) in fold(title):
                    add("Narzędzie   "+title,guarded(w,lambda k=key:w.dom.start.run(k)),lambda t=title:"Wallfice   /   "+t)
        data=w.store.db.execute("""SELECT kind,id,title FROM editor_files WHERE project=?
            UNION ALL SELECT 'xlsx',id,title FROM sheet_drafts WHERE project=? ORDER BY id DESC""",(p,p))
        for kind,i,name in data:
            if len(entries)>=65:break
            if fold(q) in fold(name):add(kind.upper()+"   "+name,lambda k=kind,j=i:w.office.simple.open_saved(k,j),
                                         lambda k=kind,j=i:read(k,j))
        if q:
            for hit in memory.search(w.store.db,p,q,35):
                add("Źródło   "+hit.name,lambda h=hit:source_view(w,w.store,p,h.sid,h.idx),
                    lambda h=hit:w.store.source(h.sid)["parts"][h.idx]["text"])
        results.setCurrentRow(0)
    timer=QTimer(dlg)
    timer.setSingleShot(True)
    timer.timeout.connect(refresh)
    field.textChanged.connect(lambda _:timer.start(190))
    field.returnPressed.connect(lambda:(timer.stop(),refresh(),run()) if timer.isActive() else run())
    results.itemDoubleClicked.connect(run)
    results.itemEntered.connect(select)
    results.currentItemChanged.connect(select)
    area.addWidget(btn("Otwórz",run))
    refresh()
    dlg.exec()


def menu_actions(w):
    from .relationships import clients,reprice
    from .resume import desk as desk_history
    from .cart import orders
    from .daily import yearly,library,privacy
    home=w.office.simple
    def show_studio():
        from .studio import tools
        tools(w.office)
    from .operator import planner,rules
    return [("Pulpit","PanelsTopLeft",lambda:(w.views.setCurrentIndex(0),w.office.pages.setCurrentIndex(0))),
        ("Wznów","Repeat2",lambda:desk_history(w)),("Moje pliki","Files",lambda:library(home)),("Otwórz","FolderOpen",home.open_existing),
        ("Poczta","MailCheck",w.office.open_inbox),("Kalendarz","Calendar",w.calendar_dialog),
        ("Klienci","ContactRound",lambda:clients(w.office)),("Finanse","ChartNoAxesColumn",lambda:yearly(w.office)),
        ("Oferty","BriefcaseBusiness",lambda:reprice(w.office)),("Zakupy","ChartNoAxesColumn",lambda:orders(w)),("Reguły","Repeat2",lambda:rules(w.office)),("Plan AI","ListChecks",lambda:planner(w.office)),
        ("Studio","FilePenLine",show_studio),("Prywatność","Settings2",lambda:privacy(w.office))]


class SidePanel(QFrame):
    def __init__(self,w):
        super().__init__()
        self.w=w
        self.setObjectName("copilot")
        self.setMinimumWidth(255)
        self.setMaximumWidth(360)
        box=QVBoxLayout(self)
        top=QHBoxLayout()
        box.addLayout(top)
        top.addWidget(label("Panel projektu","paneTitle"),1)
        top.addWidget(btn("×",self.hide))
        box.addWidget(label("Wybierz treść z aktywnego dokumentu lub wklej własny fragment.","sub"))
        self.origin=None
        self.content=QPlainTextEdit()
        self.content.setPlaceholderText("Materiał dla lokalnego modelu")
        box.addWidget(self.content,1)
        box.addWidget(btn("Pobierz zaznaczenie",self.selection))
        self.query=QLineEdit()
        self.query.setPlaceholderText("Co mam sprawdzić?")
        box.addWidget(self.query)
        box.addWidget(btn("Zapytaj lokalnie",self.ask))
        self.out=QPlainTextEdit()
        self.out.setReadOnly(True)
        box.addWidget(self.out,2)
        box.addWidget(btn("Kopiuj odpowiedź",lambda:QApplication.clipboard().setText(self.out.toPlainText())))
        self.query.returnPressed.connect(self.ask)
        self.hide()
    def selection(self):
        from .editor_ai import selection
        e=self.w.views.currentWidget()
        if not hasattr(e,"draft"):
            self.out.setPlainText("Najpierw otwórz dokument.")
            return
        try:
            text,_=selection(e,getattr(e,"kind","xlsx"))
            self.origin=e.project,getattr(e,"kind","xlsx"),e.draft.id
            self.content.setPlainText(text)
            self.out.clear()
        except Exception as exc:self.out.setPlainText(str(exc))
    def ask(self):
        from .studio import summarize
        if self.origin:
            from wallfice.office.guard import check_draft
            try:
                if self.origin[0]!=self.w.project:raise ValueError("Wybierz materiał z bieżącego projektu.")
                check_draft(self.w.store,*self.origin)
            except ValueError as exc:
                self.origin=None
                self.content.clear()
                self.out.setPlainText(str(exc))
                return
        summarize(self,self.w.office,self.content.toPlainText(),self.query.text() or "Podsumuj",self.out)


def install(w,shell,header):
    from PySide6.QtWidgets import QScrollArea
    w.satellites=[]
    shell.removeWidget(w.views)
    line=QHBoxLayout()
    line.setSpacing(0)
    shell.insertLayout(2,line,1)
    rail=QFrame()
    rail.setObjectName("rail")
    col=QVBoxLayout(rail)
    col.setSpacing(3)
    col.setContentsMargins(5,9,5,10)
    for title,icon,action in menu_actions(w):
        item=QToolButton()
        item.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
        item.setIcon(glyph(icon,"#b6dce7"))
        item.setIconSize(QSize(21,21))
        item.setText(title)
        item.setToolTip(title)
        item.setMinimumWidth(90)
        item.clicked.connect(lambda checked=False,fn=action:fn())
        col.addWidget(item)
    col.addStretch()
    class Navigation(QScrollArea):
        compact=None
        def resizeEvent(self,event):
            super().resizeEvent(event)
            small=self.height()<780
            if small!=self.compact:
                self.compact=small
                rail.setStyleSheet("QToolButton {padding: 3px 4px;}" if small else "")
                for button in rail.findChildren(QToolButton):
                    button.setIconSize(QSize(18,18) if small else QSize(21,21))
    scroller=Navigation()
    scroller.setFrameShape(QFrame.NoFrame)
    scroller.setWidgetResizable(True)
    scroller.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    scroller.setFixedWidth(106)
    scroller.setWidget(rail)
    line.addWidget(scroller)
    from .workpanes import Space
    line.addWidget(Space(w.views),1)
    w.side=SidePanel(w)
    line.addWidget(w.side)
    find=btn("Szukaj w projekcie",lambda:palette(w))
    find.setIcon(glyph("FileSearch","#125464"))
    header.insertWidget(1,find)
    def toggle_side():
        from .design import motion
        if not motion.enabled():
            w.side.setMaximumWidth(346)
            w.side.setVisible(w.side.isHidden())
            return
        a=QPropertyAnimation(w.side,b"maximumWidth",w)
        w.side.motion=a
        a.setDuration(170)
        if w.side.isHidden():
            w.side.show()
            a.setStartValue(255)
            a.setEndValue(346)
        else:
            a.setStartValue(w.side.width())
            a.setEndValue(255)
            a.finished.connect(w.side.hide)
        a.start()
    header.addWidget(btn("Panel projektu",toggle_side))
    def theme():
        hub.put(w.store,0,"dark",int(hub.get(w.store,0,"dark")!="1"))
        w.scale_text()
    header.addWidget(btn("Motyw",lambda:w.dom.switch_theme() if hasattr(w,"dom") else theme()))
    header.addWidget(btn("Widok",lambda:customize(w)))
    w.views.tabBarDoubleClicked.connect(lambda i:w.views.move_editor(i,None) if i>=2 else None)

    w.rail=scroller
    config(w)


def config(w):
    home=w.office.simple
    for name,obj in [("rail",w.rail),("today",home.today),("recent",home.recent_box)]:
        obj.setVisible(not (name=="rail" and hasattr(w,"dom")) and hub.get(w.store,0,name,"1")=="1")
    w.side.setVisible(hub.get(w.store,0,"side","0")=="1")
    home.activity_box.setVisible(hub.get(w.store,0,"activity","1")=="1")

def customize(w):
    dlg=QDialog(w)
    dlg.setWindowTitle("Układ okna")
    box=QVBoxLayout(dlg)
    options={}
    for name,text in [("rail","Nawigacja po lewej"),("today","Sprawy na dziś"),("recent","Ostatnio edytowane"),("activity","Aktywność projektu"),("side","Panel AI przy starcie")]:
        widget=QCheckBox(text)
        widget.setChecked(hub.get(w.store,0,name,"0" if name=="side" else "1")=="1")
        options[name]=widget
        box.addWidget(widget)
    box.addWidget(btn("Zastosuj",dlg.accept))
    if dlg.exec():
        for key,o in options.items():hub.put(w.store,0,key,int(o.isChecked()))
        config(w)



class Activity(QFrame):
    def __init__(self,w):
        super().__init__()
        self.w=w
        self.setMinimumHeight(85)
        self.values=[]
        self.setToolTip("Liczba odczytanych źródeł według daty dodania, razem z wersjami archiwalnymi")
    def reload(self):
        from datetime import date,timedelta
        days=[date.today()-timedelta(days=i) for i in reversed(range(7))]
        self.values=[(d.strftime("%d.%m"),n) for d,n in zip(days,[0]*7)]
        counts=dict(self.w.store.db.execute("""SELECT a.stamp,count(*) FROM today_import a JOIN sources s ON a.sid=s.id
          WHERE s.project=? AND a.stamp IN (?,?,?,?,?,?,?) GROUP BY a.stamp""",(self.w.project,*[d.strftime("%d.%m.%Y") for d in days])))
        self.values=[(d.strftime("%d.%m"),counts.get(d.strftime("%d.%m.%Y"),0)) for d in days]
        self.update()
    def paintEvent(self,event):
        if not self.values:return
        dark=hub.get(self.w.store,0,"dark")=="1"
        p=QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#1d3046" if dark else "#e7f2f1"))
        p.drawRoundedRect(self.rect(),9,9)
        color=QColor("#dce8f6" if dark else "#1a3e52")
        total=sum(v for _,v in self.values)
        p.setPen(color)
        f=p.font()
        f.setBold(True)
        p.setFont(f)
        p.drawText(16,27,"Ostatnie 7 dni")
        f.setBold(False)
        f.setPixelSize(13)
        p.setFont(f)
        p.drawText(16,53,f"Nowe źródła i wersje · {total}")
        dx=max(40,(self.width()-236)//7)
        peak=max(1,max(v for _,v in self.values))
        for i,(day,n) in enumerate(self.values):
            x=215+i*dx
            h=int(n/peak*32)
            p.fillRect(x+8,55-h,dx-16,h+2,QColor("#33b49f" if dark else "#168775"))
            p.drawText(x,59,dx,22,Qt.AlignCenter,day)
            p.drawText(x,35-h,dx,19,Qt.AlignCenter,str(n))
        p.end()
