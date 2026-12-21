"""Offline demo on the real Polish test video. No synthetic transcript or injected translations."""
import json
from pathlib import Path
import sys
import time
import hashlib
import av
import numpy as np
from PySide6.QtWidgets import QApplication
from wallfice.office import media_tracks as media, lingua, speech
from docx import Document
from pypdf import PdfReader

def check(home):
    f=speech.ROOT.parent/'examples/Napisy/polski.mp4'
    original=hashlib.sha256(f.read_bytes()).digest()
    stop=lambda:False
    progress=lambda s: None
    t=media.duration(f)[0]
    start=time.monotonic()
    langs=['pl','en','es']
    lang,rows=lingua.transcribe(f,t,'auto',langs,stop,progress)
    print('Whisper + PL/EN/ES',round(time.monotonic()-start,2),'s',flush=True)
    print(t,lang,rows,flush=True)
    assert lang=='pl' and all(len(r[x])>0 for x in langs for r in rows)
    assert 'napisy' in str(rows).lower() and 'subtitles' in str(rows).lower() and 'subtítulos' in str(rows).lower()
    dest=media.export(f,home,rows,lang,langs,t,stop,progress,formats=['srt','vtt','txt','ass','ssa'],docs=True,learn=True,voice='en',movie=True,soft=True,burn=True)
    print('Exported', len(list(dest.iterdir())), 'files',round(time.monotonic()-start,2),'s total')
    for p in sorted(dest.iterdir()):
        if p.suffix in ('.mkv','.mp4','.wav','.srt','.vtt','.ass','.ssa'):
            with av.open(str(p)) as src:
                if src.streams.audio:
                    sound=np.concatenate([f.to_ndarray().flatten().astype(float) for f in src.decode(audio=0)])
                    print(p.name,len(sound),sound.std())
                    assert sound.std()>0 and abs(src.duration/av.time_base-t)<.25
                else:
                    packets=[pk for pk in src.demux() if pk.size]
                    assert len(packets)==len(rows)
                    for packet,row in zip(packets,rows):
                        assert abs(float(packet.pts*packet.time_base)*1000-row['a'])<15
                    print(p.name,len(packets))
            if p.suffix in ('.mp4','.mkv'):
                with av.open(str(p)) as src:
                    if p.suffix=='.mkv':
                        assert len(src.streams.subtitles)==3
                    frames=sum(1 for frame in src.decode(video=0))
                    print(p.name,frames,'frames')
                    assert frames>0
        if p.suffix=='.docx':
            assert Document(p).paragraphs
        if p.suffix=='.pdf':
            assert PdfReader(p).pages
    assert hashlib.sha256(f.read_bytes()).digest()==original
    assert media.resume(dest/'Transkrypcja.json',f,t)==('pl',rows,langs)
    print("RESUME OK")
    english=[r['en'] for r in rows]
    for code in lingua.LANGS:
        result=lingua.multi(english,'en',[code])[code]
        assert len(result)==len(rows) and all(t.strip() for t in result)
        print(code,result,flush=True)
    print("All 14 target choices processed. Linguistic review still required.")

if __name__=='__main__':
    app=QApplication([])
    check(Path(sys.argv[1]))
