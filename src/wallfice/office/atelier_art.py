"""Artwork from vector primitives, shared between desktop previews and final files."""
import base64,colorsys,math,hashlib,re
from io import BytesIO
from pathlib import Path
from html import escape
from PIL import Image,ImageFont,ImageDraw,ImageFilter,ImageEnhance,ImageOps,ImageChops
from .workshop import SIZES,FORMATS,PRINTS

def font(size,bold=True):
    return ImageFont.truetype(str(Path(__file__).parents[1]/'resources'/('DMSans_700Bold.ttf' if bold else 'DMSans_400Regular.ttf')),max(6,round(size)))
def raw(im):
    stream=BytesIO();im.save(stream,'PNG',compress_level=3);return stream.getvalue()
def palette(d):
    seed=hashlib.sha256((d.get('brand','')+' '+d.get('line','')).encode()).digest()
    color=d.get('color','').strip()
    if color and not re.fullmatch('#[0-9a-fA-F]{6}',color):raise ValueError('Wybierz kolor lub pozostaw automatyczny.')
    def hsl(h,l,s):return '#'+bytes(round(x*255) for x in colorsys.hls_to_rgb(h,l,s)).hex()
    hue=seed[0]/255 if not color else colorsys.rgb_to_hls(*[v/255 for v in bytes.fromhex(color[1:])])[0]
    return (color or hsl(hue,.36,.67),hsl((hue+.08)%1,.16,.47),hsl((hue+.12)%1,.61,.68)),round(hue*359),seed
def mark(d,idx=None,size=448):
    (accent,ink,alt),_,seed=palette(d);j=d.get('logo',0) if idx is None else idx
    n=size*2
    im=Image.new('RGBA',(n,n));pen=ImageDraw.Draw(im);svg=[]
    def poly(pts,c):
        pen.polygon([(round(x*n/100),round(y*n/100)) for x,y in pts],c)
        svg.append('<polygon fill="'+c+'" points="'+' '.join(f'{x:.3f},{y:.3f}' for x,y in pts)+'"/>')
    def polar(x,y,r,a):return (x+r*math.cos(a),y+r*math.sin(a))
    def ring(x,y,r,s,a,b,c):
        points=[a+(b-a)*t/60 for t in range(61)]
        poly([polar(x,y,r,t) for t in points]+[polar(x,y,s,t) for t in reversed(points)],c)
    pi=math.pi;k=seed[1]%8
    if j==0:
        for i in range(3):
            x=5+i*28;y=42-i*15+k
            poly([(x,y),(x+23,y-10),(x+23,77),(x,87)],(ink,accent,alt)[i])
    elif j==1:
        for i,c in enumerate([ink,accent,alt]):ring(50,50,45,21,2*i*pi/3+.06,2*(i+1)*pi/3-.06,c)
    elif j==2:
        for i in range(4):
            a=i*pi/2
            poly([polar(50,50,r,a+t) for r,t in ((4,.5),(35,0),(46,.64),(36,1.5))],(accent,ink,alt,ink)[i])
    elif j==3:
        poly([(3,83),(40,14),(51,36),(26,83)],ink);poly([(33,83),(66,19),(98,83),(76,83),(66,62),(55,83)],accent)
    elif j==4:
        ring(34,50,30,14,0,2*pi,ink);ring(66,50,30,14,-.8*pi,.8*pi,accent)
    elif j==5:
        for i in range(3):
            y=14+26*i
            poly([(x,y+6*math.sin(x/12)) for x in range(8,93)]+[(x,y+15+6*math.sin(x/12)) for x in range(92,7,-1)],(ink,accent,alt)[i])
    elif j==6:
        poly([(8,28),(50,5),(92,28),(50,51)],alt);poly([(8,34),(47,56),(47,96),(8,73)],ink);poly([(53,56),(92,34),(92,73),(53,96)],accent)
    elif j==7:
        count=6+k//2
        for i in range(count):
            a=i*2*pi/count
            poly([polar(50,50,r,a+t*6/count) for r,t in [(9,0),(32,-.35),(47,0),(37,.33)]],(accent,ink,alt)[i%3])
    elif j==8:
        ring(50,50,45,29,.02*pi,1.7*pi,ink);ring(50,50,23,0,0,2*pi,accent)
    elif j==9:
        for i,c in enumerate([ink,accent]):
            x=6+41*i
            poly([(x,13),(x+21,13),(x+46,87),(x+25,87)],c)
    elif j==10:
        for i in range(2):
            x=7+46*i;ring(x+40,48,40,0,pi,pi*1.5,[accent,ink][i]);ring(x,53,40,0,0,pi/2,[ink,alt][i])
    else:
        poly([(50,3),(65,35),(96,49),(65,63),(50,97),(35,63),(3,49),(35,35)],accent)
        poly([(50,3),(65,35),(96,49),(50,49)],ink)
    data='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><title>'+escape(d.get('brand',''))+'</title>'+''.join(svg)+'</svg>'
    return im.resize((size,size),Image.Resampling.LANCZOS),data.encode()
