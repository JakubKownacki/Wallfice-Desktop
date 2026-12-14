"""Local-only review, selective sharing and multimedia exports."""
from pathlib import Path
from io import BytesIO
from datetime import datetime
import hashlib,zipfile,os,re,json,uuid,tempfile
from . import quick,personal,handy,planner,hub,versions

def review(path):
    p=Path(path);ext=p.suffix.lower()
    lines=handy.inspect(p)
    if ext in ('.pptx','.docx','.xlsx','.xlsm','.zip'):
        with zipfile.ZipFile(p) as z:
            if z.comment or any(x.comment for x in z.infolist()):lines.append('Komentarze archiwum')
            if ext=='.zip':lines.append('Pominięto zawartość plików w ZIP.')
            if any('versions/' in n.lower() or re.search(r'(?:^|/)(?:~\$|kopi[ae])|\.bak$',n,re.I) for n in z.namelist()):lines.append('Możliwe starsze wersje lub kopie')
            limit=24_000_000
            for entry in z.infolist():
                if ext=='.zip' or not entry.filename.startswith(('xl/worksheets/','ppt/slides/','word/document.')) or not entry.filename.endswith('.xml'):continue
                if entry.file_size>limit:lines.append('Pominięto duże fragmenty XML.');continue
                limit-=entry.file_size;raw=z.read(entry)
                if re.search(rb'\bhidden="(?:true|1)"|<w:vanish\b|\bshow="(?:0|false)"',raw):
                    lines.append('Możliwa ukryta treść · '+entry.filename)
        lines.append('Kontrola nie obejmuje danych wewnątrz osadzonych plików ani makr.')
    if ext=='.pdf':lines.append('Warstwy, historia zmian i skuteczność zamazania wymagają oddzielnej kontroli.')
    if ext in quick.PHOTOS:lines.append('Sprawdź widoczne osoby, numery i odbicia. Nie wszystkie odmiany metadanych są obsługiwane.')
    return '\n'.join(lines[:80])

def check(p):
    p=Path(p)
    if not p.is_file() or p.is_symlink() or str(p).startswith(('//','\\\\')):raise ValueError('Wskaż lokalny plik · '+p.name)
    return p

def read_for_review(paths,cancel,progress):
    found=[];results=[];digest={}
    for path in paths:
        if cancel.is_set():raise ValueError('Przerwano sprawdzanie.')
        p=check(path);progress('Sprawdzam · '+p.name)
        if p.stat().st_size>100_000_000:raise ValueError('Plik do przeglądu przekracza 100 MB · '+p.name)
        first=personal.digest(p,cancel.is_set)
        try:report=review(p)
        except Exception as e:report=p.name+'\nNie udało się sprawdzić zawartości · '+str(e)[:180]
        try:
            if p.suffix.lower() not in ('.txt','.pdf','.docx','.xlsx','.pptx','.csv','.md','.rtf','.odt','.eml') and p.suffix.lower() not in quick.PHOTOS:raise ValueError('Format bez podglądu tekstu')
            text=personal.text_from(p,cancel.is_set,ocr=False)
        except Exception:text=''
        results.append(report+'\n\n'+('Początek treści\n'+text[:1400] if text.strip() else 'Brak tekstu do podglądu. Sprawdź obraz lub skan osobno.'))
        for d,k,line,at in planner.candidates(text[:100000]):
            if len(found)<150:found.append((d,k,line,at,str(p)))
        if first!=personal.digest(p,cancel.is_set):raise ValueError('Plik zmienił się podczas podglądu. Powtórz sprawdzanie.')
        digest[str(p)]=first
    return '\n\n━━━━━━━━━━━━━━━━\n\n'.join(results),found,digest

