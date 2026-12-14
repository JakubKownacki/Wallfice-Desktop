"""Reference picking while entering a formula in the sheet or formula bar."""
import re
from PySide6.QtCore import Qt,QEvent,QObject,QTimer
from PySide6.QtGui import QPen,QColor
from openpyxl.utils import get_column_letter,range_boundaries

REF=re.compile(r'(?<![\w.!])\$?[A-Za-z]{1,3}\$?[1-9]\d*(?::\$?[A-Za-z]{1,3}\$?[1-9]\d*)?(?![\w.(])')
COLORS=['#2464ca','#db6b28','#863fba','#008b86','#bf327a']

def highlight(view,painter):
    e=view.editor
    if not getattr(e,'pending_bar',None) or not e.formula.text().startswith('='):return
    text=re.sub(r'"(?:[^"]|"")*"',' ',e.formula.text())
    for i,match in enumerate(REF.finditer(text)):
        if i>=32:break
        l,t,r,b=range_boundaries(match[0].replace('$','').upper())
        if l>view.model().columnCount() or t>view.model().rowCount():continue
        rect=view.outline((t,l,min(b,view.model().rowCount()),min(r,view.model().columnCount()))).adjusted(1,1,-1,-1)
        color=QColor(COLORS[i%len(COLORS)])
        painter.setPen(QPen(color,2));painter.drawRect(rect);color.setAlpha(23);painter.fillRect(rect,color)

def typing(view):
    e=getattr(view,'editor',None) or view.base.editor
    e.formula.setFocus();e.formula.selectAll();e.formula.insert('=')

class Picker(QObject):
    def __init__(self,e):
        super().__init__(e)
        self.e=e;self.drag=None;self.guard=False
        e.formula.installEventFilter(self)
        e.formula.textChanged.connect(self.repaint)
    def repaint(self,*_):
        if hasattr(self.e,'tabs') and self.e.tabs.currentWidget():
            view=self.e.tabs.currentWidget()
            view.viewport().update()
    def finish(self):
        self.drag=None;self.guard=False;self.repaint()
    def ready(self):
        e=self.e;line=e.formula
        if not e.pending_bar or not line.text().startswith('='):return False
        end=line.selectionStart() if line.hasSelectedText() else line.cursorPosition()
        prefix=line.text()[:end].rstrip()
        return prefix.count('"')%2==0 and bool(prefix) and (prefix[-1] in '=+-*/^&:;(<>' or line.hasSelectedText())
    def delayed(self):
        if self.guard and not self.e.formula.hasFocus() and self.drag is None:
            self.guard=False;self.e.perform(self.e.commit_bar)
    def eventFilter(self,obj,ev):
        ty=ev.type();e=self.e;line=e.formula
        if obj is line:
            if ty==QEvent.FocusOut and ev.reason()==Qt.MouseFocusReason and self.ready():
                self.guard=True;QTimer.singleShot(0,self.delayed)
                return True
            if ty==QEvent.KeyPress and ev.key()==Qt.Key_Escape:
                e.pending_bar=None;self.finish();e.update_bar();e.current()[0].setFocus();return True
            return False
        if ty not in (QEvent.MouseButtonPress,QEvent.MouseMove,QEvent.MouseButtonRelease):return False
        if ty==QEvent.MouseButtonPress:
            if ev.button()!=Qt.LeftButton or not self.ready():return False
            view=obj.parentWidget();idx=view.indexAt(ev.position().toPoint())
            if not idx.isValid():return False
            self.guard=False;line.setFocus()
            at=line.selectionStart() if line.hasSelectedText() else line.cursorPosition()
            end=at+len(line.selectedText())
            self.drag=(idx.row(),idx.column(),line.text()[:at],line.text()[end:])
        if self.drag is None:return False
        row,col,prefix,suffix=self.drag;view=obj.parentWidget();idx=view.indexAt(ev.position().toPoint())
        if idx.isValid():
            def addr(i,j):return get_column_letter(j+1)+str(i+1)
            ref=addr(min(row,idx.row()),min(col,idx.column()))
            if row!=idx.row() or col!=idx.column():ref+=':'+addr(max(row,idx.row()),max(col,idx.column()))
            text=prefix+ref+suffix
            line.setText(text);line.setCursorPosition(len(prefix)+len(ref))
            e.bar_edited(text);view.viewport().update()
        if ty==QEvent.MouseButtonRelease:
            self.drag=None;line.setFocus()
        ev.accept();return True

