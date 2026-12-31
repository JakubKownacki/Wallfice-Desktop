"""End-to-end checks for the installed creative tools with local models and real files."""
from pathlib import Path
from io import BytesIO
from tempfile import TemporaryDirectory
import os,json,wave,sys,time

def save(document):
    buf=BytesIO();document.save(buf);return buf.getvalue()

def files(base):
    from PIL import Image,ImageDraw
    from pypdf import PdfReader
    import pypdfium2 as pd
    from docx import Document
    from pptx import Presentation
    from openpyxl import Workbook,load_workbook
    from wallfice.office import paper_tools as paper,project_pack,retouch
    image=Image.new('RGB',(480,250),'#ffedcb')
    image.save(base/'logo.png')
    sign=Image.new('RGB',(200,100),'white')
    ImageDraw.Draw(sign).line((14,62,60,8,90,90,186,45),'navy',5)
    sign.save(base/'sign.png')
    ink=paper.signature(sign)
    assert ink.getchannel('A').getextrema()[0]==0
    sig=BytesIO();ink.save(sig,'PNG')
    page=BytesIO();image.save(page,'PDF')
    signed=paper.pdf_signature(page.getvalue(),0,(10,10,200,105),sig.getvalue())
    with pd.PdfDocument(signed) as f:
        im=f[0].render().to_pil().convert('RGB')
        assert im.getpixel((13,149))[0]>225 and im.getextrema()[0][0]<50
    for mode,n in [('four',1),('poster',4),('book',2)]:
        src=[base/'logo.png']*(1 if mode=='poster' else 3)
        sheets,count=paper.sheets(src,mode,12,True,lambda:False,lambda t:None)
        assert count==n==len(PdfReader(BytesIO(sheets)).pages)
    ImageDraw.Draw(image).ellipse((228,113,252,137),'red')
    final=retouch.render(image,[('mend',(.2,[(.5,.5)]))])
    assert final.getpixel((240,125))[1]>200
    final=retouch.render(final,[('restore',0),('tint',1),('upscale',0)])
    assert final.size==(960,500) and final.getpixel((12,8))[0]!=final.getpixel((12,8))[2]
    print('OK signature alpha + PDF raster, contact sheet, poster, booklet, object removal, restoration and resize')
    text='To jest bardzo dobry dzień.'
    doc=Document();doc.add_heading(text,0);doc.add_picture(str(base/'logo.png'));doc.add_table(rows=1,cols=1).cell(0,0).text=text
    deck=Presentation();deck.slides.add_slide(deck.slide_layouts[0]).shapes.title.text=text
    book=Workbook();book.active['A1']=text;book.active['B1']='=3+2'
    for ob,ext,load in [(doc,'.docx',Document),(book,'.xlsx',load_workbook),(deck,'.pptx',Presentation)]:
        result=paper.translate(save(ob),ext,'pl','en')
        test=load(BytesIO(result))
        if ext=='.docx':
            assert test.inline_shapes
            translated=test.tables[0].cell(0,0).text
        if ext=='.xlsx':
            assert test.active['B1'].value=='=3+2'
            translated=test.active['A1'].value
        if ext=='.pptx':translated=test.slides[0].shapes.title.text
        print(ext,translated)
        assert 'day' in translated.lower()
    raw=project_pack.pdf('Dzień dobry',[text],[],'',None)
    flat=paper.translate(raw,'.pdf','pl','en')
    assert raw!=flat and len(PdfReader(BytesIO(flat)).pages)==1
    from contextlib import closing
    with pd.PdfDocument(flat) as translated_pdf:
        page=translated_pdf[0]
        with closing(page.get_textpage()) as layer:
            assert 'day' in layer.get_text_bounded().lower(), 'Translated PDF has no searchable layer'
    print('OK real local document translation, styles, table, photo and formula')
    return raw