def profile(d,old):
    if not d.get('brand','').strip():raise ValueError('Wpisz nazwę marki.')
    c,h,_=palette(d)
    return dict(old,**{k:d.get(k,'') for k in ('brand','line','phone','_mail','location')},intro=d.get('line',''),brief=d['brand'],
                hue=h,_logo=base64.b64encode(raw(mark(d)[0])).decode(),accent=c[0],variant=d.get('logo',0))
def picture(path,limit=2600):
    with Image.open(path) as a:
        if a.width*a.height>45000000:raise ValueError('Zdjęcie jest za duże. Zmniejsz je do 45 megapikseli.')
        a.draft('RGB',(limit,limit));a.thumbnail((limit,limit),Image.Resampling.LANCZOS)
        return ImageOps.exif_transpose(a).convert('RGBA')
def symbol(prof):
    if prof.get('_logo'):return Image.open(BytesIO(base64.b64decode(prof['_logo']))).convert('RGBA')
def blend(im,pic,x,y,w,h,alpha=100,shadow=False,cover=False):
    w=max(1,int(w));h=max(1,int(h))
    pic=(ImageOps.fit if cover else ImageOps.contain)(pic,(w,h),method=Image.Resampling.LANCZOS)
    x=round(x+(w-pic.width)/2);y=round(y+(h-pic.height)/2)
    if alpha!=100:
        pic=pic.copy();pic.putalpha(pic.getchannel('A').point(lambda n:n*alpha/100))
    if shadow:
        r=max(1,int(min(w,h)*.03))
        a=Image.new('L',(pic.width+6*r,pic.height+6*r));a.paste(pic.getchannel('A'),(3*r,3*r))
        im.paste('#253449',(x-3*r,y-2*r,x-3*r+a.width,y-2*r+a.height),a.filter(ImageFilter.GaussianBlur(r)).point(lambda n:n*.29))
    im.paste(pic,(x,y),pic)
def write(im,txt,rect,sz,c,bold=True,strict=False):
    if not txt:return
    x,y,w,h=rect
    for px in range(round(sz),max(4,int(sz*.22)),-max(1,int(sz/35))):
        f=font(px,bold);lines=[]
        for part in str(txt).splitlines():
            line=''
            for word in part.split():
                test=(line+' '+word).lstrip()
                if line and f.getlength(test)>w:lines.append(line);line=word
                else:line=test
            lines.append(line)
        if len(lines)*px*1.23<=h and max(f.getlength(v) for v in lines)<=w:break
    else:
        if strict:raise ValueError('Tekst nie mieści się w wybranym formacie. Skróć napis lub zwiększ pole.')
        return
    pen=ImageDraw.Draw(im)
    for line in lines:
        if line:pen.text((x,y),line,fill=c,font=f,anchor='lt')
        y+=px*1.23

def photo(path,d,limit):
    from .retouch import cut
    im=picture(path,limit)
    if d.get('cut'):im.putalpha(ImageChops.multiply(im.getchannel('A'),cut(im,d.get('tolerance',36))))
    if d.get('light'):
        a=im.getchannel('A');im=ImageEnhance.Brightness(ImageOps.autocontrast(im.convert('RGB'),cutoff=.5,mask=a,preserve_tone=True)).enhance(1.055).convert('RGBA');im.putalpha(a)
    return im
