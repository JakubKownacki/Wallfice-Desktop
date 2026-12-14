"""Lay out the book in PDF and package the editable sample as EPUB.
Run from the source directory with PYTHONPATH=src. Fonts: Lora + Inter, OFL."""
from pathlib import Path
import math,os,re,sys,io,zipfile
from xml.etree import ElementTree as ET
from reportlab.pdfgen.canvas import Canvas
from reportlab.pdfbase import pdfmetrics as fm
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import HexColor
from reportlab.platypus import Paragraph
from reportlab.lib.styles import ParagraphStyle
from html import escape
import fitz
from wallfice.office.print_run import CHAPTERS,BACK,TITLE,SUB,sample
from wallfice.office import books
from wallfice.office.law_pl import ACTS
FONTS=Path(os.environ.get("WALLFICE_FONTS","/usr/share/fonts/truetype/artifacts"))
ROOT=Path(__file__).resolve().parents[2]
output=Path(sys.argv[1] if len(sys.argv)>1 else '.').resolve()
output.mkdir(exist_ok=True,parents=True)
pdf=output/'Probny-naklad.pdf'
for k,f,w in [('s','Inter','400Regular'),('b','Inter','700Bold'),('r','Lora','400Regular'),('i','Lora','400Regular_Italic'),('h','Lora','700Bold')]:
    fm.registerFont(TTFont(k,str(FONTS/f.lower()/(f+'_'+w+'.ttf'))))
W,H=432,648
c=Canvas(str(pdf),pagesize=(W,H),pageCompression=1)
c.setTitle(TITLE+' • '+SUB);c.setAuthor('Redakcja Wallfice');c.setSubject('Opowieść i ćwiczenia z czytania umów')
ink='#102f36';green='#006659';soft='#e6f0e9';gray='#455e60';red='#aa3b21';hot='#ff7953';cream='#faf6eb';white='#fffefa'
def text(s,x,y,font='s',size=10,col=ink,align='left',maxw=None):
    if maxw:size=min(size,maxw/max(.01,fm.stringWidth(s,font,1)))
    c.setFillColor(HexColor(col));c.setFont(font,size)
    {'left':c.drawString,'right':c.drawRightString,'center':c.drawCentredString}[align](x,H-y,s)
def rect(x,y,w,h,col):
    c.setFillColor(HexColor(col));c.rect(x,H-y-h,w,h,stroke=0,fill=1)
def line(x,y,x1,y1,col=green,w=.55):
    c.setStrokeColor(HexColor(col));c.setLineWidth(w);c.line(x,H-y,x1,H-y1)
def par(s,x,y,width,font='r',size=11,lead=16,col=ink,draw=True):
    s=re.sub(r'(?<!\S)([aAiIoOuUwWzZ]) ',r'\1'+chr(160),escape(s))
    p=Paragraph(s,ParagraphStyle('prose',fontName=font,fontSize=size,leading=lead,textColor=HexColor(col),splitLongWords=True))
    _,height=p.wrap(width,900)
    if draw:p.drawOn(c,x,H-y-height)
    return y+height
def fit(lines,x,y,width,bottom,font='r',maximum=11.6,minimum=9.0,extra=4,ratio=1.38):
    fs=maximum
    while fs>=minimum:
        z=y
        for a in lines:z=par(a,x,z,width,font,fs,fs*ratio,draw=False)+extra
        if z-extra<=bottom:break
        fs-=.1
    assert fs>=minimum,(lines[0],z,fs)
    for a in lines:y=par(a,x,y,width,font,fs,fs*ratio)+extra
    print(c.getPageNumber(),round(fs,2),round(y-extra))
    return y-extra
def footer(n,topic='PRÓBNY NAKŁAD'):
    line(37,603,W-37,603,'#a2b8ab')
    text(topic,37,621,'b',7.4,green);text(f'{n:02}',W-37,621,'b',8.8,ink,'right')
    c.linkRect('Spis treści','index',(32,19,201,43),relative=0,thickness=0)
def head(n,section,slug,title):
    c.bookmarkPage(slug);c.addOutlineEntry(title,slug,0)
    text(section,37,38,'b',8.4,green);footer(n)
def cover():
    rect(0,0,W,H,ink)
    rect(37,39,13,13,hot);text('W A L L F I C E',61,50,'b',10,cream)
    text('WYDANIE  01',395,50,'b',8.7,cream,'right')
    line(37,76,395,76,'#668588',.6)
    text('Próbny',33,164,'h',78,cream,maxw=364)
    text('nakład',34,243,'i',86,cream,maxw=363)
    text('Opowieść o jednym zdjęciu',39,289,'s',15,cream)
    text('i umowie na tysiąc egzemplarzy',39,310,'s',15,cream)
    # A typographic press proof with mirrored signature, fold and crop marks.
    c.saveState();c.translate(217,H-463);c.rotate(8);c.translate(-217,-(H-463))
    rect(-40,370,505,183,hot)
    for x in (24,403):
        line(x,384,x,400,ink,.6);line(x-8,392,x+8,392,ink,.6)
    text('ŁUCJA',218,453,'h',79,ink,'center')
    c.saveState();c.translate(0,2*(H-463));c.scale(1,-1)
    text('ŁUCJA',218,453,'h',79,'#c75334','center')
    c.restoreState()
    line(-25,463,462,463,cream,1)
    c.restoreState()
    text('DZIESIĘĆ ROZDZIAŁÓW',38,614,'b',8.4,cream)
    text('Z ĆWICZENIAMI',395,614,'b',8.4,cream,'right')
    c.showPage()
