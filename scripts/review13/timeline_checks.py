from pathlib import Path
import tempfile,os
from wallfice.__main__ import open_workspace,Window
from wallfice.office import hub,film_layers
from wallfice.ui import dom
from wallfice.ui.design.media import Media
from wallfice.ui.easy_start import Guide
from wallfice.ui.timeline import Movie
from PySide6.QtWidgets import QApplication,QPushButton,QFileDialog,QInputDialog,QMessageBox
from PySide6.QtTest import QTest
from PySide6.QtCore import QTimer,QPoint,Qt
from PIL import Image,ImageDraw
from unittest.mock import patch
app=QApplication([])
def dismiss():
 box=app.activeModalWidget()
 if isinstance(box,QMessageBox):
    print('WARN',box.text());box.reject()
watch=QTimer(app);watch.timeout.connect(dismiss);watch.start(500)
with tempfile.TemporaryDirectory() as tmp:
 base=Path(tmp);store=open_workspace(base/'p');p=store.new_project('Test')
 w=Window(store,dashboard=True,tabbed=True,project=p)
 w.office.timer.stop();h=dom.install(w,True);s=h.start
 w.resize(1366,768);w.show();app.processEvents()
 guide=Guide(s)
 for command in ['podpisz PDF','odnów stare zdjęcie','usuń osobę ze zdjęcia','wyczyść głos','przetłumacz Worda','dodaj logo do filmu','wydrukuj broszurę','zwiększ rozdzielczość fotografii','pokoloruj zdjęcie','połącz klipy']:
    guide.search.setText(command);guide.refresh();app.processEvents()
    print(command,guide.key,guide.local_action,guide.command())
    assert guide.key=='local_action' and guide.command()==command
 guide.hide()
 src=Path('examples/Napisy/polski.mp4').absolute()
 m=Movie(w,[src]);m.show();QTest.qWait(120);m.end.setValue(2.)
 QTest.qWait(850);assert m.keep()
 m.reject();m=Movie(w,[src]);m.resume();assert m.items()[0]['end']==2
 print('OK clip recovery')
 m.dirty=False;m.hide()
 d=Media(w,src);d.resize(1090,710);d.show()
 f=base/'napisy.srt';f.write_text('1\n00:00:00,300 --> 00:00:02,800\nDzień dobry!\n\n2\n00:00:03,000 --> 00:00:05,100\nTest filmu',encoding='utf8')
 with patch.object(QFileDialog,'getOpenFileName',return_value=(str(f),'')):d.tools.srt()
 assert d.read()[0]['pl']=='Dzień dobry!'
 d.dubbing.setChecked(True);app.processEvents()
 st=d.strip;st.snap.setChecked(False)
 from wallfice.ui.design.film_controls import H
 def drag(lane,x,y):
    a=QPoint(round(x*st.width()/6583),lane*H+H//2);b=QPoint(round(y*st.width()/6583),lane*H+H//2)
    QTest.mousePress(st,Qt.LeftButton,pos=a);QTest.mouseMove(st,b,10);QTest.mouseRelease(st,Qt.LeftButton,pos=b);QTest.qWait(70)
 drag(1,2770,2340)
 print(d.read());assert d.read()[0]['dub_time'][1]<2500 and d.read()[0]['b']==2800
 d.seek(1200);d.split();assert len(d.read())==3;d.join();assert len(d.read())==2
 st.change_zoom(4);assert st.zoom==4;st.change_zoom(.25)
 im=Image.new('RGB',(310,220),'white');ImageDraw.Draw(im).rectangle((50,20,280,190),fill='#156a8f')
 d.seek(230);d.tools.add_layer(png=film_layers.encode(im))
 drag(4,1400,2100)
 assert d.tools.layers[0]['a']>850
 d.tools.retouch()
 rt=d.tools.editor;QTest.qWait(80);rt.apply(('cut',['edge',30,None]))
 if os.getenv('WALLFICE_CAPTURE'):rt.grab().save(os.environ['WALLFICE_CAPTURE']+'/retouch.png')
 next(b for b in rt.findChildren(QPushButton) if b.text()=='Użyj w filmie').click()
 assert film_layers.bitmap(d.tools.layers[0]['png']).getpixel((0,0))[3]==0
 print('OK graphic transfer and editing')
 d.remember_cues();d.reject()
 d2=Media(w,src);d2.tools.resume()
 assert d.read()==d2.read() and d.tools.layers==d2.tools.layers
 with patch.object(QInputDialog,'getItem',return_value=('Angielski',True)):d2.tools.translate()
 print('Translation',d2.read())
 assert d2.read()[0]['en']!=d2.read()[0]['pl']
 d2.restore_cues(False);assert 'en' not in d2.read()[0]
 d2.restore_cues(True);assert 'en' in d2.read()[0]
 d2.hide();w.hide()
 print('OK subtitle translation and undo')
