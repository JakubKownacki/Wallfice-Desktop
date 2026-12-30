"""One set of commands for the active editor, including split and detached tabs."""
from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtGui import QKeySequence, QShortcut

ACTIONS = {
    "save": ("Zapisz", "Save", ("Ctrl+S",)),
    "save_as": ("Zapisz jako…", "SaveAs", ("Ctrl+Shift+S", "F12")),
    "undo": ("Cofnij", "Undo2", ("Ctrl+Z",)),
    "redo": ("Ponów", "Redo2", ("Ctrl+Y", "Ctrl+Shift+Z")),
}


class TextHistory(QObject):
    """Route native undo keys to the same history as the toolbar on editing surfaces.

    Leave search, address and unrelated input fields with their native undo stack.
    """
    def __init__(self, owner, undo, redo):
        super().__init__(owner)
        self.undo, self.redo = undo, redo

    def eventFilter(self, obj, event):
        if event.type() not in (QEvent.ShortcutOverride, QEvent.KeyPress):
            return False
        key = event.key()
        mods = event.modifiers()
        if mods == Qt.ControlModifier and key in (Qt.Key_Z, Qt.Key_Y):
            fn = self.undo if key == Qt.Key_Z else self.redo
        elif mods == Qt.ControlModifier | Qt.ShiftModifier and key == Qt.Key_Z:
            fn = self.redo
        else:
            return False
        event.accept()
        if event.type() == QEvent.KeyPress:
            fn()
        return True


def bind(owner, commands, fields=()):
    """Connect shortcuts to the actual buttons so disabled commands stay disabled."""
    owner.edit_actions = commands
    for name, button in commands.items():
        caption, _, keys = ACTIONS[name]
        title = button.accessibleName() or button.text() or caption
        button.setAccessibleName(title)
        button.setToolTip(title+"    ·    "+" / ".join(keys))
        if name in ("undo","redo"):
            button.setFocusPolicy(Qt.NoFocus)
        for key in keys:
            shortcut=QShortcut(QKeySequence(key),owner)
            shortcut.setContext(Qt.WidgetWithChildrenShortcut)
            shortcut.activated.connect(button.click)
    if fields:
        owner.edit_filter = TextHistory(owner, commands["undo"].click, commands["redo"].click)
        for widget in fields:
            widget.installEventFilter(owner.edit_filter)


def strip_commands(editor, strip, undo, redo):
    buttons={}
    for name,fn in zip(ACTIONS,(editor.save_file,editor.export,undo,redo)):
        title,icon,_=ACTIONS[name]
        buttons[name]=strip.command(title,icon,fn,tiny=name!="save",primary=name=="save")
    bind(editor,buttons)


def chosen_path(name, extension):
    """The native overwrite prompt only covers the exact path in the dialog."""
    from pathlib import Path
    if name.lower().endswith(extension):
        return Path(name).absolute()
    path=Path(name+extension).absolute()
    if path.exists():
        raise ValueError("Plik "+path.name+" już istnieje. Wybierz pełną nazwę z rozszerzeniem lub inną nazwę.")
    return path


def saved(editor, path):
    status=editor.note if getattr(editor,"kind","")=="pptx" else editor.status
    status.setText("Zapisano plik · "+path.name)
    status.setToolTip(str(path))
    from .saved_notice import show
    show(editor,path)
    host=getattr(editor,"tabhost",None)
    if host is not None:
        host.update_titles()


def cancelled(editor):
    status=editor.note if getattr(editor,"kind","")=="pptx" else editor.status
    status.setText("Anulowano zapis pliku. Szkic jest w projekcie.")
    status.setToolTip("")


class Timeline:
    """Bounded undo history for immutable snapshots of a single project."""
    def __init__(self, limit=24, budget=12_000_000):
        self.limit=limit
        self.budget=budget
        self.entries=[]
        self.index=-1
        self.size=0

    def clear(self):
        self.entries.clear()
        self.index=-1
        self.size=0

    def record(self, state, weight):
        if self.index>=0 and self.entries[self.index][0]==state:
            return
        while len(self.entries)>self.index+1:
            self.size-=self.entries.pop()[1]
        self.entries.append((state,weight))
        self.size+=weight
        while len(self.entries)>1 and (len(self.entries)>self.limit or self.size>self.budget):
            self.size-=self.entries.pop(0)[1]
        self.index=len(self.entries)-1

    def move(self, redo, apply):
        index=self.index+(1 if redo else -1)
        if not 0<=index<len(self.entries):
            return False
        apply(self.entries[index][0])
        self.index=index
        return True


def setup_project(owner):
    """Keep the original project for backups, even after switching the home tab."""
    node=owner.parentWidget()
    owner.project_store=owner.project=owner.project_link=None
    while node is not None:
        window=getattr(node,"w",node)
        if hasattr(window,"project") and hasattr(getattr(window,"store",None),"db"):
            owner.project_store=window.store
            owner.project=window.project
            break
        node=node.parentWidget()


def workspace(layout, widget):
    """Let the editing canvas scroll independently of project actions."""
    from PySide6.QtWidgets import QFrame,QScrollArea
    scroll=QScrollArea()
    scroll.setFrameShape(QFrame.NoFrame)
    scroll.setWidgetResizable(True)
    scroll.setWidget(widget)
    layout.addWidget(scroll,1)
    return scroll


def project_buttons(owner, save, save_as, undo, redo, fields=()):
    """Compact controls keep the export button separate from project saves."""
    from .dom_widgets import btn
    buttons={}
    for name,fn in zip(ACTIONS,(save,save_as,undo,redo)):
        title,icon,_=ACTIONS[name]
        b=btn(title if name=="save" else "",fn,icon)
        if name in ("save","save_as"):
            b.setAccessibleName("Zapisz projekt" if name=="save" else "Zapisz projekt jako…")
        buttons[name]=b
    bind(owner,buttons,fields)
    return tuple(buttons.values())


def project_file(owner, link, label, extension, data, choose=False, limit=6_000_000):
    """Update an explicitly linked project only when its disk copy still matches."""
    from hashlib import sha256
    from types import SimpleNamespace
    from PySide6.QtWidgets import QFileDialog, QMessageBox
    from wallfice.office.preservation import checked_write
    from .dom_widgets import folder
    if len(data)>limit:
        raise ValueError("Projekt jest za duży.")
    old, digest = link or (None,None)
    if old and owner.project_store is None:
        choose=True
    if old and not choose and (not old.is_file() or old.stat().st_size>limit or
                               sha256(old.read_bytes()).digest()!=digest):
        QMessageBox.information(owner,"Plik został zmieniony",
                                "Plik został zmieniony lub przeniesiony. Wybierz nazwę swojej wersji.")
        choose=True
    path=old
    if choose or path is None:
        proposal=old.with_name(old.stem+" – kopia"+extension) if old else folder()/(label+extension)
        name,_=QFileDialog.getSaveFileName(owner,"Zapisz projekt jako",str(proposal),label+" (*"+extension+")")
        if not name:
            return None
        path=chosen_path(name,extension)
        if path.exists() and (path!=old or owner.project_store is None):
            raise ValueError("Wybierz nową nazwę, żeby zachować istniejący projekt.")
    context=SimpleNamespace(store=owner.project_store,project=owner.project)
    checked_write(context,path,data,digest.hex() if path==old else None)
    return path,sha256(data).digest()