cover()
rect(0,0,W,H,cream)
head(2,'REDAKCJA WALLFICE     /     2026','index','Spis treści')
text('Jak czytać tę książkę',36,87,'h',26)
y=par('Najpierw przeczytaj opowieść o Ninie. Po każdej scenie możesz zajrzeć do notesu i sprawdzić jeden zapis we własnej umowie. Numery stron i tytuły prowadzą do rozdziałów. Dotknij tytułu w stopce, żeby tu wrócić.',37,110,358,'r',11.1,15.7)
y+=28
for k,(name,scene,h,q,note,ref) in enumerate(CHAPTERS,1):
    page=k*2+1
    line(37,y-15,395,y-15,'#c4c9ba',.4)
    text(f'{k:02}',37,y,'b',9,red);text(name,63,y,'h',11.5,ink,maxw=148)
    text(h,213,y,'s',8.6,green,maxw=151);text(f'{page:02}',395,y,'b',9,ink,'right')
    c.linkRect('Rozdział',f's{k}',(36,H-y-5,210,H-y+14),relative=0,thickness=0)
    c.linkRect('Notes',f'n{k}',(212,H-y-5,368,H-y+14),relative=0,thickness=0)
    c.linkRect('Rozdział',f's{k}',(369,H-y-5,397,H-y+14),relative=0,thickness=0)
    y+=27
y+=9
for n,(name,_) in enumerate(BACK,23):
    text(name,38,y,'b',10.5,green);text(str(n),395,y,'b',9,ink,'right')
    c.linkRect('Dodatek',f'b{n}',(36,H-y-5,397,H-y+14),relative=0,thickness=0);y+=21
par('Fikcja literacka i materiał edukacyjny. Przed podpisaniem umowy sprawdź przepisy właściwe dla swojej sytuacji.',37,y+1,352,'s',8.6,12,gray)
c.showPage()
for k,(name,scene,h,q,note,ref) in enumerate(CHAPTERS,1):
    n=k*2+1
    rect(0,0,W,H,white)
    head(n,f'ROZDZIAŁ    /    {k:02}',f's{k}',name)
    text(name,35,87,'h',27,ink,maxw=356);rect(37,105,34,2,red)
    y=fit(scene.splitlines(),37,125,358,581,maximum=11.65,minimum=9.2,extra=3.9,ratio=1.34)
    c.showPage()
    rect(0,0,W,H,soft);head(n+1,f'NOTES    /    {k:02}                                     UMOWA W PRAKTYCE',f'n{k}',h)
    text(h,36,89,'h',23,ink,maxw=360)
    y=par(q,37,116,353,'i',16.6,22,green)
    line(37,y+18,395,y+18,'#8eb9a8')
    y=fit(note.splitlines(),37,y+39,358,511,'r',11.65,9.6,10,1.42)
    text('DO SPRAWDZENIA',37,548,'b',8.2,red)
    par(ref,37,557,356,'s',9.5,12,ink)
    if ref.startswith('Próba własna'):slug='b23'
    else:slug='b25'
    c.linkRect('Przejdź do dodatku',slug,(35,H-588,395,H-530),relative=0,thickness=0)
    c.showPage()
for n,(name,body) in enumerate(BACK,23):
    rect(0,0,W,H,cream);head(n,'DODATEK    /    '+str(n-22),f'b{n}',name)
    text(name,36,85,'h',25,ink,maxw=358);lines=body.splitlines()
    if n==23:
        y=par(lines[1],37,105,354,'r',10.5,14.4)+14
        for line_text in lines[2:12]:
            tag,content=line_text.split('    ',1);text(tag,37,y+9,'b',9,red)
            y=par(content,63,y,332,'s',9.95,13.3)+6
        text(lines[-2],37,y+19,'h',14.2,green)
        y=par(lines[-1],37,y+30,358,'i',10.3,14,ink)
    elif n==24:y=fit(lines,37,108,358,577,'r',11.25,9.8,10,1.4)
    else:
        y=par(lines[0],37,109,356,'r',11.2,16.3)+11
        y=par(lines[1],37,y,356,'r',11.2,16.3)+24
        for act,url in ACTS.values():
            line(37,y,395,y,'#b7bda9')
            text(act,37,y+20,'b',10.2,green,maxw=346)
            text(url,37,y+36,'s',8.9,gray,maxw=356)
            c.linkURL(url,(35,H-y-43,398,H-y),relative=0,thickness=0);y+=53
        text('PRÓBNY NAKŁAD     /     WYDANIE PIERWSZE',37,560,'b',8.1,red)
        text('Redakcja Wallfice     •     grudzień 2026',37,576,'s',9,gray)
    print(n,y);assert y<590
    c.showPage()
c.save()
doc=fitz.open(pdf)
assert len(doc)==25
path=ROOT/'src/wallfice/resources/probny-naklad.jpg'
doc[0].get_pixmap(matrix=fitz.Matrix(2.5,2.5)).save(path,jpg_quality=92)
assert len(doc[24].get_links())>=6
for n,p in enumerate(doc):
    for w in p.get_text('words'):
        if n>0:assert 0<=w[0]<w[2]<W and 0<=w[1]<w[3]<H,(n,w)
assert 'rower jadący' in doc[20].get_text().replace('\n',' ')
book=sample()
assert not books.check(book),books.check(book)
epub=output/'Probny-naklad.epub';epub.write_bytes(books.export(book,'EPUB'))
with zipfile.ZipFile(epub) as z:
    assert not z.testzip()
    for f in z.namelist():
        if f.endswith(('.xml','.xhtml','.opf')):ET.fromstring(z.read(f))
        assert book['ending'].encode() not in z.read(f)
print('OK',pdf.stat().st_size,epub.stat().st_size)