def editor(base,w,app,raw):
    from PySide6.QtWidgets import QPushButton,QFileDialog,QCheckBox,QMessageBox
    from PySide6.QtCore import QTimer,QPoint,Qt
    from wallfice.ui import dom,document_editor,paper_tools
    from wallfice.ui.word_ink import Pad
    from wallfice.office import hub
    from docx import Document
    from pypdf import PdfReader
    import pypdfium2 as pd
    h=dom.install(w,True)
    h.change(False,False)
    doc=Document();doc.add_paragraph('Umowa')
    def snap(win,title):
        if len(sys.argv)>1:win.grab().save(str(Path(sys.argv[1])/(title+'.png')))
    for kind,body in [('docx',save(doc)),('pdf',raw)]:
        assert document_editor.show(w.office,kind,body,'Podpis')
        app.processEvents()
        e=w.views.space.active.currentWidget()
        assert e.kind==kind
        if kind=='docx':e.views.setCurrentIndex(0)
        original=QFileDialog.getOpenFileName
        QFileDialog.getOpenFileName=lambda *a,**k:(str(base/'sign.png'),'')
        failed=[]
        def click():
            d=app.activeModalWidget()
            try:
                def press(title):next(b for b in d.findChildren(QPushButton) if b.text()==title).click()
                if kind=='docx':
                    from PySide6.QtCore import QPointF
                    pad=d.findChild(Pad)
                    pad.strokes.append((pad.color,4,[QPointF(x,y) for x,y in [(31,100),(102,34),(130,123),(240,63)]]))
                    pad.update()
                    d.findChild(QCheckBox).setChecked(True)
                else:
                    press('Z projektu');press('Ze zdjęcia')
                app.processEvents()
                snap(d,'sign-'+kind)
                press('Wstaw podpis')
            except Exception as exc:
                failed.append(exc);d.reject()
        QTimer.singleShot(100,click)
        paper_tools.sign(e)
        QFileDialog.getOpenFileName=original
        assert not failed,failed
        assert hub.get(w.store,w.project,'signature_png')
        if kind=='docx':assert len(Document(BytesIO(e.draft.data)).inline_shapes)==1
        else:assert b'/SMask' in e.draft.data
        snap(e,'signed-'+kind)
    print('OK graphic signatures in both editors, local recall, drawing and photo import')

def background(base,source):
    """Regression: a leveler must not boost stationary interference during a pause."""
    import numpy as np
    from wallfice.office import dom_media
    with wave.open(str(source),'rb') as f:
        rate=f.getframerate()
        speech=np.frombuffer(f.readframes(f.getnframes()),'<i2').astype('f')/32768
    noise=np.random.default_rng(42).normal(0,.01,len(speech)+rate*5)
    noise+=.022*np.sin(2*np.pi*45*np.arange(len(noise))/rate)
    noise[:len(speech)]+=speech*.75
    with wave.open(str(base/'noisy.wav'),'wb') as f:
        f.setparams((1,2,rate,0,'NONE',''))
        f.writeframes((np.clip(noise,-1,.999)*32768).astype('<i2').tobytes())
    dom_media.clean_audio(base/'noisy.wav',base/'after.wav','noise',lambda:False,lambda t:None)
    with wave.open(str(base/'after.wav'),'rb') as f:
        hz=f.getframerate()
        data=np.frombuffer(f.readframes(f.getnframes()),'<i2').astype('f')/32768
    assert abs(len(data)/hz-len(noise)/rate)<.02
    def level(x):return float(10*np.log10(np.mean(x*x)+1e-14))
    before=level(noise[-2*rate:-rate])
    after=level(data[-2*hz:-hz])
    assert before-after>5 and level(data[:6*hz])>after+5,(before,after)
    print('OK voice in noise. Pause RMS, dBFS',round(before,1),round(after,1))


