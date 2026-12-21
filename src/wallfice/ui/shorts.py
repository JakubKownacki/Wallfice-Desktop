"""One reviewed operation with several checked, non-destructive outputs."""
import json
from pathlib import Path
import re
import shutil
import tempfile
from PySide6.QtWidgets import QFileDialog
from ..office import lingua, media_tracks, speech, subtitles
from ..office.intent import clean
from .caption_studio import work
from .dom_widgets import confirm, reveal
from .timeline import clip,render


def plan(text):
    q=clean(text)
    count=re.search(r'\b([2-9]|dwa|dwie|trzy|cztery|piec)\s+(?:krotki\w* )?(?:film\w*|klip\w*|rolk\w*|fragment\w*)\b',q)
    if not count:raise ValueError('Podaj liczbę od 2 do 9 klipów.')
    n=int({'dwa':'2','dwie':'2','trzy':'3','cztery':'4','piec':'5'}.get(count[1],count[1]))
    captions=lingua.targets(q) or ['pl']
    if len(captions)>1:raise ValueError('Do klipów wybierz jeden język. Wiele języków utworzysz w oknie „Napisy i lektor”.')
    return n,bool(re.search('cisz|przerw',q)),bool(re.search('popraw dzwiek|wyrownaj|normaliz',q)),captions[0] if 'napis' in q else None


def split(ranges,n):
    if not 2<=n<=9:raise ValueError('Wybierz od 2 do 9 klipów.')
    duration=sum(b-a for a,b in ranges)
    if duration<n:raise ValueError('Za mało materiału na wskazaną liczbę klipów.')
    groups=[]
    for i in range(n):
        low,high=duration*i/n,min(duration*(i+1)/n,duration*i/n+60)
        offset=0
        parts=[]
        for a,b in ranges:
            start,end=max(low,offset),min(high,offset+b-a)
            if end-start>=.08:parts.append((round(a+start-offset,3),round(a+end-offset,3)))
            offset+=b-a
        if not parts or len(parts)>16:
            raise ValueError('Zbyt wiele krótkich fragmentów. Wybierz krótszy film lub zmniejsz liczbę cięć.')
        groups.append(parts)
    return groups


def process(source,target,settings,stop,progress):
    import numpy as np
    import av
    n,cut,volume,key=settings
    stamp=media_tracks.fingerprint(source,stop)
    base=clip(source)
    length=base['length']
    if not base['sound'] and (key or volume or cut):raise ValueError('Brak dźwięku potrzebnego do tych czynności.')
    ranges=speech.voice_ranges(source,0,length,stop,progress) if cut else [(0,length)]
    groups=split(ranges,n)
    gain=100
    if volume:
        progress('Mierzę poziom dźwięku')
        peak=max((float(np.max(np.abs(samples))) for _,samples in speech.audio_blocks(source,0,length,stop) if len(samples)),default=0)
        if peak:gain=min(200,max(1,round(90/peak)))
    cues=[]
    if key:
        _,cues=lingua.transcribe(source,length,'auto',[key],stop,progress)
    dest=Path(tempfile.mkdtemp(prefix='.klipy-',dir=target))
    try:
        log=[]
        for j,parts in enumerate(groups,1):
            speech.check(stop)
            pieces=[]
            for a,b in parts:
                lo,hi=round(a*1000),round(b*1000)
                rows=[dict(a=max(lo,c['a']),b=min(hi,c['b']),pl=c[key],en='') for c in cues
                      if min(hi,c['b'])-max(lo,c['a'])>=50]
                pieces.append(dict(base,start=a,end=b,canvas='portrait',gain=gain,cues=rows,mode='pl',
                                   sub=subtitles.track(rows,'pl') if rows else ''))
            movie=dest/f'Klip-{j:02}.mp4'
            render(pieces,movie,stop,lambda s:progress(f'{j}/{n}  ·  '+s))
            seconds=sum(b-a for a,b in parts)
            if base['sound']:media_tracks.verify_movie(movie,seconds,stop=stop)
            with av.open(str(movie)) as src:
                frame=next(src.decode(video=0),None)
                if frame is None or frame.width*16!=frame.height*9:
                    raise ValueError('Nie potwierdzono proporcji 9 na 16.')
            if key and any(piece['cues'] for piece in pieces):
                result=subtitles.joined(pieces)
                movie.with_suffix('.'+key+'.srt').write_text(subtitles.track(result,'pl'),'utf8')
            log.append(dict(plik=movie.name,fragmenty=parts,glosnosc=gain,jezyk=key,
                            napisy=any(bool(piece['cues']) for piece in pieces),sha256=media_tracks.fingerprint(movie,stop)))
        if stamp!=media_tracks.fingerprint(source,stop):raise ValueError('Plik źródłowy uległ zmianie.')
        (dest/'Wyniki.json').write_text(json.dumps(log,indent=2,ensure_ascii=False),'utf8')
        out=dest.with_name('Klipy-'+dest.name.split('-',1)[1])
        if out.exists():raise ValueError('Nazwa zajęta.')
        dest.rename(out)
        return out
    except Exception:
        shutil.rmtree(dest,ignore_errors=True)
        raise


def dialog(start,paths,text):
    if len(paths)!=1:raise ValueError('Wybierz jeden film.')
    settings=plan(text)
    n,cut,volume,key=settings
    actions=[f'Podzielę materiał na {n} części i zapiszę początek każdej z nich, do 60 sekund. Powstaną pionowe filmy MP4.']
    if cut:actions.append('Skrócę przerwy dłuższe niż 1,2 s na podstawie poziomu dźwięku.')
    if volume:actions.append('Dopasuję głośność do zmierzonego poziomu szczytowego.')
    if key:actions.append('Dodam napisy na obrazie i oddzielne SRT dla klipów z mową. Wybrany język · '+lingua.LANGS[key]+'.')
    if not confirm(start,'\n\n'.join(actions)+'\n\nOryginał zostanie bez zmian. Przygotować klipy?'):return
    folder=QFileDialog.getExistingDirectory(start,'Wybierz miejsce na folder z klipami')
    if not folder:return
    result=work(start,'Tworzenie pionowych klipów',lambda c,p:process(paths[0],folder,settings,c.is_set,p))
    if result:reveal(result)
