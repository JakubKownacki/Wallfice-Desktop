from PySide6.QtCore import Qt
from PySide6.QtGui import QPainter, QColor, QFont
from PySide6.QtWidgets import QWidget


class Ruler(QWidget):
    """Show centimetres from the left text margin in the editing pane."""
    def __init__(self,parent):
        super().__init__(parent)
        self.setFixedHeight(21)
        self.setAccessibleName("Linijka w centymetrach")
        self.page_width, self.left, self.right = 794,96,96

    def paintEvent(self,event):
        scale=min(1,self.width()/self.page_width)
        left,right=self.left*scale,self.width()-self.right*scale
        painter=QPainter(self)
        painter.fillRect(self.rect(),QColor("#dce3eb"))
        painter.fillRect(round(left),0,max(0,round(right-left)),self.height(),QColor("#f9fbfd"))
        painter.setFont(QFont("Segoe UI",7))
        painter.setPen(QColor("#647387"))
        step=96/2.54*scale/2
        n=0
        while left+n*step<right:
            x=round(left+n*step)
            painter.drawLine(x,16,x,20 if n%2 else 13)
            if n%2==0:
                painter.drawText(x+2,11,str(n//2))
            n+=1
        painter.end()
