"""Rebuild release resources from the same vector used in the Qt shell."""
from pathlib import Path
from PySide6.QtCore import Qt, QRectF
from PySide6.QtGui import QPixmap, QPainter, QColor
from PySide6.QtWidgets import QApplication
from wallfice.ui.design.icons import monogram, brand
from PIL import Image
import tempfile

root=Path(__file__).resolve().parents[2]/'src/wallfice/resources'
if __name__ == '__main__':
    app=QApplication([])
    pm=QPixmap(512,512)
    pm.fill(Qt.transparent)
    p=QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setBrush(QColor('#effbfc'))
    p.setPen(Qt.NoPen)
    p.drawRoundedRect(QRectF(0,0,512,512),120,120)
    p.translate(42,81)
    p.scale(7,7)
    monogram(p)
    p.end()
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/'mark.png'
        assert pm.save(str(path))
        with Image.open(path) as art:
            art.save(root/'wallfice.ico',sizes=[(x,x) for x in (16,20,24,32,40,48,64,96,128,256)])
    assert brand().copy(0,0,384,100).save(str(root/'wallfice-logo.png'))
