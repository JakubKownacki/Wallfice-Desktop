"""One native dashboard over the existing local and project controllers."""

from datetime import date, timedelta
import json
from pathlib import Path
from wallfice import DISPLAY_NAME
from PySide6.QtCore import Qt, QSize, QTimer, QEvent, QDate
from PySide6.QtGui import (
    QPainter,
    QColor,
    QPen,
    QPixmap,
    QKeySequence,
    QShortcut,
)
from PySide6.QtWidgets import (
    QWidget,
    QFrame,
    QVBoxLayout,
    QHBoxLayout,
    QGridLayout,
    QSizePolicy,
    QScrollArea,
    QPushButton,
    QLabel,
    QLineEdit,
    QComboBox,
    QCheckBox,
    QMenu,
    QDialog,
    QListWidget,
    QListWidgetItem,
    QDialogButtonBox,
    QApplication,
)
from wallfice.office import hub, planner, guard, intent, memory, cv_request
from ..dom_widgets import label, btn, row, guarded, notice
from ..word_icons import glyph
from ..tool_catalog import metadata, GROUPS
from . import theme, icons, motion
from .library import Recent, library, entries, open_entry, read_list

DEFAULTS = ("scan", "pdf", "cleanup", "project_estimate")
PRESETS = {
    "Domyślne": DEFAULTS,
    "Uczeń": ("learn", "quiz", "picture_table", "slides"),
    "Student": ("captions", "reader", "learn", "translate"),
    "Nauczyciel": ("gift", "quiz", "letters", "scan"),
    "Przedsiębiorca": ("project_estimate", "project_quote", "project_clients", "project_finance"),
    "Pracownik biurowy": ("docx", "sheet", "mail", "agenda"),
    "Pisarz": ("writer", "docx", "versions_doc", "trace"),
    "Grafik": ("retouch", "cut", "improve", "png"),
    "Twórca filmów": ("timeline", "captions", "video", "mp3"),
    "Użytkownik domowy": ("bill", "devices", "returns", "memories"),
}
CAPTIONS = {
    "scan": "Skanuj\ndokument",
    "pdf": "Połącz\nPDF",
    "cleanup": "Porządkuj\npliki",
    "project_estimate": "Zrób\nkosztorys",
}
NEW = {"docx": "docx", "sheet": "xlsx", "slides": "pptx", "blank_pdf": "pdf"}
SETTINGS = (
    ("Ogólne", "project_profile", "project_manage"),
    ("Wygląd", "appearance"),
    ("Pliki i dokumenty", "storage", "project_folder"),
    ("Prywatność", "project_privacy"),
    ("Lokalne AI", "local_ai"),
    ("Poczta i integracje", "project_connections", "project_connect_mail"),
    ("Powiadomienia", "agenda", "project_calendar"),
    ("Kopie zapasowe", "project_backup", "project_restore", "migrate"),
    ("Aktualizacje", "project_update", "offline_kit"),
    ("Dostępność", "project_text_size"),
    ("Informacje o programie", "check"),
)


def frame(name="surface", margin=12):
    panel = QFrame()
    panel.setObjectName(name)
    v = QVBoxLayout(panel)
    v.setContentsMargins(margin, margin, margin, margin)
    v.setSpacing(9)
    return panel, v


def title(text):
    t = label(text)
    t.setObjectName("section")
    return t


