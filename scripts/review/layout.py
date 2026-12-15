"""Measure Qt logical bounds at a chosen scale, using a disposable offline profile."""
import json
import os
from pathlib import Path
import sys
import tempfile
import time

def run(folder):
    start=time.monotonic()
    folder.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory() as work:
        os.environ['WALLFICE_HOME']=work
        from PySide6.QtWidgets import QApplication
        from PySide6.QtGui import QFont
        from PySide6.QtTest import QTest
        from wallfice.__main__ import open_workspace,Window
        from wallfice.office import guard
        from wallfice.ui import dom
        app=QApplication([])
        app.setStyle('Fusion')
        app.setFont(QFont('Segoe UI',10))
        store=open_workspace(Path(work)/'profile')
        guard.network(store.home,True)
        window=Window(store,dashboard=True,tabbed=True,project=store.new_project('Pracownia'))
        window.office.timer.stop()
        home=dom.install(window,True)
        window.show()
        QTest.qWait(120)
        cat=home.start.catalog
        scale=window.devicePixelRatioF()
        print('start',round(time.monotonic()-start,3),flush=True)
        for width,height in [(1366,768),(1920,1080),(2560,1440),(3840,2160)]:
            w,h=int(width/scale),int(height/scale)
            window.resize(w,h)
            home.select(6)
            QTest.qWait(150)
            label=f'{width}-{int(100*scale)}'
            if not window.grab().save(str(folder/('home-'+label+'.png'))):
                raise OSError('capture')
            home.start.show_catalog()
            QTest.qWait(180)
            print(json.dumps(dict(width=width,height=height,scale=scale,w=w,h=h,
                actual=[window.width(),window.height()],columns=cat.columns,
                viewport=home.scroll.viewport().width(),start=home.start.width(),
                outerX=home.scroll.horizontalScrollBar().maximum(),
                innerX=cat.scroll.horizontalScrollBar().maximum(),
                truncated=[k for k,b in cat.buttons.items() if b.width()<b.sizeHint().width()],
                catalog=[cat.width(),cat.height()])),flush=True)
            if (window.width(),window.height())!=(w,h) or home.scroll.horizontalScrollBar().maximum() or cat.scroll.horizontalScrollBar().maximum():
                raise RuntimeError(f'Niepoprawny układ pulpitu {label}')
            if any(b.width()<b.sizeHint().width() for b in cat.buttons.values()):
                raise RuntimeError(f'Przycięty przycisk {label}')
            if not window.grab().save(str(folder/('tools-'+label+'.png'))):
                raise OSError('capture')
        window.hide()
        store.db.close()

if __name__=='__main__':
    run(Path(sys.argv[1]))