def design(d,prof,fmt,preview=False,source=None,size=None):
    W,H=size or SIZES[fmt]
    if preview:
        ratio=min(650/W,490/H);W,H=round(W*ratio),round(H*ratio)
    s=min(W,H);acc=prof.get('accent','#047967');ink='#122e40'
    dark=d.get('layout',0)==1;bg=ink if dark else '#f7f6f1';fg='white' if dark else ink
    im=Image.new('RGB',(W,H),bg);p=ImageDraw.Draw(im)
    wide=W>=H*1.24
    paths=d.get('paths',[])
    has=bool(paths) or source is not None
    if wide:box=(.53*W,0,.47*W,H)
    else:box=(0,.51*H,W,.49*H)
    x=.068*W;w=W-x*2 if not has or not wide else .42*W
    h=H if wide or not has else H*.505
    if d.get('layout')==2 and has and wide:box=(0,0,.47*W,H);x=.525*W
    def layer(key):
        if key=='Zdjęcie' and has:
            pic=source if source is not None else photo(paths[0],d,900 if preview else 2600)
            a,b,c,e=box;z=d.get('scale',100)/100
            a+=W*d.get('dx',0)/100+c*(1-z)/2;b+=H*d.get('dy',0)/100+e*(1-z)/2
            blend(im,pic,a,b,c*z,e*z,d.get('alpha',100),d.get('shadow'),not d.get('cut') and not d.get('fit'))
        if key=='Marka':
            logo=symbol(prof);lh=min(w*.15,h*.15)
            if logo is not None:
                p.rounded_rectangle((x,.093*h,x+lh,.093*h+lh),radius=lh*.15,fill='white')
                blend(im,logo,x,.093*h,lh,lh)
            pad=lh*1.2 if logo is not None else 0
            write(im,prof.get('brand',''),(x+pad,.125*h,w-pad,h*.13),h*.068,fg,strict=not preview)
        if key=='Nagłówek':
            y=.302*h+H*d.get('ty',0)/100
            write(im,d.get('title',''),(x,y,w,.355*h),h*.166*d.get('textsize',100)/100,fg,strict=not preview)
        if key=='Cena i opis':
            write(im,d.get('price',''),(x,.687*h,w,.16*h),h*.126,'#93e4da' if dark else acc,strict=not preview)
            write(im,d.get('detail',''),(x,.854*h,w,.115*h),h*.052,fg,False,not preview)
    p.rectangle((0,0,max(2,W*.014),H),fill=acc)
    for key in d.get('layers',['Zdjęcie','Marka','Nagłówek','Cena i opis']):layer(key)
    return im
def product(path,d,prof,preview=False):
    import numpy as np
    pic=photo(path,d,780 if preview else 2400);w,h=pic.size
    target=d.get('surface',0)
    if target:
        logo=symbol(prof)
        if logo is None:raise ValueError('Najpierw zapisz znak w Studiu marki lub w profilu firmy.')
        n=max(12,round(min(w,h)*d.get('size',30)/100))
        x=round(w*d.get('x',50)/100-n/2);y=round(h*d.get('y',50)/100-n/2)
        u,v=np.meshgrid(np.linspace(-1,1,n,dtype='f'),np.linspace(-1,1,n,dtype='f'))
        shade=np.asarray(pic.crop((x,y,x+n,y+n)).convert('L'),dtype='f')/255
        if target==1:u=np.arcsin(u*.93)/1.194;v=v+.16*u*u
        if target==2:u=u+.045*np.sin(10*v+u*5)*(1-shade);v=v+.09*(.5-shade)
        if target==3:v=(v+.17*u)/(1-.14*u);u=u/(1-.15*u)
        a=np.array(logo.resize((n,n),Image.Resampling.LANCZOS))[np.clip(((v+1)*(n-1)/2).astype(int),0,n-1),np.clip(((u+1)*(n-1)/2).astype(int),0,n-1)]
        a[:,:,:3]=(a[:,:,:3]*(.55+shade[:,:,None]*.45)).astype('uint8')
        a[:,:,3]=a[:,:,3]*((abs(u)<1)&(abs(v)<1))*float(d.get('alpha',92))/100
        pic.alpha_composite(Image.fromarray(a),(x,y))
    if d.get('cut') and d.get('white',True):
        im=Image.new('RGB',(w,h),'white');blend(im,pic,w*.045,h*.045,w*.91,h*.91,shadow=d.get('shadow',True));return im
    return pic
