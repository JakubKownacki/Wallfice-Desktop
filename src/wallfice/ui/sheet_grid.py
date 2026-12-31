"""Paint workbook borders, the selection outline and a draggable fill handle."""
from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QStyledItemDelegate
from wallfice.sheets import grid_actions
from . import sheet_ribbon


class CellBorders(QStyledItemDelegate):
    def createEditor(self,parent,option,index):
        from PySide6.QtWidgets import QLineEdit
        edit=super().createEditor(parent,option,index)
        if isinstance(edit,QLineEdit):
            from .sheet_plus import formula_help
            formula_help(edit,True)
            owner=index.model().editor
            def reflect(value):
                if not owner.pending_bar and owner.current()[0].currentIndex()==index:
                    owner.formula.setText(value)
            edit.textEdited.connect(reflect)
        return edit

    def destroyEditor(self,editor,index):
        # On Escape revert the mirror, on Enter show the formatted saved value.
        if index.isValid():
            owner=index.model().editor
            if not owner.rebuilding and not owner.pending_bar:
                owner.update_bar()
        super().destroyEditor(editor,index)

    def initStyleOption(self,option,index):
        super().initStyleOption(option,index)
        model=index.model()
        addr=grid_actions.coord(index.row()+1,index.column()+1)
        if model.editor.book.appearance(model.name,addr).get('wrap'):
            from PySide6.QtWidgets import QStyleOptionViewItem
            option.features |= QStyleOptionViewItem.WrapText

    def paint(self, painter, option, index):
        super().paint(painter,option,index)
        model = index.model()
        addr = grid_actions.coord(index.row()+1,index.column()+1)
        edges = model.editor.book.appearance(model.name,addr).get('edges')
        if not edges:
            return
        box = option.rect.adjusted(0,0,-1,-1)
        segments = {'top':(box.topLeft(),box.topRight()),'bottom':(box.bottomLeft(),box.bottomRight()),
                    'left':(box.topLeft(),box.bottomLeft()),'right':(box.topRight(),box.bottomRight())}
        painter.save()
        for edge,(style,color) in edges.items():
            pen = QPen(QColor(color))
            pen.setWidth(2 if style in ('medium','thick','double') else 1)
            if style=='dotted':
                pen.setStyle(Qt.DotLine)
            elif 'dash' in style.lower():
                pen.setStyle(Qt.DashLine)
            painter.setPen(pen)
            painter.drawLine(*segments[edge])
        painter.restore()


class FillHandle:
    def selected_range(self):
        selected = self.selectionModel().selection()
        if len(selected)==1:
            a = selected[0]
            return a.top()+1,a.left()+1,a.bottom()+1,a.right()+1

    def outline(self,area):
        r,c,rr,cc = area
        return QRect(self.visualRect(self.model().index(r-1,c-1)).topLeft(),
                     self.visualRect(self.model().index(rr-1,cc-1)).bottomRight())

    def handle(self,area):
        anchor = self.outline(area).bottomRight()
        return QRect(anchor.x()-4,anchor.y()-4,8,8)

    def paintEvent(self,event):
        super().paintEvent(event)
        area = self.selected_range()
        if not area:
            return
        painter = QPainter(self.viewport())
        try:
            painter.setPen(QPen(QColor('#17804d'),2))
            painter.drawRect(self.outline(self.fill_target or area).adjusted(0,0,-1,-1))
            painter.fillRect(self.handle(area),QColor('#17804d'))
            from .sheet_point import highlight
            highlight(self,painter)
        finally:
            painter.end()

    def mousePressEvent(self,event):
        area = self.selected_range()
        if event.button()==Qt.LeftButton and area and self.handle(area).contains(event.position().toPoint()):
            self.fill_source = self.fill_target = area
            event.accept()
            return
        super().mousePressEvent(event)

    def drag_target(self,point):
        index = self.indexAt(point)
        if not index.isValid():
            return self.fill_target
        r,c,rr,cc = self.fill_source
        i,j = index.row()+1,index.column()+1
        vertical = max(r-i,i-rr,0)
        horizontal = max(c-j,j-cc,0)
        if vertical >= horizontal:
            return min(i,r),c,max(i,rr),cc
        return r,min(j,c),rr,max(j,cc)

    def mouseMoveEvent(self,event):
        if self.fill_source:
            self.fill_target = self.drag_target(event.position().toPoint())
            self.viewport().update()
            event.accept()
            return
        area = self.selected_range()
        on_handle = area and self.handle(area).contains(event.position().toPoint())
        if on_handle:
            self.viewport().setCursor(Qt.CrossCursor)
        else:
            self.viewport().unsetCursor()
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self,event):
        if self.fill_source and event.button()==Qt.LeftButton:
            source,target = self.fill_source,self.drag_target(event.position().toPoint())
            self.fill_source = self.fill_target = None
            def finish():
                e = self.editor
                e.commit_bar()
                name = self.model().name
                styles = {}
                changes = grid_actions.fill(e.book,name,source,target,series=True,styles=styles)
                e.edit_styled(name,changes,styles)
                sheet_ribbon.select(e.current()[0],target)
            self.editor.perform(finish)
            self.viewport().update()
            event.accept()
            return
        super().mouseReleaseEvent(event)


from PySide6.QtWidgets import QHeaderView


class SectionHeader(QHeaderView):
    """Commit only completed interactive header resizes, as one undoable change."""
    def __init__(self,orientation,view):
        super().__init__(orientation,view)
        self.view = view
        self.resizing = False
        self.last_size = None
        self.setSectionsClickable(True)
        self.sectionResized.connect(self.track_resize)

    def track_resize(self,index,old,new):
        if self.resizing and new!=old:
            self.last_size = index,new

    def mousePressEvent(self,event):
        self.resizing = event.button()==Qt.LeftButton
        self.last_size = None
        super().mousePressEvent(event)

    def mouseDoubleClickEvent(self,event):
        self.resizing = True
        self.last_size = None
        super().mouseDoubleClickEvent(event)

    def mouseReleaseEvent(self,event):
        super().mouseReleaseEvent(event)
        self.resizing = False
        if self.last_size:
            index,pixels = self.last_size
            self.last_size = None
            self.view.editor.perform(lambda:self.save_size(index,pixels))

    def save_size(self,index,pixels):
        from wallfice.sheets.appearance import resize_section
        e = self.view.editor
        _,name,addr = e.current()
        axis = 'col' if self.orientation()==Qt.Horizontal else 'row'
        pixels /= getattr(self.view.model(),'view_scale',1)
        size = min(255,max(0.1,(pixels-15)/7)) if axis=='col' else min(409,max(1,pixels*.75))
        scroll = self.view.verticalScrollBar().value(),self.view.horizontalScrollBar().value()
        e.commit_bar()
        result = resize_section(e.book,name,axis,index+1,round(size,3))
        e.book.replace_package(result)
        e.rebuild(e.draft)
        e.focus_cell(name,addr)
        view = e.current()[0]
        view.verticalScrollBar().setValue(scroll[0])
        view.horizontalScrollBar().setValue(scroll[1])
        e.changed()