class Tile(motion.HoverButton):
    def __init__(self, s, key):
        super().__init__()
        self.s = s
        self.key = key
        self.setCursor(Qt.PointingHandCursor)
        self.setAccessibleName({"code":"Strona WWW","blank_pdf":"PDF"}.get(key,metadata(key)[0]))
        self.setToolTip(metadata(key)[2])
        self.setObjectName("create_" + key)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Expanding)
        self.setProperty("role", "create")
        self.clicked.connect(guarded(self, lambda: s.run("code") if key=="code" else s.h.new_doc(NEW[key])))

    def paintEvent(self, e):
        c = self.s.h.colours
        kind = NEW.get(self.key, "www")
        lift = self.lift() if not self.isDown() else 0
        hot = self.hasFocus() or self.underMouse()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = self.rect().adjusted(2, 4 - round(2 * lift), -2, -2 - round(2 * lift))
        p.setPen(QPen(QColor(c.accent if hot else c.line), 2 if hot else 1))
        p.setBrush(QColor(c.rail))
        p.drawRoundedRect(r, 9, 9)
        if c != theme.HIGH:
            tint = QColor(icons.TONES[kind][0])
            tint.setAlpha((47 if c == theme.LIGHT else 26) + round(34 * lift))
            p.setBrush(tint)
            p.setPen(Qt.NoPen)
            p.drawRoundedRect(r, 9, 9)
        n = max(8, min(72, self.height() - 43, self.width() - 22))
        center = self.height() / 2
        p.save()
        p.translate(self.width() / 2, center - 12 - lift * 2)
        p.rotate(-4 * lift)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        icons.paper(kind).paint(p, -n // 2, -n // 2, n, n)
        p.restore()
        p.setFont(icons.display_font(14 if self.width() > 107 else (12 if self.width()<88 else 13)))
        p.setPen(QColor(c.ink))
        caption = "WWW" if kind=="www" and self.width()<90 else self.accessibleName()
        p.drawText(0, round(center + n / 2 - 10), self.width(), 26, Qt.AlignCenter,
                   p.fontMetrics().elidedText(caption,Qt.ElideRight,self.width()-6))
        p.end()


class Dashboard(QWidget):
    def __init__(self, s):
        super().__init__()
        self.s = s
        self.h = s.h
        box = QVBoxLayout(self)
        box.setContentsMargins(2, 4, 2, 4)
        box.setSpacing(10)
        self.hero = motion.Hero(self.h)
        v = QVBoxLayout(self.hero)
        v.setContentsMargins(21, 11, 14, 12)
        v.setSpacing(5)
        heading = self.heading = label("Twoje biuro")
        heading.setObjectName("headline")
        from ..desk_layout import LayoutDialog, read
        from ..offline_help import show as show_help
        self.arrangement=read(s.store)
        self.adjust_desk=btn("Dostosuj pulpit",lambda:LayoutDialog(self).exec())
        self.guide=btn("Pomoc",lambda:show_help(self))
        self.edu=btn("Wallfice Edu",self.study_today)
        self.guide.setToolTip("Otwórz pomoc")
        self.adjust_desk.setToolTip("Zmień kolejność i rozmiar sekcji pulpitu")
        for control in (self.guide,self.edu,self.adjust_desk):
            control.setProperty("deskAction",True)
        v.addLayout(row((heading,1),self.edu,self.guide))
        from ..personalize import KEY, PROFILES
        name = hub.get(s.store, 0, KEY)
        sub = self.tagline = label(name + "   ·   Twój pulpit" if name in PROFILES else "Otwórz plik, przeciągnij go tutaj lub wpisz polecenie u góry.")
        sub.setObjectName("tagline")
        v.addWidget(sub)
        v.addSpacing(1)
        op = btn("Otwórz plik", self.h.openfile, "FolderOpen", "go")
        op.setIconSize(QSize(20, 20))
        op.setObjectName("openLocal")
        op.setToolTip("Otwórz dokument, PDF, zdjęcie albo inny plik   ·   Ctrl+O")
        def project():
            from .project import open_project
            open_project(s, self.h.w)
        self.new_project = btn("Utwórz projekt", project)
        self.new_project.setObjectName("newLocalProject")
        self.new_project.setIcon(glyph("Grid2X2", "#ffffff"))
        self.new_project.setIconSize(QSize(18, 18))
        self.new_project.setToolTip("Z jednego opisu utwórz prezentację, stronę, kosztorys i dokumenty.")
        v.addLayout(row(op, self.new_project, None, self.adjust_desk))
        box.addWidget(self.hero)
        grid = self.grid = QGridLayout()
        box.addLayout(grid, 1)
        grid.setSpacing(11)
        new, top = frame()
        top.addWidget(title("Utwórz nowy"))
        create = self.create = QGridLayout()
        create.setSpacing(5)
        top.addLayout(create, 1)
        self.tiles = [Tile(s, k) for k in (*NEW,"code")]
        day, self.tasks = frame()
        stamp=self.day_stamp=label("","accent")
        self.tasks.addLayout(row(title("Twój dzień"),None,stamp))
        files, mid = frame()
        self.header = QHBoxLayout()
        self.header.setSpacing(5)
        self.resume = btn(" Wznów pracę", self.resume_work, "Clock", "link")
        self.all = btn("Zobacz wszystkie  ›", lambda: library(s), role="link")
        self.headline = title("Ostatnie pliki i projekty")
        self.headline.setWordWrap(True)
        mid.addLayout(row((self.headline, 1), self.resume, self.all))
        self.recents = Recent(s)
        mid.addWidget(self.recents, 1)
        self.site_row=btn("Wróć do strony WWW",lambda:s.run("code"),"Braces","item")
        self.site_row.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Fixed)
        mid.insertWidget(1,self.site_row)
        from .welcome import starter
        self.empty=starter(s)
        mid.addWidget(self.empty, 1)
        # Keep a single unfinished site under the heading even on a tall screen.
        self.site_space=QWidget()
        self.site_space.setMinimumHeight(0)
        mid.addWidget(self.site_space,1)
        self.site_space.hide()
        quick, q = frame()
        edit = btn("•••", self.customize, role="link")
        edit.setAccessibleName("Dostosuj szybkie działania")
        edit.setToolTip(edit.accessibleName())
        q.addLayout(row((title("Szybkie działania"), 1), edit))
        self.quick = QGridLayout()
        self.quick.setSpacing(7)
        q.addLayout(self.quick, 1)
        self.edit_quick=edit
        pins,pl=frame()
        pl.addWidget(title("Przypięte pliki"))
        self.pins=Recent(s,full=True)
        self.pins.reload=self.refresh_files
        self.pins.setAccessibleName("Przypięte pliki")
        pl.addWidget(self.pins)
        self.pin_tip=btn("Przypnij plik w widoku Pliki",lambda:library(s))
        pl.addWidget(self.pin_tip)
        fav,self.favbox=frame()
        self.favbox.addWidget(title("Ulubione narzędzia"))
        back,bl=frame()
        bl.addWidget(title("Wznów pracę"))
        self.back_btn=btn("Wznów ostatnią pracę",lambda:self.resume_work() if self.recents.topLevelItemCount() else self.h.openfile())
        bl.addWidget(self.back_btn)
        self.panels = [new, day, files, quick,pins,fav,back]
        for panel in self.panels:
            panel.setMaximumHeight(430)
        self.hero.setMaximumHeight(135)
        self.project_link=btn("Projekty",self.pick_project,"Files","link")
        self.project_link.setToolTip("Wybierz inny projekt albo utwórz nowy")
        box.addLayout(row(self.project_link,None))
        self.mode = None
        self.reflow(1050)
        self.shortcuts()

    def pick_project(self):
        self.h.w.projects_dialog()
        self.refresh()

    def resume_work(self):
        from .. import resume

        w = self.h.w
        if resume.previous(w):
            self.h.change(False, False)
            resume.restore(w)
        elif w.views.count() > 2:
            self.h.change(False, False)
            w.views.setCurrentIndex(w.views.count() - 1)
        elif not self.site_row.isHidden() and not self.recents.topLevelItemCount():
            self.s.run("code")
        elif self.recents.topLevelItemCount():
            self.recents.open(self.recents.topLevelItem(0))
        else:
            self.s.run("project_resume")

    def reflow(self, width):
        mode = (width >= 790, width < 790, width < 590)
        if mode == self.mode:
            return
        self.mode = mode
        wide, small, narrow = mode
        self.heading.setWordWrap(small)
        self.day_stamp.setVisible(not narrow)
        self.adjust_desk.setText("Dostosuj" if small else "Dostosuj pulpit")
        self.new_project.setText("Projekt" if narrow else "Utwórz projekt")
        self.tagline.setVisible(wide)
        self.headline.setText(("Ostatnie" if small else "Ostatnie pliki i projekty"))
        self.all.setText("Wszystkie  ›" if small else "Zobacz wszystkie  ›")
        self.resume.setText("Wznów" if small else " Wznów pracę")
        for panel in self.panels:
            self.grid.removeWidget(panel)
        r=c=0
        visible=[(i,big) for i,on,big in self.arrangement if on]
        for i,on,big in self.arrangement:self.panels[i].setVisible(on)
        for pos,(i,big) in enumerate(visible):
            panel=self.panels[i]
            alone=not c and (pos+1==len(visible) or visible[pos+1][1])
            if wide and big and c:r+=1;c=0
            panel.setMinimumHeight((320 if i in (1,2,4) else 205) if big else 0)
            self.grid.addWidget(panel,r,c,1,2 if wide and (big or alone) else 1)
            if not wide or big or alone or c:r+=1;c=0
            else:c=1
        # Keep the original proportions. Reserve a little extra room for files.
        normal=wide and visible==[(i,False) for i in range(4)]
        self.grid.setRowStretch(0, 9 if normal else 0)
        self.grid.setRowStretch(1, 11 if normal else 0)
        self.grid.setColumnStretch(0, 60)
        self.grid.setColumnStretch(1, 40 if wide else 0)
        for i, b in enumerate(self.tiles):
            self.create.removeWidget(b)
            self.create.addWidget(b, i//3 if narrow else 0, i%3 if narrow else i)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.reflow(self.width())


    def shortcuts(self):
        from ..launchpad import ALL

        keys = read_list(self.s.store, 0, "quick3")
        self.keys = (
            keys
            if len(set(keys)) == len(keys) == 4 and all(k in ALL for k in keys)
            else DEFAULTS
        )
        while self.quick.count():
            b = self.quick.takeAt(0).widget()
            b.hide()
            b.deleteLater()
        for i, key in enumerate(self.keys):
            name, art, desc = metadata(key)
            text = CAPTIONS.get(key, name)
            b = btn(text, lambda k=key: self.s.run(k), role="item")
            b.setAccessibleName(name)
            b.setToolTip(name + " · " + desc)
            b.setObjectName("quick_" + key)
            b.setProperty("shortcutTile", True)
            tone = (icons.SEA, icons.CORAL, icons.LILAC, icons.SUN)[i]
            b.setIcon(motion.badge(glyph(art, icons.INK), tone)
                      if self.h.colours != theme.HIGH else glyph(art, theme.HIGH.accent))
            b.setIconSize(QSize(33, 33))
            b.setMinimumHeight(53)
            b.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Expanding)
            if key not in CAPTIONS:
                b.setText(b.fontMetrics().elidedText(name, Qt.ElideRight, 114))
            self.quick.addWidget(b, i // 2, i % 2)

    def set_shortcut(self, key, slot):
        """Swap existing shortcuts instead of duplicating or losing one."""
        from ..launchpad import ALL
        keys = list(self.keys)
        if key not in ALL or not 0 <= slot < len(keys):
            raise ValueError("Wybierz narzędzie i miejsce na pulpicie.")
        if key in keys:
            keys[keys.index(key)] = keys[slot]
        keys[slot] = key
        hub.put(self.s.store, 0, "quick3", json.dumps(keys))
        self.shortcuts()

    def customize(self):
        from ..launchpad import ALL

        d = QDialog(self)
        d.setWindowTitle("Szybkie działania")
        v = QVBoxLayout(d)
        v.addWidget(label("Wybierz cztery różne narzędzia.", "title"))
        preset = QComboBox()
        preset.addItems(["Własny układ", *PRESETS])
        preset.setAccessibleName("Profil szybkich działań")
        v.addLayout(row("Profil", (preset,1)))
        boxes = []
        for key in self.keys:
            b = QComboBox()
            for k in sorted(ALL, key=ALL.get):
                b.addItem(ALL[k], k)
            b.setCurrentIndex(b.findData(key))
            boxes.append(b)
            v.addWidget(b)

        current = list(self.keys)
        def select_preset(name):
            for box, k in zip(boxes, PRESETS.get(name,current)):
                box.setCurrentIndex(box.findData(k))
        preset.currentTextChanged.connect(select_preset)
        def save():
            keys = [b.currentData() for b in boxes]
            if len(set(keys)) != 4:
                return notice(d, "Wybierz cztery różne skróty.")
            hub.put(self.s.store, 0, "quick3", json.dumps(keys))
            self.shortcuts()
            d.accept()

        v.addLayout(
            row(btn("Anuluj", d.reject), None, btn("Zapisz", save, "Save", "go"))
        )
        d.exec()
        d.deleteLater()

    def study_today(self):
        uid=getattr(self,'study_uid',None)
        if uid:
            from ..edu import open_edu
            key="edu-"+str(self.h.w.project)
            return open_edu(self.s,uid=None if key in self.s.windows else uid)
        return self.s.run("quiz")

    def study_hint(self):
        import sqlite3
        self.study_uid=None
        self.edu.setText("Wallfice Edu")
        self.edu.setToolTip("Utwórz zestaw lub wróć do nauki")
        if not self.h.db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='edu_sets'").fetchone():return
        try:
            from wallfice.office.edu_store import Library
            lib=Library(self.h.db,self.h.w.project)
            entries=list(self.h.db.execute("SELECT id, title, draft!='' FROM edu_sets WHERE project=? ORDER BY 3 DESC,touched DESC,id DESC LIMIT 5",(lib.project,)))
            for uid,title,active in entries:
                due=len(lib.queue(lib.load(uid),"Na dziś"))
                if not due and not active:continue
                self.study_uid=uid
                self.edu.setText("Wznów naukę" if active else f"Powtórz · {due}")
                self.edu.setToolTip("Wallfice Edu · "+title)
                break
        except (ValueError,KeyError,TypeError,sqlite3.Error):
            self.edu.setToolTip("Otwórz Wallfice Edu, aby sprawdzić zestawy")

    def refresh(self):
        self.study_hint()
        from PySide6.QtCore import QLocale
        self.day_stamp.setText(QLocale(QLocale.Polish).toString(QDate.currentDate(), "dddd, d MMMM"))
        if (
            self.tasks.count() == 2
            and getattr(self, "_empty_tasks", False)
            and not self.h.w.office.cards
            and not planner.entries(self.h.db)
        ):
            self.refresh_files()
            return
        while self.tasks.count() > 1:
            w = self.tasks.takeAt(1).widget()
            if w:
                w.hide()
                w.deleteLater()
        days = [r for r in planner.entries(self.h.db) if not r["done"]]
        w = self.h.w
        project = w.project

        def appointment(r):
            self.s.run("agenda")
            a = self.s.windows.get("agenda")
            if a:
                a.search.clear()
                a.mode.setCurrentIndex(0)
                a.refresh()
                for i, x in enumerate(a.shown):
                    if x["id"] == r["id"]:
                        a.list.setCurrentRow(i)
                        break

        def card(a):
            if w.project == project:
                w.office.open_card(a)

        def dayitem(r):
            d = date.fromisoformat(r["day"])
            gap = (d - date.today()).days
            time = {0: "Dzisiaj", 1: "Jutro"}.get(gap, d.strftime("%d.%m.%Y"))
            return (
                r["title"],
                r["kind"] + "   ·   " + time + ", " + r["at_time"],
                "Calendar",
                lambda: appointment(r),
            )

        items = [dayitem(r) for r in days[:1]]
        if w.office.last_project == project:
            items.extend(
                (a.title, a.reason, "FileText", lambda a=a: card(a))
                for a in w.office.cards[:3]
            )
        items.extend(dayitem(r) for r in days[1:3])
        self._empty_tasks = not items
        if not items:
            from .welcome import free_day
            self.tasks.addWidget(free_day(self.s),1)
        for i, (name, detail, art, fn) in enumerate(items[:3]):
            b = btn("", fn, role="item")
            b.setMinimumHeight(46)
            b.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
            tone = (icons.LIME, icons.SKY, icons.LILAC)[i]
            b.setIcon(motion.badge(glyph(art, icons.INK), tone)
                      if self.h.colours != theme.HIGH else glyph(art, theme.HIGH.accent))
            b.setIconSize(QSize(32, 32))
            b.setText(
                "\n".join(
                    b.fontMetrics()
                    .elidedText(x.replace("\n", " "), Qt.ElideRight, 295)
                    .replace("&", "&&")
                    for x in (name, detail)
                )
            )
            b.setToolTip(name + "\n" + detail)
            b.setAccessibleName(name + " " + detail)
            self.tasks.addWidget(b)
        if items:
            self.tasks.addStretch()
        self.refresh_files()

    def refresh_files(self):
        from ..launchpad import ALL
        enabled = {i for i, on, big in self.arrangement if on}
        if 4 in enabled:
            self.pins.refresh(mode=3)
            self.pin_tip.setVisible(not self.pins.topLevelItemCount())
        if 5 in enabled:
            while self.favbox.count()>1:
                self.favbox.takeAt(1).widget().deleteLater()
            for k in [x for x in read_list(self.s.store,0,"favorite3") if isinstance(x,str) and x in ALL][:4]:
                self.favbox.addWidget(btn(ALL[k],lambda key=k:self.s.run(key)))
            self.favbox.addWidget(btn("Wybierz ulubione ★",self.s.show_catalog))
        name=next((x['name'] for x in self.s.store.projects() if x['id']==self.h.w.project),'')
        self.project_link.setText("Projekt  ·  "+self.fontMetrics().elidedText(name,Qt.ElideRight,210))
        website=self.s.store.db.execute("SELECT length(value)>2 FROM hub_setting WHERE project=? AND key='site_scratch'",(self.s.h.w.project,)).fetchone()
        self.site_row.setVisible(bool(website and website[0]))
        if website and website[0]:
            from .thumbnails import site_icon
            site_icon(self.s.store,self.site_row,self.s.h.w.project)
            self.site_row.setText("Kontynuuj stronę WWW   ·   "+hub.get(self.s.store,self.s.h.w.project,"site_last_brand","Szkic lokalny")[:42].replace("&","&&"))
        else:
            from PySide6.QtGui import QIcon
            self.site_row.setText('')
            self.site_row.setIcon(QIcon())
        self.recents.refresh()
        self.back_btn.setText("Wznów ostatnią pracę" if self.recents.topLevelItemCount() or self.h.w.views.count()>2 else ("Wznów stronę WWW" if not self.site_row.isHidden() else "Otwórz pierwszy plik"))
        empty = not self.recents.topLevelItemCount()
        self.recents.setVisible(not empty)
        self.empty.setVisible(empty and self.site_row.isHidden())
        self.headline.setText(('Ostatnie' if self.width()<790 else 'Ostatnie pliki i projekty'))
        self.site_space.setVisible(empty and not self.site_row.isHidden())
        if empty and self.site_row.iconSize().width()==62:
            self.site_row.setIconSize(QSize(135,80))
        self.resume.setVisible(not empty or not self.site_row.isHidden() or self.h.w.views.count()>2)
        self.recents.setMinimumHeight(108 if not self.site_row.isHidden() else 138)


def settings(s):
    from PySide6.QtWidgets import QStackedWidget,QListWidgetItem
    page,layout=frame()
    s.prefs=page
    s.preference_targets={}
    s.settings_pages=QStackedWidget()
    s.settings_options=QListWidget()
    options=s.settings_options
    options.setObjectName("preferenceIndex")
    options.setAccessibleName("Kategorie ustawień")
    options.setMinimumWidth(185)
    options.setMaximumWidth(255)
    options.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    options.setVerticalScrollMode(QListWidget.ScrollPerPixel)
    query=QLineEdit()
    query.setClearButtonEnabled(True)
    query.setPlaceholderText("Znajdź ustawienie")
    query.setAccessibleName(query.placeholderText())
    s.settings_query=query
    layout.addLayout(row((title("Ustawienia"),1), (query,1)))
    rowbox=QHBoxLayout()
    rowbox.setSpacing(15)
    rowbox.addWidget(options,1)
    rowbox.addWidget(s.settings_pages,3)
    layout.addLayout(rowbox,1)
    sections=[]
    for i,(name,*keys) in enumerate(SETTINGS):
        art=("PanelsTopLeft","Palette","FolderOpen","Eye","MessagesSquare","MailCheck","Calendar","FileStack","RefreshCw","AArrowUp","BookOpen")[i]
        item=QListWidgetItem(glyph(art,theme.current().accent),name)
        item.setData(Qt.UserRole,art)
        item.setToolTip(name)
        item.setSizeHint(QSize(150,37))
        options.addItem(item)
        content=QWidget()
        content.setObjectName("preferencePage")
        v=QVBoxLayout(content)
        v.setContentsMargins(2,5,10,5)
        v.setSpacing(10)
        v.addWidget(title(name))
        terms=[name]
        def add(text,fn,art,tip=''):
            control=btn(text,fn,art,"item")
            control.setToolTip(tip or text)
            v.addWidget(control)
            terms.append(text+' '+tip)
            return control
        if name=="Ogólne":
            add("Profil i szybkie działania pulpitu",lambda:s.dashboard.customize(),"Grid2X2")
            add("Profile skrótów i polecenia",s.advanced,"PanelsTopLeft")
            add("Ułóż sekcje pulpitu",s.dashboard.adjust_desk.click,"Settings2")
        if name=="Wygląd":
            for text,key,default in [("Krajobraz na pulpicie","lake3","0"),("Animacje","motion3","1")]:
                b=QCheckBox(text)
                b.setChecked(hub.get(s.store,0,key,default)=="1")
                def update(value,key=key):
                    hub.put(s.store,0,key,int(value))
                    s.h.refresh_theme()
                b.toggled.connect(update)
                v.addWidget(b)
                terms.append(text)
        if name=="Pliki i dokumenty":
            from .project import show_changes
            add("Sprawdź zmiany w pakiecie firmowym",lambda:show_changes(s),"ListChecks")
        if name=="Prywatność":
            from .vault import show as vault
            add("Sejf · szyfruj lub otwórz kopię",lambda:vault(s),"Files")
            from ..profile_reset import request
            add("Usuń dane",lambda:request(s.h.w),"Trash2",
                "Wyczyść lokalne projekty, szkice, historię i ustawienia na tym komputerze")
            v.addWidget(label("Usuwanie wymaga potwierdzenia. Pliki poza folderem danych pozostaną na dysku.", "mini", True))
        if name=="Informacje o programie":
            info=label(DISPLAY_NAME + "   ·   Windows x64\nLicencja GPL-3.0-only", "mini", True)
            v.addWidget(info)
            s.preference_targets[name]=info
        for key in keys:
            caption,art,tip=metadata(key)
            control=add(caption,lambda k=key:s.run(k),art,tip)
            s.preference_targets.setdefault(name,control)
            if tip!=caption:v.addWidget(label(tip,"mini",True))
        v.addStretch()
        scroll=QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setWidget(content)
        s.settings_pages.addWidget(scroll)
        sections.append(intent.clean(" ".join(terms)))
    none=label("Brak wyników. Spróbuj krótszej nazwy.","mini",True)
    s.settings_pages.addWidget(none)
    def filter_rows(text):
        words=intent.clean(text).split()
        matching=[]
        for i,desc in enumerate(sections):
            show=all(word in desc for word in words)
            options.item(i).setHidden(not show)
            if show:matching.append(i)
        if not matching:
            options.setCurrentRow(-1)
            s.settings_pages.setCurrentIndex(len(sections))
        elif options.currentRow() not in matching:
            options.setCurrentRow(matching[0])
    options.currentRowChanged.connect(s.settings_pages.setCurrentIndex)
    options.setCurrentRow(0)
    query.textChanged.connect(filter_rows)
    return page


def show_settings(s, section=None):
    if s.prefs is None:
        s.pages.addWidget(settings(s))
    s.display(s.prefs,9)
    s.settings_query.clear()
    s.h.scroll.verticalScrollBar().setValue(0)
    target=s.preference_targets.get(section)
    if target:
        s.settings_options.setCurrentRow([row[0] for row in SETTINGS].index(section))
        def reveal():
            if s.pages.currentWidget() is s.prefs:
                if isinstance(target,QPushButton):target.setFocus(Qt.ShortcutFocusReason)
                s.settings_pages.currentWidget().ensureWidgetVisible(target,0,30)
        QTimer.singleShot(0,s,reveal)


def navigation(h, root):
    from ..launchpad import ALL

    h.colours = theme.colors(hub.get(h.w.store, 0, "theme10", "Jasny"))
    h.lake = QPixmap(str(Path(__file__).parents[2] / "resources" / "jezioro.jpg"))
    h.motion = True
    h.show_lake = True
    h.compact = None
    h.rail = QScrollArea()
    h.rail.setObjectName("railScroll")
    h.rail.setWidgetResizable(True)
    h.rail.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    h.rail.setFrameShape(QFrame.NoFrame)
    rail, v = frame("navigation", 11)
    v.setSpacing(6)
    h.rail.setWidget(rail)
    h.logo = QLabel()
    h.logo.setAccessibleName("Wallfice")
    h.logo.setToolTip(DISPLAY_NAME)
    h.logo.setAlignment(Qt.AlignCenter)
    v.addWidget(h.logo)
    v.addSpacing(15)
    root.setContentsMargins(10, 11, 10, 11)
    root.addWidget(h.rail)
    h.routes = {}
    for i, (name, icon, fn) in enumerate(
        (
            ("Pulpit", "PanelsTopLeft", lambda: h.change(True)),
            ("Pliki", "FolderOpen", lambda: library(h.start)),
            ("Projekty", "Files", lambda: h.project_space()),
            ("PDF i skany", "Scan", lambda: h.start.show_catalog(2)),
            ("Poczta", "MailCheck", lambda: h.start.run("mail")),
            ("Kalendarz", "Calendar", lambda: h.start.run("agenda")),
            ("Finanse", "ChartNoAxesColumn", lambda: h.start.show_catalog(6)),
            ("Multimedia", "Image", lambda: h.start.show_catalog(3)),
            (
                "Narzędzia",
                "Grid2X2",
                lambda: h.start.show_catalog(h.start.catalog.simple_index if hub.get(h.w.store,0,"ui_complexity","simple")=="simple" else 0),
            ),
            ("Ustawienia", "Settings2", lambda: show_settings(h.start)),
            ("Tryb ciemny", "CircleDot", lambda: h.switch_theme()),
        )
    ):
        if i == 9:
            v.addStretch()

        def click(fn=fn):
            fn()
            h.sync()

        b = btn(name, click, icon, "nav")
        b.setCheckable(True)
        b.setAccessibleName(name)
        b.setToolTip(name)
        b.setIconSize(QSize(21, 21))
        v.addWidget(b)
        h.routes[i] = (b, name, icon)
    view = h.view = QVBoxLayout()
    view.setSpacing(9)
    view.setContentsMargins(18, 9, 8, 7)
    root.addLayout(view, 1)
    class CommandField(QLineEdit):
        def dragEnterEvent(self, e):
            if any(u.isLocalFile() for u in e.mimeData().urls()):
                e.acceptProposedAction()
            elif not e.mimeData().hasUrls():
                super().dragEnterEvent(e)

        def dropEvent(self, e):
            if not e.mimeData().hasUrls():
                return super().dropEvent(e)
            paths = [Path(u.toLocalFile()) for u in e.mimeData().urls() if u.isLocalFile()]
            if paths:
                def dropped():
                    h.start.assign(paths)
                    self.setFocus()
                    if self.text().strip():
                        suggest(h)
                    elif not paths[0].is_dir():
                        if any(p.suffix.lower()==".pdf" for p in paths) or not any(not b.isHidden() for b in h.choices):h.start.run("actions")
                guarded(self,dropped)()
                e.acceptProposedAction()

    h.search = CommandField()
    h.search.setAcceptDrops(True)
    h.search.setObjectName("universal")
    h.search.setClearButtonEnabled(True)
    h.search.setMinimumWidth(130)
    h.search.setMaxLength(2000)
    h.search.setPlaceholderText(
        "Szukaj lub opisz zadanie   ·   Ctrl+K"
    )
    h.search.setAccessibleName("Szukaj plików, narzędzi i poleceń")
    h.search.addAction(glyph("Search", "#487789"), QLineEdit.LeadingPosition)
    h.connection = btn("Praca lokalna", lambda: h.start.run("project_privacy"))
    h.connection.setObjectName("connection")
    h.connection.setAccessibleName("Prywatność i połączenia")
    h.options = btn("•••", lambda: None)
    h.options.setObjectName("commandMenu")
    h.options.setAccessibleName("Pliki i polecenia")
    h.options.setToolTip("Załączniki, dyktowanie i profile skrótów")
    menu = QMenu(h.options)
    h.options.setMenu(menu)
    mode=menu.addAction('')
    def update_mode(toggle=False):
        simple=hub.get(h.w.store,0,'ui_complexity','simple')=='simple'
        if toggle:
            simple=not simple
            hub.put(h.w.store,0,'ui_complexity','simple' if simple else 'all')
            if h.start._catalog and h.start.pages.currentWidget()==h.start._catalog:
                h.start.show_catalog(h.start.catalog.simple_index if simple else 0)
        mode.setText('Włącz widok zaawansowany' if simple else 'Włącz widok prosty')
    update_mode()
    mode.triggered.connect(lambda: update_mode(True))
    from ..personalize import offer as profile
    from ..studio_recovery import choose as recover
    def convert_file():
        from ..transfer import choose
        choose(h.start)
    for name, fn in [
        ("Przekształć plik…",convert_file),
        ("Dane mojej firmy" ,lambda:h.start.run("kit")), 
        ("Odzyskaj CV lub prezentację", lambda: recover(h.start)),
        ("Zmień profil pulpitu", lambda: (h.select(6), profile(h.start.dashboard))),
        ("Dodaj pliki", lambda: h.start.attach()),
        ("Wybierz folder", lambda: h.start.attach_folder()),
        ("Wklej", lambda: h.start.paste()),
        ("Dyktuj", lambda: h.start.run("record")),
        ("Polecenia i profile skrótów", lambda: h.start.advanced()),
        ("Wróć do kart", lambda: h.change(False, False)),
    ]:
        menu.addAction(name, guarded(h, fn))
    h.options.setFixedWidth(43)
    h.connection.setSizePolicy(QSizePolicy.Maximum,QSizePolicy.Fixed)
    def run_brief():
        h.debounce.stop()
        h.matches.hide()
        query=h.search.text().strip()
        if not query:
            h.search.setPlaceholderText("Opisz, co mam zrobić…")
            return h.search.setFocus()
        aliases={"excel":"sheet","word":"docx","powerpoint":"slides","studio www":"code","tworzenie witryn":"code"}
        key=aliases.get(intent.clean(query))
        if key and not h.start.paths:
            h.search.clear()
            return h.start.run(key)
        h.start.go()
    h.execute=btn("Zrób z AI",run_brief,"MessagesSquare","go")
    h.execute.setToolTip("Wpisz, co chcesz zrobić")
    h.execute.setObjectName("aiGo")
    plus=btn("",lambda:h.start.attach(),"FilePlus2")
    plus.setToolTip("Dołącz pliki do polecenia")
    plus.setAccessibleName(plus.toolTip())
    from ..workshop import open_studio
    from ...office.workshop import NAMES
    h.kit=btn("Dla firmy",lambda:None,"BriefcaseBusiness")
    from PySide6.QtWidgets import QMenu as StudioMenu
    studios=StudioMenu(h.kit)
    studios.addAction("Materiały dla firmy",guarded(h,lambda:h.start.run("kit",h.search.text())))
    studios.addSeparator()
    for pos,name in enumerate(NAMES):
        studios.addAction(name,guarded(h,lambda pos=pos:open_studio(h.start,pos,h.search.text())))
    h.kit.setMenu(studios)
    h.kit.setToolTip("Utwórz stronę, ofertę, cennik i grafikę z jednego opisu")
    view.addLayout(row((h.search,6),plus,h.execute,h.kit,h.connection,h.options))
    h.attachments,bar=frame("surface",4)
    h.attached=label("","mini",True)
    h.choices=[btn('',lambda:None) for i in range(2)]
    for b in h.choices:b.hide()
    from ..continue_work import file_menu
    h.use_file=btn("Użyj dalej",lambda:file_menu(h.use_file,h.start,h.w.project,h.start.paths),role="link")
    h.use_file.setToolTip("Kontynuuj w innym narzędziu bez ponownego szukania pliku")
    bar.addLayout(row((h.attached,1),*h.choices,h.use_file,btn("Odłącz pliki" ,lambda:h.start.assign([]),role="link")))
    view.addWidget(h.attachments)
    h.attachments.hide()
    h.title = label("", "heading", True)
    view.addWidget(h.title)
    h.due = h.routes[5][0]
    h.matches = QListWidget()
    h.matches.setMaximumHeight(270)
    h.matches.hide()
    h.matches.setAccessibleName("Wyniki wyszukiwania")
    view.addWidget(h.matches)
    h.selection = []
    h.debounce = QTimer(h)
    h.debounce.setSingleShot(True)
    h.debounce.timeout.connect(guarded(h, lambda: suggest(h)))
    h.search.textChanged.connect(lambda text: changed(h, text))
    h.search.returnPressed.connect(guarded(h, lambda: activate(h)))
    h.matches.itemActivated.connect(guarded(h, lambda: activate(h)))
    h.matches.itemClicked.connect(guarded(h, lambda: activate(h)))

    for key, fn in [("Ctrl+N", lambda: h.new_doc("docx"))]:
        sc = QShortcut(QKeySequence(key), h)
        sc.setContext(Qt.WidgetWithChildrenShortcut)
        sc.activated.connect(guarded(h, fn))


def changed(h, text):
    h.debounce.stop()
    h.matches.hide()
    h.selection = []
    if text.strip():
        # A settings command only needs the local list. Skip the document search.
        if intent.clean(text.strip()).startswith('ustawienia ') and hasattr(h,'start'):
            guarded(h,lambda:suggest(h))()
        else:
            h.debounce.start(115)


def suggest(h):
    from ..launchpad import ALL, tool_results, website_request
    from ..simple_home import source_view

    s = h.start
    w = h.w
    p = w.project
    q = h.search.text().strip()
    needle = intent.clean(q)
    if not needle:
        return
    h.search_project = p
    h.matches.clear()
    h.selection = []

    def add(group, name, fn):
        h.matches.addItem(group + "    ·    " + name)
        h.selection.append(fn)

    from ...office.workshop import route as studio_route,NAMES
    from ..workshop import open_studio
    action=studio_route(q,s.paths)
    if action is not None:
        add("Pracownia",NAMES[action],lambda:open_studio(s,action,q))
        h.suggested_tools=set();h.matches.setFixedHeight(56);h.matches.setCurrentRow(0);h.matches.show()
        return
    from ...office.launch_kit import route as kit_route
    route=kit_route(q,s.paths)
    if route:
        add('Lokalnie','Sprawdź kosztorys i przygotuj ofertę' if route=='estimate' else 'Materiały dla firmy', lambda:s.run('kit',q))
        h.suggested_tools=set();h.matches.setFixedHeight(56);h.matches.setCurrentRow(0);h.matches.show()
        return
    if needle.startswith("ustawienia "):
        for name,*_ in SETTINGS:
            if all(word in intent.clean(name) for word in needle.split()[1:]):
                add("Ustawienia",name,lambda name=name:show_settings(s,name))
        if h.selection:
            h.suggested_tools=set()
            h.matches.setFixedHeight(min(252,14+38*len(h.selection)))
            h.matches.setCurrentRow(0)
            h.matches.show()
            return
    if s.site_change(q):
        def apply_change():
            h.search.setText(q)
            h.debounce.stop()
            s.go()
        add("Studio WWW","Zmień ostatnio tworzoną stronę",apply_change)
        h.matches.setFixedHeight(52)
        h.matches.setCurrentRow(0)
        h.matches.show()
        return
    if "skupienie".startswith(needle) and w.views.count()>2:
        def focus():
            h.change(False,False)
            if w.views.currentIndex()<2:w.views.setCurrentIndex(w.views.count()-1)
            space=w.views.space
            space.focus_mode(space.active)
        add("Edytor","Skupienie · Ctrl+Alt+J",focus)
    if any(t in needle for t in ("formularz","ankiet","kwestionariusz")):
        add("Dokumenty","Formularze · utwórz lub wypełnij PDF",lambda:s.run("smart_forms",q))
    if "sprawdz zmiany" in needle or "kontrola projektu" in needle:
        from .project import show_changes
        add("Projekt","Sprawdź zmiany w pakiecie firmowym",lambda:show_changes(s))
    if any(w in needle.split() for w in ("sejf","sejfu","zaszyfruj","odszyfruj","szyfrowanie")):
        from .vault import show as vault
        add("Prywatność", "Sejf · szyfruj lub otwórz kopię", lambda:vault(s))
    keys, corrected = tool_results(q)
    h.suggested_tools = set()
    favorites = read_list(s.store, 0, "favorite3")
    recent = read_list(s.store, 0, "local_actions")
    for key in sorted(
        keys, key=lambda k: (intent.clean(ALL[k]) != needle, k not in favorites, k not in recent)
    )[:15]:
        add(
            "Czy chodziło o" if corrected else "★ Ulubione" if key in favorites
            else "Ostatnio" if key in recent else "Narzędzie",
            ALL[key],
            lambda k=key: s.run(k),
        )
        if corrected:
            h.suggested_tools.add(h.selection[-1])
    for name, *keys in SETTINGS:
        if all(word in intent.clean(name + " ustawienia") for word in needle.split()):
            add("Ustawienia", name, lambda name=name: show_settings(s, name))
    for pr in w.store.projects():
        if needle in intent.clean(pr["name"]):

            def switch(pid=pr["id"]):
                w.project = pid
                w.refresh()
                h.project_space()

            add("Projekt", pr["name"], switch)
    for e in entries(w, -1):
        if needle in intent.clean(e[1]) and len(h.selection) < 60:
            add(
                "Szkic" if e[3] == "Szkic projektu" else "Plik",
                e[1],
                lambda e=e: open_entry(s, p, e),
            )
    for (folder,) in h.db.execute(
        "SELECT address FROM office_inputs WHERE project=? AND kind='folder' AND paused=0",
        (p,),
    ):
        if needle in intent.clean(folder):
            add("Folder", folder, lambda: s.run("project_connections"))
    if len(needle) >= 3:
        for hit in memory.search(h.db, p, q, 8):
            add(
                "Źródło",
                hit.name,
                lambda hit=hit: source_view(w, w.store, p, hit.sid, hit.idx),
            )
    if len(needle.split()) > 1:

        def command():
            h.search.blockSignals(True)
            h.search.setText(q)
            h.search.blockSignals(False)
            s.go()

        from .creation import route
        from ...office import lingua
        target = ("captions" if lingua.intent(q) else
                  route(q) if not s.paths else None)
        from ...office.director import plan
        if website_request(q,s.paths):
            h.matches.insertItem(0,"Studio WWW    ·    Utwórz stronę z opisu")
            h.selection.insert(0, command)
        elif cv_request.matches(q,s.paths):
            h.matches.insertItem(0,"CV   ·   Dobierz szablon i otwórz szkic do edycji")
            h.selection.insert(0,command)
        elif needle.startswith('ai:'):
            from ..tool_commands import resolve
            hit=resolve(q,ALL)
            title=ALL[hit[0]] if hit else 'Wykonaj polecenie'
            h.matches.insertItem(0,'AI    ·    '+title)
            h.selection.insert(0,command)
        elif plan(q,s.paths):
            h.matches.insertItem(0, "Utwórz pliki w Dokumenty / Wallfice    ·    "+q)
            h.selection.insert(0, command)
        elif target:
            title = {"captions":"Napisy i lektor → Sprawdź języki", "docx":"Napisz książkę → Dokument", "pdf":"Napisz książkę → PDF",
                     "xlsx":"Kosztorys → Arkusz", "writer":"Napisz → Pracownia książek",
                     "pack":"Utwórz projekt → Wybierz pliki",
                     "site":"Studio WWW","clarify":"Doprecyzuj polecenie"}[target]
            h.matches.insertItem(0, title + "    ·    " + q)
            h.selection.insert(0, command)
        else:
            add("Polecenie", q, command)
    if not h.selection:
        h.matches.addItem("Brak wyników w tym projekcie")
    h.matches.setCurrentRow(-1)
    h.matches.setFixedHeight(min(252, 12 + max(1, h.matches.count()) * 34))
    h.matches.show()


def activate(h):
    from ..launchpad import website_request
    from ...office.director import plan
    text=h.search.text().strip()
    from ...office.launch_kit import route as kit_route
    if (kit_route(text,h.start.paths) or h.start.site_change(text) or website_request(text,h.start.paths) or cv_request.matches(text,h.start.paths) or text.lower().startswith('ai:') or plan(text,h.start.paths)) and (not h.matches.isVisible() or h.matches.currentRow()<=0):
        if h.matches.isVisible() and h.search_project!=h.w.project:
            h.search.clear()
            return
        h.debounce.stop()
        h.matches.hide()
        return h.start.go()
    if h.debounce.isActive():
        h.debounce.stop()
        suggest(h)
    if not h.matches.isVisible() or not h.selection:
        return
    idx = h.matches.currentRow()
    if idx < 0 and (len(h.selection) > 1 or h.selection[0] in getattr(h, "suggested_tools", ())):
        h.matches.setCurrentRow(0)
        return
    if h.search_project != h.w.project:
        h.search.clear()
        return
    fn = h.selection[max(0, idx)]
    h.search.clear()
    h.matches.hide()
    fn()


def backdrop(h):
    p = QPainter(h)
    p.fillRect(h.rect(), QColor(h.colours.base))
    p.end()
