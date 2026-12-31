"""Portable overlay data. No external paths, network fetches or fonts from project JSON."""
from io import BytesIO
from functools import lru_cache
import base64,os,re
from pathlib import Path
from PIL import Image,ImageOps,ImageDraw,ImageFont

STYLES={
    'Czytelny':dict(face=0,size=100,color='#ffffff',shade='#12263a',alpha=76,stroke=1,shadow=False),
    'Krótki film':dict(face=2,size=125,color='#ffe260',shade='#000000',alpha=0,stroke=4,shadow=True),
    'Reportaż':dict(face=1,size=108,color='#ffffff',shade='#1b2c38',alpha=85,stroke=0,shadow=False),
    'Kontrast':dict(face=2,size=119,color='#ffffff',shade='#000000',alpha=100,stroke=0,shadow=False),
    'Miętowy':dict(face=2,size=114,color='#8ef5ce',shade='#0f222f',alpha=88,stroke=1,shadow=True)}
def font_path(face):
    fonts=('arial.ttf','times.ttf','arialbd.ttf') if os.name=='nt' else ('DejaVuSans.ttf','DejaVuSerif.ttf','DejaVuSans-Bold.ttf')
    return str(Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts'/fonts[face]) if os.name=='nt' else fonts[face]

def style(value):
    out={}
    for k,lo,hi in [('size',60,160),('face',0,2),('alpha',0,100),('stroke',0,6)]:
        if k in value:
            if type(value[k]) is not int or not lo<=value[k]<=hi:raise ValueError('Sprawdź wygląd napisów.')
            out[k]=value[k]
    for k in ('color','shade'):
        if k in value:
            if not re.fullmatch('#[0-9a-fA-F]{6}',value[k]):raise ValueError('Sprawdź kolor.')
            out[k]=value[k]
    for k in ('shadow','top','box'):
        if k in value:out[k]=bool(value[k])
    if 'face' in out:out['font']=font_path(out['face'])
    if 'alpha' in out:out['box']=out['alpha']>0
    return out

def voice_rows(rows,key,limit):
    last=0;out=[]
    for i,r in enumerate(rows):
        a,b=r.get('dub_time',(r['a'],r['b']))
        if not (type(a)==type(b)==int and last<=a<b<=limit):raise ValueError(f'Głos w wierszu {i+1} nakłada się na sąsiedni. Dopasuj lektora do napisów.')
        last=b
        t=r.get('spoken',{}).get(key,r[key])
        if not isinstance(t,str) or not 1<=len(t.strip())<=350:raise ValueError('Sprawdź tekst lektora.')
        out.append(dict(r,**{'a':a,'b':b,key:t}))
    return out

def encode(im):
    im=im.convert('RGBA');im.thumbnail((1500,1500),Image.Resampling.LANCZOS)
    buf=BytesIO();im.save(buf,'PNG',compress_level=3)
    return base64.b64encode(buf.getvalue()).decode('ascii')

@lru_cache(maxsize=3)
def bitmap(value):
    with Image.open(BytesIO(base64.b64decode(value,validate=True)),formats=('PNG',)) as pic:
        if max(pic.size)>1500:raise ValueError('Za duża warstwa.')
        return pic.convert('RGBA')

def check(layers,limit):
    if not isinstance(layers,list) or len(layers)>24 or sum(len(d.get('png','')) for d in layers)>16000000:
        raise ValueError('Użyj do 24 warstw i 12 MB grafik.')
    for d in layers:
        if not all(type(d[k])==int and 0<=d[k]<=100 for k in ('x','y','width','opacity')) or d['width']<1 or d['anim'] not in (0,1,2):
            raise ValueError('Nieprawidłowa warstwa.')
        if type(d['a'])!=int or type(d['b'])!=int or not (0<=d['a']<d['b']<=limit):raise ValueError('Popraw czas warstwy.')
        if d.get('png'):bitmap(d['png'])
        elif not isinstance(d.get('text'),str) or not 1<=len(d.get('text',''))<=100:raise ValueError('Wpisz do 100 znaków.')
    return layers

@lru_cache(maxsize=6)
def text_bitmap(text):
    font=ImageFont.truetype(font_path(2),60)
    bb=font.getbbox(text)
    pic=Image.new('RGBA',(bb[2]-bb[0]+12,bb[3]-bb[1]+12))
    ImageDraw.Draw(pic).text((6-bb[0],6-bb[1]),text,font=font,fill='white',stroke_width=3,stroke_fill='#0b2031')
    return pic

def compose(im,layers,ms):
    active=[d for d in layers if d['a']<=ms<d['b']]
    if not active:return im
    im=im.copy()
    for d in active:
        pic=bitmap(d['png']) if d.get('png') else text_bitmap(d['text'])
        k=min(1.,(ms-d['a'])/300,(d['b']-ms)/300)
        width=max(1,int(im.width*d['width']/100))
        zoom=1 if d['anim']!=2 else .86+.14*k
        size=max(1,int(width*zoom)),max(1,int(im.height*.97))
        pic=ImageOps.contain(pic,size,Image.Resampling.BILINEAR)
        alpha=pic.getchannel('A').point(lambda n:n*(k if d['anim']==1 else 1)*d['opacity']/100)
        im.paste(pic,(round((im.width-pic.width)*d['x']/100),round((im.height-pic.height)*d['y']/100)),alpha)
    return im

def viewport(im,aspect,crop):
    if aspect=='original':return im
    from .dom_media import canvas
    ratio={'portrait':9/16,'wide':16/9,'square':1}[aspect]
    h=max(2,min(720,int(900/ratio),max(im.size)))
    size=(max(2,round(h*ratio)),h)
    return ImageOps.fit(im,size) if crop else canvas(im,size)


def import_sound(path,folder,limit,stop,progress):
    """Stream local audio into the profile, never put binary PCM into undo history."""
    from . import fala
    import wave,uuid
    token=uuid.uuid4().hex
    target=folder/(token+'.wav')
    frames=0
    try:
        with wave.open(str(target),'wb') as f:
            f.setparams((2,2,44100,0,'NONE',''))
            for block in fala.pcm(path,volume=lambda:100,stop=stop):
                if stop():raise InterruptedError()
                f.writeframesraw(block)
                frames+=len(block)//4
                if frames>=44100*limit/1000:break
                if frames%44100<1024:progress(f'Wczytano {frames//44100} s')
        if stop():raise InterruptedError()
        if frames<500:raise ValueError('Nagranie jest za krótkie.')
        return dict(token=token,a=0,b=min(round(frames*1000/44100),limit),length=round(frames*1000/44100),gain=65)
    except BaseException:
        target.unlink(missing_ok=True)
        raise


def soundtrack(data,folder,limit):
    if not data:return None
    if not isinstance(data,dict) or not re.fullmatch('[a-f0-9]{32}',data.get('token','')):raise ValueError('Sprawdź źródło ścieżki audio.')
    path=folder/(data['token']+'.wav')
    if not path.is_file() or path.is_symlink():raise ValueError('Dodatkowe nagranie jest w pierwotnym profilu. Wróć do tego projektu lub otwórz film MP4.')
    if not all(type(data[k])==int for k in ('gain','a','b','length')) or not (0<=data['gain']<=200 and 0<=data['a']<data['b']<=limit and data['b']-data['a']<=data['length']):
        raise ValueError('Sprawdź czas dodatkowego nagrania.')
    return dict(data,path=path)


def mix_clip(reader,info,pos,n):
    import numpy as np
    output=np.zeros((n,2),dtype='float32')
    start=round(info['a']*44.1)
    first=max(0,start-pos);last=min(n,round(info['b']*44.1)-pos)
    if first<last and info['gain']:
        reader.setpos(min(reader.getnframes(),pos+first-start))
        sound=np.frombuffer(reader.readframes(last-first),dtype='<i2').reshape(-1,2)
        output[first:first+len(sound)]=sound*(info['gain']/3276800.)
    return output


def audition(path,has_audio,info,gain,voice,seconds):
    def play(offset,stop):
        from . import fala
        from contextlib import nullcontext
        import wave,numpy as np
        source=voice(offset,stop) if voice else fala.pcm(path,offset,volume=lambda:100,stop=stop,movie=True) if has_audio else ()
        source=iter(source)
        pos=round(offset*44100)
        end=round(seconds*44100)
        with wave.open(str(info['path']),'rb') if info else nullcontext() as reader:
            while not stop() and pos<end:
                raw=next(source,None)
                if not raw:
                    if not info or pos>=round(info['b']*44.1):break
                    raw=bytes(4*min(end-pos,2048))
                signal=np.frombuffer(raw,dtype='<i2').reshape(-1,2).astype('f')*(1. if voice else gain/100)
                if info:signal+=mix_clip(reader,info,pos,len(signal))*32768
                yield signal.clip(-32768,32767).astype('<i2').tobytes()
                pos+=len(signal)
    return play
