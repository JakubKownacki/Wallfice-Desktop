"""Offline smoke checks for the installed package and the local tree."""
from pathlib import Path
import tempfile,os,struct
from unittest.mock import patch

def run(root):
    os.environ.update(WALLFICE_HOME=str(root/'profile'),QT_QPA_PLATFORM='offscreen')
    from PySide6.QtWidgets import QApplication
    from wallfice.__main__ import open_workspace
    app=QApplication.instance() or QApplication([])
    app.setQuitOnLastWindowClosed(False)
    store=open_workspace(root/'data')
    try:
        exercise(app,store,root)
    finally:
        store.db.close()

def exercise(app,store,root):
    from PySide6.QtWidgets import QFileDialog,QInputDialog,QMessageBox
    from PySide6.QtTest import QTest
    from PySide6.QtCore import QTimer
    from wallfice.__main__ import Window
    from wallfice.office import guard,voice
    from wallfice.ui import rescue,dom,continue_work,workshop
    from wallfice.ui.easy_start import Guide
    from wallfice.ui.retouch import Retouch
    from PIL import Image,ImageDraw
    guard.network(store.home,True)
    p=store.new_project('Pracownia')
    w=Window(store,dashboard=True,tabbed=True,project=p)
    w.office.timer.stop();s=dom.install(w,True).start
    w.resize(1366,768);w.show();app.processEvents()
    out=os.getenv('WALLFICE_CAPTURE')
    def snap(win,key):
        if out:
            QTest.qWait(120);win.grab().save(str(Path(out)/(key+'.png')))
    def dismiss():
        box=app.activeModalWidget()
        if isinstance(box,QMessageBox):
            print('Notice',box.text());box.reject()
    timer=QTimer(app);timer.timeout.connect(dismiss);timer.start(500)
    guide=Guide(s)
    failures=[]
    for command,key in [
        ('Zniknęły mi zdjęcia z pendrive','rescue'),
        ('Przypadkiem skasowałem plik z pulpitu','rescue'),
        ('Nie mogę znaleźć dokumentu','rescue'),
        ('Jak podpisać umowę?','signature'),
        ('Podpsiz PDF','signature'),
        ('Przetłumacz Worda','translate_file'),
        ('Szum w nagraniu','soundfix'),
        ('Mój mikrofon trzeszczy','soundfix'),
        ('Proszę usunąć przechodnia z fotografii','mend'),
        ('Moje stare zdjęcie wyblakło','restore'),
        ('Wygeneruj napisy do filmu','film_edit'),
        ('Wydrukuj broszurę','sheets'),
        ('Wytnij tło ze zdjęcia','cut'),
        ('Potrzebuję jednego PDF, scal pliki','pdf')]:
        guide.search.setText(command);guide.refresh();app.processEvents()
        actual=guide.local_action or guide.key
        if key!=actual:failures.append((command,key,actual))
    print("commands",failures,flush=True)
    guide.hide()
    assert voice.spoken_text('PDF za 22 zł','pl')=='pe de ef za dwadzieścia dwa złote'
    if os.name=='nt':
        # No access to files in the real Recycle Bin. Validate the enumeration only.
        volumes=rescue.salvage.local_bins()
        assert volumes and all(v.parent.name=='$Recycle.Bin' for _,v in volumes)
        print('OK Windows x64 local volume enumeration',flush=True)
    bin=root/'Kosz';bin.mkdir()
    data={}
    for i,name in enumerate(('Zdjęcie.png','Oferta.docx','Inny.docx')):
        raw=('C:\\Praca\\'+name+chr(0)).encode('utf-16le')
        ext=Path(name).suffix
        token=f'{123456+i}'+ext
        target=bin/('$R'+token)
        if i:
            from docx import Document
            d=Document();d.add_heading('Oferta');d.save(target)
        else:Image.new('RGB',(180,90),'green').save(target)
        data[name]=target.read_bytes()
        (bin/('$I'+token)).write_bytes(struct.pack('<QQQI',2,len(data[name]),134103700000000000,len(raw)//2)+raw)
    r=rescue.Rescue(w);r.show();r.place.setCurrentIndex(1)
    r.type_filter.setCurrentText('Dokumenty');r.wanted.setText('Oferta')
    snap(r,'recover')
    with patch.object(QInputDialog,'getItem',return_value=('Folder z kopią plików Kosza ($I i $R)',True)),patch.object(QFileDialog,'getExistingDirectory',return_value=str(bin)):
        r.quick.click()
        for i in range(500):
            QTest.qWait(20)
            if not r.job:break
    assert not r.job and r.table.rowCount()==3,r.state.text()
    r.select()
    assert [h.title() for h in r.selected()]==['Oferta.docx']
    snap(r,'results')
    try:rescue.salvage.restore_bin(r.selected(),root)
    except ValueError as exc:assert "inny dysk fizyczny" in str(exc),exc
    else:raise AssertionError('Same drive accepted')
    assert all((bin/n).is_file() for n in os.listdir(bin)) and len(list(bin.iterdir()))==6
    r.hide();print('OK recycle filter and blocked same disk',flush=True)
    im=Image.new('RGB',(620,380),'#ffecca')
    ImageDraw.Draw(im).rectangle((282,160,338,220),fill='red')
    target=root/'produkt.png';im.save(target);original=target.read_bytes()
    pic=Retouch(w);pic.show();pic.add([target]);pic.apply(('mend',(.28,[(.5,.5)])))
    assert pic.display.getpixel((310,190))[1]>200
    pic.pair.click();app.processEvents()
    from PySide6.QtCore import Qt
    count=len(pic.ops)
    QTest.mouseClick(pic.screen,Qt.LeftButton)
    assert pic.screen.isEnabled() and not pic.screen.pts and len(pic.ops)==count
    center=pic.screen.grab().toImage()
    vertical='U góry' in pic.note.text()
    def sample(index):
        x,y=(2,index) if vertical else (index,2)
        return center.pixelColor(x*center.width()//4,y*center.height()//4)
    red=sample(1)
    assert red.red()>red.green()+60 and sample(3).green()>200,red.name()
    snap(pic,'retouch')
    pic.pair.click();pic.undo();pic.again()
    assert pic.display.getpixel((310,190))[1]>200 and target.read_bytes()==original
    output=root/'Po retuszu.png'
    pic.display.save(output)
    pic.hide();print('OK retouch + undo/redo',flush=True)
    site=continue_work.dispatch(s,p,output,'site_photo');app.processEvents()
    assert site and site.data.get('_art') and site.data['_photos'][0][0] in str(site.files())
    from wallfice.office.webcraft import photo
    assert site.data["_photos"][0][0]==photo(output,"Produkt")[0]
    snap(site,'site');site.hide();print('OK image to web studio',flush=True)
    src=root/'Lekcja.srt'
    src.write_text('1\n00:00:00,100 --> 00:00:02,800\nPortugalia – Lizbona\n\n2\n00:00:03,000 --> 00:00:05,100\nFrancja – Paryż\n\n3\n00:00:05,300 --> 00:00:09,100\nGrecja – Ateny\n',encoding='utf8')
    edu=continue_work.dispatch(s,p,src,'cards')
    assert edu.deck and len(edu.deck.cards)>=2
    from wallfice.office import atelier_media as ad
    with patch.object(workshop,'open_studio') as stub:
        edu.listen_cards()
        args=stub.call_args.kwargs['values']
    assert 'Lizbona' in args['text'] and '-->' not in args['text']
    audio,cues=ad.narration(args,lambda:False,lambda t:None)
    assert len(audio)>44100 and max(audio)>0 and cues[-1][1]==len(audio)
    print('OK subtitles ->',len(edu.deck.cards),'cards -> narration script',flush=True)
    edu.hide()
    from PySide6.QtCore import Qt
    from wallfice.ui.design import creation
    from wallfice.sheets import advanced
    from wallfice.sheets.book import Book
    with patch('wallfice.ui.dom_widgets.confirm',return_value=True):
        creation.create(s,'Kosztorys 20 m² malowania po 40 zł i 5 l farby po 30 zł','xlsx')
    app.processEvents()
    sheet=w.views.currentWidget()
    sheet.focus_cell('Materiały','B5')
    grid=sheet.current()[0]
    w.activateWindow()
    grid.setFocus()
    app.processEvents()
    QTest.keyClicks(grid,'1')
    QTest.keyClicks(app.focusWidget(),'5')
    assert sheet.formula.text()=='15'
    assert not any(view.isVisible() for view,_,_ in grid.pinned)
    snap(w,'kosztorys')
    QTest.keyClick(app.focusWidget(),Qt.Key_Return)
    app.processEvents()
    assert sheet.book.value('Materiały','E5')==450
    saved=Book(advanced.baked(sheet.book))
    assert saved.value('Podsumowanie','F5')==1250
    sheet.flush()
    w.hide()
    print('OK material quantity, formula bar, 1250 PLN after XLSX reload',flush=True)
    assert not failures,failures
if __name__=='__main__':
    with tempfile.TemporaryDirectory() as d:run(Path(d))