def bundle(paths,approved,stop=lambda:False,report=lambda s:None):
    if not paths or sum(check(p).stat().st_size for p in paths)>200_000_000:raise ValueError('Zaznacz pliki o łącznym rozmiarze do 200 MB.')
    result=BytesIO();index=['Spis załączników','Rozmiar w bajtach i suma kontrolna SHA-256','']
    with zipfile.ZipFile(result,'w',zipfile.ZIP_DEFLATED,compresslevel=2) as z:
        for i,path in enumerate(paths,1):
            if stop():raise ValueError('Przerwano pakowanie.')
            p=check(path);report(p.name)
            with p.open('rb') as f:data=f.read(100_000_001)
            sha=hashlib.sha256(data).hexdigest()
            if approved.get(str(p))!=sha:raise ValueError('Zawartość zmieniła się od przeglądu. Sprawdź pliki ponownie.')
            name=f'{i:02} - '+re.sub(r'[\\/:*?"<>|\x00-\x1f\u202a-\u202e\u2066-\u2069]','_',p.name)
            z.writestr(name,data);index.extend([name,f'{len(data)} B    {sha}',''])
        z.writestr('Spis.txt','\n'.join(index).encode('utf-8-sig'))
    with zipfile.ZipFile(result) as z:
        if z.testzip():raise ValueError('Błąd weryfikacji paczki.')
    return result.getvalue()

def event(store,item,field,day,quote,path,lead,months):
    key=item['key']+' · '+field
    db=store.db
    db.execute('CREATE TABLE IF NOT EXISTS life_reminders(ref TEXT PRIMARY KEY, item INTEGER UNIQUE REFERENCES dom_items(id))')
    db.execute("CREATE TRIGGER IF NOT EXISTS life_clear AFTER DELETE ON dom_items BEGIN DELETE FROM life_reminders WHERE item=old.id; END")
    old=db.execute('SELECT item FROM life_reminders WHERE ref=?',(key,)).fetchone()
    kind={'Gwarancja':'Gwarancja','Płatność':'Rachunek','Odnowienie':'Subskrypcja','Wypowiedzenie':'Umowa'}.get(field,'Termin')
    name=field+' · '+item['name']
    i=planner.put(db,name,kind,day,lead=lead,cycle=months,body=quote,path=path,ident=old[0] if old else None)
    with db:
        db.execute('UPDATE dom_items SET body=?,path=? WHERE id=?',(quote,path,i))
        db.execute('INSERT OR REPLACE INTO life_reminders VALUES(?,?)',(key,i))
    return i

def timeline(store,project):
    db=store.db
    rows=[dict(x) for x in db.execute("""SELECT f.id,f.stamp,f.draft,f.kind,f.revision,d.title
            FROM file_versions f JOIN (SELECT id,project,kind,title FROM editor_files UNION ALL
            SELECT id,project,'xlsx',title FROM sheet_drafts) d
            ON d.kind=f.kind AND d.project=f.project AND d.id=f.draft
            WHERE f.project=? ORDER BY f.id DESC LIMIT 1000""",(project,))]
    if db.execute("SELECT 1 FROM sqlite_master WHERE name='life_originals'").fetchone():
        rows.extend(dict(r) for r in db.execute("SELECT id AS backup,title,stamp FROM life_originals WHERE project=?",(project,)))
    if db.execute("SELECT 1 FROM sqlite_master WHERE name='hub_log'").fetchone():
        rows.extend(dict(r) for r in db.execute("SELECT stamp,kind||' · '||description AS title FROM hub_log WHERE project=? ORDER BY id DESC LIMIT 300",(project,)))
    for table in ('life_journal','event_history'):
        if not db.execute("SELECT 1 FROM sqlite_master WHERE name=?",(table,)).fetchone():continue
        query=("SELECT stamp,title FROM life_journal WHERE project=?" if table=='life_journal' else
               "SELECT stamp,old||' → '||new AS title FROM event_history WHERE project=?")
        rows.extend(dict(r) for r in db.execute(query+' ORDER BY stamp DESC LIMIT 500',(project,)))
    return sorted(rows,key=lambda x:x['stamp'],reverse=True)

def journal(store,project,title):
    with store.db as db:
        db.execute("CREATE TABLE IF NOT EXISTS life_journal(project INTEGER,title TEXT,stamp TEXT DEFAULT(datetime('now','localtime')))")
        db.execute("INSERT INTO life_journal(project,title) VALUES(?,?)",(project,title))
        db.execute("DELETE FROM life_journal WHERE project=? AND rowid NOT IN (SELECT rowid FROM life_journal WHERE project=? ORDER BY rowid DESC LIMIT 500)",(project,project))

