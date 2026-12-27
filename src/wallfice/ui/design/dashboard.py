"""One native dashboard over the existing local and project controllers."""

from datetime import date, timedelta
import json
from pathlib import Path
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


def frame(name="surface", margin=14):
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
        self.setAccessibleName("PDF" if key == "blank_pdf" else metadata(key)[0])
        self.setToolTip(metadata(key)[2])
        self.setObjectName("create_" + key)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Expanding)
        self.setProperty("role", "create")
        self.clicked.connect(guarded(self, lambda: s.h.new_doc(NEW[key])))

    def paintEvent(self, e):
        c = self.s.h.colours
        kind = NEW[self.key]
        lift = self.lift() if not self.isDown() else 0
        hot = self.hasFocus() or self.underMouse()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = self.rect().adjusted(2, 4 - round(2 * lift), -2, -2 - round(2 * lift))
        p.setPen(QPen(QColor(c.accent if hot else c.line), 2 if hot else 1))
        p.setBrush(QColor(c.rail))
        p.drawRoundedRect(r, 15, 15)
        if c != theme.HIGH:
            tint = QColor(icons.TONES[kind][0])
            tint.setAlpha((47 if c == theme.LIGHT else 26) + round(34 * lift))
            p.setBrush(tint)
            p.setPen(Qt.NoPen)
            p.drawRoundedRect(r, 15, 15)
        n = max(8, min(106, self.height() - 52, self.width() - 24))
        center = self.height() / 2
        p.save()
        p.translate(self.width() / 2, center - 14 - lift * 4)
        p.rotate(-7 * lift)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        icons.paper(kind).paint(p, -n // 2, -n // 2, n, n)
        p.restore()
        p.setFont(icons.display_font(15 if self.width() > 123 else 13))
        p.setPen(QColor(c.ink))
        p.drawText(0, round(center + n / 2 - 9), self.width(), 28, Qt.AlignCenter, self.accessibleName())
        p.end()


class Dashboard(QWidget):
    def __init__(self, s):
        super().__init__()
        self.s = s
        self.h = s.h
        box = QVBoxLayout(self)
        box.setContentsMargins(2, 4, 2, 4)
        box.setSpacing(14)
        self.hero = motion.Hero(self.h)
        v = QVBoxLayout(self.hero)
        v.setContentsMargins(27, 15, 18, 18)
        v.setSpacing(5)
        heading = label("Twoje biuro")
        heading.setObjectName("headline")
        from ..desk_layout import LayoutDialog, read
        from ..tour import help_menu
        self.arrangement=read(s.store)
        self.adjust_desk=btn("Dostosuj pulpit",lambda:LayoutDialog(self).exec())
        self.guide=btn("Pomoc",lambda:help_menu(self))
        v.addLayout(row((heading,1),btn("Wallfice Edu",lambda: s.run("quiz")),self.guide))
        from ..personalize import KEY, PROFILES
        name = hub.get(s.store, 0, KEY)
        sub = self.tagline = label(name + "   ·   Twój pulpit" if name in PROFILES else "Wszystko, czego potrzebujesz do pracy")
        sub.setObjectName("tagline")
        v.addWidget(sub)
        v.addSpacing(6)
        op = btn("  Otwórz plik     ›", self.h.openfile, "FolderOpen", "go")
        op.setIconSize(QSize(23, 23))
        op.setObjectName("openLocal")
        def project():
            from .project import open_project
            open_project(s, self.h.w)
        self.new_project = btn("  Utwórz projekt", project)
        self.new_project.setObjectName("newLocalProject")
        self.new_project.setIcon(glyph("Grid2X2", "#ffffff"))
        self.new_project.setIconSize(QSize(18, 18))
        self.new_project.setToolTip("Z jednego opisu utwórz prezentację, stronę, kosztorys i dokumenty.")
        v.addLayout(row(op, self.new_project, None, self.adjust_desk))
        box.addWidget(self.hero)
        grid = self.grid = QGridLayout()
        box.addLayout(grid, 1)
        grid.setSpacing(14)
        new, top = frame()
        from ..template_library import browse
        top.addLayout(row((title("Utwórz nowy"), 1), btn("Szablony", lambda: browse(s))))
        create = self.create = QGridLayout()
        create.setSpacing(8)
        top.addLayout(create, 1)
        self.tiles = [Tile(s, k) for k in NEW]
        day, self.tasks = frame()
        self.tasks.addWidget(title("Twój dzień"))
        files, mid = frame()
        self.header = QHBoxLayout()
        self.header.setSpacing(5)
        self.resume = btn(" Wznów pracę", self.resume_work, "Clock", "link")
        self.all = btn("Zobacz wszystkie  ›", lambda: library(s), role="link")
        self.headline = title("Ostatnie dokumenty")
        self.headline.setWordWrap(True)
        mid.addLayout(row((self.headline, 1), self.resume, self.all))
        self.recents = Recent(s)
        mid.addWidget(self.recents, 1)
        self.empty = motion.EmptyPanel(label(
            "Otwarte pliki i szkice projektu pojawią się tutaj.", "mini", True
        ), files=True)
        mid.addWidget(self.empty, 1)
        quick, q = frame()
        edit = btn("•••", self.customize, role="link")
        edit.setAccessibleName("Dostosuj szybkie działania")
        edit.setToolTip(edit.accessibleName())
        q.addLayout(row((title("Szybkie działania"), 1), edit))
        self.quick = QGridLayout()
        self.quick.setSpacing(10)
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
        self.hero.setMaximumHeight(265)
        box.addStretch(0)
        self.mode = None
        self.reflow(1050)
        self.shortcuts()

    def resume_work(self):
        from .. import resume

        w = self.h.w
        if resume.previous(w):
            self.h.change(False, False)
            resume.restore(w)
        elif w.views.count() > 2:
            self.h.change(False, False)
            w.views.setCurrentIndex(w.views.count() - 1)
        elif self.recents.topLevelItemCount():
            self.recents.open(self.recents.topLevelItem(0))
        else:
            self.s.run("project_resume")

    def reflow(self, width):
        mode = (width >= 1000, width < 570)
        if mode == self.mode:
            return
        self.mode = mode
        wide, small = mode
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
        self.grid.setColumnStretch(0, 59)
        self.grid.setColumnStretch(1, 41 if wide else 0)
        for i, b in enumerate(self.tiles):
            self.create.removeWidget(b)
            self.create.addWidget(b, i // 2 if small else 0, i % 2 if small else i)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.reflow(self.width())
        self.hero.setMinimumHeight(min(250, self.height() // 5) if self.mode[0] else 0)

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
            b.setIconSize(QSize(35, 35))
            b.setMinimumHeight(65)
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

    def refresh(self):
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
            t = label("Nie masz obecnie spraw wymagających uwagi", "mini", True)
            self.tasks.addWidget(motion.EmptyPanel(t), 1)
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
        self.recents.refresh()
        self.back_btn.setText("Wznów ostatnią pracę" if self.recents.topLevelItemCount() else "Otwórz pierwszy plik")
        empty = not self.recents.topLevelItemCount()
        self.recents.setVisible(not empty)
        self.empty.setVisible(empty)


def settings(s):
    page, v = frame()
    s.prefs = page
    s.preference_targets = {}
    v.addWidget(title("Ustawienia"))
    controls = QHBoxLayout()
    for name, key, default in [
        ("Krajobraz na pulpicie", "lake3", "0"),
        ("Animacje", "motion3", "1"),
    ]:
        b = QCheckBox(name)
        b.setChecked(hub.get(s.store, 0, key, default) == "1")

        def change(value, key=key):
            hub.put(s.store, 0, key, int(value))
            s.h.refresh_theme()

        b.toggled.connect(change)
        controls.addWidget(b)
    v.addLayout(controls)
    v.addWidget(btn("Profil i szybkie działania pulpitu",lambda:s.dashboard.customize(),"Grid2X2"))
    v.addWidget(btn("Profile skrótów i polecenia", s.advanced, "Grid2X2"))
    for name, *keys in SETTINGS:
        if name == "Informacje o programie":
            info = label(
                "Wallfice 1.0 · 3.0.0.11 · Windows x64   /   GPL-3.0-only", "mini"
            )
            s.preference_targets[name] = info
            v.addWidget(info)
            continue
        v.addWidget(label(name, "accent"))
        if name == "Pliki i dokumenty":
            from .project import show_changes
            v.addWidget(btn("Sprawdź zmiany w pakiecie firmowym",lambda:show_changes(s),role="item"))
        if name == "Prywatność":
            from .vault import show as vault
            v.addWidget(btn("Sejf · szyfruj lub otwórz kopię",lambda:vault(s),role="item"))
        for key in keys:
            control = btn(
                metadata(key)[0], lambda k=key: s.run(k), metadata(key)[1], "item"
            )
            control.setToolTip(metadata(key)[2])
            s.preference_targets.setdefault(name, control)
            v.addWidget(control)
    return page


def show_settings(s, section=None):
    s.display(s.prefs, 9)
    s.h.scroll.verticalScrollBar().setValue(0)
    target = s.preference_targets.get(section)
    if target:

        def reveal():
            if s.pages.currentWidget() == s.prefs:
                if isinstance(target, QPushButton):
                    target.setFocus(Qt.ShortcutFocusReason)
                s.h.scroll.ensureWidgetVisible(target, 0, 68)

        QTimer.singleShot(0, s, reveal)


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
    rail, v = frame("navigation", 11)
    v.setSpacing(6)
    h.rail.setWidget(rail)
    h.logo = QLabel()
    h.logo.setAccessibleName("Wallfice")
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
                lambda: h.start.show_catalog(h.start.catalog.simple_index),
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
                        h.start.run("actions")
                guarded(self,dropped)()
                e.acceptProposedAction()

    h.search = CommandField()
    h.search.setAcceptDrops(True)
    h.search.setObjectName("universal")
    h.search.setClearButtonEnabled(True)
    h.search.setMaximumWidth(740)
    h.search.setMaxLength(2000)
    h.search.setPlaceholderText(
        "Szukaj lub opisz, co chcesz stworzyć"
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
    from ..personalize import offer as profile
    from ..studio_recovery import choose as recover
    from ..template_library import browse
    for name, fn in [
        ("Biblioteka szablonów", lambda: browse(h.start)),
        ("Odzyskaj CV lub prezentację", lambda: recover(h.start)),
        ("Zmień profil pulpitu", lambda: (h.select(6), profile(h.start.dashboard))),
        ("Przykłady poleceń AI", lambda: examples(h)),
        ("Dodaj pliki", lambda: h.start.attach()),
        ("Wybierz folder", lambda: h.start.attach_folder()),
        ("Wklej", lambda: h.start.paste()),
        ("Dyktuj", lambda: h.start.run("record")),
        ("Polecenia i profile skrótów", lambda: h.start.advanced()),
        ("Wróć do kart", lambda: h.change(False, False)),
    ]:
        menu.addAction(name, guarded(h, fn))
    view.addLayout(row((h.search, 6), h.connection, h.options))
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
        h.debounce.start(160)


def suggest(h):
    from ..launchpad import ALL, tool_results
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
        if cv_request.matches(q,s.paths):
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
                     "clarify":"Doprecyzuj polecenie"}[target]
            h.matches.insertItem(0, title + "    ·    " + q)
            h.selection.insert(0, command)
        else:
            add("Polecenie", q, command)
    if not h.selection:
        h.matches.addItem("Brak wyników w tym projekcie")
    h.matches.setCurrentRow(-1)
    h.matches.setFixedHeight(min(252, 12 + max(1, h.matches.count()) * 34))
    h.matches.show()


def examples(h):
    from ..director import examples as show
    show(h.start)

def activate(h):
    from ...office.director import plan
    text=h.search.text().strip()
    if (cv_request.matches(text,h.start.paths) or text.lower().startswith('ai:') or plan(text,h.start.paths)) and (not h.matches.isVisible() or h.matches.currentRow()<=0):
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
