"""Click each visible catalog button in a disposable profile. Stop at input boundaries."""
import psutil
from PySide6.QtWidgets import QWidget,QAbstractButton,QSpinBox,QComboBox,QLineEdit,QSlider
from pathlib import Path
import sys,os,json,time,tempfile,traceback
from PySide6.QtCore import Qt,QTimer,QCoreApplication,QEvent
from PySide6.QtWidgets import QDialog,QFileDialog,QApplication
from PySide6.QtTest import QTest
from shiboken6 import isValid
from wallfice.ui.launchpad import ALL
from wallfice.ui.tool_catalog import GROUPS
from wallfice.ui.design import theme
from wallfice.__main__ import open_workspace,Window
from wallfice.ui import dom
from wallfice.office import guard
if sys.argv[1:] not in (['light'],['dark'],['contrast']):
 raise SystemExit("Pass light, dark or contrast")
folder=Path(os.environ.get('WALLFICE_CAPTURE','../evidence'))/sys.argv[1]
folder.mkdir(parents=True,exist_ok=False)
fake=tempfile.TemporaryDirectory()
for var in ['HOME','XDG_CONFIG_HOME','XDG_DATA_HOME','WALLFICE_HOME']:os.environ[var]=fake.name
app=QApplication([]);app.setStyle('Fusion')
store=open_workspace(Path(fake.name)/'profile');guard.network(store.home,True)
p=store.new_project('Pracownia')
w=Window(store,dashboard=True,tabbed=True,project=p);w.office.timer.stop()
h=dom.install(w,True);s=h.start
app.setQuitOnLastWindowClosed(False)
mode={'dark':'Nocny','contrast':'Wysoki kontrast'}.get(sys.argv[1],'Jasny')
theme.apply(h,mode)
assert h.colours==theme.colors(mode)
w.resize(*map(int,os.getenv('WALLFICE_VIEW','1366x768').split('x')));w.show();QTest.qWait(180)
assert guard.offline
def capture(win):
 if not metrics:
  metrics.update(ms=round(1000*(time.monotonic()-started),1),rss=round(proc.memory_info().rss/1048576,1),buttons=sum(b.isVisible() and b.isEnabled() for b in win.findChildren(QAbstractButton)),fields=sum(b.isVisible() for b in win.findChildren(QWidget) if isinstance(b,(QSpinBox,QLineEdit,QSlider,QComboBox))))
 if isinstance(win,QFileDialog):return 'wybór pliku lub folderu'
 name=key+('-'+str(len(shots)) if shots else '')+'.png'
 pixmap=win.grab()
 assert not pixmap.isNull() and pixmap.save(str(folder/name))
 return name
def close_modal():
 modal=app.activeModalWidget()
 if modal and isinstance(modal,QDialog):
  timer.stop()
  try:
   if len(shots)<4:shots.append((type(modal).__name__,capture(modal)))
  finally:
   modal.reject()
   timer.start(90)
def issue(kind,value,tb):
 errors.append(kind.__name__);traceback.print_exception(kind,value,tb)
sys.excepthook=issue
timer=QTimer();timer.timeout.connect(close_modal)
def play(key):
 h.change(True);s.show_catalog()
 cat=s.catalog
 s.assign([])
 cat.scroll.ensureWidgetVisible(cat.buttons[key])
 app.processEvents()
 assert cat.buttons[key].isVisible()
 timer.start(120)
 if os.environ.get('WALLFICE_FILTER'):
  cat.search.setText(ALL[key]);app.processEvents();assert key in cat.visible_keys
 cat.buttons[key].setFocus();app.processEvents()
 global started
 started=time.monotonic()
 cat.buttons[key].click()
 QTest.qWait(70)
 end=time.monotonic()+60
 while getattr(w,'ai_worker',None) is not None and time.monotonic()<end:QTest.qWait(50)
 app.processEvents()
 timer.stop()
 if not shots:
  windows=[win for win in app.topLevelWidgets() if win.isVisible() and win is not w and not win.windowFlags() & Qt.Popup==Qt.Popup]
  view=next((v for v in windows if v.isActiveWindow()),windows[0] if windows else w)
  kind=type(view).__name__
  if view is w:
   if h.isVisible():kind='Home#'+str(h.tabs.currentIndex())+('/catalog' if s.pages.currentWidget() is cat else '')
   else:kind='Project#'+str(w.views.currentIndex())
  shots.append((kind,capture(view)))
 for win in app.topLevelWidgets():
  if isValid(win) and win is not w and win.isVisible():win.hide()
 QCoreApplication.sendPostedEvents(None,QEvent.DeferredDelete)
for i,(group,keys) in enumerate(GROUPS,1):
 for key in keys:
  print('START',key,flush=True)
  shots=[];errors=[];metrics={};started=time.monotonic();proc=psutil.Process()
  try:play(key)
  except Exception as exc:issue(type(exc),exc,exc.__traceback__)
  finally:timer.stop()
  out=dict(key=key,title=ALL[key],views=shots,errors=errors,**metrics)
  (folder/(key+'.json')).write_text(json.dumps(out,ensure_ascii=False))
  print('END',key,shots,errors,flush=True)
w.hide();assert guard.offline;store.db.close()

outcomes = {f.stem:json.loads(f.read_text()) for f in folder.glob("*.json")}
assert set(outcomes) == set(ALL)
failures = {k:v['errors'] for k,v in outcomes.items() if v['errors']}
assert not failures, failures
print("Checked",len(outcomes),"catalog entries")
