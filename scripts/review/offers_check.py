"""Check the real local GGUF, saved review, three sources and reopened exports."""
from pathlib import Path
import tempfile
import threading
import time
import sys
import os
import json

from PySide6.QtWidgets import QApplication, QTextBrowser
from PySide6.QtCore import QTimer
from PySide6.QtTest import QTest
from docx import Document
from openpyxl import load_workbook
from wallfice.__main__ import open_workspace, Window
from wallfice.ui import dom
from wallfice.ui.comparison import Review, analyze, apply_review, snapshot, Server
from wallfice.ui.window import export_word, export_project, ranking
from wallfice.office import guard


def check(binary, model, root, cache=None):
    out = root/'Oferty'
    out.mkdir(exist_ok=True)
    (root/'gallery').mkdir(exist_ok=True)
    start = time.monotonic()
    def log(msg):
        print(round(time.monotonic()-start,1),msg,flush=True)
    def grab(dialog, name):
        dialog.show()
        QTest.qWait(240)
        assert dialog.grab().save(str(root/'gallery'/(name+'.png')))
    with tempfile.TemporaryDirectory() as temp:
        os.environ['WALLFICE_HOME']=temp
        store=open_workspace(Path(temp)/'profile')
        guard.network(store.home,True)
        pid=store.new_project('Pracownia · porównanie pakietów')
        for f in sorted(Path('examples/offers').glob('Oferta_?.pdf')):
            store.import_path(pid,f)
        docs=[store.source(d['id']) for d in store.sources(pid)]
        assert len(docs)==3
        base=snapshot(store,pid)
        prompt='Porównaj ceny ofert na rok. Podaj cenę, walutę, okres i rodzaj podatku. Nie zgaduj brakującego okresu.'
        if cache:
            result=json.loads(cache.read_text(encoding='utf-8'))
            log('Ponowna kontrola zapisanego wyniku')
        else:
            cancel=threading.Event()
            with Server(model,cancel,log,binary=binary) as engine:
                result=analyze(engine,prompt,docs,cancel,log)
            (out/'Odczyt.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
        log(result['reports'])
        log([(f.get('key'),f['field'],f['value']) for f in result['offers']])
        w=Window(store,dashboard=True,tabbed=True,project=pid)
        w.office.timer.stop()
        dom.install(w,True)
        w.resize(1536,864)
        dlg=Review(w,result,docs,base)
        dlg.resize(1100,700)
        grab(dlg,'compare')
        chosen,overrides,cols=dlg.selection()
        dlg.hide()
        assert not overrides
        apply_review(store,pid,chosen['offers'],cols,base,{s['id'] for s in docs},
                     overrides,chosen['requests'],chosen['dates'],result['reports'],prompt)
        w.refresh()
        def report():
            d=QApplication.activeModalWidget()
            if d:
                grab(d,'comparison-result')
                log(d.findChild(QTextBrowser).toPlainText())
                d.accept()
        QTimer.singleShot(150,report)
        w.comparison_report()
        rows=w.rows
        log(ranking(rows))
        log([(r.get('key'),r.get('price'),r.get('period')) for r in rows])
        sources=w.export_sources()
        args=('Oferty na pakiet',rows,sources,store.unit(pid))
        columns=store.comparison_options(pid).get('columns')
        file=out/'Zestawienie'
        export_word(str(file.with_suffix('.docx')),*args,columns)
        export_project(str(file.with_suffix('.xlsx')),*args,store.reminders(pid),columns)
        doc=Document(file.with_suffix('.docx'))
        text='\n'.join(cell.text for t in doc.tables for row in t.rows for cell in row.cells)
        book=load_workbook(file.with_suffix('.xlsx'))
        cells='\n'.join(str(c.value) for ws in book for row in ws for c in row)
        book.close()
        for code in ('A-17','B-17','C-17'):
            assert code in text and code in cells,code
        log('DOCX XLSX reopen, A-17 B-17 C-17 OK')
        assert all(r['total']==r['done'] and not r['unread'] for r in result['reports'])
        prices={f['key']:float(f['value']) for f in result['offers'] if f['field']=='price'}
        assert prices=={'A-17':1200,'B-17':110,'C-17':920}, prices
        assert not any(f['key']=='C-17' and f['field']=='period' for f in result['offers'])
        log('3 prices and missing C period OK')
        store.db.close()


if __name__=='__main__':
    app=QApplication([])
    app.setStyle('Fusion')
    check(*(Path(x).resolve() for x in sys.argv[1:]))
