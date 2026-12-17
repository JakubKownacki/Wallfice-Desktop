from datetime import date,timedelta
from pathlib import Path
import tempfile,os,json,sys
from PySide6.QtWidgets import QApplication
from PySide6.QtTest import QTest
from PySide6.QtGui import QFont
from wallfice.__main__ import open_workspace,Window
from wallfice.ui import dom
from wallfice.ui.design import theme,library
from wallfice.ui.design.project import ProjectDialog
from wallfice.ui.design.media import Media
from wallfice.office import guard,planner
from scripts.review.pack_check import NAME,PLAN,ROWS
root=Path(sys.argv[1]).resolve()
out=root/'gallery'
out.mkdir(exist_ok=True)
project=root/'Projekt Dąb i Len'
app=QApplication([])
app.setStyle("Fusion")
app.setFont(QFont("Segoe UI",10))
def pic(d,n):
 d.show();QTest.qWait(385)
 im=d.grab()
 assert im.save(str(out/(n+'.png')))
 assert im.save(str(out/(n+'.webp')),"WEBP",91)
 print(n,im.size(),flush=True)
with tempfile.TemporaryDirectory() as temp:
 os.environ['WALLFICE_HOME']=temp
 store=open_workspace(Path(temp)/'profile')
 guard.network(store.home,True)
 pid=store.new_project("Moje dokumenty")
 w=Window(store,dashboard=True,tabbed=True,project=pid)
 w.office.timer.stop()
 h=dom.install(w,True)
 w.resize(1536,864);w.show();h.select(6)
 for i,(name,at) in enumerate([("Pomiar w pracowni","14:30"),("Zatwierdź wycenę","10:00"),("Odbiór zamówienia","15:00")]):
  planner.put(store.db,name,"Spotkanie",(date.today()+timedelta(days=i)).isoformat(),at,0,body="Dąb i Len")
 for f in ["Prezentacja.pptx","Kosztorys.xlsx","Biznesplan.docx"]:library.remember(store,pid,project/f)
 h.start.dashboard.refresh()
 pic(w,"desk")
 theme.apply(h,"Nocny");pic(w,"night")
 assert (out/"night.png").read_bytes() != (out/"desk.png").read_bytes()
 theme.apply(h,"Wysoki kontrast");pic(w,"contrast")
 theme.apply(h,"Systemowy");pic(w,"system")
 theme.apply(h,"Jasny")
 h.start.show_catalog();pic(w,"tools")
 dialog = ProjectDialog(w,w,"Utwórz kompletny projekt firmy")
 dialog.name.setText(NAME)
 dialog.plan.setPlainText(PLAN)
 dialog.table.setRowCount(0)
 for r in ROWS:dialog.add(r)
 dialog.resize(870,864)
 pic(dialog,"project-form")
 dialog.hide()
 for f in ["Biznesplan.docx","Kosztorys.xlsx","Prezentacja.pptx","Katalog.pdf"]:
  h.change(True,False)
  h.editor(project/f)
  print(type(w.views.currentWidget()).__name__)
  pic(w,Path(f).suffix[1:])
 w.hide()
 d=Media(None,Path("examples/Napisy/polski.mp4"),"Zrób mi napisy po polsku, angielsku i hiszpańsku.")
 d.resize(980,710)
 pic(d,"media")
 rows=json.loads((root/'Napisy – polski/Transkrypcja.json').read_text())['rows']
 d.review("pl",rows,['pl','en','es'])
 d.table.selectRow(1);d.split();d.join()
 d.tabs.setCurrentIndex(1)
 pic(d,"subs")
 d.voice.setCurrentIndex(2);d.movie.setChecked(True);d.docs.setChecked(True);d.soft.setChecked(True)
 d.tabs.setCurrentIndex(2)
 pic(d,"export")
 d.hide()
 from PySide6.QtCore import QTimer
 from wallfice.ui import timeline, maildesk, agenda
 w.show()
 h.change(True)
 def capture_library():
  dlg=QApplication.activeModalWidget()
  if dlg:
   dlg.resize(1000,620)
   pic(dlg,'files')
   dlg.reject()
 QTimer.singleShot(200,capture_library)
 h.routes[1][0].click()
 h.routes[9][0].click()
 pic(w,'prefs')
 h.routes[2][0].click()
 pic(w,'projects')
 h.change(True)
 for path in sorted(Path('examples/Sprawa-LT-4').iterdir()):
  if path.suffix.lower()=='.eml':
   store.import_path(pid,path)
 w.refresh()
 mail=maildesk.Desk(w.office)
 mail.resize(1100,704)
 pic(mail,'mail')
 mail.hide()
 cal=agenda.Agenda(h.start)
 cal.resize(1070,708)
 pic(cal,'calendar')
 cal.hide()
 movie=timeline.Movie(h.start,[Path('examples/Napisy/polski.mp4').resolve()])
 movie.resize(1300,810)
 movie.show()
 QTest.qWait(900)
 pic(movie,'film')
 movie.stop()
 movie.timer.stop()
 movie.hide()
 h.change(False,False)
 w.office.estimate_demo()
 QTest.qWait(950)
 pic(w,'estimate')
 w.hide()
 store.db.close()
