"""Offline narration with a bounded in-memory PCM cache; streaming short-form export."""
from pathlib import Path
from fractions import Fraction
from collections import OrderedDict
from io import BytesIO
from threading import RLock
import re,wave,base64,math,hashlib
from .workshop import amount

def form(n,words):
    return words[0 if n==1 else 1 if n%10 in (2,3,4) and n%100 not in (12,13,14) else 2]
def number(n):
    if n<20:return 'zero jeden dwa trzy cztery pięć sześć siedem osiem dziewięć dziesięć jedenaście dwanaście trzynaście czternaście piętnaście szesnaście siedemnaście osiemnaście dziewiętnaście'.split()[n]
    if n<100:
        word='- - dwadzieścia trzydzieści czterdzieści pięćdziesiąt sześćdziesiąt siedemdziesiąt osiemdziesiąt dziewięćdziesiąt'.split()[n//10];rest=n%10
    elif n<1000:
        word='- sto dwieście trzysta czterysta pięćset sześćset siedemset osiemset dziewięćset'.split()[n//100];rest=n%100
    else:
        big,rest=divmod(n,1000);word=('' if big==1 else number(big)+' ')+form(big,['tysiąc','tysiące','tysięcy'])
    return word+(' '+number(rest) if rest else '')
def pronounce(text,custom=''):
    changes={}
    for line in custom.splitlines():
        if not line.strip():continue
        k,sep,v=line.partition('=')
        if not sep or not k.strip() or not v.strip() or len(v)>120:raise ValueError('W słowniku podaj słowo i wymowę po znaku =, w osobnych wierszach.')
        changes[k.strip().casefold()]=v.strip()
    if changes:text=re.sub(r'(?<!\w)(?:'+'|'.join(map(re.escape,sorted(changes,key=len,reverse=True)))+r')(?!\w)',lambda m:changes.get(m[0].casefold(),m[0]),text,flags=re.I)
    # Numbers with spaces as thousands separators are common in Polish price lists.
    text=re.sub(r'(?<![\w.,])(\d{1,3})[ \u00a0\u202f](\d{3})(?=(?:[,.]\d{1,2})?\s*(?:zł|pln)\b)',r'\1\2',text,flags=re.I)
    for k,v in [('PDF','pe de ef'),('WWW','wu wu wu'),('USB','u es be'),('AI','ej aj')]:
        text=re.sub(r'(?<!\w)'+k+r'(?!\w)',v,text)
    text=re.sub(r'(?<!\w)wallfice(?!\w)','łol fis',text,flags=re.I)
    def contact(m):
        label = "telefon" if m[1].lower().startswith("tel") else m[1]
        digits = " ".join(number(int(n)) for n in m[3] if n.isdigit())
        return label + (" plus czterdzieści osiem " if m[2] else " ") + digits
    text=re.sub(r'(?i)\b(tel\.|telefon:?|zadzwoń pod numer)\s*(\+48[ -]?)?((?:\d[ -]?){8}\d)(?![ -]?\d)',contact,text)
    def units(m):
        n=int(m[1])
        forms={"kg":("kilogram","kilogramy","kilogramów"),"km":("kilometr","kilometry","kilometrów"),
               "cm":("centymetr","centymetry","centymetrów"),"mm":("milimetr","milimetry","milimetrów")}
        return number(n)+' '+form(n,forms[m[2]])
    text=re.sub(r'(?<![\w.,])(\d{1,6})\s*(km|kg|cm|mm)(?![\w/²³])',units,text)
    def clock(m):
        before=(m[1] or '').lower()
        when=before.startswith('o') and len(before)>1
        hour=int(m[2]); minute=int(m[3])
        if not hour:
            if not minute:
                return 'o północy' if when else 'północ'
            minutes = 'minutę' if minute==1 else number(minute)
            if minute!=1:
                if minute%10==2 and minute!=12:
                    minutes=minutes.removesuffix('dwa')+'dwie'
                minutes+=' '+form(minute,['minuta','minuty','minut'])
            return minutes+' po północy'
        words='- pierwsza druga trzecia czwarta piąta szósta siódma ósma dziewiąta dziesiąta jedenasta dwunasta trzynasta czternasta piętnasta szesnasta siedemnasta osiemnasta dziewiętnasta dwudziesta'.split()
        parts=[hour] if hour<=20 else [20,hour-20]
        phrase=' '.join(('drugiej' if n==2 else words[n][:-1]+'ej') if when else words[n] for n in parts)
        return ('o ' if when else 'godzina ' if before else '')+phrase+(' '+('zero ' if minute<10 else '')+number(minute) if minute else '')
    text=re.sub(r'(?<![\w:])((?:o\s+(?:godz(?:inie|\.)\s+)?|godz(?:ina|\.)\s+))?([01]?\d|2[0-3]):([0-5]\d)(?![\w:])',clock,text,flags=re.I)
    def money(m):
        n=int(m[1]);g=int((m[2] or '0').ljust(2,'0'))
        return number(n)+' '+form(n,['złoty','złote','złotych'])+(' i '+number(g)+' '+form(g,['grosz','grosze','groszy']) if g else '')
    text=re.sub(r'(?<![\d.,])(\d{1,6})(?:[,.](\d{1,2}))?\s*(?:zł|pln)\b',money,text,flags=re.I)
    text=re.sub(r'(?<![\w.,])(\d{1,6})[,.](\d{1,3})\s*%',lambda m:number(int(m[1]))+' przecinek '+' '.join(number(int(n)) for n in m[2])+' procent',text)
    text=re.sub(r'(?<![\w.,])(\d{1,6})\s*m²(?!\w)',lambda m:number(int(m[1]))+' '+form(int(m[1]),['metr kwadratowy','metry kwadratowe','metrów kwadratowych']),text)
    text=re.sub(r'(?<![\d.,])(\d{1,6})\s*%',lambda m:number(int(m[1]))+' procent',text)
    text=re.sub(r'(?<![\w.,])([1-9]\d{0,5}|0)(?!\w|[.,]\d)',lambda m:number(int(m[1])),text)
    for k,v in [('np.','na przykład'),('m.in.','między innymi'),('itd.','i tak dalej'),('ok.','około'),('godz.','godzina'),('tel.','telefon'),('ul.','ulica'),('m²','metrów kwadratowych')]:
        text=re.sub(r'(?<!\w)'+re.escape(k)+r'(?!\w)',v,text,flags=re.I)
    return ' '.join(text.replace('[',' ').replace(']',' ').split())
def phrases(text):
    from .phrasing import sentences
    yield from sentences(text, narration=True)




_cache=OrderedDict();_lock=RLock()
def clips(rows,engine,speed,stop,progress):
    from . import voice,natural
    import numpy as np
    keys=[(engine,speed,hashlib.sha256(v.encode()).digest()) for v in rows]
    with _lock:known={k:_cache[k] for k in keys if k in _cache}
    need=dict((k,v) for k,v in zip(keys,rows) if k not in known)
    def classic():
        for line in need.values():
            stop()
            buf=BytesIO()
            voice.narrate([dict(pl=line,a=0,b=55000)],'pl',buf,55,stop,lambda s:None,speed=speed,volume=95)
            buf.seek(0)
            with wave.open(buf,'rb') as f:arr=np.frombuffer(f.readframes(f.getnframes()),dtype='<i2')
            ids=np.flatnonzero(arr);yield arr[:ids[-1]+1].copy() if len(ids) else arr[:1].copy()
    if need:
        generator=natural.render(list(need.values()),engine,speed,stop,progress) if engine else classic()
        from contextlib import closing
        with closing(generator):
            for j,(k,sound) in enumerate(zip(need,generator,strict=True)):
                stop();progress(f'Lektor • {j+1} z {len(need)} nowych wypowiedzi')
                if engine:sound=voice._fit(sound,22050,len(sound)*2).astype('<i2')
                known[k]=sound
                with _lock:
                    _cache[k]=sound
                    while sum(v.nbytes for v in _cache.values())>16000000:_cache.popitem(last=False)
    return [known[k] for k in keys]
def narration(d,stop,progress):
    from . import natural
    import numpy as np
    text=d.get('text','').strip()
    if not text or len(text)>5000:raise ValueError('Wpisz do 5000 znaków tekstu dla lektora.')
    lines=[];original=[]
    for line in phrases(text):
        if line.strip():
            part=pronounce(line,d.get('dictionary',''))
            if not part or len(part)>320:raise ValueError('Podziel długie zdanie na krótsze wiersze lub sprawdź wymowę.')
            lines.append(part);original.append(line)
    choice=d['engine'] if 'engine' in d else natural.polish_default()
    if choice not in (0,1,2):raise ValueError('Wybierz głos z listy.')
    engine=['','gosia','darkman'][choice]
    if engine and natural.missing([engine]):raise ValueError('Wybierz głos wbudowany lub kliknij Pobierz głos w narzędziu Lektor polski.')
    if len(lines)>180 or sum(map(len,lines))>9500:raise ValueError('Podziel nagranie na części do 180 wypowiedzi i 9500 znaków po rozwinięciu skrótów.')
    sounds=clips(lines,engine,d.get('speed',155 if engine=='gosia' else 160),stop,progress)
    gap=np.zeros(round(d.get('pause',300 if engine=='gosia' else 260)*44.1),dtype='<i2')
    track=[];cues=[];pos=0
    for line,clip in zip(original,sounds):
        if track:track.append(gap);pos+=len(gap)
        cues.append((pos,pos+len(clip),line));track.append(clip);pos+=len(clip)
    return np.concatenate(track),cues
def speak(root,d,profile,stop,progress):
    data,cues=narration(d,stop,progress)
    with wave.open(str(root/'Lektor.wav'),'wb') as out:
        out.setparams((1,2,44100,0,'NONE',''));out.writeframes(data.tobytes())
    def stamp(n):
        t=round(n/44.1);return f'{t//3600000:02}:{t//60000%60:02}:{t//1000%60:02},{t%1000:03}'
    s='\n\n'.join(f'{i}\n{stamp(a)} --> {stamp(b)}\n{txt}' for i,(a,b,txt) in enumerate(cues,1))
    (root/'Napisy.srt').write_text(s,encoding='utf-8-sig')

IMAGES=('.jpg','.jpeg','.png','.webp','.bmp')
def inspect_clip(path,length,stop):
    import av,numpy as np
    with av.open(str(path),options={'protocol_whitelist':'file'}) as src:
        v=src.streams.video[0];duration=float(v.duration*v.time_base) if v.duration else (src.duration or 0)/1000000
        if not 0<duration<=7200:raise ValueError('Sprawdź długość nagrania (do dwóch godzin).')
        best=(-1,0);prev=None
        for t in np.linspace(0,max(0,duration-length),min(10,max(1,int(duration)))):
            stop();src.seek(int(t/v.time_base),stream=v)
            f=next(src.decode(v),None)
            if not f:continue
            img=f.reformat(width=96,height=54,format='gray').to_ndarray().astype(float)
            motion=min(30,np.abs(prev-img).mean()) if prev is not None else 0
            score=motion+np.abs(np.diff(img,axis=1)).mean()-.14*abs(img.mean()-125)
            if score>best[0]:best=score,float(t)
            prev=img
        return best[1],duration
def audio_for(path,t,n,stop):
    import av,numpy as np
    sound=np.zeros(n,'f')
    if Path(path).suffix.lower() in IMAGES:return sound
    with av.open(str(path),options={'protocol_whitelist':'file'}) as src:
        if not src.streams.audio:return sound
        a=src.streams.audio[0];src.seek(int(t*1000000));res=av.AudioResampler(format='flt',layout='mono',rate=44100)
        pos=0
        for x in src.decode(a):
            stop()
            for chunk in res.resample(x):
                offset=round((chunk.time-t)*44100) if chunk.time is not None else pos
                arr=chunk.to_ndarray().ravel();pos=offset+len(arr)
                if offset>=n:break
                if pos>0:sound[max(0,offset):min(pos,n)]=arr[max(0,-offset):min(n-offset,len(arr))]
            if pos>=n:break
    rms=float(np.sqrt(np.mean(sound*sound)))
    if rms>.0001:sound*=min(3,.145/rms)
    return sound
def moments(path,t,ts,size,stop,fit):
    import av
    from PIL import ImageOps,Image
    from .atelier_art import picture
    from .dom_media import orientation
    def canvas(pic):
        if not fit:return ImageOps.fit(pic,size,method=Image.Resampling.BILINEAR)
        im=Image.new('RGB',size,'#112839');p=ImageOps.contain(pic,size);im.paste(p,((size[0]-p.width)//2,(size[1]-p.height)//2));return im
    if Path(path).suffix.lower() in IMAGES:
        im=canvas(picture(path).convert('RGB'))
        for j in range(len(ts)):
            if fit:
                yield im
                continue
            zoom=round(j/len(ts)*min(size)*.035);y=round(zoom*size[1]/size[0])
            yield im.crop((zoom,y,im.width-zoom,im.height-y)).resize(size,Image.Resampling.BILINEAR)
        return
    with av.open(str(path),options={'protocol_whitelist':'file'}) as src:
        v=src.streams.video[0];angle=orientation(v);src.seek(int(t/v.time_base),stream=v)
        it=src.decode(v);frame=None;pic=None
        for pos in ts:
            while frame is None or (frame.time or 0)<t+pos-.015:
                stop();new=next(it,None)
                if new is None:break
                frame=new;pic=None
                if frame.time is None:break
            if frame is None:raise ValueError('Nie można odczytać klatek wideo.')
            if pic is None:
                pic=frame.to_image()
                if angle:pic=pic.rotate(angle,expand=True)
                pic=canvas(pic)
            yield pic
def movie(root,d,profile,stop,progress):
    import av,numpy as np
    from PIL import Image,ImageDraw
    from .atelier_art import symbol,blend,write
    paths=d['paths'];size=[(720,1280),(1280,720),(720,720)][d.get('aspect',0)];w,h=size
    seconds=d.get('seconds',30);fps=25;step=44100//fps;count=fps*seconds
    if not 1<=len(paths)<=min(seconds,24):raise ValueError('Dodaj od jednego do 24 ujęć. Zostaw przynajmniej sekundę na każde.')
    mix=np.zeros(count*step,'f');mark=symbol(profile);notes=[]
    lines=[x.strip() for x in d.get('title','').splitlines() if x.strip()]
    if d.get('read') and lines:
        lector,cues=narration(dict(d,text='\n'.join(lines)),stop,progress)
        if len(lector)>len(mix):raise ValueError('Lektor nie mieści się w filmie. Skróć napisy lub wydłuż reklamę.')
    else:cues=[]
    with av.open(str(root/'Reklama.mp4'),'w') as dst:
        v=dst.add_stream('libx264',rate=fps);v.width=w;v.height=h;v.pix_fmt='yuv420p'
        v.options={'crf':'21','preset':'veryfast','threads':'2'}
        a=dst.add_stream('aac',rate=44100);a.layout='mono';prev=None;index=0
        for j,path in enumerate(paths):
            stop();progress('Wybór ujęcia • '+str(j+1)+' z '+str(len(paths)))
            frames=round((j+1)*count/len(paths))-index
            t,duration=(0,frames/fps) if Path(path).suffix.lower() in IMAGES else inspect_clip(path,frames/fps,stop)
            n=max(1,min(round((duration-t)*fps),frames+(fps*2 if d.get('trim') else 0)))
            snd=audio_for(path,t,n*step,stop).reshape(n,step)
            active=np.max(np.abs(snd),axis=1)>.014
            mask=np.convolve(active.astype(int),np.ones(min(n,9),int),'same')>0
            ids=np.flatnonzero(mask) if d.get('trim') and mask.any() else np.arange(n)
            ids=ids[:frames];notes.append(f'{j+1}. {Path(path).name} • od {t:.2f} s • {len(ids)/fps:.2f} s nagrania • {frames/fps:.2f} s na osi')
            segment=snd[ids].flatten();ramp=min(700,len(segment)//2);segment[:ramp]*=np.linspace(0,1,ramp);segment[-ramp:]*=np.linspace(1,0,ramp)
            mix[index*step:index*step+len(segment)]=segment
            ts=np.pad(ids,(0,frames-len(ids)),mode='edge')/fps
            prev_last=prev
            for k,frame in enumerate(moments(path,t,ts,size,stop,d.get('fit',False))):
                stop()
                if index%25==0:progress(f'Montaż • {index//25} z {seconds} s')
                if k<6 and prev_last is not None:frame=Image.blend(prev_last,frame,(k+1)/7)
                prev=frame;frame=frame.copy()
                caption=next((x for b,e,x in cues if b<=index*step<e),'') if cues else lines[min(len(lines)-1,index*len(lines)//count)] if lines else ''
                pen=ImageDraw.Draw(frame)
                if mark and not d.get('artwork'):
                    pen.rounded_rectangle((24,24,112,112),10,'white');blend(frame,mark,29,29,78,78)
                if caption and not d.get('artwork'):
                    pen.rounded_rectangle((w*.06,h*.71,w*.94,h*.9),14,'#102437')
                    write(frame,caption,(w*.095,h*.75,w*.81,h*.135),min(w,h)*.062,'white',strict=True)
                f=av.VideoFrame.from_image(frame);f.pts=index;f.time_base=Fraction(1,fps)
                for packet in v.encode(f):dst.mux(packet)
                index+=1
        for packet in v.encode():dst.mux(packet)
        if cues:
            for b,e,x in cues:
                mix[b:e]*=.2
                n=min(b,4410);mix[b-n:b]*=np.linspace(1,.2,n);n=min(len(mix)-e,4410);mix[e:e+n]*=np.linspace(.2,1,n)
            mix[:len(lector)]+=lector/32768
        for n in range(0,len(mix),1024):
            stop();f=av.AudioFrame.from_ndarray(np.tanh(mix[n:n+1024]).reshape(1,-1),format='flt',layout='mono');f.sample_rate=44100;f.pts=n;f.time_base=Fraction(1,44100)
            for packet in a.encode(f):dst.mux(packet)
        for packet in a.encode():dst.mux(packet)
    (root/'Ujęcia.txt').write_text('\n'.join(notes),encoding='utf8')
