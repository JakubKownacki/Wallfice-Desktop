"""Small, repeatable Linux workload, not a hardware certification."""
import resource
import tempfile
import time
from io import BytesIO
from pathlib import Path
import json
import os

def usage(start):
    r=resource.getrusage(resource.RUSAGE_SELF)
    return dict(seconds=round(time.perf_counter()-start,3),peak_MiB=round(r.ru_maxrss/1024,1),
                cpu_s=round(r.ru_stime+r.ru_utime,3))

def run(root):
    begin=time.perf_counter()
    os.environ['WALLFICE_HOME']=str(root)
    from PySide6.QtWidgets import QApplication
    from PySide6.QtTest import QTest
    from wallfice.__main__ import open_workspace,Window
    from wallfice.ui import dom
    from wallfice.office import guard
    from wallfice.sheets.book import Book
    from openpyxl import Workbook
    app=QApplication([])
    app.setStyle('Fusion')
    store=open_workspace(root)
    guard.network(root,True)
    p=store.new_project('Próba')
    w=Window(store,dashboard=True,project=p,tabbed=True)
    home=dom.install(w,True)
    w.resize(1366,768)
    w.show()
    app.processEvents()
    assert not w.grab().isNull()
    print('first paint',json.dumps(usage(begin)),flush=True)
    start=time.perf_counter()
    for _ in range(50):
        home.select(6)
        home.start.show_catalog()
        home.start.catalog.search.setText('OCR')
        app.processEvents()
        home.start.catalog.search.clear()
        home.select(1)
        app.processEvents()
    print('50 cycles',json.dumps(usage(start)),flush=True)
    w.close()
    store.db.close()
    book=Workbook(write_only=True)
    page=book.create_sheet('Ceny')
    for i in range(1,10001):
        page.append([i,2,f'=A{i}*B{i}'])
    stream=BytesIO()
    book.save(stream)
    start=time.perf_counter()
    sheet=Book(stream.getvalue())
    value=sum(sheet.value('Ceny','C'+str(i)) for i in range(1,10001))
    assert value==100010000
    print('10000 formulas',value,json.dumps(usage(start)))

if __name__=='__main__':
    with tempfile.TemporaryDirectory() as h:
        run(Path(h))
