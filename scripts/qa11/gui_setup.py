from wallfice.__main__ import *
from wallfice.ui import dom
from wallfice.office import guard
from PySide6.QtTest import QTest
from PySide6.QtCore import Qt
from PIL import Image
import tempfile
from pathlib import Path
out=Path(__file__).parent
tmp=tempfile.TemporaryDirectory()
app=QApplication([]);app.setStyle('Fusion');app.setFont(QFont("Segoe UI", 10))
store=open_workspace(Path(tmp.name)/'profile');guard.network(store.home,True)
w=Window(store,dashboard=True,project=store.new_project('Test'),tabbed=True)
h=dom.install(w,True);w.resize(1440,900);w.show();QTest.qWait(150)
def shot(win,name):
 win.show();QTest.qWait(180);print(name,win.size(),win.minimumSizeHint())
 win.grab().save(str(out/(name+'-full.png')))
 im=Image.open(out/(name+'-full.png'));im.thumbnail((800,550));im.save(out/(name+'.png'))
