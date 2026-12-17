"""Offscreen Qt scan and restore of a synthetic Windows Recycle Bin snapshot."""
from pathlib import Path
import tempfile
import struct
import os
import sys
import time
from unittest.mock import patch

from PySide6.QtWidgets import QApplication,QInputDialog,QFileDialog,QPushButton
from PySide6.QtTest import QTest
from wallfice.ui import rescue


def wait(w):
    end=time.monotonic()+15
    while w.job and time.monotonic()<end:
        QTest.qWait(20)
    assert not w.job,w.state.text()

def check(out,other):
    project=out/'Projekt Dąb i Len'
    with tempfile.TemporaryDirectory() as a,tempfile.TemporaryDirectory(dir=other) as b:
        assert os.stat(a).st_dev!=os.stat(b).st_dev
        data={}
        for i,name in enumerate(('Kosztorys.xlsx','Prezentacja.pptx','Katalog.pdf','Biznesplan.docx','Logo.svg','Logo.png')):
            p=project/name
            if not p.is_file():continue
            data[name]=content=p.read_bytes()
            path='C:\\Pracownia\\'+('Materiały' if i in (1,2,4,5) else 'Finanse')+'\\'+name
            raw=(path+chr(0)).encode("utf-16le")
            suffix=f'{i+123456}'+p.suffix
            (Path(a)/('$I'+suffix)).write_bytes(struct.pack('<QQQI',2,len(content),134103700000000000+i*7800000000,len(raw)//2)+raw)
            (Path(a)/('$R'+suffix)).write_bytes(content)
        assert len(data)==6
        w=rescue.Rescue()
        w.show()
        with patch.object(QInputDialog,'getItem',return_value=('Folder z kopią plików Kosza ($I i $R)',True)),patch.object(QFileDialog,'getExistingDirectory',return_value=a):
            w.trash.click()
            wait(w)
        assert w.table.rowCount()==6, w.state.text()
        w.query.setText('finanse')
        btn=lambda name:next(x for x in w.findChildren(QPushButton) if name==x.text())
        btn('Zaznacz widoczne').click()
        assert {k.title() for k in w.selected()}=={'Biznesplan.docx','Kosztorys.xlsx'}
        w.query.clear()
        QTest.qWait(80)
        assert w.grab().save(str(out/'gallery'/'rescue.webp'),"WEBP",92)
        assert w.grab().save(str(out/'gallery'/'rescue.png'))
        with patch.object(QFileDialog,'getExistingDirectory',return_value=b),patch.object(rescue,'confirm',return_value=True):
            btn('Zapisz na innym dysku').click()
            wait(w)
        assert w.results.isVisible(),w.state.text()
        restored={p.name.split('-',1)[1]:p.read_bytes() for p in w.result_dir.iterdir() if p.name!='Wyniki.jsonl'}
        assert restored=={n:data[n] for n in ('Biznesplan.docx','Kosztorys.xlsx')}
        assert len(list(Path(a).glob('$R*')))==6
        print(w.state.text(),sorted(restored),'6 sources preserved')
        w.close()

if __name__=='__main__':
    app=QApplication([])
    app.setStyle('Fusion')
    check(Path(sys.argv[1]),sys.argv[2])
