"""Linux / offscreen. Pass a local 1080p MP4, 4s or longer, to measure preview work."""
from time import perf_counter as clock
import os,json,sys,tempfile,resource
from pathlib import Path
with tempfile.TemporaryDirectory() as f:
 os.environ['WALLFICE_HOME']=f
 start=clock()
 from PySide6.QtWidgets import QApplication
 from wallfice.__main__ import open_workspace,Window
 from wallfice.ui import dom
 from wallfice.office import guard
 app=QApplication([]);app.setStyle('Fusion')
 store=open_workspace(Path(f));guard.network(store.home,True)
 project=store.new_project('Test')
 win=Window(store,dashboard=True,tabbed=True,project=project)
 win.office.timer.stop();h=dom.install(win,True);win.resize(1366,768);win.show();app.processEvents();win.grab()
 print('start',round(clock()-start,3),round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,1),[k for k in ('PIL','numpy','av','pypdfium2','docx','pptx','openpyxl','pypdf','xlsxwriter','pdfplumber','ctranslate2') if k in sys.modules],flush=True)
 from wallfice.ui.design.media_preview import Frames
 path=Path(sys.argv[1]).resolve()
 decoder=Frames(); start=clock()
 for i in range(120):
  im=decoder.read(path,i*33)
 print('preview',im.size,round(clock()-start,3))
 start=clock()
 for i in range(200):decoder.read(path,119*33)
 print('same frame',round(clock()-start,3))
 decoder.close()
 from PIL import Image,ImageDraw
 from wallfice.office import retouch
 import numpy as np
 y,x=np.indices((500,800))
 arr=np.uint8(np.where((x//12+y//12)%2,55,180))
 clean=Image.fromarray(arr).convert('RGBA')
 damaged=clean.copy();ImageDraw.Draw(damaged).ellipse((382,232,418,268),'red')
 start=clock();fixed=retouch.mend(damaged,(.096,[(.5,.5)]));print('fill',round(clock()-start,3),abs(np.asarray(fixed,dtype='f')-np.asarray(clean))[230:270,380:420,:3].mean())
 win.hide();store.db.close()
