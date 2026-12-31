"""Plan and publish a set of independent, editable offline results from one source."""
import re
from io import BytesIO
from pathlib import Path
from .intent import clean
from .quality import sentences,excerpt
from html import escape
import tempfile,shutil

def match(text):
    q=clean(text)
    if '|' in q or re.search(r'\b(nie|bez|wyslij|opublikuj|zastap|usun|nadpisz|anuluj)\b',q):return False
    return bool(re.search(r'\b(?:fisz\w+|kart\w* do nauki)\b',q) and re.search(r'prezentac|slajd',q) and re.search(r'przygotuj|zrob|utworz|zbuduj|stworz|wygeneruj|zamien|przerob|dodaj|paczke|pakiet',q))

def plan(command):
    q=clean(command)
    n=re.search(r'\b(\d+)\s*fisz',q);count=int(n[1]) if n else 15
    s=re.search(r'\b(\d+)\s*slajd',q);slides=int(s[1]) if s else 12
    if not 1<=count<=200 or not 2<=slides<=40:raise ValueError('Wybierz od 1 do 200 fiszek i od 2 do 40 slajdów.')
    return count,slides

def preview(data,page):
    import pypdfium2 as pdfium
    with pdfium.PdfDocument(data) as doc:
        p=doc[page]
        try:
            w,h=p.get_size()
            if min(w,h)<1:return None
            b=p.render(scale=min(1.6,1000/max(w,h)))
            try:
                raw=BytesIO();b.to_pil().convert('RGB').save(raw,'JPEG',quality=84)
                return raw.getvalue()
            finally:b.close()
        finally:p.close()

