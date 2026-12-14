"""Playback driven by a private slide cursor. Notes stay on the operator's display."""
from PySide6.QtCore import Qt,QTimer,QElapsedTimer,QPropertyAnimation
from PySide6.QtGui import QShortcut,QKeySequence,QPixmap,QPainter
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QLabel,QTextBrowser,
    QPushButton,QGraphicsOpacityEffect,QApplication,QWidget,QMessageBox)
from pptx.oxml.ns import qn
from pptx.oxml.xmlchemy import OxmlElement


def transition(slide,fade):
    root=slide._element
    node=root.find(qn('p:transition'))
    if node is not None:
        if any(c.tag!=qn('p:fade') for c in node) or set(node.attrib)-{'spd'}:
            raise ValueError("Ten slajd ma już niestandardowe przejście. Pozostawiono je bez zmian.")
        root.remove(node)
    if fade:
        node=OxmlElement('p:transition');node.set('spd','med')
        node.append(OxmlElement('p:fade'))
        root.insert_element_before(node,'p:timing','p:extLst')


def set_transition(e,fade,all_slides=False):
    for slide in (e.prs.slides if all_slides else [e.slide]):
        transition(slide,fade)
    e.persist()


def fade_in(slide):
    t=slide._element.find(qn('p:transition'))
    return t is not None and t.find(qn('p:fade')) is not None


def notes(slide):
    if slide.has_notes_slide:
        tf=slide.notes_slide.notes_text_frame
        if tf is not None:return tf.text
    return ''


