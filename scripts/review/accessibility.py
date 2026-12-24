"""Measure reachable controls, independently of programmatic button dispatch."""
from pathlib import Path
import tempfile, os, sys, json
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication
from PySide6.QtTest import QTest
from wallfice.__main__ import Window,open_workspace
from wallfice.ui import dom
from wallfice.ui.maildesk import Desk
from wallfice.office import guard

def check(out):
    app=QApplication([])
    app.setStyle('Fusion')
    out.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory() as tmp:
        os.environ['WALLFICE_HOME']=tmp
        db=open_workspace(Path(tmp)/'profile')
        guard.network(db.home,True)
        w=Window(db,dashboard=True,tabbed=True,project=db.new_project('Pracownia'))
        w.office.timer.stop()
        h=dom.install(w,True);w.resize(1092,614);w.show();QTest.qWait(120)
        cat=h.start.catalog
        events=[]
        for scale in [100,160]:
            w.scale_text(60 if scale==160 else 0)
            d=Desk(w.office)
            d.show()
            for tab in range(5):
                d.tabs.setCurrentIndex(tab); QTest.qWait(55)
                events.append(dict(desk=tab,scale=scale,size=[d.frameGeometry().width(),d.frameGeometry().height()]))
                if not tab:d.grab().save(str(out/f'mail-{scale}.png'))
            d.reject()
            for width,height in ([(1366,768),(1092,614),(910,512),(683,384)] if scale==100 else [(1366,768),(1092,614)]):
                w.resize(width,height);h.start.show_catalog();QTest.qWait(130)
                hit=set();seen=set()
                for key,button in cat.buttons.items():
                    cat.scroll.ensureWidgetVisible(button,2,2)
                    app.processEvents()
                    if w.childAt(button.mapTo(w,button.rect().center())) is button:hit.add(key)
                w.activateWindow();cat.search.setFocus();QTest.qWait(50)
                for _ in range(4*len(cat.buttons)):
                    el=app.focusWidget()
                    if not el: break
                    if el in cat.buttons.values() and w.childAt(el.mapTo(w,el.rect().center())) is el:
                        seen.add(el.objectName())
                    if len(seen)==len(cat.buttons):break
                    QTest.keyClick(el,Qt.Key_Tab);app.processEvents()
                first=next(iter(cat.buttons.values()))
                cat.scroll.ensureWidgetVisible(first)
                clicks=[]
                from unittest.mock import patch
                with patch.object(h.start,'run',lambda key,*args:clicks.append(key)):
                    QTest.mouseClick(w.windowHandle(),Qt.LeftButton,pos=first.mapTo(w,first.rect().center()))
                events.append(dict(scale=scale,width=width,height=height,actual=[w.width(),w.height()],
                    outer=h.scroll.verticalScrollBar().maximum(),mouseCenters=len(hit),realClick=clicks,tab=len(seen)))
                print(events[-1],flush=True)
                w.grab().save(str(out/f'catalog-{width}-{scale}.png'))
        (out/'results.json').write_text(json.dumps(events,indent=2))
        w.hide();db.db.close()
if __name__=='__main__':check(Path(sys.argv[1]))
