"""Smoke-test all 10 offline processes in an isolated profile using synthetic fixtures."""
import os,sys,time,tempfile,traceback,hashlib
from pathlib import Path
from io import BytesIO
def exercise(base):
    from PySide6.QtWidgets import QApplication
    from PIL import Image,ImageDraw
    from wallfice.office import workshop as a,atelier_art as art
    from pypdf import PdfReader
    from pptx import Presentation
    import av
    app=QApplication.instance() or QApplication([])
    pic=Image.new('RGB',(800,750),'#fffdf9')
    pen=ImageDraw.Draw(pic);pen.rounded_rectangle((141,95,651,655),48,'#d7c6ba');pen.ellipse((141,64,651,157),'#bd9d80')
    photo=base/'foto.png';pic.save(photo);paths=[str(photo)]
    profile={}
    src=base/'wejście';src.mkdir(exist_ok=True)
    file=src/'index.html';file.write_text('<h1>Test</h1><p>Opis</p><img src="nie-ma.png"><a href="x.html">Brak</a>',encoding='utf8')
    data=[dict(brand='Pracownia Lato',line='Ceramika użytkowa',phone='',_mail='',logo=7),
          dict(title='Kolekcja letnia',price='35 zł',paths=paths,format=0,all=True,cut=True,shadow=True),
          dict(a.from_prompt(2,'Zrób kalkulator malowania mieszkań. Cena za metr 25 zł, gruntowanie 8 zł, dojazd 50 zł.'),area='40',unit='m²',include=True,vat='23',discount='10'),
          dict(client='Pracownia',title='Malowanie',value='1516.59',deposit=500,paid=0,cost=700,status=1),
          dict(purpose=0,title='Rezerwacje'),dict(paths=paths,cut=True,light=True,surface=1),
          dict(paper=0,title='Ceramika',qr='https://example.org/',detail='Pracownia'),
          dict(paths=paths*2,title='Lato\nCeramika',seconds=3),dict(text='Cena 35 zł. Nowa kolekcja.',speed=160),
          dict(paths=[str(src)])]
    errors=[]
    for i,d in enumerate(data):
        t=time.perf_counter()
        try:
            dest=a.export(base,i,d,profile,lambda:False,lambda msg:None)
            if i==0:
                profile=art.profile(d,{})
                assert len(Presentation(str(dest/'Prezentacja.pptx')).slides)>0
                assert len(list((dest/'Warianty').glob('*.svg')))==12
            if i==1:assert len(list(dest.glob('*.png')))==7
            if i==2:assert str(a.quote(d)[-1][-1])=='1516.59'
            if i in (0,2,3,6):assert len(PdfReader(next(dest.glob('*.pdf'))).pages)
            if i==4:assert (dest/'app.webmanifest').is_file()
            if i==5:Image.open(dest/'Produkt-01.png').verify()
            if i==7:
                with av.open(str(dest/'Reklama.mp4')) as video:assert len(list(video.decode(video=0)))==75
                again=a.export(base,7,dict(d,paths=[str(dest/'Reklama.mp4')],trim=True,read=True,title='Lato'),profile,lambda:False,lambda _:None)
                with av.open(str(again/'Reklama.mp4')) as video:assert video.streams.audio and next(video.decode(audio=0)).samples
            if i==8:assert (dest/'Lektor.wav').stat().st_size>10000 and (dest/'Napisy.srt').exists()
            if i==9:assert 'wf-mobile' in (dest/'Strona/index.html').read_text('utf8') and 'wf-mobile' not in file.read_text('utf8')
            print('OK',i,a.NAMES[i],round(time.perf_counter()-t,3),flush=True)
        except Exception:
            errors.append(i);traceback.print_exc()
    assert not errors,errors
    from wallfice.ui.easy_start import Guide
    from PySide6.QtWidgets import QWidget,QLineEdit
    start=QWidget();start.paths=[];start.input=QLineEdit(start);start.h=start;start.w=start
    guide=Guide(start)
    for i,name in enumerate(a.NAMES):
        guide.search.setText(name)
        assert guide.key=="workshop" and guide.workshop==i and guide.command()==name
    guide.reject();start.close()
    print("OK 10 CTRL+K menu entries",flush=True)

if __name__=='__main__':
    with tempfile.TemporaryDirectory() as t:
        os.environ.update(WALLFICE_HOME=t,QT_QPA_PLATFORM='offscreen')
        exercise(Path(t))
