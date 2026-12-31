"""Edycja tekstu w obszarze slajdu. Bez osobnego okna i zapisu do pliku źródłowego."""
from PySide6.QtCore import Qt, QEvent, QTimer
from PySide6.QtGui import QFont, QTextCursor
from PySide6.QtWidgets import QTextEdit, QFrame
from pptx.enum.text import MSO_ANCHOR
from .slides import rect, font_data
from .slide_studio import text_document


class Inline(QTextEdit):
    def __init__(self, editor):
        super().__init__(editor.canvas)
        self.e = editor
        self.obj = editor.shape
        self.before = editor.draft.data
        self.saved = False
        self.busy = False
        self.setObjectName("tekstSlajdu")
        self.setAccessibleName(self.obj.name or "Tekst na slajdzie")
        self.setAcceptRichText(False)
        self.setFrameShape(QFrame.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.viewport().setAutoFillBackground(False)
        family, size, bold, color = font_data(self.obj)
        self.setStyleSheet("QTextEdit#tekstSlajdu{background:transparent;border:0;padding:0;margin:0;"
                           "selection-background-color:#175c98;selection-color:white;color:"+color.name()+"}")
        self.setPlaceholderText("Wpisz tytuł" if self.obj.name == "Tytuł" else "Wpisz tekst")
        self.z = editor.canvas.transform()[1]
        font=QFont(family)
        font.setPixelSize(max(1, round(size*self.z)))
        font.setBold(bold)
        self.setFont(font)
        self.document().setDefaultFont(font)
        self.setLineWrapMode(QTextEdit.LineWrapMode.NoWrap if self.obj.text_frame.word_wrap is False else QTextEdit.LineWrapMode.WidgetWidth)
        text_document(self.document(), self.obj, self.area().width()*self.z, self.z)
        self.document().clearUndoRedoStacks()
        self.original = self.last = self.value()
        self.textChanged.connect(self.place)

    def area(self):
        f=self.obj.text_frame
        return rect(self.obj).adjusted(f.margin_left.pt,f.margin_top.pt,-f.margin_right.pt,-f.margin_bottom.pt)

    def value(self):
        return self.document().toRawText().replace('\u2029','\n').replace('\u2028','\v')

    def begin(self):
        self.e.canvas.editing_id=self.obj.shape_id
        self.place()
        self.show()
        if not self.original:
            family,sz,bold,color=font_data(self.obj)
            font=QFont(family)
            font.setPixelSize(max(1,round(sz*self.z)))
            font.setBold(bold)
            self.setCurrentFont(font)
            self.setTextColor(color)
        self.setFocus()
        if self.original:self.moveCursor(QTextCursor.End)
        self.e.canvas.update()
        self.e.note.setText("Kliknij poza tekstem, aby zakończyć   ·   Esc anuluje zmianę")

    def place(self):
        origin,z=self.e.canvas.transform()
        r=self.area()
        if z!=self.z:
            self.setZoomRatio(z/self.z)
            self.z=z
        width=max(24,round(r.width()*z))
        self.document().setTextWidth(width)
        height=max(self.fontMetrics().height(),int(self.document().size().height()+1))
        anchor=self.obj.text_frame.vertical_anchor
        shift=max(0,r.height()*z-height)
        top=0 if anchor==MSO_ANCHOR.TOP else shift if anchor==MSO_ANCHOR.BOTTOM else shift/2
        self.setGeometry(round(origin.x()+z*r.x()),round(origin.y()+z*r.y()+top),width,
                         min(height+3,max(self.fontMetrics().height()+3,round(r.height()*z))))
        self.ensureCursorVisible()

    def setZoomRatio(self,ratio):
        # Reflow the visible text without replacing the document or losing Qt's undo chain.
        self.blockSignals(True)
        try:
            cursor=self.textCursor()
            cursor.beginEditBlock()
            block=self.document().begin()
            spans=[]
            while block.isValid():
                it=block.begin()
                while not it.atEnd():
                    part=it.fragment()
                    if part.isValid():spans.append((part.position(),part.length(),part.charFormat()))
                    it+=1
                block=block.next()
            for start,n,fmt in spans:
                font=fmt.font()
                if font.pixelSize()<=0:continue
                font.setPixelSize(max(1,round(font.pixelSize()*ratio)))
                fmt.setFont(font)
                cursor.setPosition(start)
                cursor.setPosition(start+n,QTextCursor.KeepAnchor)
                cursor.setCharFormat(fmt)
            cursor.endEditBlock()
            font=self.font()
            font.setPixelSize(max(1,round(font.pixelSize()*ratio)))
            self.setFont(font)
        finally:self.blockSignals(False)

    def checkpoint(self):
        value=self.value()
        if value==self.last:return
        draft=self.e.draft
        self.e.replace(value,quiet=True)
        if self.saved and len(draft.undo_stack)>1 and draft.undo_stack[-2] is self.before:
            draft.undo_stack.pop()
        self.saved=True
        self.last=value
        self.e.note.setText("Zapisano w Wallfice   ·   Esc anuluje zmianę")

    def finish(self,cancel=False):
        if self.e.typing is not self or self.busy:return
        self.busy=True
        try:
            if not cancel:self.checkpoint()
            if self.saved and (cancel or self.value()==self.original):
                d=self.e.draft
                d._save(self.before)
                if d.undo_stack and d.undo_stack[-1] is self.before:d.undo_stack.pop()
            self.e.typing=None
            self.e.canvas.editing_id=None
            self.hide()
            self.deleteLater()
            if self.saved:
                selected=self.e.selected
                self.e.refresh(cancel or self.value()==self.original)
                self.e.select(selected)
            self.e.canvas.update()
        except Exception:
            self.busy=False
            raise

    def event(self,event):
        if event.type()==QEvent.ShortcutOverride:
            if event.key() in (Qt.Key_Escape,Qt.Key_Return,Qt.Key_Enter,Qt.Key_Backspace,Qt.Key_Delete,
                               Qt.Key_Left,Qt.Key_Right,Qt.Key_Up,Qt.Key_Down,Qt.Key_Home,Qt.Key_End,
                               Qt.Key_PageUp,Qt.Key_PageDown,Qt.Key_Space) or (
                    event.modifiers() & Qt.ControlModifier and event.key() in
                    (Qt.Key_A,Qt.Key_C,Qt.Key_X,Qt.Key_V,Qt.Key_Z,Qt.Key_Y,Qt.Key_S)):
                event.accept()
                return True
        return super().event(event)

    def keyPressEvent(self,event):
        key=event.key()
        ctrl=event.modifiers() & Qt.ControlModifier
        if key==Qt.Key_Escape or (ctrl and key in (Qt.Key_Enter,Qt.Key_Return,Qt.Key_S)):
            try:
                self.finish(key==Qt.Key_Escape)
                self.e.canvas.setFocus()
                if key==Qt.Key_S:self.e.save_file()
            except Exception as exc:self.e.note.setText(str(exc))
            return
        super().keyPressEvent(event)

    def focusOutEvent(self,event):
        super().focusOutEvent(event)
        if event.reason()!=Qt.PopupFocusReason:
            try:self.finish()
            except Exception as exc:
                self.e.note.setText("Nie zapisano zmian · "+str(exc))
                QTimer.singleShot(0,self,self.setFocus)