def print_card(d,prof,preview=False,page=0):
    pw,ph=list(PRINTS.values())[d.get('paper',0)]
    bleed=3 if d.get('bleed',True) else 0
    mm=(min(650/(pw+6),480/(ph+6)) if preview else 300/25.4)
    w,h=round(mm*(pw+2*bleed)),round(mm*(ph+2*bleed));pad=(bleed+4)*mm
    im=Image.new('RGB',(w,h),'#faf9f5');pen=ImageDraw.Draw(im);acc=prof.get('accent','#056e69')
    pen.rectangle((0,0,w,(bleed+1.5)*mm),acc)
    width=w-pad*2;avail=h-pad*2;unit=min(width,avail)
    paths=d.get('paths',[])
    if paths:
        pic=picture(paths[page%len(paths)])
        if h>w:
            blend(im,pic,0,h*.57,w,h*.43,cover=True);avail=h*.55-pad
        else:
            blend(im,pic,w*.66,0,w*.34,h,cover=True);width=w*.66-pad*1.6
    qr=d.get('qr','').strip()
    if qr:
        from .delivery_mobile import qr_image
        if not qr.isascii() or len(qr)>180:raise ValueError('Użyj krótkiego linku QR bez polskich znaków, do 180 znaków.')
        label=qr_image(qr);edge=min(round(unit*.54),round(25*mm))
        if edge/label.width*6/mm<.27:raise ValueError('Skróć link lub wybierz większy format wydruku.')
        im.paste(label.resize((edge,edge),Image.Resampling.NEAREST),(round(pad+width-edge),round(pad+avail-edge)))
        width-=edge+mm
    logo=symbol(prof);s=avail*.19
    if logo:blend(im,logo,pad,pad,s,s)
    left=s*1.15 if logo else 0
    write(im,prof.get('brand'),(pad+left,pad+avail*.03,width-left,avail*.16),avail*.102,acc,True,not preview)
    write(im,d.get('title'),(pad,pad+avail*.25,width,avail*.29),avail*.19,'#112e3c',True,not preview)
    lines=d.get('detail','').split('---')
    write(im,lines[page%len(lines)].strip(),(pad,pad+avail*.57,width,avail*.43),min(avail*.10,mm*5),'#153546',False,not preview)
    return im