class Show(QDialog):
    def __init__(self,e,current,presenter=False,steps=False):
        super().__init__(e,Qt.Dialog|Qt.FramelessWindowHint)
        from .slides import Canvas
        self.editor=e;self.size_pts=e.size_pts
        self.list=e.prs.slides;self.index=e.index if current else 0
        import time
        self.times=[0.0]*len(self.list);self.last_clock=time.monotonic()
        self.steps=steps;self.count=0;self.audience=None
        self.setWindowTitle("Widok prelegenta" if presenter else "Pokaz slajdów")
        self.setStyleSheet("""QDialog,QWidget#speaker{background:#101823;color:white}
        QLabel{background:transparent;color:#e3edf8;font-size:15px}
        QPushButton{padding:9px;color:white;background:#2c4457;border:0;border-radius:4px}
        QPushButton:hover{background:#345874}
        QTextBrowser{font-size:18px;background:#1a293a;color:white;border:0;padding:9px}""")
        box=QHBoxLayout(self);box.setContentsMargins(0,0,0,0)
        self.pane=Canvas(self,True);box.addWidget(self.pane,1)
        self.presenter=presenter
        if presenter:
            side=QWidget();side.setObjectName("speaker");side.setMaximumWidth(375)
            panel=QVBoxLayout(side);box.addWidget(side)
            row=QHBoxLayout();self.position=QLabel();self.clock=QLabel()
            row.addWidget(self.position);row.addStretch();row.addWidget(self.clock)
            panel.addLayout(row)
            self.time=QElapsedTimer();self.time.start();self.tick()
            self.timer=QTimer(self);self.timer.timeout.connect(self.tick);self.timer.start(500)
            panel.addWidget(QLabel("Następny slajd"))
            self.preview=QLabel();self.preview.setAlignment(Qt.AlignCenter);panel.addWidget(self.preview)
            panel.addWidget(QLabel("Notatki prelegenta"))
            self.script=QTextBrowser();self.script.setReadOnly(True);panel.addWidget(self.script,1)
            row=QHBoxLayout();panel.addLayout(row)
            for title,fn in [('Wstecz',lambda:self.step(-1)),('Dalej',lambda:self.step(1)),('Zakończ',self.accept)]:
                b=QPushButton(title);b.setAutoDefault(False);b.clicked.connect(fn);row.addWidget(b)
            from .relay import remote
            from .dom_widgets import guarded
            phone=QPushButton("Pilot z telefonu");phone.setAutoDefault(False)
            phone.clicked.connect(guarded(self,lambda:remote(self,phone)));panel.addWidget(phone)
            if len(QApplication.screens())>1:
                b=QPushButton("Pokaż na drugim ekranie");b.setAutoDefault(False)
                b.clicked.connect(self.project);panel.addWidget(b)
        for key,d in [('Right',1),('Down',1),('Left',-1),('Up',-1),('Space',1),
                      ('Return',1),('PgDown',1),('PgUp',-1)]:
            QShortcut(QKeySequence(key),self,activated=lambda d=d:self.step(d))
        for key,fn in [('Home',lambda:self.goto(0)),('End',lambda:self.goto(len(self.list)-1)),
                       ('B',self.dark),('Esc',self.reject)]:
            QShortcut(QKeySequence(key),self,activated=fn)
        self.finished.connect(self.cleanup)
        self.refresh()

    @property
    def slide(self):return self.list[self.index]

    def project(self):
        from .slides import Canvas
        if self.audience is not None:
            self.audience.close();self.audience.deleteLater();self.audience=None
            self.sender().setText("Pokaż na drugim ekranie");return
        screen=next((x for x in QApplication.screens() if x!=self.screen()),None)
        if screen is None:
            QMessageBox.information(self,"Ekran","Podłącz drugi ekran w trybie rozszerzonym.");return
        win=self.audience=Canvas(self,True)
        win.setWindowFlags(Qt.Window|Qt.FramelessWindowHint|Qt.WindowDoesNotAcceptFocus)
        win.setAttribute(Qt.WA_ShowWithoutActivating);win.winId()
        win.windowHandle().setScreen(screen);win.setGeometry(screen.geometry())
        win.black=getattr(self.pane,'black',False)
        self.refresh();win.showFullScreen()
        self.sender().setText("Wyłącz drugi ekran")

    def cleanup(self,*_):
        if getattr(self,"remote",None):
            self.pilot.stop();self.remote.close();self.remote=None
        if self.audience is not None:
            self.audience.close();self.audience.deleteLater();self.audience=None

    def tick(self):
        sec=self.time.elapsed()//1000
        self.clock.setText(f"{sec//60:02}:{sec%60:02}")

    def sequence(self):
        if not self.steps:return []
        return [s.shape_id for s in self.slide.shapes if s.name not in ('Tło','Tytuł') and not s.is_placeholder]

    def refresh(self,animate=False):
        seq=self.sequence()
        for target in (self.pane,self.audience):
            if target is None:continue
            target.hide_ids=set(seq[self.count:])
            if animate and fade_in(self.slide):
                if not target.graphicsEffect():
                    effect=QGraphicsOpacityEffect(target);target.setGraphicsEffect(effect)
                    target.motion=QPropertyAnimation(effect,b'opacity',target)
                    target.motion.setDuration(410);target.motion.setStartValue(0.0);target.motion.setEndValue(1.0)
                target.motion.stop();target.motion.start()
            target.update()
        if self.presenter:
            self.position.setText(f"Slajd {self.index+1} z {len(self.list)}")
            self.script.setPlainText(notes(self.slide) or "Brak notatek")
            if self.index+1<len(self.list):
                from .slides import draw
                w,h=self.size_pts();scale=min(322/w,190/h)
                pix=QPixmap(int(w*scale),int(h*scale));pix.fill(Qt.white);p=QPainter(pix)
                try:p.scale(scale,scale);draw(p,self.list[self.index+1],w,h)
                finally:p.end()
                self.preview.setPixmap(pix)
            else:self.preview.setText("Koniec pokazu")

    def clock_slide(self):
        import time
        now=time.monotonic();self.times[self.index]+=now-self.last_clock;self.last_clock=now
    def goto(self,i):
        self.clock_slide()
        self.index=i;self.count=0;self.refresh(True)

    def step(self,d):
        if getattr(self.pane,'black',False):self.dark();return
        if d>0 and self.count<len(self.sequence()) or d<0 and self.count>0:
            self.count+=d;self.refresh()
        elif self.index+d>=len(self.list):self.accept()
        elif self.index+d>=0:
            self.clock_slide();self.index+=d
            self.count=0 if d>0 else len(self.sequence())
            self.refresh(True)

    def dark(self):
        for target in (self.pane,self.audience):
            if target is not None:target.black=not getattr(target,'black',False);target.update()


def play(e,current=False,presenter=False,steps=False):
    dlg=Show(e,current,presenter,steps)
    try:dlg.showFullScreen();dlg.exec()
    finally:dlg.cleanup();dlg.deleteLater()
