"""Clip, convert and subtitle one local media file using the bundled libraries."""
from pathlib import Path
from fractions import Fraction
import os, re, textwrap
from PIL import Image,ImageFont,ImageDraw

def captions(text):
    rows=[]
    from .subtitles import millis
    def seconds(v):
        return millis(v)/1000
    text=text.lstrip('\ufeff').replace('\r\n','\n').replace('\r','\n')
    for part in re.split(r'\n\s*\n',text.strip()):
        lines=part.strip().splitlines()
        if not lines:continue
        if lines[0].isdigit():lines.pop(0)
        if not lines or '-->' not in lines[0]:raise ValueError("Użyj formatu SRT lub zapisu 1 --> 4 i tekstu w kolejnym wierszu.")
        t0,t1=map(seconds,lines[0].split('-->'))
        if not 0<=t0<t1 or len(lines)<2 or (rows and t0<rows[-1][1]):raise ValueError("Sprawdź zakres i treść napisów.")
        rows.append((t0,t1,'\n'.join(lines[1:])))
    return rows

def stamp(frame,caption,style=None,position=None):
    style=style or {}
    w,h=frame.size
    initial=max(10,int(min(h//19,w//21)*style.get("size",100)/100))
    for size in range(initial,6,-1):
        try:font=ImageFont.truetype(style.get('font') or (str(Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts/arial.ttf') if os.name=='nt' else 'DejaVuSans.ttf'),size)
        except OSError:font=ImageFont.load_default(size=size)
        lines=[]
        for n,paragraph in enumerate(caption.splitlines()):
            current=''
            for word in paragraph.split():
                proposed=(current+' '+word).strip()
                if current and font.getlength(proposed)>w*.90:
                    lines.append((current,n))
                    current=word
                else:current=proposed
            if current:lines.append((current,n))
        if (len(lines)<=5 and len(lines)*size*1.25<h*.43
                and all(font.getlength(line)<w*.94 for line,_ in lines)):break
    else:raise ValueError('Napis nie mieści się w kadrze. Skróć tekst albo podziel go na dwa wiersze z różnymi czasami.')
    draw=ImageDraw.Draw(frame)
    padding=round(size*style['stroke']/24) if 'stroke' in style else max(1,size//12)
    width=max(font.getlength(line) for line,_ in lines)
    cx=w/2
    last=h*.075+len(lines)*size*1.25 if style.get('top') else h*.914
    if position is not None:
        # Coordinates are fractions of the picture, independent of preview size.
        edge=min(w/2,width/2+padding+7)
        cx=max(edge,min(w-edge,w*position[0]))
        last=min(h-size*.35-padding-3,max((len(lines)-1)*size*1.25+size+padding+3,
                 h*position[1]+(len(lines)-1)*size*.625+size*.35))
    bounds=[]
    for i,(line,n) in enumerate(reversed(lines)):
        xy=(cx,last-i*size*1.25)
        x,y,r,b=draw.textbbox(xy,line,font=font,anchor="ms")
        bounds.append((x-6,y-2,r+6,b+2))
        if style.get("box"):
            ImageDraw.Draw(frame,"RGBA" if frame.mode=="RGB" else None).rounded_rectangle((x-6,y-2,r+6,b+2),radius=3,fill=style.get('shade','#112638')+f"{round(255*style.get('alpha',100)/100):02x}")
        if style.get('shadow'):
            draw.text((xy[0]+2,xy[1]+3),line,font=font,anchor='ms',fill='#071321',stroke_width=padding,stroke_fill='#071321')
        draw.text(xy,line,font=font,anchor='ms',fill=style.get("color") or ('#ffdf8a' if n else 'white'),stroke_width=padding,stroke_fill='#0a1119')
    return tuple(fn(v[i] for v in bounds) for i,fn in enumerate((min,min,max,max)))


def orientation(video):
    import struct,math
    matrix=video.cctx.coded_side_data.get('display_matrix')
    if matrix and len(matrix)==36:
        a,b=struct.unpack_from("=ii",matrix)
        return round(math.degrees(math.atan2(-b,a))/90)*90%360
    return 0


def grade_frame(im,grade,fade,t,start,end):
    from PIL import ImageEnhance, ImageOps
    if grade=='mono':im=ImageOps.grayscale(im).convert("RGB")
    if grade in ('cinema','warm','vivid'):
        im=ImageEnhance.Contrast(im).enhance(1.13 if grade=='cinema' else 1.06)
        im=ImageEnhance.Color(im).enhance({'cinema':.85,'warm':1.06,'vivid':1.35}[grade])
        if grade!='vivid':
            r,g,b=im.split()
            if grade=='warm':r=r.point(lambda x:x*1.055+3);b=b.point(lambda x:x*.93)
            else:r=r.point(lambda x:x*1.05-5);b=b.point(lambda x:x*.91+13)
            im=Image.merge("RGB",(r,g,b))
    if fade and end>start:
        period=min(.42,(end-start)/4)
        scale=min(t-start,end-t)/period
        if scale<1:im=ImageEnhance.Brightness(im).enhance(max(0,scale))
    return im

def canvas(im,dimensions):
    from PIL import ImageOps,ImageFilter
    bg=ImageOps.fit(im,dimensions).filter(ImageFilter.GaussianBlur(radius=max(5,dimensions[1]//34)))
    im=ImageOps.contain(im,bg.size)
    bg.paste(im,((bg.width-im.width)//2,(bg.height-im.height)//2))
    return bg

def convert(path,out,kind,start=0,end=0,height=720,quality=24,sub='',cancel=lambda:False,progress=lambda _:None,effect=None,gain=100,caption="",blur=None,grade="original",fade=False,voice=None,background=18,style=None):
    import av
    import lameenc
    if end and end<=start:raise ValueError("Koniec musi wypadać po początku.")
    from . import film_layers as layers
    style=style or {}
    import wave,contextlib
    extra=style.get('extra')
    graphics=style.get('layers',[])
    row_styles=style.get('styles',[])
    subs=captions(sub)
    subidx=0
    if any(r[0]<l[1] for l,r in zip(subs,subs[1:])):raise ValueError("Uporządkuj nakładające się napisy.")
    encoded=audio_count=0
    out=Path(out)
    with Path(path).open('rb') as src, av.open(src,options={'protocol_whitelist':'none'}) as inp:
        video=next(iter(inp.streams.video),None)
        audio=next(iter(inp.streams.audio),None)
        if effect=='mute':audio=None
        mp3=kind=='mp3'
        if mp3 and audio is None:raise ValueError("Brak ścieżki audio.")
        if not mp3 and video is None:raise ValueError("Wybierz film do konwersji MP4.")
        streams=[s for s in ((None if mp3 else video),audio) if s is not None]
        base=(inp.start_time or 0)/av.time_base
        if start>0:
            try:inp.seek(int((base+start)*av.time_base),backward=True)
            except Exception:raise ValueError("Nie można przewinąć tego nagrania.")
        sampler=av.AudioResampler(format='s16' if mp3 else 'fltp',layout='stereo',rate=44100)
        if mp3:
            dest=out.open('xb')
            enc=lameenc.Encoder()
            enc.set_bit_rate(192)
            enc.set_in_sample_rate(44100)
            enc.set_channels(2)
            enc.set_quality(2)
        else:
            dest=av.open(str(out),'w',format="mp4",options={'movflags':'+faststart'})
        with dest, (wave.open(str(extra['path']),'rb') if extra else contextlib.nullcontext()) as song:
            if not mp3:
                import struct,math
                width0,height0=video.cctx.width,video.cctx.height
                turn=orientation(video)
                if turn in (90,270):width0,height0=height0,width0
                factor=min(1,height/height0)
                rate=video.average_rate or Fraction(30)
                vs=dest.add_stream('libx264',rate=rate if 1<=rate<=120 else Fraction(30))
                vs.width=max(2,int(width0*factor)//2*2)
                vs.height=max(2,int(height0*factor)//2*2)
                if effect in ('portrait','square','wide'):
                    vs.height=height
                    vs.width={'portrait':int(height*9/16)//2*2,'square':height,'wide':int(height*16/9)//2*2}[effect]
                vs.pix_fmt="yuv420p"
                vs.options={'crf':str(quality),'preset':'veryfast'}
                vs.codec_context.time_base=Fraction(1,90000)
                if audio or voice is not None or extra:
                    aus=dest.add_stream('aac',rate=44100)
                    aus.layout='stereo'
                    aus.bit_rate=160000
            cleaner=None
            if style.get('clean') and audio and not mp3:
                cleaner=av.filter.Graph()
                source=cleaner.add_abuffer(sample_rate=44100,format='fltp',layout='stereo',time_base=Fraction(1,44100))
                sink=cleaner.add('abuffersink')
                cleaner.link_nodes(source,*voice_filters(cleaner,background_level(path,start,end,cancel)),cleaner.add('aformat','sample_fmts=fltp:sample_rates=44100:channel_layouts=stereo'),sink)
                cleaner.configure()
            def filtered(piece):
                if cleaner is None:
                    if piece is not None:emit_audio(piece)
                    return
                source.push(piece)
                while True:
                    try:frame=sink.pull()
                    except (av.error.BlockingIOError,av.error.EOFError):break
                    emit_audio(frame)
            def emit_audio(a):
                nonlocal audio_count
                t=a.time-base if a.pts is not None else start+audio_count/44100
                first=max(0,round((start-t)*44100))
                last=min(a.samples,round((end-t)*44100)) if end else a.samples
                n=last-first
                if n<=0:return
                if mp3:
                    dest.write(enc.encode(bytes(a.planes[0])[4*first:4*last]))
                else:
                    piece=av.AudioFrame(format="fltp",layout="stereo",samples=n)
                    pos=max(audio_count,round((t-start)*44100)+first)
                    if extra:stereo=layers.mix_clip(song,extra,pos,n)
                    for ch,(dst,source) in enumerate(zip(piece.planes,a.planes)):
                        samples=bytes(source)[4*first:4*last]
                        if gain!=100:
                            import numpy as np
                            samples=(np.frombuffer(samples,'<f4')*(gain/100)).clip(-1,1).astype('<f4').tobytes()
                        if voice is not None:
                            from .voice import mix
                            samples=mix(samples,voice,max(audio_count,round((t-start)*44100)+first),background)
                        if extra:
                            import numpy as np
                            samples=(np.frombuffer(samples,'<f4')+stereo[:,ch]).clip(-1,1).astype('<f4').tobytes()
                        dst.update(samples)
                    piece.sample_rate=44100
                    piece.time_base=Fraction(1,44100)
                    piece.pts=max(audio_count,round((t-start)*44100)+first)
                    for packet in aus.encode(piece):dest.mux(packet)
                audio_count+=n
            finished=set()
            def fill_voice(until):
                # Silent video or the part after a shorter audio track.
                while audio_count<until:
                    if cancel():raise InterruptedError("Anulowano.")
                    count=min(4096,until-audio_count)
                    block=av.AudioFrame(format="fltp",layout="stereo",samples=count)
                    for plane in block.planes:plane.update(bytes(plane.buffer_size))
                    block.sample_rate=44100
                    emit_audio(block)
            prev=-1
            for frame in inp.decode(*streams):
                if cancel():raise InterruptedError("Anulowano.")
                if frame.pts is None:continue
                t=frame.time-base
                if end and t>=end:
                    finished.add(type(frame))
                    if len(finished)>=len(streams):break
                    continue
                if isinstance(frame,av.VideoFrame):
                    if t<start:continue
                    if (voice is not None or extra) and not audio:
                        fill_voice(round((t-start)*44100))
                    if effect in ('portrait','square','wide','blur'):
                        from PIL import ImageOps,ImageFilter
                        im=frame.to_image().rotate(turn,expand=True) if turn else frame.to_image()
                        if effect=='blur':
                            im=im.resize((vs.width,vs.height))
                            box=(im.width//4,im.height//4,im.width*3//4,im.height*3//4)
                            im.paste(im.crop(box).filter(ImageFilter.GaussianBlur(radius=26)),box)
                        else:
                            im=ImageOps.fit(im,(vs.width,vs.height)) if style.get('crop') else canvas(im,(vs.width,vs.height))
                        f=av.VideoFrame.from_image(im).reformat(format='yuv420p')
                    elif turn:
                        flip=turn in (90,270)
                        im=frame.reformat(width=vs.height if flip else vs.width,height=vs.width if flip else vs.height,format="rgb24").to_image()
                        f=av.VideoFrame.from_image(im.rotate(turn,expand=True)).reformat(format="yuv420p")
                    else:
                        f=frame.reformat(width=vs.width,height=vs.height,format="yuv420p")
                    if blur:
                        from PIL import ImageFilter
                        im=f.to_image()
                        l,u,r,b=[x/100 for x in blur];box=tuple(round(x) for x in (l*im.width,u*im.height,r*im.width,b*im.height))
                        im.paste(im.crop(box).filter(ImageFilter.GaussianBlur(radius=26)),box)
                        f=av.VideoFrame.from_image(im).reformat(format='yuv420p')
                    while subidx<len(subs) and subs[subidx][1]<=t:subidx+=1
                    label=subs[subidx][2] if subidx<len(subs) and subs[subidx][0]<=t else caption
                    if label or fade or grade!="original" or graphics:
                        im=grade_frame(f.to_image(),grade,fade,t,start,end)
                        if graphics:im=layers.compose(im,graphics,round(t*1000))
                        if label:
                            positions=(style or {}).get('positions',())
                            stamp(im,label,dict(style,**layers.style(row_styles[subidx])) if subidx<len(row_styles) and row_styles[subidx] else style,positions[subidx] if subidx<len(positions) else None)
                        f=av.VideoFrame.from_image(im).reformat(format='yuv420p')
                    f.time_base=Fraction(1,90000)
                    f.pts=prev=max(prev+1,round((t-start)*90000))
                    f.pict_type=0
                    for packet in vs.encode(f):dest.mux(packet)
                    encoded+=1
                else:
                    for a in sampler.resample(frame):filtered(a)
                progress(f"Przetworzono {max(0,int(t-start))} s nagrania")
            if audio:
                for a in sampler.resample(None):filtered(a)
                filtered(None)
            if mp3:
                if not audio_count:raise ValueError("Wybrany fragment nie zawiera dźwięku.")
                dest.write(enc.flush())
            else:
                if not encoded:raise ValueError("Brak klatek w wybranym zakresie.")
                for packet in vs.encode():dest.mux(packet)
                if extra:
                    fill_voice(round(style['duration']*44100))
                elif voice is not None:
                    fill_voice(min(voice.getnframes(),round((end-start)*44100)) if end else voice.getnframes())
                if audio or voice is not None or extra:
                    for packet in aus.encode():dest.mux(packet)
    return out.stat().st_size


def stills(source,out,start,duration,gif,cancel,progress):
    import av
    frames=[];step=0
    with Path(source).open('rb') as raw,av.open(raw,options={'protocol_whitelist':'none'}) as inp:
        video=next(iter(inp.streams.video),None)
        if video is None:raise ValueError("Brak obrazu w nagraniu.")
        base=(inp.start_time or 0)/av.time_base
        if start:inp.seek(int((base+start)*av.time_base))
        for frame in inp.decode(video):
            if cancel():raise InterruptedError("Anulowano.")
            if frame.pts is None:continue
            t=frame.time-base-start
            if t<step*.1:continue
            if t>=duration and gif:break
            im=frame.to_image()
            if frame.rotation:im=im.rotate(frame.rotation,expand=True)
            if not gif:im.save(out,format='PNG');return
            im.thumbnail((540,480));frames.append(im.convert('P',palette=Image.Palette.ADAPTIVE,colors=160))
            step+=1;progress(f"GIF · {step} klatek")
            if step>=150:break
    if not frames:raise ValueError("Nie ma klatki w wybranym zakresie.")
    frames[0].save(out,format='GIF',save_all=True,append_images=frames[1:],loop=0,duration=100,disposal=2)

def join(sources,out,cancel,progress,dimensions=(1280,720),lengths=None):
    """Render a common canvas and time base, padding missing audio with silence."""
    import av
    from PIL import ImageOps
    if not 2<=len(sources)<=16:raise ValueError("Wybierz od 2 do 16 filmów.")
    with av.open(str(out),'w',format='mp4') as dst:
        video=dst.add_stream('libx264',rate=30)
        video.width,video.height=dimensions;video.pix_fmt='yuv420p'
        video.options={'crf':'23','preset':'veryfast'};video.codec_context.time_base=Fraction(1,90000)
        audio=dst.add_stream('aac',rate=44100);audio.layout='stereo'
        audio_pos=0;prev=-1;offset=0
        def sound(piece):
            nonlocal audio_pos
            piece.sample_rate=44100;piece.pts=audio_pos;piece.time_base=Fraction(1,44100)
            if stop_at is not None and audio_pos+piece.samples>stop_at:
                count=stop_at-audio_pos
                if count<=0:return
                trimmed=av.AudioFrame(format="fltp",layout="stereo",samples=count)
                for target,source in zip(trimmed.planes,piece.planes):target.update(bytes(source)[:count*4])
                trimmed.sample_rate=44100;trimmed.pts=audio_pos;trimmed.time_base=Fraction(1,44100)
                piece=trimmed
            audio_pos+=piece.samples
            for packet in audio.encode(piece):dst.mux(packet)
        def pad(stop):
            if stop_at is not None:stop=min(stop,stop_at)
            while audio_pos<stop:
                if cancel():raise InterruptedError("Anulowano.")
                empty=av.AudioFrame(format='fltp',layout='stereo',samples=min(4096,stop-audio_pos))
                for plane in empty.planes:plane.update(bytes(plane.buffer_size))
                sound(empty)
        for i,path in enumerate(sources):
            progress(f"Łączenie filmu {i+1} z {len(sources)}")
            with Path(path).open('rb') as f,av.open(f,options={'protocol_whitelist':'none'}) as inp:
                if not inp.streams.video:raise ValueError(f'Brak obrazu w pliku {path.name}.')
                v=inp.streams.video[0];a=next(iter(inp.streams.audio),None)
                base=(inp.start_time or 0)/av.time_base
                sampler=av.AudioResampler(format='fltp',layout='stereo',rate=44100)
                n=0
                stop_at=round((offset+lengths[i])*44100) if lengths else None
                for frame in inp.decode(*([v,a] if a else [v])):
                    if cancel():raise InterruptedError("Anulowano.")
                    if frame.pts is None:continue
                    time=max(0,frame.time-base)
                    if time>14400:raise ValueError("Odcinek przekracza 4 godziny.")
                    if isinstance(frame,av.VideoFrame):
                        im=frame.to_image()
                        if frame.rotation:im=im.rotate(frame.rotation,expand=True)
                        im=ImageOps.pad(im,dimensions,color='black')
                        x=av.VideoFrame.from_image(im).reformat(format='yuv420p')
                        x.time_base=Fraction(1,90000);x.pts=prev=max(prev+1,round((offset+time)*90000));n+=1
                        for packet in video.encode(x):dst.mux(packet)
                    else:
                        if audio_pos<round((offset+time)*44100)-4410:pad(round((offset+time)*44100))
                        for part in sampler.resample(frame):sound(part)
                if not n:raise ValueError("Brak poprawnych klatek.")
                if a:
                    for part in sampler.resample(None):sound(part)
                offset=(offset+lengths[i] if lengths else max(prev/90000+1/float(v.average_rate or 30),audio_pos/44100))
                pad(round(offset*44100))
        for stream in (video,audio):
            for packet in stream.encode():dst.mux(packet)

def background_level(path,start,end,cancel):
    """Estimate broadband hiss on quiet frames. Never learn sustained speech."""
    import numpy as np
    from .speech import audio_blocks
    limit=min(start+6,end)
    if limit<=start:return -38
    samples=audio_blocks(path,start,limit,cancel,seconds=6)
    try:
        _,data=next(samples)
    except InterruptedError:
        raise
    except (StopIteration,ValueError,OSError):
        return -38
    finally:
        samples.close()
    if len(data)<8000:return -38
    frames=data[:len(data)//640*640].reshape((-1,640))
    rms=np.mean(frames**2,axis=1)
    quiet=frames[rms<=np.percentile(rms,20)]
    power=np.abs(np.fft.rfft(quiet*np.hanning(640)))[:,4:]**2+1e-14
    flatness=np.exp(np.mean(np.log(power),axis=1))/np.mean(power,axis=1)
    if not np.isfinite(rms).all() or np.median(flatness)<.20:return -38
    level=10*np.log10(1e-10+float(np.percentile(rms,12)))
    return int(np.clip(round(level+1),-38,-25))


def voice_filters(graph,noise=-38):
    # Estimate once, before levelling, to avoid raising hiss in pauses.
    return [graph.add('highpass','f=85'),graph.add('highpass','f=85'),
            graph.add('afftdn',f'nr=17:nf={noise}:tn=0'),
            graph.add('agate','threshold=0.009:ratio=1.7:range=0.13:attack=4:release=190'),
            graph.add('acompressor','threshold=0.1:ratio=3:attack=10:release=180:makeup=1.45'),
            graph.add('dynaudnorm','f=180:g=7:p=0.86:m=6:r=0.15:b=1:t=0.003')]

def clean_audio(source,out,mode,cancel,progress):
    import av,wave
    with Path(source).open('rb') as f,av.open(f,options={'protocol_whitelist':'none'}) as inp,wave.open(str(out),'wb') as dst:
        if not inp.streams.audio:raise ValueError('Brak ścieżki audio.')
        dst.setparams((1,2,16000,0,'NONE',''))
        resample=av.AudioResampler(format='s16',layout='mono',rate=16000)
        graph=av.filter.Graph()
        src=graph.add_abuffer(sample_rate=16000,format='s16',layout='mono',time_base=Fraction(1,16000))
        if mode=='silence':
            fx=graph.add('silenceremove','start_periods=1:start_duration=0.08:start_threshold=-44dB:stop_periods=-1:stop_duration=0.7:stop_threshold=-44dB:stop_silence=0.18')
        effects=[fx] if mode=='silence' else voice_filters(graph,background_level(source,0,6,cancel))
        sink=graph.add('abuffersink')
        graph.link_nodes(src,*effects,graph.add('aformat','sample_fmts=s16:sample_rates=16000:channel_layouts=mono'),sink)
        graph.configure()
        def push(piece):
            src.push(piece)
            while True:
                try:x=sink.pull()
                except (av.error.BlockingIOError,av.error.EOFError):break
                dst.writeframesraw(bytes(x.planes[0])[:x.samples*2])
        last=-1
        for frame in inp.decode(audio=0):
            if dst.tell()//16000!=last:
                last=dst.tell()//16000;progress(f'Oczyszczono {last} s')
            if cancel():raise InterruptedError("Anulowano.")
            for part in resample.resample(frame):push(part)
            if dst.tell()>16000*7200:raise ValueError('Limit to dwie godziny.')
        for part in resample.resample(None):push(part)
        push(None)
        if not dst.tell():raise ValueError('Brak dźwięku po przetwarzaniu.')