def build(name,data,command,stop,progress):
    from ..readers import files
    from . import education as ed,decks
    from .transfer import serialize
    from docx import Document
    from textwrap import shorten
    count,cap=plan(command)
    stop();progress('1 z 4 · Odczytuję materiał')
    parts=files.read_bytes(name,data,progress=lambda i,n:progress(f'Strona {i} z {n}'),cancel=stop)['parts']
    source=[];titles={};notes=Document();notes.add_heading(Path(name).stem[:100],0)
    if sum(len(x['text']) for x in parts)>500000:raise ValueError('Wybierz krótszy materiał, do 500 tys. znaków.')
    cards=[];seen=set();images=Path(name).suffix.lower()=='.pdf'
    for i,part in enumerate(parts):
        stop()
        s=part['text'].strip()
        if not s:continue
        origin=part['label']
        heading=next((x for x in sentences(s) if 4<=len(x)<=56 and not x.isupper() and not x.endswith(('.',':')) and '/' not in x),'')
        titles[i]=heading
        text=excerpt(s)
        notes.add_heading(origin,2);notes.add_paragraph(text)
        for t in dict.fromkeys(sentences(text)):
            if len(t)>5:source.append((i,origin,t))
        for card in ed.make_cards('\n'.join(sentences(s))):
            if len(card.source.split())<5 and '____' in card.q and not re.search(r'\d',card.a):continue
            if card.source.endswith('?') and '____' in card.q:continue
            if re.match(r'(?i)^(jego|jej|ich|ona|on|je|ta|te|tak|tam|druga strona|choć|jednak|teraz|od tej|w tym|dzięki temu|czy wiesz)\b',card.source):continue
            if card.source.isupper() or re.match(r'^\d+\s*/\s*\d+$',card.source):continue
            if card.key not in seen:
                cards.append((card,origin));seen.add(card.key)
    if not source or not cards:raise ValueError('Za mało materiału na fiszki. Dodaj zdania lub pary pojęcie – definicja.')
    progress('2 z 4 · Układam slajdy i notatki')
    def sample(rows,n):
        if len(rows)<=n:return rows
        return [rows[round(i*(len(rows)-1)/max(1,n-1))] for i in range(n)]
    cards=sample(cards,count)
    deck=decks.new()
    def short(t,n):
        return shorten(t,width=n,placeholder='…') if ' ' in t and len(t)>n else t[:n]
    title=short(Path(name).stem,55)
    decks.add(deck,0,title,['Notatki do powtórki'],footer='Opracowano na podstawie własnego pliku')
    chosen=sample(source,(cap-1)*3)
    for start in range(0,len(chosen),3):
        stop()
        page,origin,t=chosen[start]
        group=chosen[start:start+3]
        image=preview(data,page) if images and start%6==0 else None
        lines=[short(s,92 if image else 120) for _,_,s in group]
        layout=2 if image else (8 if start%6 or len(lines)<2 else 3)
        label=' · '.join(dict.fromkeys(o for _,o,_ in group))
        caption=titles.get(page) or label
        if caption==lines[0] and len(lines)>1:lines=lines[1:]
        if layout==3 and len(lines)<2:layout=8
        slide=decks.add(deck,layout,short(caption,60),lines,image=image,footer=short(name+'  ·  '+label,70))
        slide.notes_slide.notes_text_frame.text='\n'.join(o+' — '+s for _,o,s in group)
    progress('3 z 4 · Przygotowuję fiszki i sprawdzian')
    rows=[];items=[];exam=Document();exam.add_heading('Sprawdzian · '+title,0)
    for n,(c,o) in enumerate(cards,1):
        stop()
        q=' '.join(c.q.split());answer=' '.join(c.a.split())
        rows.append(q+'\t'+answer)
        items.append('<details><summary>'+str(n)+'. '+escape(q)+'</summary><p>'+escape(answer)+'</p><small>'+escape(o)+'</small></details>')
        exam.add_paragraph(f'{n}. {q}');exam.add_paragraph('..............................................................................................')
    exam.add_page_break();exam.add_heading('Klucz odpowiedzi',1)
    for n,(c,o) in enumerate(cards,1):exam.add_paragraph(f'{n}. {c.a}  ·  {o}')
    page='''<!doctype html><html lang="pl"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Powtórka</title><style>body{margin:4vw auto;max-width:760px;padding:20px;font:18px/1.5 system-ui;color:#113246}details{border-bottom:1px solid #c9dfe0;padding:16px 0}summary{cursor:pointer;font-weight:600}p{color:#006457}small{color:#496177}</style><h1>'''+escape(title)+'</h1>Odpowiedz z pamięci. Kliknij pytanie, aby sprawdzić wynik.'+''.join(items)+'</html>'
    return {'Prezentacja.pptx':decks.dump(deck),'Notatki.docx':serialize(notes),'Sprawdzian.docx':serialize(exam),
            'Fiszki.txt':'\n'.join(rows).encode(),'Powtórka.html':page.encode(),
            'Zacznij tutaj.txt':(f'Źródło · {name}\nSlajdy · {len(deck.slides)} z maksymalnie {cap}\nFiszki · {len(cards)} z maksymalnie {count}\nNie powielano pytań dla osiągnięcia limitu. Sprawdź opracowanie w oryginale. Slajdy zawierają wybrane fragmenty.'+
             (' Ilustracje są podglądami stron źródłowych. Sprawdź je przed udostępnieniem.' if images else '')+'\nOtwórz Powtórka.html lub wczytaj Fiszki.txt w Wallfice Edu. Sprawdzian ma odpowiedzi na końcu.').encode()}

def export(folder,name,data,command,stop,progress):
    from .business_kit import review
    from .quick import free_path
    payload=build(name,data,command,stop,progress)
    progress('4 z 4 · Sprawdzam zapisane materiały')
    root=Path(folder)
    temp=Path(tempfile.mkdtemp(dir=root,prefix='.nauka-'))
    try:
        for key,b in payload.items():
            stop()
            ext=key.split('.')[-1]
            if ext in ('pptx','docx'):review(ext,b)
            p=temp/key;p.write_bytes(b)
            if not b or p.read_bytes()!=b:raise OSError('Niepełny zapis '+key)
        stop()
        for i in range(1,10001):
            target=root/('Materiały do nauki'+(f' ({i})' if i>1 else ''))
            if target.exists():continue
            try:temp.rename(target)
            except FileExistsError:continue
            return target
        raise ValueError('Wybierz inny katalog.')
    finally:
        if temp.exists():shutil.rmtree(temp)