def video(base,w,app):
    import av
    from PIL import Image
    from wallfice.ui.design.media import Media
    from wallfice.office import dom_media,lingua,film_layers,media_tracks
    from PySide6.QtWidgets import QFileDialog
    from PySide6.QtCore import QEventLoop,QTimer
    src=Path('examples/Napisy/polski.mp4').absolute()
    secs=media_tracks.duration(src)[0]
    wav=base/'clean.wav'
    dom_media.clean_audio(src,wav,'noise',lambda:False,lambda t:None)
    with wave.open(str(wav),'rb') as f:
        assert abs(f.getnframes()/f.getframerate()-secs)<.09 and any(f.readframes(f.getnframes()))
    t=time.monotonic()
    key,rows=lingua.transcribe(src,secs,'pl',['pl'],lambda:False,lambda t:None)
    print('OK automatic captions',round(time.monotonic()-t,2),len(rows))
    assert rows and all(r['pl'] for r in rows)
    d=Media(w,src);d.show();app.processEvents()
    d.review('pl',rows,['pl'])
    d.dubbing.setChecked(True)
    d.engine.setCurrentIndex(d.engine.findData('classic'))
    d.tools.picker.setCurrentIndex(1);d.tools.apply(False)
    assert d.read()[0]['style']['stroke']==4
    d.tools.add_layer(text='Wallfice')
    d.remember_cues();d.restore_cues(False);assert not d.tools.layers
    d.restore_cues(True);assert d.tools.layers[0]['text']=='Wallfice'
    d.tools.add_layer(png=film_layers.encode(Image.open(base/'logo.png')))
    d.tools.controls['y'].setValue(50)
    d.tools.clean.setChecked(True)
    from wallfice.ui.design.film_controls import working_folder
    extra=film_layers.import_sound(wav,working_folder(d,None),d.slider.maximum(),lambda:False,lambda t:None)
    extra.update(a=400,b=2800,gain=40)
    d.tools.set_extra(extra)
    assert d.tools.sound()['path'].is_file()
    d.tools.aspect.setCurrentIndex(3)
    d.tools.quality.setCurrentIndex(0)
    d.tools.crop.setChecked(True)
    r=[dict(a=300,b=2900,pl='Dzień dobry',spoken={'pl':'Witaj.'},dub_time=[480,2630],style=d.read()[0]['style']),
       dict(a=3200,b=5800,pl='Zapraszamy.')]
    d.populate(r)
    d.remember_cues()
    d.reject();app.processEvents()
    d=Media(w,src);d.show();d.tools.resume();app.processEvents()
    assert d.read()==r and len(d.tools.layers)==2 and d.tools.clean.isChecked()
    assert d.tools.extra==extra
    assert d.dubbing.isChecked() and d.engine.currentData()=='classic',d.engine.currentData()
    original=QFileDialog.getExistingDirectory
    QFileDialog.getExistingDirectory=lambda *a,**kw:str(base)
    t=time.monotonic();d.proceed()
    QFileDialog.getExistingDirectory=original
    background(base,d.result/'Lektor_PL.wav')
    out=d.result/'Film_lektor_PL.mp4'
    assert media_tracks.resume(d.result/'Transkrypcja.json',src,secs)[1]==r,media_tracks.resume(d.result/'Transkrypcja.json',src,secs)[1]
    assert (d.result/'Napisy_PL.srt').read_text('utf-8').count('-->')==2
    with av.open(str(out)) as f:
        streams=f.streams
        durations=[float(s.duration*s.time_base) for s in streams]
        assert len(durations)==2 and abs(durations[0]-durations[1])<.13,durations
        frame=list(f.decode(video=0))[11]
        assert frame.width==frame.height==540
        picture=frame.to_image()
        assert picture.getextrema()[0][1]>220
        if len(sys.argv)>1:picture.save(str(Path(sys.argv[1])/'export.png'))
    print('OK MP4 captions + voice + graphics + cleanup',round(time.monotonic()-t,2),durations)
    d.reject();app.processEvents()
    d=Media(w,src)
    d.tools.visual();d.tools.add_layer(text='Logo')
    result=d.proceed(base)
    assert result and result.is_file()
    d.reject()
    print('OK graphic-only MP4, no captions')

def run():
    with TemporaryDirectory() as tmp:
        base=Path(tmp);os.environ['WALLFICE_HOME']=str(base/'home')
        os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
        from wallfice.__main__ import open_workspace,Window
        from PySide6.QtWidgets import QApplication,QMessageBox
        from PySide6.QtCore import QTimer
        from wallfice.office import guard
        app=QApplication.instance() or QApplication([])
        app.setQuitOnLastWindowClosed(False)
        def dismiss():
            box=app.activeModalWidget()
            if isinstance(box,QMessageBox):
                print('Dialog',box.text());box.reject()
        watchdog=QTimer(app);watchdog.timeout.connect(dismiss);watchdog.start(300)
        store=open_workspace(base/'profile')
        guard.network(store.home,True)
        p=store.new_project('Pracownia')
        w=Window(store,dashboard=True,tabbed=True,project=p)
        w.office.timer.stop();w.resize(1366,768);w.show();app.processEvents()
        raw=files(base)
        editor(base,w,app,raw)
        video(base,w,app)
        w.hide();app.processEvents();store.db.close()
        print('OK creative workflow')

if __name__=='__main__':run()
