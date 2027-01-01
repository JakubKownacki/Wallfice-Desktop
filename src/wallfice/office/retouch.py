"""Non-destructive, resolution independent photo operations for desktops without a GPU."""
from PIL import Image,ImageChops,ImageEnhance,ImageOps,ImageFilter,ImageDraw,ImageStat
from collections import Counter
import math,json,hashlib
from . import quick

def distance(rgb,back):
    d=ImageChops.difference(rgb,back);a,b,c=d.split()
    return ImageChops.lighter(a,ImageChops.lighter(b,c))

def cut(im,tolerance=36,mode='auto',seed=None):
    from .cutout import trim
    return trim(im,tolerance,mode,seed,_fallback)[0]


def _fallback(im,tolerance=36,mode='auto',seed=None):
    if min(im.size)<4:raise ValueError('Zdjęcie jest za małe.')
    # Fit a per-channel bilinear background and compare against a palette learned from the border.
    orig=im.size
    rgb=im.convert('RGB')
    if max(orig)>2200:rgb.thumbnail((2200,2200),Image.Resampling.LANCZOS)
    w,h=rgb.size;t=max(3,min(175,int(tolerance)))
    if seed:
        diff=distance(rgb,Image.new('RGB',(w,h),rgb.getpixel(point(seed,w,h))))
    else:
        a=max(1,min(9,min(w,h)//20))
        corners=[tuple(ImageStat.Stat(rgb.crop((x,y,x+a,y+a))).median) for y in (0,h-a) for x in (0,w-a)]
        top=Image.new('RGB',(2,2));top.putdata(corners)
        # Pillow's bilinear resize holds the end values outside pixel centers.
        back=top.resize((2*w,2*h),Image.Resampling.BILINEAR).crop((w//2,h//2,w//2+w,h//2+h))
        diff=distance(rgb,back)
        if mode=='auto':
            sample=diff.resize((96,96));edge=[v for j,v in enumerate(sample.tobytes()) if j%96 in (0,95) or j//96 in (0,95)]
            baseline=sorted(edge)[int(len(edge)*.78)]
            t=min(t,max(6,baseline+5))
    mask=diff.point(lambda x:max(0,min(255,(x-t)*255//max(3,t//2))))
    if mode=='auto' and not seed and baseline>18:
        # Learn which colours belong to the background using a border/centre likelihood ratio.
        small=rgb.resize((220,220),Image.Resampling.NEAREST).quantize(80,dither=Image.Dither.NONE)
        rim=Counter();middle=Counter()
        for i,k in enumerate(small.tobytes()):
            x,y=i%220,i//220
            if min(x,y,219-x,219-y)<10:rim[k]+=1
            if 30<x<190 and 30<y<190:middle[k]+=1
        lut=[min(255,max(0,int(110*(middle[k]+1)/(3*rim[k]+1)-65))) if middle[k]+rim[k] else 0 for k in range(256)]
        quant=rgb.quantize(palette=small,dither=Image.Dither.NONE)
        mask=quant.point(lut,'L').filter(ImageFilter.MedianFilter(3))
    if mode=='edge':
        edge=ImageOps.expand(mask.point(lambda x:255 if x else 0),1,fill=0)
        ImageDraw.floodfill(edge,(0,0),128)
        mask=edge.crop((1,1,w+1,h+1)).point(lambda x:0 if x==128 else 255)
    if mode=='auto' and not seed and baseline<=18:
        # Keep openings in products and logos transparent. Edge mode protects interiors.
        mask=mask.filter(ImageFilter.GaussianBlur(.52))
    if not mask.getbbox() or mask.getextrema()[0]==255:
        raise ValueError('Nie rozpoznano tła. Wskaż kolor lub skorzystaj z pędzla.')
    return mask.resize(orig,Image.Resampling.BILINEAR) if mask.size!=orig else mask

def point(pair,w,h):
    return tuple(round(max(0,min(1,float(t)))*(size-1)) for t,size in zip(pair,(w,h)))

def render(src,ops,cache=None,*,cancel=None):
    im=src.convert('RGBA');im.info.clear();alpha=im.getchannel('A');mask=Image.new('L',im.size,255)
    for step,(op,arg) in enumerate(ops):
        if cancel and cancel():
            raise InterruptedError("Anulowano obróbkę zdjęcia.")
        w,h=im.size
        if op=='caption':continue
        if op=='shadow':
            if not isinstance(arg,bool):raise ValueError('Sprawdź efekt cienia.')
            continue
        if op=='mend':im=mend(im,arg)
        elif op=='restore':im=restore_photo(im,cancel=cancel)
        elif op=='tint':
            palette=[('#112639','#ffeedb','#bd8b71'),('#222638','#faf1de','#789690'),('#302012','#fff3d4','#ae835e')][arg]
            im=ImageOps.colorize(ImageOps.grayscale(im),*palette).convert('RGBA')
        elif op=='upscale':
            if w*h>6400000:raise ValueError('Powiększenie 2× obsługuje oryginał do 6,4 megapiksela.')
            size=w*2,h*2
            im=im.resize(size,Image.Resampling.LANCZOS).filter(ImageFilter.UnsharpMask(.9,24,4))
            alpha=alpha.resize(size);mask=mask.resize(size)
        elif op=='turn':
            im=im.transpose(Image.Transpose.ROTATE_270);mask=mask.transpose(Image.Transpose.ROTATE_270);alpha=alpha.transpose(Image.Transpose.ROTATE_270)
        elif op=='flip':
            im=ImageOps.mirror(im);alpha=ImageOps.mirror(alpha);mask=ImageOps.mirror(mask)
        elif op=='cut':
            from .cutout import trim,unmix
            mode,t,seed=arg
            key=repr(ops[:step+1]) if cache is not None else None
            if cache is not None and key in cache:
                stored,base=cache[key];mask=stored.copy()
            else:
                mask,base=trim(im,t,mode,seed,_fallback)
                if cache is not None:
                    cache.clear();cache[key]=(mask.copy(),base)
            im=unmix(im,mask,base)
        elif op=='stroke':
            action,width,pairs=arg;pts=[point(p,w,h) for p in pairs]
            size=max(1,round(min(w,h)*min(.5,max(.001,width))))
            brush=Image.new('L',im.size,0);draw=ImageDraw.Draw(brush)
            draw.line(pts,255,width=size,joint='curve')
            for x,y in (pts[0],pts[-1]):
                r=size//2;draw.ellipse((x-r,y-r,x+r,y+r),fill=255)
            replacement=mask.filter(ImageFilter.GaussianBlur(min(15,size/4))) if action=='soft' else (255 if action=='keep' else 0)
            mask.paste(replacement,mask=brush)
        elif op=='feather':mask=mask.filter(ImageFilter.GaussianBlur(max(0,min(18,float(arg)))))
        elif op=='crop':
            x,y=point(arg[0],w,h);a,b=point(arg[1],w,h)
            bounds=(min(x,a),min(y,b),max(x,a)+1,max(y,b)+1)
            if min(abs(a-x),abs(b-y))<3:raise ValueError('Zaznacz większy obszar.')
            im=im.crop(bounds);alpha=alpha.crop(bounds);mask=mask.crop(bounds)
        elif op=='scan':
            if len(arg)!=4:raise ValueError('Wskaż cztery narożniki.')
            a,b,c,d=[point(p,w,h) for p in arg]
            width=round(max(math.dist(a,b),math.dist(c,d)));height=round(max(math.dist(a,d),math.dist(b,c)))
            if min(width,height)<8 or width*height>min(55_000_000,2*w*h):raise ValueError('Sprawdź położenie narożników.')
            def fix(pic):return pic.transform((width,height),Image.Transform.QUAD,a+d+c+b,Image.Resampling.BICUBIC)
            im=fix(im);alpha=fix(alpha);mask=fix(mask)
        elif op in ('auto_photo','negative','denoise','shadows','lights'):
            from .photo_lab import adjust
            im=adjust(im,op,arg,cancel=cancel)
        elif op=='balance':
            v=max(-70,min(70,arg))
            red,g,blue,_=im.split()
            im=Image.merge('RGBA',(red.point(lambda val:val*(1+v/150)),g,blue.point(lambda val:val*(1-v/150)),alpha))
        elif op in ('brightness','contrast','sharp','color'):
            cls={'brightness':ImageEnhance.Brightness,'contrast':ImageEnhance.Contrast,'sharp':ImageEnhance.Sharpness,'color':ImageEnhance.Color}[op]
            im=cls(im).enhance(max(0,min(3,arg)))
        else:raise ValueError('Nieobsługiwana operacja projektu.')
    im.putalpha(ImageChops.multiply(alpha,mask))
    if next((v for k,v in reversed(ops) if k=='shadow'),False):
        radius=max(1,min(46,min(im.size)//55))
        shade=Image.new('RGBA',im.size,(5,25,40,0))
        alpha=im.getchannel('A').filter(ImageFilter.GaussianBlur(radius)).point(lambda n:n*0.42)
        matte=Image.new('L',im.size,0);matte.paste(alpha,(radius,2*radius));shade.putalpha(matte)
        shade.alpha_composite(im);im=shade
    return caption(im,last_title(ops))

def backdrop(im,kind):
    if kind=='transparent':return im
    if kind=='checker':
        tile=Image.new('RGB',(28,28),'#ffffff');d=ImageDraw.Draw(tile)
        for x in (0,14):d.rectangle((x,x,x+13,x+13),'#ced8df')
        bg=Image.new('RGB',im.size)
        for x in range(0,im.width,28):
            for y in range(0,im.height,28):bg.paste(tile,(x,y))
    else:bg=Image.new('RGB',im.size,kind)
    bg.paste(im,mask=im.getchannel('A'));return bg

def output(im,kind='PNG',background='transparent',preset=0,quality=95):
    if preset:
        bounds=[None,(1600,1600),(1200,1500),(1920,1080),(700,900),(1080,1920),(1280,720),(1080,1080)][preset]
        box=im.getchannel('A').getbbox()
        if not box:raise ValueError('Obraz jest pusty. Sprawdź maskę.')
        obj=im.crop(box);obj.thumbnail(tuple(round(k*.94) for k in bounds),Image.Resampling.LANCZOS)
        im=Image.new('RGBA',bounds)
        im.paste(obj,((bounds[0]-obj.width)//2,(bounds[1]-obj.height)//2))
    if background=='transparent' and kind=='JPEG':background='white'
    im=backdrop(im,background)
    if im.mode=='RGBA':
        # Drop color samples hidden by a fully transparent mask in the exported copy.
        im=im.copy()
        im.paste((0,0,0,0),mask=im.getchannel('A').point(lambda x:0 if x else 255))
    im.info.clear()
    if kind=='PDF':return quick.encode(quick.white(im),'PDF',resolution=144,quality=95)
    return quick.encode(im,kind,quality=quality)
def project(path,ops):
    from .rescue import digest
    return json.dumps({'format':'Wallfice photo 1','sha256':digest(path),'steps':ops},ensure_ascii=False).encode('utf-8')
def load(path,raw):
    from .rescue import digest
    if len(raw)>6000000:raise ValueError('Zbyt duży projekt.')
    obj=json.loads(raw)
    if obj['format']!='Wallfice photo 1' or obj['sha256']!=digest(path):raise ValueError('Projekt wymaga właściwego zdjęcia źródłowego.')
    if not isinstance(obj['steps'],list) or len(obj['steps'])>1000:raise ValueError('Nieprawidłowa historia zmian.')
    return obj['steps']


def last_title(steps):
    for key,value in reversed(steps):
        if key=='caption':return value
    return ''

def title_size(im,text):
    from PIL import ImageFont
    from pathlib import Path
    if not isinstance(text,str) or len(text)>90 or any(ord(x)<32 for x in text):
        raise ValueError('Wpisz do 90 znaków w jednym wierszu.')
    fontfile=Path(__file__).parents[1]/'resources'/'DMSans_700Bold.ttf'
    font=ImageFont.truetype(str(fontfile),100)
    scale=min(im.height*.10,im.width*.90*100/max(1,font.getlength(text)))
    if scale<8:raise ValueError('Skróć podpis lub wybierz większy obraz.')
    return ImageFont.truetype(str(fontfile),int(scale))

def caption(im,text):
    if not text:return im
    font=title_size(im,text)
    w,h=im.size
    pen=ImageDraw.Draw(im)
    pen.rectangle((0,int(.80*h),w,h),fill='#102f47')
    pen.rectangle((0,int(.80*h),w,int(.80*h)+max(1,h//160)),fill='#35debc')
    pen.text((w*.05,h*.90+max(1,h//330)),text,font=font,fill='#031c2b',anchor='lm')
    pen.text((w*.05,h*.90),text,font=font,fill='white',anchor='lm')
    return im

def advertisement(src,steps):
    """Editable SVG text over stripped raster content. No original metadata, unmasked pixels or scripts."""
    from html import escape
    from base64 import b64encode
    im=render(src,[pair for pair in steps if pair[0]!='caption'])
    w,h=im.size;label=last_title(steps)
    encoded=b64encode(output(im)).decode('ascii')
    overlay=''
    if label:
        font=title_size(im,label)
        overlay=f'<rect y="{h*.8}" width="{w}" height="{h*.2}" fill="#102f47"/><rect y="{h*.8}" width="{w}" height="{max(1,h//160)}" fill="#35debc"/><text x="{w*.05}" y="{h*.90}" dominant-baseline="central" font-family="DM Sans, Arial, sans-serif" font-weight="700" font-size="{font.size}" fill="#fff">{escape(label)}</text>'
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}"><image width="{w}" height="{h}" href="data:image/png;base64,{encoded}"/>{overlay}</svg>'.encode()

def portable(path,ops):
    from io import BytesIO
    from zipfile import ZipFile,ZIP_DEFLATED
    from pathlib import Path
    path=Path(path)
    if path.stat().st_size>64_000_000:raise ValueError('Dla plików ponad 64 MB skopiuj osobno oryginał i projekt.')
    if path.suffix.lower() in quick.RAW:
        quick.pic(path)
    else:
        with Image.open(path) as src:
            ext=Image.registered_extensions().get(path.suffix.lower())
            if not ext or src.format!=ext:raise ValueError('Sprawdź rozszerzenie zdjęcia.')
            src.verify()
    raw=path.read_bytes()
    if not raw or len(raw)>64_000_000:raise ValueError('Otwórz ponownie zdjęcie.')
    history=project(path,ops)
    if hashlib.sha256(raw).hexdigest()!=json.loads(history)['sha256']:raise ValueError('Zdjęcie zostało zmienione.')
    load(path,history)
    buf=BytesIO()
    original='Oryginal'+path.suffix.lower()
    with ZipFile(buf,'w') as z:
        z.writestr(original,raw)
        z.writestr('Edycja.wfoto',history,compress_type=ZIP_DEFLATED)
        z.writestr('Czytaj.txt',('Rozpakuj ZIP. Otwórz w edytorze zdjęć plik '+original+' i wczytaj historię z Edycja.wfoto. Archiwum zawiera oryginał wraz z jego metadanymi.').encode('utf-8-sig'))
    return buf.getvalue()

def _repeat_patch(img,known):
    """Match the rim against nearby intact texture, otherwise use diffusion."""
    import numpy as np
    y,x=np.nonzero(~known)
    if not len(x):return
    l,r,t,b=x.min(),x.max()+1,y.min(),y.max()+1
    height,width=known.shape
    if max(r-l,b-t)>300 or min(l,t,width-r,height-b)<3:return
    rim=Image.fromarray((~known).astype('uint8')*255).filter(ImageFilter.MaxFilter(7))
    yy,xx=np.nonzero((np.asarray(rim)>0)&known)
    if not len(xx):return
    step=max(1,len(xx)//220)
    xx,yy=xx[::step],yy[::step]
    ref=img[yy,xx]
    variation=ref.std(axis=0).mean()
    if variation<8:return
    best=(float('inf'),0,0)
    # A translated bounding box must not overlap any painted pixel.
    for horizontal in (True,False):
        span=(r-l) if horizontal else (b-t)
        for move in range(span+3,span+62):
            for sign in (-1,1):
                for shift in (0,-1,1,-2,2,-4,4):
                    dx,dy=(sign*move,shift) if horizontal else (shift,sign*move)
                    if min(l+dx,t+dy,width-r-dx,height-b-dy)<3:continue
                    delta=img[yy+dy,xx+dx]-ref
                    score=float(np.abs(delta).mean())
                    if score<best[0]:best=(score,dx,dy)
                    if score<.35:break
                if best[0]<.35:break
            if best[0]<.35:break
        if best[0]<.35:break
    error,dx,dy=best
    if error>min(19,variation*.45):return
    result=img.copy()
    result[y,x]=img[y+dy,x+dx]
    return result

def mend(im,arg):
    """Fill a brush mask from nearby pixels, with a coarse-to-fine harmonic extension."""
    import numpy as np
    width,pts=arg
    if not 0<width<=.4 or not 1<=len(pts)<=100000:raise ValueError('Zaznacz mniejszy obiekt.')
    w,h=im.size
    points=[point(p,w,h) for p in pts]
    diameter=max(3,round(width*min(w,h)))
    r=diameter//2
    xs,ys=zip(*points)
    margin=diameter+64
    box=max(min(xs)-margin,0),max(min(ys)-margin,0),min(w,max(xs)+margin+1),min(h,max(ys)+margin+1)
    src=im.crop(box);ink=Image.new('L',src.size)
    draw=ImageDraw.Draw(ink);path=[(x-box[0],y-box[1]) for x,y in points]
    draw.line(path,255,width=diameter,joint='curve')
    for x,y in (path[0],path[-1]):draw.ellipse((x-r,y-r,x+r,y+r),255)
    if ink.getextrema()[0]:raise ValueError('Zostaw nieco tła wokół zaznaczenia.')
    # A thin scratch needs local continuation of gradients at full resolution.
    # Retain exemplar search for wide masks and repeated patterns.
    if diameter <= 12 and src.width*src.height <= 3_000_000:
        from .cutout import cv
        c=cv()
        rgb=np.asarray(src.convert("RGB"))
        # Rasterise slanted strokes with round joins, as in the preview.
        # Integer diagonal widths can otherwise leave a one-pixel seam.
        if any(x!=u and y!=v for (x,y),(u,v) in zip(path,path[1:])):
            coverage=np.zeros((src.height,src.width),dtype=np.uint8)
            c.polylines(coverage,[np.int32(path)],False,255,diameter-1,c.LINE_AA)
            ink=Image.fromarray(np.uint8(coverage>=128)*255)
            if ink.getextrema()[0]:raise ValueError('Zostaw nieco tła wokół zaznaczenia.')
        mask=np.asarray(ink)
        filled=c.inpaint(rgb,mask,3,c.INPAINT_NS)
        # Relax the fill against undamaged boundary pixels only.
        active=mask>0
        kernel=np.array([[0,.25,0],[.25,0,.25],[0,.25,0]],dtype='f')
        filled=filled.astype('f')
        for _ in range(16):
            filled[active]=c.filter2D(filled,-1,kernel)[active]
        filled=np.uint8(filled+.5)
        out=im.copy()
        out.paste(Image.fromarray(filled),box,ink)
        if im.mode=="RGBA":out.putalpha(im.getchannel("A"))
        return out
    region=src.copy();region.thumbnail((900,900))
    known=np.asarray(ink.resize(region.size,Image.Resampling.BOX))<20
    if not known.any():raise ValueError('Zmniejsz zaznaczenie.')
    img=np.asarray(region.convert('RGB'),dtype=np.float32)
    def diffuse(a,valid):
        if not valid.any():return np.zeros_like(a)
        if valid.all():return a
        if min(a.shape[:2])<=6:
            result=np.broadcast_to(a[valid].mean(axis=0),a.shape).copy()
        else:
            p=np.pad(a*valid[:,:,None],((0,len(a)%2),(0,a.shape[1]%2),(0,0)),mode='edge')
            v=np.pad(valid,((0,len(a)%2),(0,a.shape[1]%2)),mode='edge')
            l,k=p.shape[:2]
            count=v.reshape(l//2,2,k//2,2).sum((1,3))
            mean=p.reshape(l//2,2,k//2,2,3).sum((1,3))/np.maximum(count[:,:,None],1)
            coarse=diffuse(mean.astype('f'),count>0)
            result=np.array(Image.fromarray(coarse.astype('uint8')).resize((a.shape[1],a.shape[0]),Image.Resampling.BILINEAR),dtype='f')
        result[valid]=a[valid]
        for j in range(9):
            b=np.pad(result,((1,1),(1,1),(0,0)),mode='edge')
            result=(b[:-2,1:-1]+b[2:,1:-1]+b[1:-1,:-2]+b[1:-1,2:])*.25
            result[valid]=a[valid]
        return result
    fill=_repeat_patch(img,known)
    if fill is None:fill=diffuse(img,known)
    fixed=Image.fromarray(fill.astype('uint8')).resize(src.size,Image.Resampling.BICUBIC)
    out=im.copy();out.paste(fixed,box,ink.filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.GaussianBlur(.65)))
    if im.mode=='RGBA':out.putalpha(im.getchannel('A'))
    return out

def restore_photo(im,*,cancel=None):
    rgb=im.convert('RGB')
    clean=rgb.filter(ImageFilter.MedianFilter(3))
    diff=distance(rgb,clean)
    # Treat isolated dust more strongly than adjacent detail (letters and edges).
    contrast=diff.point(lambda v:min(255,max(0,(v-38)*7)))
    cluster=contrast.filter(ImageFilter.BoxBlur(1))
    dust=ImageChops.multiply(contrast,cluster.point(lambda n:max(48,255-max(0,n-32)*3)))
    rgb=Image.composite(clean,rgb,dust)
    from .photo_lab import grain_sigma,reduce_grain
    grain=grain_sigma(rgb)
    if grain>4:
        rgb=reduce_grain(rgb,min(.55,grain/25),grain,cancel=cancel)
    sample=rgb.copy()
    sample.thumbnail((400,400))
    histogram=ImageOps.grayscale(sample).histogram()
    import numpy as np
    counts=np.cumsum(histogram)
    low,high=np.searchsorted(counts,counts[-1]*np.array([.01,.99]))
    if 12 < high-low < 204:
        stretch=ImageOps.autocontrast(rgb,cutoff=.25,preserve_tone=True)
        rgb=Image.blend(rgb,stretch,min(.85,(214-int(high-low))/120))
    result=rgb.filter(ImageFilter.UnsharpMask(radius=1.1,percent=24,threshold=8)).convert('RGBA')
    if im.mode=='RGBA':result.putalpha(im.getchannel('A'))
    return result
