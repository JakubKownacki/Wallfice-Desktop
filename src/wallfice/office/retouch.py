"""Non-destructive, resolution independent photo operations for desktops without a GPU."""
from PIL import Image,ImageChops,ImageEnhance,ImageOps,ImageFilter,ImageDraw,ImageStat
from collections import Counter
import math,json,hashlib
from . import quick

def distance(rgb,back):
    d=ImageChops.difference(rgb,back);a,b,c=d.split()
    return ImageChops.lighter(a,ImageChops.lighter(b,c))

def cut(im,tolerance=36,mode='auto',seed=None):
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
    if not mask.getbbox() or mask.getextrema()[0]==255:
        raise ValueError('Nie rozpoznano tła. Wskaż kolor lub skorzystaj z pędzla.')
    return mask.resize(orig,Image.Resampling.BILINEAR) if mask.size!=orig else mask

def point(pair,w,h):
    return tuple(round(max(0,min(1,float(t)))*(size-1)) for t,size in zip(pair,(w,h)))

def render(src,ops):
    im=src.convert('RGBA');im.info.clear();alpha=im.getchannel('A');mask=Image.new('L',im.size,255)
    for op,arg in ops:
        w,h=im.size
        if op=='turn':
            im=im.transpose(Image.Transpose.ROTATE_270);mask=mask.transpose(Image.Transpose.ROTATE_270);alpha=alpha.transpose(Image.Transpose.ROTATE_270)
        elif op=='flip':
            im=ImageOps.mirror(im);alpha=ImageOps.mirror(alpha);mask=ImageOps.mirror(mask)
        elif op=='cut':
            mode,t,seed=arg;mask=cut(im,t,mode,seed)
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
        elif op=='balance':
            v=max(-70,min(70,arg))
            red,g,blue,_=im.split()
            im=Image.merge('RGBA',(red.point(lambda val:val*(1+v/150)),g,blue.point(lambda val:val*(1-v/150)),alpha))
        elif op in ('brightness','contrast','sharp','color'):
            cls={'brightness':ImageEnhance.Brightness,'contrast':ImageEnhance.Contrast,'sharp':ImageEnhance.Sharpness,'color':ImageEnhance.Color}[op]
            im=cls(im).enhance(max(0,min(3,arg)))
        else:raise ValueError('Nieobsługiwana operacja projektu.')
    im.putalpha(ImageChops.multiply(alpha,mask))
    return im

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

def output(im,kind='PNG',background='transparent',preset=0):
    if preset:
        bounds=[None,(1600,1600),(1200,1500),(1920,1080),(700,900)][preset]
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
    return quick.encode(im,kind,quality=95)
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

