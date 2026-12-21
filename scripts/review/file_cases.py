"""Supply controlled local inputs to the 35 tools which requested file dialogs in empty profiles."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import site
import sys
import tempfile
import time
import traceback
from unittest.mock import patch
from zipfile import ZipFile
from PySide6.QtCore import QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication,QFileDialog,QDialog,QMessageBox,QProgressDialog
from docx import Document
from pypdf import PdfReader
from PIL import Image,ImageDraw,ImageFont
from openpyxl import load_workbook
import av
from wallfice.__main__ import open_workspace,Window
from wallfice.office import guard
from wallfice.ui import dom
from wallfice.ui.design import theme


def validate(p):
    assert p.exists()
    ext=p.suffix.lower()
    if p.is_dir():
        assert any(p.rglob('*.docx'))
        return 'Folder z DOCX'
    if ext=='.pdf':
        pages=PdfReader(p).pages
        assert pages
        return str(len(pages))+' str. PDF'
    if ext in ('.png','.jpg','.webp','.jpeg'):
        with Image.open(p) as image:
            image.load()
            return str(image.size)+' '+image.format
    if ext=='.docx':
        assert 'Katalog' in ' '.join(x.text for x in Document(p).paragraphs)
    if ext=='.xlsx':
        book=load_workbook(p)
        assert book.sheetnames
        book.close()
    if ext in ('.zip','.docx','.xlsx'):
        with ZipFile(p) as archive:
            assert archive.namelist() and archive.testzip() is None
            return str(len(archive.namelist()))+' wpisów '+ext
    if ext in ('.mp3','.mp4'):
        with av.open(str(p)) as stream:
            assert stream.streams.audio
            if ext=='.mp4':
                assert stream.streams.video
                assert next(stream.decode(video=0)).width>0
            else:
                assert next(stream.decode(audio=0)).samples>0
    assert p.stat().st_size
    return str(p.stat().st_size)+' B '+ext


def run(evidence,tmp):
    dest=evidence/'wejscia'
    dest.mkdir(exist_ok=True)
    # Isolate application preferences without hiding the host's Linux OCR wheel from its worker.
    os.environ['PYTHONPATH']=os.pathsep.join([os.environ['PYTHONPATH'],site.getusersitepackages()])
    for var in ['HOME','WALLFICE_HOME','XDG_CONFIG_HOME','XDG_DATA_HOME']:
        os.environ[var]=str(tmp)
    app=QApplication([])
    app.setStyle('Fusion')
    app.setQuitOnLastWindowClosed(False)
    store=open_workspace(tmp/'profil')
    guard.network(store.home,True)
    p=store.new_project('Pracownia')
    w=Window(store,dashboard=True,tabbed=True,project=p)
    w.office.timer.stop()
    h=dom.install(w,True)
    start=h.start
    theme.apply(h,'Jasny')
    w.resize(1366,768)
    w.show()
    QTest.qWait(120)
    project=evidence/'Projekt Dąb i Len'
    folder=tmp/'Dokumenty'
    folder.mkdir()
    for f in project.iterdir():
        if f.is_file():shutil.copyfile(f,folder/f.name)
    one=folder/'Biznesplan.docx'
    two=folder/'Materiały.docx'
    sheet=folder/'Kosztorys.xlsx'
    pdf=folder/'Katalog.pdf'
    pdf2=Path('examples/Pakiety_biurowe.pdf').resolve()
    pic=folder/'Etykieta.png'
    label=Image.new('RGB',(960,440),'white')
    d=ImageDraw.Draw(label)
    face=ImageFont.truetype('DejaVuSans.ttf',36)
    d.multiline_text((30,30),"Faktura nr 25/2026\nOpis          Sztuki          Cena\nStolik          2            125 PLN\nRazem do zaplaty 250,00 PLN\nTermin platnosci 20.12.2026",fill='#152534',font=face,spacing=15)
    label.save(pic)
    jpg=folder/'Etykieta.jpg'
    label.save(jpg)
    text=folder/'Lista.txt'
    text.write_text('Katalog produktów\nStół i krzesła\nRazem 250 zł',encoding='utf-8')
    data=folder/'Faktura.txt'
    data.write_text('Faktura nr 1\nDo zapłaty 250,00 PLN\nData zakupu 12.12.2026\nTermin płatności 20.12.2026',encoding='utf-8')
    movie=Path('examples/Napisy/polski.mp4').resolve()
    digest=lambda file:hashlib.sha256(file.read_bytes()).hexdigest()
    before={f:digest(f) for f in [*folder.iterdir(),pdf2,movie]}
    cases=dict(open=[one],letters=[one,sheet],versions_doc=[one,two],check=[pic],captions=[movie],
        compare=[pdf,pdf2],mask=[pdf],recover=[one],names=[pic,text],cut=[pic],jpg=[pic],
        png=[jpg],webp=[jpg],merge=[text,data],doc=[pic,jpg],pdf=[pdf,pdf2],mp3=[movie],mp4=[movie],
        zip=[pic,text],unzip=[folder/'Projekt.zip'],pages=[pdf],improve=[pic],scan=[pic,jpg],expense=[],
        bill=[data],returns=[data],receipts=[data],ocr=[pic],picture_table=[pic],send_pack=[pic,text],
        space=[],migrate=[],project_backup=[],project_restore=[],project_folder=[])
    required={f.stem for f in (evidence/'final').glob('*.json') if json.loads(f.read_text())['views'][0][0]=='QFileDialog'}
    assert set(cases)==required
    timer=QTimer()
    def close_modal():
        modal=app.activeModalWidget()
        if not isinstance(modal,QDialog) or isinstance(modal,QProgressDialog):return
        timer.stop()
        try:
            title=modal.windowTitle()
            if isinstance(modal,QMessageBox):title+=' · '+modal.text()
            dialog.append(title)
            if modal.isVisible():modal.grab().save(str(dest/f'{key}-{len(dialog)}.png'))
            modal.reject()
        finally:timer.start(130)
    timer.timeout.connect(close_modal)
    def errors(kind,value,tb):
        failures.append(kind.__name__+' '+str(value))
        traceback.print_exception(kind,value,tb)
    sys.excepthook=errors
    timer.start(140)
    def wait():
        end=time.monotonic()+120
        QTest.qWait(90)
        while getattr(w,'ai_worker',None) and time.monotonic()<end:
            QTest.qWait(50)
        assert not getattr(w,'ai_worker',None)
        QTest.qWait(120)
    for key,files in cases.items():
        dialog=[];failures=[];validation=[]
        print('BEGIN',key,flush=True)
        out=tmp/key
        out.mkdir()
        target=out/'Kopia'
        ext=dict(project_backup='.wallbackup',expense='.xlsx',pages='.zip',improve='.png',scan='.pdf')
        selected=Path(str(target)+ext.get(key,''))
        try:
            h.change(True);start.show_catalog()
            h.files.clear();h.files.destination=out
            h.files.outputs=[]
            h.source.clear()
            start.assign(files)
            with patch.object(QFileDialog,'getSaveFileName',return_value=(str(selected),'')), \
                 patch.object(QFileDialog,'getExistingDirectory',return_value=str(folder)), \
                 patch.object(QFileDialog,'getOpenFileName',return_value=(str(tmp/'project_backup'/'Kopia.wallbackup'),'')), \
                 patch.object(QMessageBox,'question',return_value=QMessageBox.Yes if key=='project_restore' else QMessageBox.No):
                start.catalog.buttons[key].click()
                wait()
                if key in ('cut','jpg','png','webp','merge','doc','pdf','mp3','mp4','zip','unzip'):
                    assert h.files.key==key and h.files.go.isEnabled(), (key,h.files.key)
                    h.files.go.click()
                    wait()
                    assert h.files.outputs
                    validation.extend(validate(f) for f in h.files.outputs)
                if key in ext:validation.append(validate(selected))
                if key in ('recover','ocr'):
                    raw=h.source.toPlainText().strip()
                    assert ('250' in raw and 'Faktura' in raw) if key=='ocr' else 'Dąb' in raw
                    print('READ',raw[:120].replace('\n',' '),flush=True)
                    validation.append(str(len(raw))+' znaków')
                if key=='project_restore':
                    assert any((tmp/'profiles').glob('*/workspace.sqlite')),dialog
                    validation.append('Baza w osobnym profilu')
                assert not any('Brak czytelnej treści' in d or 'Brak tekstu' in d for d in dialog)
                if key=='project_folder':
                    end=time.monotonic()+120
                    while (w.office.job or w.office.index_job) and time.monotonic()<end:
                        QTest.qWait(120)
                    assert not (w.office.job or w.office.index_job)
                    assert store.db.execute("SELECT COUNT(*) FROM office_inputs WHERE project=?", (p,)).fetchone()[0]
                    validation.append("Folder zarejestrowany w bazie")
                if not dialog:
                    w.grab().save(str(dest/f'{key}.png'))
        except Exception as exc:
            errors(type(exc),exc,exc.__traceback__)
        result=dict(key=key,inputs=[p.name for p in files],views=dialog,checked=validation,errors=failures)
        (dest/(key+'.json')).write_text(json.dumps(result,ensure_ascii=False))
        print('END',key,dialog,validation,failures,flush=True)
    timer.stop()
    w.hide()
    w.office.timer.stop()
    assert guard.offline and all(digest(file)==sha for file,sha in before.items())
    print('All sources unchanged')
    assert w.office.stop()
    store.db.close()
    assert not [k for k in cases if json.loads((dest/(k+'.json')).read_text())['errors']]


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:run(Path(sys.argv[1]).resolve(),Path(tmp))