def similar(paths,cancel,progress):
    # Compare luminance gradients and colour thumbnails. Never discard automatically.
    groups=[];known=[]
    for i,p in enumerate(paths):
        if cancel.is_set():raise ValueError('Przerwano porównanie.')
        progress(f'Porównuję zdjęcie {i+1} z {len(paths)}')
        pic=quick.white(quick.pic(check(p))).resize((9,8))
        grey=pic.convert('L').tobytes();rgb=pic.resize((4,4)).tobytes()
        key=sum(int(grey[j]>grey[j+1])<<j for j in range(71) if j%9<8)
        for j,(k,v) in enumerate(known):
            if (k^key).bit_count()<=6 and sum(abs(a-b) for a,b in zip(rgb,v))<780:
                groups.append((j,i));break
        known.append((key,rgb))
    return groups

def album(paths,ext,sound,seconds,cancel,progress):
    from PIL import Image,ImageOps
    from .portrait import photo_pdf
    if not 1<=len(paths)<=150:raise ValueError('Wybierz od 1 do 150 zdjęć.')
    def photos(size):
        for i,p in enumerate(paths,1):
            if cancel.is_set():raise ValueError('Przerwano tworzenie albumu.')
            progress(f'Zdjęcie {i} z {len(paths)} · {Path(p).name}')
            pic=quick.white(quick.pic(check(p)));pic.info.clear()
            pic.thumbnail(size,Image.Resampling.LANCZOS)
            yield pic
    if ext=='.pdf':
        return photo_pdf((quick.encode(im,'JPEG',quality=90) for im in photos((2200,1650))),297,210)
    if ext=='.pptx':
        from pptx import Presentation
        from pptx.util import Inches
        from pptx.dml.color import RGBColor
        pres=Presentation();pres.slide_width=Inches(13+1/3);pres.slide_height=Inches(7.5)
        for im in photos((1920,1080)):
            slide=pres.slides.add_slide(pres.slide_layouts[6]);fill=slide.background.fill
            fill.solid();fill.fore_color.rgb=RGBColor(18,34,48)
            scale=min(pres.slide_width/im.width,pres.slide_height/im.height)
            w,h=int(im.width*scale),int(im.height*scale)
            slide.shapes.add_picture(BytesIO(quick.encode(im,'JPEG',quality=93)),(pres.slide_width-w)//2,(pres.slide_height-h)//2,w,h)
        out=BytesIO();pres.save(out);return out.getvalue()
    if ext!='.mp4':raise ValueError('Wybierz PDF, PPTX lub MP4.')
    import av
    from fractions import Fraction
    from .fala import pcm
    buf=BytesIO();index=0;offset=0;fps=10
    audio=pcm(check(sound),volume=lambda:90,stop=cancel.is_set) if sound else iter(())
    try:
        with av.open(buf,mode='w',format='mp4') as output:
            vid=output.add_stream('mpeg4',rate=fps);vid.codec_context.width=1280;vid.codec_context.height=720;vid.codec_context.pix_fmt='yuv420p';vid.codec_context.bit_rate=2500000
            if sound:
                music=output.add_stream('aac',rate=44100);music.codec_context.layout='stereo';music.codec_context.bit_rate=160000
            for im in photos((1280,720)):
                canvas=Image.new('RGB',(1280,720),(18,34,48));canvas.paste(im,((1280-im.width)//2,(720-im.height)//2))
                pic=av.VideoFrame.from_image(canvas).reformat(format='yuv420p')
                for _ in range(seconds*fps):
                    if cancel.is_set():raise ValueError('Przerwano tworzenie filmu.')
                    pic.pts=index;pic.time_base=Fraction(1,fps)
                    for packet in vid.encode(pic):output.mux(packet)
                    index+=1
                    while sound and offset<index*44100//fps:
                        data=next(audio,None)
                        if not data:
                            if not offset:raise ValueError('Nie można odczytać muzyki.')
                            audio=pcm(sound,volume=lambda:90,stop=cancel.is_set);data=next(audio,None)
                            if not data:raise ValueError('Brak kolejnej próbki audio.')
                        data=data[:4*(len(paths)*seconds*44100-offset)]
                        frame=av.AudioFrame(format='s16',layout='stereo',samples=len(data)//4)
                        frame.sample_rate=44100;frame.pts=offset;frame.time_base=Fraction(1,44100)
                        frame.planes[0].update(data);offset+=frame.samples
                        for packet in music.encode(frame):output.mux(packet)
            for packet in vid.encode():output.mux(packet)
            if sound:
                for packet in music.encode():output.mux(packet)
    finally:
        if sound:audio.close()
    return buf.getvalue()

