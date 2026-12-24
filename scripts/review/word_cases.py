"""Use the actual command line in the home window and inspect saved DOCX, PDF and ZIP files."""
from pathlib import Path
import tempfile, os, sys, json, traceback
from unittest.mock import patch
from zipfile import ZipFile
from io import BytesIO
from PySide6.QtCore import Qt,QTimer
from PySide6.QtWidgets import QApplication,QFileDialog,QAbstractButton,QComboBox,QCheckBox,QSlider,QTextBrowser
from PySide6.QtTest import QTest
from wallfice.__main__ import Window,open_workspace
from wallfice.ui import dom,pdf_compare
from wallfice.ui.launchpad import ALL
from wallfice.office import guard
from scripts.windows.demo_data import sample_pdf
from docx import Document
from pypdf import PdfReader
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'tests'))
from test_release_documents import template,app

def run(out):
    app.setStyle('Fusion')
    out.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory() as tmp:
        os.environ['WALLFICE_HOME']=tmp
        db=open_workspace(Path(tmp)/'profile')
        guard.network(db.home,True)
        w=Window(db,dashboard=True,tabbed=True,project=db.new_project('Pracownia'))
        w.office.timer.stop()
        h=dom.install(w,True);w.resize(1092,614);w.show();QTest.qWait(120)
        scripts=[];errors=[]
        def click(dialog,name):
            b=next(b for b in dialog.findChildren(QAbstractButton) if name in b.text())
            assert b.isVisible() and b.isEnabled(),name
            QTest.mouseClick(b,Qt.LeftButton)
        def drive():
            d=app.activeModalWidget()
            try:
                assert d,'no dialog'
                key=scripts.pop(0)
                print(key,d.windowTitle(),d.frameGeometry(),flush=True)
                assert d.screen().availableGeometry().contains(d.frameGeometry()),d.frameGeometry()
                if key=='merge':
                    d.findChild(QComboBox).setCurrentText('Pierwsza')
                    next(b for b in d.findChildren(QCheckBox) if 'PDF' in b.text()).setChecked(True)
                if key=='pdf':
                    mode=d.findChild(QComboBox)
                    for i in [0,1,2]:
                        mode.setCurrentIndex(i)
                        d.findChild(QSlider).setValue(45+30*i)
                        QTest.qWait(220)
                        d.grab().save(str(out/f'pdf-{i}.png'))
                if key=='help':
                    view=d.findChild(QTextBrowser)
                    assert 'Pisma seryjne' in view.toPlainText()
                    from PySide6.QtCore import QUrl
                    view.anchorClicked.emit(QUrl('Poczta.md'))
                    assert 'EML' in view.toPlainText()
                d.grab().save(str(out/f'{key}.png'))
                if scripts:QTimer.singleShot(170,drive)
                if key=='merge':click(d,'Sprawdź pisma')
                if key=='preview':click(d,'Zatwierdź i przygotuj ZIP')
                if key=='diff':click(d,'Zapisz raport DOCX');click(d,'Zamknij')
                if key in ['pdf','help']:click(d,'Zamknij')
            except BaseException:
                traceback.print_exc()
                errors.append('dialog error')
                if d:d.reject()
                QTimer.singleShot(150,lambda:app.activeModalWidget() and app.activeModalWidget().reject())
        def command(key,paths,target,steps):
            h.start.assign(paths)
            h.search.setText("AI: "+ALL[key])
            scripts.extend(steps)
            with patch.object(QFileDialog,'getSaveFileName',return_value=(str(target),'')):
                QTimer.singleShot(200,drive)
                h.start.go()
                for _ in range(240):
                    if target.is_file() or errors:break
                    QTest.qWait(30)
            assert target.is_file() and not scripts and not errors,(scripts,errors,target)
        doc,sheet=template(out)
        letters=out/'Pisma.zip'
        command('letters',[doc,sheet],letters,['merge','preview'])
        with ZipFile(letters) as z:
            p=Document(BytesIO(z.read('Pismo-001.docx')))
            assert p.paragraphs[0].text=='Do Firma A'
            assert p.sections[1].footer.paragraphs[0].text=='Dla Firma A'
            assert p.sections[0].header.tables[0].cell(0,0).text=='Kod 00012'
            pdf=PdfReader(BytesIO(z.read('Pismo-001.pdf')))
            assert 'Firma A' in ' '.join(' '.join(t.extract_text().split()) for t in pdf.pages)
        versions=[]
        for n in (7,21):
            p=Document()
            p.add_paragraph('Umowa')
            p.sections[0].header.paragraphs[0].text=f'Termin {n} dni'
            versions.append(out/f'umowa-{n}.docx')
            p.save(versions[-1])
        target=out/'Porownanie.docx'
        command('versions_doc',versions,target,['diff'])
        with ZipFile(target) as z:
            report=z.read('word/document.xml').decode()
            assert '7 dni' in report and '21 dni' in report
        f=out/'Drugi.pdf';f.write_bytes(sample_pdf('B'))
        scripts.append('pdf');QTimer.singleShot(450,drive)
        pdf_compare.compare(w,f,sample_pdf('A'))
        scripts.append('help');QTimer.singleShot(240,drive)
        w.activateWindow();QTest.qWait(90);QTest.keyClick(w,Qt.Key_F1);QTest.qWait(300)
        assert not scripts and not errors,(scripts,errors)
        print('OK')
        w.hide();db.db.close()
if __name__=='__main__':run(Path(sys.argv[1]).resolve())
