"""One pair of live tab hosts per window. Ownership stays in the same project."""

from PySide6.QtCore import Qt, QEvent, QTimer, QPoint, QRect
from PySide6.QtGui import QShortcut, QKeySequence
from PySide6.QtWidgets import (
    QApplication,
    QWidget,
    QLabel,
    QHBoxLayout,
    QVBoxLayout,
    QSplitter,
    QToolButton,
    QMenu,
    QMessageBox,
    QFileDialog,
    QSizePolicy,
    QTabWidget,
    QFrame,
)
from shiboken6 import isValid


def hosts(w):
    result = []
    for t in [w.views] + [win.tabs for win in w.satellites]:
        result.append(t)
        if hasattr(t, "space") and t.space.other.count():
            result.append(t.space.other)
    return result


def editors(t):
    return [t.widget(i) for i in range(t.fixed, t.count())]


def pending(e):
    if hasattr(e, "book"):
        return bool(
            e.pending_bar
            or e.timer.isActive()
            or e.book.snapshot() != e.draft.saved
            or e.book.data is not e.draft.saved_data
        )
    return getattr(e, "dirty", False) or bool(
        getattr(getattr(e, "canvas", None), "moved", False) and getattr(e.canvas, "drag", None)
    )


def finish(t):
    from .desktop import commit

    timers = [
        timer
        for tab in (t, t.space.other)
        for e in editors(tab)
        for name in ("timer", "autosave")
        if (timer := getattr(e, name, None)) is not None and timer.isActive()
    ]
    for timer in timers:
        timer.stop()

    def cancel():
        for timer in timers:
            if isValid(timer):
                timer.start()
        return False

    pending_list = []
    for tab in [t, t.space.other]:
        for e in editors(tab):
            if pending(e) or getattr(e, "timer", None) in timers:
                answer = QMessageBox.question(
                    t,
                    "Niezapisane zmiany",
                    f"Zapisać zmiany w projekcie?\n{e.draft.title}\nOdrzucenie dotyczy zmian od ostatniego autozapisu.",
                    QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel,
                    QMessageBox.Save,
                )
                if answer == QMessageBox.Cancel:
                    return cancel()
                if answer == QMessageBox.Discard:
                    pending_list.append(e)
                    continue
            try:
                commit(e)
            except Exception as exc:
                QMessageBox.warning(t, "Zapis projektu", str(exc))
                return cancel()
    for e in pending_list:
        for name in ("timer", "autosave"):
            if hasattr(e, name):
                getattr(e, name).stop()
    return True


