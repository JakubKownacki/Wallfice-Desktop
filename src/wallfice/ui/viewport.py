"""Constrain transient windows to the active work area, keeping the focus reachable."""
from PySide6.QtCore import QEvent, QObject, QTimer, QSize
from PySide6.QtWidgets import (QApplication,QDialog,QFileDialog,QMessageBox,QProgressDialog,
    QScrollArea,QWidget,QVBoxLayout,QHBoxLayout,QAbstractButton,QDialogButtonBox,QFrame)
from shiboken6 import isValid

def wrap(window,layout,limit):
    if hasattr(window,'_content_scroll'):return
    # Transfer the layout, not a copy of the controls. Connections and input state survive.
    content=QWidget()
    content.setLayout(layout)
    outer=QVBoxLayout(window)
    outer.setContentsMargins(2,2,2,2)
    scroll=QScrollArea()
    scroll.setFrameShape(QFrame.NoFrame)
    scroll.setWidgetResizable(True)
    scroll.setWidget(content)
    outer.addWidget(scroll,1)
    if isinstance(layout,QVBoxLayout) and layout.count()>1:
        last=layout.itemAt(layout.count()-1)
        if last.minimumSize().width()<limit.width()-16 and last.minimumSize().height()<limit.height()//3:
            footer=last.widget()
            if isinstance(footer,(QAbstractButton,QDialogButtonBox)):
                layout.removeWidget(footer);outer.addWidget(footer);footer.show()
            elif isinstance(last.layout(),QHBoxLayout):
                bar=last.layout()
                if all(not bar.itemAt(i).widget() or isinstance(bar.itemAt(i).widget(),QAbstractButton) for i in range(bar.count())):
                    layout.removeItem(bar);outer.addLayout(bar)
                    for i in range(bar.count()):
                        item=bar.itemAt(i).widget()
                        if item and not item.isHidden():item.show()
    window._content_scroll=scroll
    window.setMinimumSize(0,0)
    outer.activate()
    content.show();scroll.show()

def fit(window):
    if not isValid(window) or not window.isVisible() or window.isMaximized() or window.isFullScreen():return
    # Movie, Captions and SortDialog use screen, size and move for controls.
    # Resolve geometry through Qt directly, independent of dialog field names.
    screen=QWidget.screen(window)
    if not screen or window.layout() is None:return
    area=screen.availableGeometry().adjusted(6,6,-6,-6)
    current=QWidget.size(window)
    delta=window.frameGeometry().size()-current
    limit=area.size()-QSize(max(0,delta.width()),max(0,delta.height()))
    if limit.isEmpty():return
    size=current.boundedTo(limit)
    required=window.minimumSizeHint().expandedTo(window.minimumSize())
    if required.width()>limit.width() or required.height()>limit.height():
        wrap(window,window.layout(),limit)
    window.resize(size)
    frame=window.frameGeometry()
    x=max(area.x(),min(frame.x(),area.right()+1-frame.width()))
    y=max(area.y(),min(frame.y(),area.bottom()+1-frame.height()))
    if frame.x()!=x or frame.y()!=y:QWidget.move(window,x,y)

class Bounds(QObject):
    def eventFilter(self,obj,ev):
        if not isinstance(obj,QDialog):return False
        kind=ev.type()
        if kind not in (QEvent.Show,QEvent.ScreenChangeInternal,QEvent.LayoutRequest,QEvent.FontChange,QEvent.DevicePixelRatioChange):return False
        if isinstance(obj,(QFileDialog,QMessageBox,QProgressDialog)) or not obj.isWindow():return False
        if kind!=QEvent.Show and not obj.isVisible():return False
        if getattr(obj,'_fit_pending',False):return False
        obj._fit_pending=True
        def apply():
            if isValid(obj):
                try:
                    fit(obj)
                finally:
                    if isValid(obj):obj._fit_pending=False
        QTimer.singleShot(0,obj,apply)
        return False

def install():
    app=QApplication.instance()
    if not hasattr(app,'_wallfice_bounds'):
        app._wallfice_bounds=Bounds(app)
        app.installEventFilter(app._wallfice_bounds)
