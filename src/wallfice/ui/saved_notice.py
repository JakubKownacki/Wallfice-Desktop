"""One non-modal outcome with a keyboard-accessible folder action."""
from pathlib import Path
from PySide6.QtCore import Qt,QTimer
from PySide6.QtWidgets import QWidget,QFrame,QHBoxLayout
from .dom_widgets import label,btn,reveal


def show(parent,path,*,paths=None,start=None,project=None):
    if not isinstance(parent,QWidget):
        return
    from .continue_work import source,remember,file_menu
    from ..office.project_links import ACCEPT
    owner=parent.window()
    start=start or source(parent)
    ongoing=list(paths or [path])
    if start is not None:
        pid=project if project is not None else getattr(parent,"workspace_id",getattr(parent,"project",start.h.w.project))
        if pid!=start.h.w.project:return
        remember(start,pid,ongoing)
    if not owner.isVisible():
        return
    path=Path(path).absolute()
    old=owner.findChild(QFrame,'savedOutcome',Qt.FindDirectChildrenOnly)
    if old is not None:
        old.setObjectName('')
        old.hide()
        old.deleteLater()
    bar=QFrame(owner)
    bar.setObjectName('savedOutcome')
    from .design.theme import current
    c=current()
    bar.setStyleSheet(f"QFrame#savedOutcome{{background:{c.paper};border:2px solid {c.accent};border-radius:11px}} QLabel{{color:{c.ink}}}")
    line=QHBoxLayout(bar)
    line.setContentsMargins(15,9,10,9)
    info=label('')
    info.setToolTip(str(path))
    info.setAccessibleName('Zapisano plik '+str(path))
    line.addWidget(info,1)
    advance=start is not None and path.suffix.lower() in ACCEPT and owner.width()>=454
    if advance:
        more=btn('Użyj dalej',lambda:file_menu(more,start,pid,ongoing),'','go')
        line.addWidget(more)
    line.addWidget(btn('Otwórz folder',lambda:reveal(path),'FolderOpen'))
    close=btn('',bar.hide,'X')
    close.setAccessibleName('Zamknij potwierdzenie')
    close.setToolTip(close.accessibleName())
    line.addWidget(close)
    width=min(640,owner.width()-20)
    if width<345:
        bar.deleteLater()
        return
    info.setText(info.fontMetrics().elidedText('Zapisano  ·  '+path.name,Qt.ElideMiddle,max(50,width-(346 if advance else 222))))
    height=bar.sizeHint().height()
    bar.setGeometry((owner.width()-width)//2,owner.height()-height-12,width,height)
    bar.raise_()
    bar.show()
    def expire():
        from PySide6.QtWidgets import QApplication
        if QApplication.activePopupWidget() or bar.underMouse() or bar.focusWidget() and bar.focusWidget().hasFocus():
            QTimer.singleShot(1800,bar,expire)
        else:
            bar.hide()
            bar.deleteLater()
    QTimer.singleShot(7500,bar,expire)