def move(src, i, target, point=None):
    from .desktop import Detached

    if not src.fixed <= i < src.count() or target is src:
        return False
    if target is not None and (not isValid(target) or target.w is not src.w):
        return False
    e = src.widget(i)
    for t in (src, target):
        if t is not None and t.space.focused:
            t.space.restore()
    new = None
    try:
        if target is None:
            new = Detached(src.w)
            rect = (
                QApplication.screenAt(point) if point is not None else src.screen()
            ) or QApplication.primaryScreen()
            a = rect.availableGeometry()
            new.resize(min(a.width(), 1120), min(a.height(), 760))
            p = point if point is not None else a.center()
            new.move(
                max(a.left(), min(p.x() - new.width() // 2, a.right() - new.width() + 1)),
                max(a.top(), min(p.y() - 42, a.bottom() - new.height() + 1)),
            )
            target = new.tabs
        src.removeTab(i)
        target.add_editor(e)
    except Exception as exc:
        if target is not None and isValid(target) and target.indexOf(e) >= 0:
            target.removeTab(target.indexOf(e))
        if src.indexOf(e) < 0:
            src.add_editor(e)
            src.tabBar().moveTab(src.indexOf(e), i)
        if new:
            new.close()
        QMessageBox.warning(src, "Nie przeniesiono karty", str(exc))
        return False
    if new:
        new.show()
    if target.space.root is src.w.views and hasattr(src.w, "dom"):
        src.w.dom.change(False, False)
    target.show()
    target.space.activate(target)
    target.window().raise_()
    target.window().activateWindow()
    target.space.focus_editor(e)
    src.space.tidy()
    return True


class Space(QWidget):
    def __init__(self, t):
        super().__init__()
        from .desktop import Tabs

        self.root = self.active = t
        self.other = Tabs(t.w, 0)
        self.focused = None
        self.hidden = []
        self.busy = False
        col = QVBoxLayout(self)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(2)
        self.line = QWidget()
        self.line.setObjectName("workingLine")
        self.line.setStyleSheet(
            "QWidget#workingLine{background:#0d3046;border-radius:6px} #workingLine QLabel{color:#e1fbfa;padding-left:9px} #workingLine QToolButton{background:#16475c;color:white;border:1px solid #417183;padding:5px 8px;border-radius:5px} #workingLine QToolButton:hover,#workingLine QToolButton:focus{background:#006b71;border-color:#60ead1}"
        )
        row = QHBoxLayout(self.line)
        row.setContentsMargins(3, 2, 3, 2)
        col.addWidget(self.line)
        self.title = QLabel()
        self.title.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        row.addWidget(self.title, 1)

        def button(name, fn):
            b = QToolButton()
            b.setText(name)
            b.setFocusPolicy(Qt.TabFocus)
            b.setToolTip(name)
            b.clicked.connect(lambda: fn())
            row.addWidget(b)
            return b

        self.save = button("Zapisz", self.save_now)
        self.formats = [
            button(
                name,
                lambda k=k: self.active.currentWidget().safe(
                    lambda: self.active.currentWidget().format_range(k)
                ),
            )
            for name, k in [("B", "bold"), ("I", "italic"), ("U", "underline")]
        ]
        for b, name in zip(self.formats, ("Pogrubienie", "Kursywa", "Podkreślenie")):
            b.setAccessibleName(name)
            b.setToolTip(name)
        self.swap_btn = button("Zamień strony", self.swap)
        self.axis = button("Obróć podział", self.rotate)
        self.single = button("Jeden widok", self.merge)
        def follow():
            from PySide6.QtWidgets import QMenu
            from .continue_work import editor_menu
            menu=QMenu(self)
            editor_menu(menu,self.active.currentWidget(),self.root.w.dom.start,nested=False)
            if menu.actions():
                menu.exec(self.follow.mapToGlobal(self.follow.rect().bottomLeft()))
            menu.deleteLater()
        self.follow=button("Użyj dalej",follow)
        self.follow.setToolTip("Użyj bieżącej treści w innym narzędziu · Ctrl+Alt+K")
        self.focus_btn = button("Skupienie", lambda: self.focus_mode(self.active))
        self.focus_btn.setToolTip("Skupienie · Ctrl+Alt+J")
        self.menu_btn = button("Karta ▾", self.menu)
        self.menu_btn.setToolTip("Menu karty · Shift+F10")
        self.line.hide()
        self.split = QSplitter()
        self.split.setChildrenCollapsible(False)
        self.split.setHandleWidth(7)
        self.split.setObjectName("deskSplit")
        self.split.setStyleSheet(
            "QSplitter#deskSplit::handle:horizontal,QSplitter#deskSplit::handle:vertical{background:#80c8c3}"
        )
        col.addWidget(self.split, 1)
        for tab in (t, self.other):
            tab.space = self
            tab.setMinimumSize(0, 0)
            tab.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
            self.split.addWidget(tab)
            tab.currentChanged.connect(lambda i, x=tab: self.activate(x) if i >= 0 else None)
        self.other.hide()
        QApplication.instance().focusChanged.connect(self.changed)
        for key, fn in [
            ("Ctrl+Alt+K",lambda:self.follow.click() if self.follow.isVisible() else None),
            ("Ctrl+Alt+J", lambda: self.focus_mode(self.active)),
            ("Shift+F10", self.menu),
            ("Ctrl+W", lambda: self.active.close_at(self.active.currentIndex())),
        ]:
            hot = QShortcut(QKeySequence(key), self)
            hot.setContext(Qt.WidgetWithChildrenShortcut)
            hot.activated.connect(fn)
        self.tick = QTimer(self)
        self.tick.timeout.connect(self.status)
        self.tick.start(450)

    def eventFilter(self, obj, ev):
        if (
            self.focused
            and ev.type() in (QEvent.ShortcutOverride, QEvent.KeyPress)
            and isinstance(obj, QWidget)
            and obj.window() == self.window()
            and (ev.key(), ev.modifiers())
            in [(Qt.Key_K, Qt.ControlModifier), (Qt.Key_Q, Qt.AltModifier)]
        ):
            ev.accept()
            if ev.type() == QEvent.KeyPress:
                from .commands_local import search

                home = getattr(self.root.w,"dom",None)
                search(self.focus_document, getattr(home,"start",None))
            return True
        if (
            ev.type() == QEvent.KeyPress
            and self.focused
            and ev.key() == Qt.Key_Escape
            and isinstance(obj, QWidget)
            and obj.window() == self.window()
            and not QApplication.activePopupWidget()
            and not QApplication.activeModalWidget()
        ):
            self.restore()
            return True
        return False

    def changed(self, old, new):
        if not new or not self.isVisible() or self.busy:
            return
        for t in (self.root, self.other):
            if t is new or t.isAncestorOf(new):
                self.activate(t)
                break

    def activate(self, t):
        if self.busy or (self.focused and t is not self.focused):
            return
        if self.focused and t.currentWidget() is not self.focus_document:
            self.restore()
            return
        self.active = t
        pair = self.other.count() > 0
        ok = t.currentIndex() >= t.fixed
        self.line.setVisible(ok or pair)
        self.menu_btn.setEnabled(ok)
        e=t.currentWidget()
        self.follow.setVisible(bool(ok and getattr(self.root.w,'dom',None) and
                              (hasattr(e,'book') or getattr(e,'kind','') in ('docx','pptx','pdf'))))
        if self.root is self.root.w.views and hasattr(self.root.w, "shell_keys"):
            for hot in self.root.w.shell_keys:
                hot.setEnabled(
                    not ok
                    and not getattr(getattr(self.root.w, "dom", None), "isVisible", lambda: False)()
                )
        self.focus_btn.setEnabled(ok)
        self.save.setVisible(ok and bool(self.focused))
        for b in (self.swap_btn, self.axis, self.single):
            b.setVisible(pair and not self.focused)
        for b in self.formats:
            b.setVisible(bool(self.focused) and getattr(t.currentWidget(), "kind", "") == "docx")
        for side in (self.root, self.other):
            style = "QTabWidget#workspace::pane{border:2px solid #009c91}" if pair and side is t else ""
            if side.styleSheet() != style:
                side.setStyleSheet(style)
        self.status()

    def status(self):
        if not self.line.isVisible():
            return
        e = self.active.currentWidget()
        if not hasattr(e, "draft"):
            self.title.clear()
            return
        changing = bool(e.pending_bar or e.timer.isActive()) if hasattr(e, "book") else pending(e)
        text = e.draft.title + ("  •  Zmiany w toku" if changing else "  ·  Szkic projektu")
        self.title.setText(
            self.title.fontMetrics().elidedText(text, Qt.ElideRight, max(80, self.title.width()))
        )
        self.title.setToolTip(text)

    def save_now(self):
        try:
            self.active.currentWidget().save_file()
        except Exception as exc:
            QMessageBox.warning(self, "Błąd zapisu", str(exc))

    def menu(self):
        t = self.active
        if t.currentIndex() >= t.fixed:
            t.tabBar().popup(t.tabBar().tabRect(t.currentIndex()).center())

    def focus_editor(self, e):
        if getattr(e, "kind", "") == "docx":
            e.edit.setFocus()
        elif hasattr(e, "book"):
            e.current()[0].setFocus()
        elif hasattr(e, "canvas"):
            e.canvas.setFocus()
        elif e.list.isVisible():
            e.list.setFocus()
        else:
            e.preview.setFocus(Qt.OtherFocusReason)

    def beside(self, first, second, orientation=Qt.Horizontal):
        if first is second or first.tabhost.space is not self or second.tabhost.w is not first.tabhost.w:
            return
        if self.focused:
            self.restore()
        left = first.tabhost
        right = self.other if left is self.root else self.root
        left.setCurrentWidget(first)
        self.busy = True
        try:
            if second.tabhost is not right:
                src = second.tabhost
                if not move(src, src.indexOf(second), right):
                    return
            right.setCurrentWidget(second)
            right.show()
            self.split.insertWidget(0, left)
            self.split.setOrientation(orientation)
            self.split.setSizes([500, 500])
        finally:
            self.busy = False
        self.activate(right)
        self.focus_editor(second)

    def from_disk(self, e, axis):
        path, _ = QFileDialog.getOpenFileName(
            self, "Pokaż obok", "", "Dokumenty (*.pdf *.docx *.xlsx *.xlsm *.pptx)"
        )
        if not path:
            return
        w = self.root.w
        before = [x for t in hosts(w) for x in editors(t)]
        w.office.simple.open_path(path)
        created = [x for t in hosts(w) for x in editors(t) if x not in before]
        if created:
            self.beside(e, created[-1], axis)

    def swap(self):
        sizes = self.split.sizes()
        self.split.insertWidget(0, self.split.widget(1))
        self.split.setSizes(sizes[::-1])

    def rotate(self):
        self.split.setOrientation(
            Qt.Vertical if self.split.orientation() == Qt.Horizontal else Qt.Horizontal
        )

    def merge(self):
        if self.focused:
            self.restore()
        current = self.active.currentWidget()
        for e in editors(self.other):
            if not move(self.other, self.other.indexOf(e), self.root):
                break
        if current and self.root.indexOf(current) >= 0:
            self.root.setCurrentWidget(current)
        self.activate(self.root)

    def tidy(self):
        if self.busy:
            return
        if self.root.count() == self.root.fixed and self.other.count():
            self.merge()
            return
        if not self.other.count():
            self.other.hide()
            self.activate(self.root)
        if not self.root.count() and not self.root.fixed:
            self.window().close()

    def focus_mode(self, t):
        if self.focused:
            return self.restore()
        if t.currentIndex() < t.fixed:
            return
        e = t.currentWidget()
        self.active = t
        self.focus_document = e
        self.focused = t
        QApplication.instance().installEventFilter(self)
        self.ratio = self.split.sizes()
        self.hidden = []

        def hide(x):
            if x is not None and not x.isHidden():
                self.hidden.append(x)
                x.hide()

        hide(t.tabBar())
        hide(self.other if t is self.root else self.root)
        w = t.w
        if self.root is w.views:
            for x in (
                w.side,
                w.rail,
                w.findChild(QFrame, "brandBar"),
                getattr(getattr(w, "dom", None), "rail", None),
                w.findChild(QFrame, "status"),
            ):
                hide(x)
        if getattr(e, "kind", "") == "pptx":
            hide(e.pages)
        else:
            for x in e.children():
                if isinstance(x, QWidget) and x.objectName() in (
                    "wordTitle",
                    "wordRibbon",
                    "studio",
                    "sheetTitle",
                ):
                    hide(x)
            for name in ("navigation", "ribbon", "command_panel"):
                hide(getattr(e, name, None))
            if getattr(e, "kind", "") == "pdf":
                hide(e.list)
        if getattr(e, "kind", "") == "docx":
            hide(e.views.tabBar())
            self.oldwidth = e.sheet.maximumWidth()
            e.sheet.setMaximumWidth(900)
        self.focus_btn.setText("Wyjdź · Esc")
        self.menu_btn.hide()
        self.activate(t)
        self.focus_editor(e)

    def restore(self):
        t = self.focused
        if not t:
            return
        QApplication.instance().removeEventFilter(self)
        e = self.focus_document
        if isValid(e) and getattr(e, "kind", "") == "docx":
            e.sheet.setMaximumWidth(self.oldwidth)
        self.focused = None
        for x in self.hidden:
            if isValid(x):
                x.show()
        self.hidden = []
        self.split.setSizes(self.ratio)
        self.focus_btn.setText("Skupienie")
        self.menu_btn.show()
        self.activate(t)
        if e and isValid(e) and t.currentWidget() is e:
            self.focus_editor(e)


class Drag(QWidget):
    """Qt keeps mouse capture from the initial press until release, even off-window."""

    def __init__(self, bar, i):
        super().__init__(bar, Qt.ToolTip | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setWindowOpacity(0.69)
        self.setStyleSheet("background:#007c78;color:white")
        self.label = QLabel(self)
        self.source = bar.tabs
        self.editor = self.source.widget(i)
        self.outside = False
        self.target = None
        QApplication.instance().installEventFilter(self)

    def preview(self, p):
        from .desktop import Tabs

        self.hide()
        self.target = None
        self.edge = None
        self.anchor = None
        self.slot = -1
        under = QApplication.widgetAt(p)
        # Native children, overlays and screen boundaries can leave widgetAt empty.
        if under is None and self.source.isVisible() and self.source.rect().contains(self.source.mapFromGlobal(p)):
            under = self.source
        while under and not isinstance(under, Tabs):
            under = under.parentWidget()
        if under is None:
            self.outside = not any(
                w.isVisible() and w.frameGeometry().contains(p)
                for w in QApplication.topLevelWidgets()
                if w is not self
            )
            self.label.setText("  Nowe okno" if self.outside else "  Anuluj")
            self.setGeometry(p.x() + 14, p.y() + 14, 145, 38)
        elif under.w is not self.source.w:
            self.outside = False
            return
        else:
            self.target = under
            bar = under.tabBar()
            pt = under.mapFromGlobal(p)
            box = under.rect()
            pos = bar.mapFromGlobal(p)
            if bar.rect().contains(pos):
                self.slot = bar.tabAt(pos)
                if self.slot < under.fixed:
                    self.slot = under.count() - 1
                box = QRect(
                    bar.mapTo(under, bar.tabRect(self.slot).topLeft()), bar.tabRect(self.slot).size()
                )
            elif under.currentIndex() >= under.fixed:
                self.anchor = under.currentWidget()
                if self.anchor is self.editor:
                    self.anchor = next((x for x in editors(under) if x is not self.editor), None)
                dx, dy = min(pt.x(), box.width() - pt.x()), min(pt.y(), box.height() - pt.y())
                if self.anchor is not None and min(dx, dy) < 85:
                    axis = Qt.Horizontal if dx < dy else Qt.Vertical
                    before = pt.x() < box.center().x() if dx < dy else pt.y() < box.center().y()
                    self.edge = axis, before
                    if dx < dy:
                        box.setWidth(box.width() // 2)
                    else:
                        box.setHeight(box.height() // 2)
                    if not before:
                        box.moveBottomRight(under.rect().bottomRight())
            # A drop back onto this pane used to target itself, which move() rejects.
            if under is self.source and not self.edge and self.slot < 0:
                self.target = None
                self.outside = True
                self.label.setText("  Otwórz w nowym oknie")
                self.label.adjustSize()
                self.setGeometry(p.x()+14, p.y()+14, self.label.width()+16, 38)
                self.show()
                return
            self.label.setText("  Pokaż obok" if self.edge else "  Zmień kolejność" if under is self.source else "  Przenieś tutaj")
            self.setGeometry(QRect(under.mapToGlobal(box.topLeft()), box.size()))
        self.label.adjustSize()
        self.show()

    def eventFilter(self, obj, ev):
        typ = ev.type()
        if typ == QEvent.MouseMove:
            self.preview(ev.globalPosition().toPoint())
            return True
        cancel = typ == QEvent.KeyPress and ev.key() == Qt.Key_Escape
        if not cancel and typ != QEvent.MouseButtonRelease:
            return False
        QApplication.instance().removeEventFilter(self)
        self.hide()
        self.deleteLater()
        if cancel or ev.button() != Qt.LeftButton:
            return True
        src = self.source
        i = src.indexOf(self.editor)
        dst = self.target
        if i < src.fixed:
            return True
        if dst is None:
            if self.outside:
                move(src, i, None, ev.globalPosition().toPoint())
        elif isValid(dst) and self.edge:
            axis, before = self.edge
            dst.space.beside(self.anchor, self.editor, axis)
            if before:
                dst.space.swap()
        elif isValid(dst) and (src is dst or move(src, i, dst)) and self.slot >= dst.fixed:
            dst.tabBar().moveTab(dst.indexOf(self.editor), self.slot)
        return True


def zoom_menu(menu, e):
    kind = getattr(e, "kind", "xlsx")
    sub = menu.addMenu("Powiększenie podglądu" if kind == "docx" else "Powiększenie")
    levels = {
        "docx": [60, 80, 100, 125, 150, 200],
        "pdf": [75, 100, 150, 200, 300, 400],
        "pptx": [100, 125, 150, 200],
    }
    for p in levels.get(kind, [75, 100, 125, 150, 200]):
        label = "Dopasuj" if kind == "pptx" and p == 100 else f"{p}%"
        sub.addAction(label, lambda checked=False, n=p: set_zoom(e, n))


def set_zoom(e, p):
    kind = getattr(e, "kind", "xlsx")
    if kind == "pdf":
        e.zoom.setCurrentText(f"{p}%")
        e.safe(lambda: e.display(e.current_index))
    elif kind == "docx":
        e.views.setCurrentIndex(1)
        e.preview.zoom.setCurrentText(f"{p}%")
    elif kind == "pptx":
        size = e.slide_scroll.viewport().size()
        e.canvas.setMinimumSize(size * (p / 100) if p > 100 else size * 0)
    else:
        grid = e.current()[0]
        if grid is None:
            return
        cells = grid.model()
        cells.view_scale = p / 100
        cells.font_cache.clear()
        grid.horizontalHeader().setDefaultSectionSize(round(108 * p / 100))
        grid.verticalHeader().setDefaultSectionSize(round(24 * p / 100))
        grid.viewport().update()