def print_job(root,d,prof,stop,progress):
    pw,ph=list(PRINTS.values())[d['paper']]
    mm=300/25.4;gap=10
    cols=max(1,202//(pw+gap));rows=max(1,289//(ph+gap))
    pages=[];warnings=[];paths=d.get('paths',[])
    if max(len(paths),len(d.get('detail','').split('---')))>60:raise ValueError('Podziel nakład na serie po 60 stron.')
    try:
        for i in range(max(len(paths),len(d.get('detail','').split('---')))):
            stop();progress('Arkusz A4 • '+str(i+1))
            card=print_card(d,prof,page=i)
            if paths:
                photo_path=paths[i%len(paths)]
                with Image.open(photo_path) as a:
                    dpi=min(a.width/((pw+6)*(1 if ph>pw else .34)),a.height/((ph+6)*(.43 if ph>pw else 1)))*25.4
                    warnings.append(f'{Path(photo_path).name} • ok. {int(dpi)} dpi'+(' • niska rozdzielczość' if dpi<250 else ''))
            out=Image.new('RGB',(2480,3508),'white');pen=ImageDraw.Draw(out)
            for x in range(cols):
                for y in range(rows):
                    l=round((105+(x-(cols-1)/2)*(pw+gap))*mm);t=round((148.5+(y-(rows-1)/2)*(ph+gap))*mm)
                    out.paste(card,(l-card.width//2,t-card.height//2))
                    if d.get('marks',True):
                        for u in (-1,1):
                            for v in (-1,1):
                                a=l+round(u*pw*mm/2);b=t+round(v*ph*mm/2)
                                for f,g in [(u*mm,0),(0,v*mm)]:pen.line((a+f*3.1,b+g*3.1,a+f*4.8,b+g*4.8),'black',2)
            p=root/f'arkusz-{i+1}.png';out.save(p,dpi=(300,300),compress_level=2);pages.append(Image.open(p))
        # Stream JPEG-backed PDF pages, one sheet at a time.
        from pypdf import PdfWriter
        pdf=PdfWriter()
        for p in pages:
            stop();buf=BytesIO();p.save(buf,'PDF',resolution=300,quality=97,subsampling=0);p.close()
            buf.seek(0);pdf.append(buf)
        pdf.write(str(root/'Druk.pdf'))
        (root/'Kontrola wydruku.txt').write_text('\n'.join([f'A4 • 100% • {pw} × {ph} mm • {cols*rows} szt. / stronę • RGB 300 dpi','Spad 3 mm' if d.get('bleed') else 'Bez spadu','Sprawdź QR i wydruk próbny. Drukarnia może wymagać CMYK lub PDF/X.',*warnings]),encoding='utf8')
    finally:
        for p in pages:p.close()
def brand_job(root,d,old,stop,progress):
    from . import launch_kit as kit
    from docx import Document
    from docx.shared import Mm,RGBColor
    prof=profile(d,old);name=prof['brand'];line=prof['line'];c=prof['accent']
    logo=base64.b64decode(prof['_logo']);contact=' • '.join(x for x in (prof['phone'],prof['_mail'],prof['location']) if x)
    variants=root/'Warianty';variants.mkdir()
    for j in range(12):
        stop();im,svg=mark(d,j)
        (variants/f'Znak-{j+1:02}.svg').write_bytes(svg)
        if j==d.get('logo',0):(root/'Logo.svg').write_bytes(svg)
    from .site_products import set_rows
    data=set_rows(kit.suggested('',prof),prof.get('offers') or [])
    if not prof.get('offers'):
        data['_order']=[item for item in data.get('_order',[]) if item not in ('offer','shop')]
        data['_suggested']=False
    data.update(brand=name,line=line or name,intro=line or name,_logo=prof['_logo'])
    data['_deliver']=['Strona.html','Wizytówka.png','Oferta.docx','Oferta.pdf','Prezentacja.pptx','Logo.png']
    for k,b in kit.materials(data,stop,progress).items():(root/k).write_bytes(b)
    doc=Document()
    for part in (doc.sections[0].header,):
        par=part.paragraphs[0];par.add_run().add_picture(BytesIO(logo),width=Mm(16))
        run=par.add_run('   '+name);run.bold=True;run.font.color.rgb=RGBColor.from_string(c[1:].upper())
    doc.sections[0].footer.paragraphs[0].text=contact
    doc.add_paragraph('');doc.save(str(root/'Papier firmowy.docx'))
    doc=Document(root/'Oferta.docx');doc.sections[0].header.paragraphs[0].add_run().add_picture(BytesIO(logo),width=Mm(16));doc.save(str(root/'Oferta.docx'))
    pic=Image.new('RGB',(640,640),'white');blend(pic,symbol(prof),80,80,480,480);pic.save(root/'Avatar.png')
    design(dict(title=line or name,detail=contact,layout=1),prof,4).save(root/'Baner.png')
    (root/'Podpis.html').write_text('<meta charset="utf-8"><div style="font:16px Arial;color:'+c+'"><img width="62" alt="" src="data:image/png;base64,'+prof['_logo']+'"><br><b>'+escape(name)+'</b><br>'+escape(line)+'<br>'+escape(contact)+'</div>',encoding='utf8')
    (root/'Kolory i pismo.txt').write_text('DM Sans Bold / Regular\n'+'   '.join(palette(d)[0])+'\nPrzed użyciem sprawdź podobieństwo znaku do istniejących marek.',encoding='utf8')
def save(root,i,d,prof,stop,progress):
    if i==0:return brand_job(root,d,prof,stop,progress)
    if i==6:return print_job(root,d,prof,stop,progress)
    if i==1:
        if not d.get('title') and not d.get('paths'):raise ValueError('Dodaj zdjęcie lub tekst.')
        src=photo(d['paths'][0],d,2600) if d.get('paths') else None
        for j in (range(len(FORMATS)) if d.get('all') else [d['format']]):
            stop();progress(FORMATS[j]);design(d,prof,j,source=src).save(root/(FORMATS[j].replace(':','-')+'.png'),dpi=(300,300),compress_level=3)
    else:
        for j,p in enumerate(d['paths']):
            stop();progress(f'Zdjęcie {j+1} z {len(d["paths"])}')
            product(p,d,prof).save(root/f'Produkt-{j+1:02}.png',compress_level=3)
        info=' · '.join(v for v in [prof.get('brand'),d.get('title'),d.get('price')] if v)
        desc=d.get('title','').strip() or 'Produkt'
        if prof.get('brand'):desc+=' • '+prof['brand']
        if d.get('detail'):desc+='. '+d['detail'].strip().rstrip('.')
        if d.get('price'):desc+='. Cena wynosi '+d['price']
        (root/'Opis.txt').write_text(info+'\n\n'+desc+'.\n\n'+'\n'.join(f'{j+1:02} — '+p for j,p in enumerate([Path(path).stem for path in d['paths']])),encoding='utf8')
