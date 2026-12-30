"""Integration checks with a real isolated Wallfice profile, no account or external mail."""
from pathlib import Path
import tempfile, os, time, sys, json
from datetime import date,timedelta
from email.parser import BytesParser
from email import policy

def exercise():
    with tempfile.TemporaryDirectory() as tmp:
        base=Path(tmp)
        os.environ.update(WALLFICE_HOME=str(base/'home'))
        os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
        from wallfice.__main__ import open_workspace,Window
        from PySide6.QtWidgets import QApplication,QMenu,QMessageBox,QFileDialog
        from PySide6.QtCore import QTimer
        from wallfice.office import guard,hub,planner,project_links,workshop,transfer
        from wallfice.ui import dom,continue_work,document_editor
        from wallfice.ui.design.library import read_list
        from wallfice.ui.workshop import Studio
        from PIL import Image
        from pptx import Presentation
        from io import BytesIO
        app=QApplication.instance() or QApplication([])
        app.setQuitOnLastWindowClosed(False)
        errors=[]
        def dismiss_errors():
            box=app.activeModalWidget()
            if isinstance(box,QMessageBox):
                if box.windowTitle()!='Zapisano kopię':
                    errors.append(box.text())
                    print('Unexpected dialog',box.text(),flush=True)
                box.reject()
        watchdog=QTimer(app)
        watchdog.timeout.connect(dismiss_errors)
        watchdog.start(400)
        store=open_workspace(base/'profile')
        guard.network(store.home,True)
        p=store.new_project('Pracownia')
        other=store.new_project('Drugi projekt')
        w=Window(store,dashboard=True,tabbed=True,project=p)
        w.office.timer.stop()
        h=dom.install(w,True);s=h.start
        w.resize(1366,768);w.show();app.processEvents()
        out=Path(sys.argv[1]) if len(sys.argv)>1 else None
        if out:out.mkdir(exist_ok=True,parents=True)
        def snap(obj,name):
            app.processEvents()
            if out:obj.grab().save(str(out/(name+'.png')))
        def ready(x):
            until=time.monotonic()+50
            while x.jobs or x.busy or x.timer.isActive():
                app.processEvents();time.sleep(.012)
                assert time.monotonic()<until,x.status.text()
            app.processEvents()
        def export(x):
            ready(x)
            x.export(base);ready(x)
            assert x.last and x.last.is_dir() and x.outputs,x.status.text()
            assert x.further.isVisible() and x.further.width()>=x.further.sizeHint().width()
            return x.outputs[0]
        x=Studio(s,2)
        x.show()
        for k,v in dict(title='Malowanie',client='Pracownia Lato',rate='25',area='40',fee='50',extra='8',vat='23',discount='10').items():
            x.inputs[k].setText(v)
        q=export(x)
        assert q.name=='Wycena.pdf'
        snap(x,'Wycena')
        x.to_order(False);ready(x)
        assert x.paths==[str(q)] and x.inputs['value'].text()=='1516.59'
        x.inputs['deposit'].setText('500')
        x.inputs['contact'].setText('biuro@example.org')
        x.inputs['deadline'].setText((date.today()+timedelta(days=5)).isoformat())
        x.inputs['history'].appendPlainText('Wewnętrzna notatka')
        x.schedule()
        calendar=planner.entries(store.db)
        n=len(calendar)
        when=(date.today()+timedelta(days=7)).isoformat()
        x.inputs['deadline'].setText(when);x.schedule()
        calendar=planner.entries(store.db)
        assert len(calendar)==n and any(r['day']==when and 'Malowanie' in r['title'] for r in calendar)
        x.revisit();ready(x)
        x.to_order(True);ready(x)
        assert len(x.state['orders'])==1 and x.inputs['status'].currentIndex()==1
        assert x.inputs['deposit'].text()=='500' and x.inputs['deadline'].text()==when
        assert 'Wewnętrzna notatka' in x.inputs['history'].toPlainText()
        invoice=export(x);snap(x,'Zlecenie')
        assert len(x.paths)==2 and invoice.name=='Rozliczenie.pdf'
        raw=project_links.eml(invoice,invoice.read_bytes(),'biuro@example.org','Dokument','Pozdrawiam')
        msg=BytesParser(policy=policy.default).parsebytes(raw)
        assert msg['X-Unsent']=='1' and len(list(msg.iter_attachments()))==1
        assert next(msg.iter_attachments()).get_payload(decode=True)==invoice.read_bytes()
        from pypdf import PdfReader
        assert 'Wewnętrzna notatka' not in PdfReader(invoice).pages[0].extract_text()
        assert 'Malowanie' in project_links.script_for(q.name,q.read_bytes(),lambda:False)
        x.reject();app.processEvents()
        print('OK quote -> order -> calendar update -> settlement -> single EML attachment',flush=True)
        x=Studio(s,3);x.show();ready(x)
        assert x.inputs['deposit'].text()=='500' and len(x.paths)==2 and x.list.count()==1
        photo=base/'foto.png'
        Image.new('RGB',(640,480),'#455F64').save(photo)
        x.nav.setCurrentRow(5);x.attach([str(photo)])
        x.inputs['title'].setText('Kolekcja letnia')
        x.inputs['price'].setText('35 zł')
        item=export(x)
        x.forward('ad',item);ready(x)
        assert x.paths==[str(item)] and x.inputs['title'].text()=='Kolekcja letnia'
        advert=export(x);snap(x,'Reklama')
        x.forward('movie',advert);ready(x)
        assert x.paths==[str(advert)] and x.data()['fit'] and x.data()['artwork']
        x.inputs['seconds'].setValue(3);x.words(8)
        x.inputs['speed'].setValue(170);x.words(7);ready(x)
        assert x.data()['read'] and x.data()['speed']==170 and x.data()['title']=='Kolekcja letnia'
        movie=export(x);snap(x,'Film')
        import av
        with av.open(str(movie)) as data:
            assert data.streams.audio and sum(1 for _ in data.decode(video=0))==75
        with av.open(str(movie)) as data:
            assert any(abs(frame.to_ndarray()).max()>.01 for frame in data.decode(audio=0))
        x.reject();app.processEvents()
        assert not read_list(store,other,'files3')
        assert str(movie) in read_list(store,p,'files3') and str(q) in read_list(store,p,'files3')
        s.dashboard.refresh_files();snap(w,'Pulpit')
        print('OK product -> advert -> narrator -> voiced film -> recent files in one project',flush=True)
        from docx import Document
        doc=Document()
        doc.add_heading('Przyroda',0)
        doc.add_paragraph('Wisła jest najdłuższą rzeką w Polsce. Wpada do Morza Bałtyckiego.')
        doc.add_paragraph('Tatry to najwyższe góry w Polsce. Najwyższym szczytem w Polsce są Rysy.')
        buf=BytesIO();doc.save(buf)
        h.change(False,False)
        assert document_editor.show(w.office,'docx',buf.getvalue(),'Przyroda')
        app.processEvents()
        e=w.views.space.active.currentWidget()
        assert e.kind=='docx' and w.views.space.follow.isVisible()
        original=QFileDialog.getExistingDirectory
        QFileDialog.getExistingDirectory=lambda *args,**kwargs:str(base)
        def converted(ext):
            end=time.monotonic()+35
            while getattr(w,'ai_worker',None):
                app.processEvents();time.sleep(.02)
                assert time.monotonic()<end
            app.processEvents()
            assert not errors,errors
            files=list(base.glob('*.'+ext))
            assert len(files)==1,files
            assert str(files[0]) in read_list(store,p,'files3')
            assert not read_list(store,other,'files3')
            return files[0]
        labels=[]
        def inspect_menu():
            popup=app.activePopupWidget()
            if isinstance(popup,QMenu):
                labels.extend(a.text() for a in popup.actions())
                popup.close()
                next(a for a in popup.actions() if a.text()=='Z dokumentu do prezentacji').trigger()
        QTimer.singleShot(100,inspect_menu)
        w.views.space.follow.click()
        assert 'Utwórz fiszki' in labels and 'Przeczytaj lektorem' in labels
        snap(w,'Dokument')
        ppt=converted('pptx')
        assert len(Presentation(str(ppt)).slides)>=2
        continue_work.dispatch(s,p,ppt,'slides_pdf')
        pdf=converted('pdf')
        assert len(PdfReader(pdf).pages)>=2
        QFileDialog.getExistingDirectory=original
        print('OK editor menu -> slides -> saved history -> PDF -> saved history',flush=True)
        w.close();app.processEvents()
        store.db.close()
        store=open_workspace(base/'profile')
        assert str(movie) in read_list(store,p,'files3') and len(json.loads(hub.get(store,p,'atelier13'))['orders'])==1
        store.db.close()
        print('OK full profile reopen',flush=True)

if __name__=='__main__':exercise()
