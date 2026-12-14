"""Data kept separate from business sources. Nothing is indexed implicitly."""
import os,re,json,hashlib,datetime,collections,zipfile,uuid
from pathlib import Path
from io import BytesIO
from decimal import Decimal
from . import quick,organizer
from wallfice.domain.language import fold

def init(db):
    with db:
        db.execute("""CREATE TABLE IF NOT EXISTS dom_items(id INTEGER PRIMARY KEY,
            title TEXT,kind TEXT,path TEXT,body TEXT,day TEXT,cents INTEGER,created TEXT)""")
        db.execute("CREATE TABLE IF NOT EXISTS dom_recipes(name TEXT PRIMARY KEY,params TEXT)")
        db.execute("""CREATE TABLE IF NOT EXISTS dom_moves(id INTEGER PRIMARY KEY,
            batch TEXT,src TEXT,dest TEXT,digest TEXT,state TEXT)""")

def keep(db,title,kind,path='',text='',day='',price=''):
    if not title.strip():raise ValueError("Podaj tytuł.")
    if day:datetime.date.fromisoformat(day)
    if price and not re.fullmatch(r'\d{1,9}([,.]\d{1,2})?',price.strip()):raise ValueError("Podaj kwotę w złotych, np. 79,90.")
    cents=int(Decimal(price.replace(',','.'))*100) if price else 0
    with db:
        return db.execute("INSERT INTO dom_items VALUES(NULL,?,?,?,?,?,?,?)",
             (title.strip(),kind,str(path or ''),text,day,cents,datetime.date.today().isoformat())).lastrowid

def score(text,query):
    stop={'znajdz','dokument','pliki','plik','gdzie','jest','moj','moja','mnie','chce','pokaz','szukaj','jak','ten','ktory','ktora','mam','dla','jakie','albo','czy','jakim','prosze','wszystkie','ostatni','moje'}
    terms=[t for t in re.findall(r'\w+',fold(query)) if (len(t)>2 or t.isdigit()) and t not in stop]
    blob=fold(text)
    return sum(5 if t in blob else 2 if len(t)>=5 and t[:-2] in blob else 0 for t in set(terms)) if terms else 1

def search(db,query=''):
    items=[]
    for r in db.execute("SELECT * FROM dom_items ORDER BY day='',day,id DESC"):
        rank=score(" ".join([r['title'],r['path'],r['kind'],r['body'],r['day']]),query)
        if rank:items.append((rank,dict(r)))
    return [v for _,v in sorted(items,key=lambda t:-t[0])]

def ledger(rows):
    import xlsxwriter
    buf=BytesIO()
    with xlsxwriter.Workbook(buf,{'in_memory':True,'strings_to_formulas':False,'strings_to_urls':False}) as wb:
        sh=wb.add_worksheet("Dom")
        title=wb.add_format(dict(bold=True,bg_color='#13344B',font_color='white'))
        money=wb.add_format({'num_format':'#,##0.00 "zł"'})
        sh.write_row(0,0,['Wpis','Rodzaj','Dodano','Termin','Kwota'],title)
        sh.set_column(0,0,45);sh.set_column(1,4,19)
        for k,r in enumerate(rows,1):
            sh.write_row(k,0,[r['title'],r['kind'],r['created'],r['day']])
            sh.write_number(k,4,r['cents']/100,money)
        sh.freeze_panes(1,0)
        if rows:
            sh.autofilter(0,0,len(rows),4)
            sh.write(len(rows)+1,3,'Suma',title)
            sh.write_formula(len(rows)+1,4,f'=SUBTOTAL(9,E2:E{len(rows)+1})',money,sum(r['cents'] for r in rows)/100)
    return buf.getvalue()

def text_from(path,cancel=lambda:False,ocr=True):
    from wallfice.readers.files import read_bytes,file_bytes
    path=Path(path)
    name=path.name
    if path.suffix.lower() in quick.PHOTOS:
        data=quick.encode(quick.white(quick.pic(path)),'JPEG',quality=97)
        name='Skan.jpg'
    else:data=file_bytes(path)
    got=read_bytes(name,data,attachments=False,ocr=ocr,cancel=cancel)
    return "\n\n".join(x['text'] for x in got['parts'] if x['text'].strip())

def study(text,action='Fiszki'):
    lines=[x.strip(' \t•–-') for x in re.split(r'\n+|(?<=[.!?])\s+',text) if len(x.strip())>=8]
    if not lines:raise ValueError("Dodaj kilka zdań lub definicji.")
    if action=='Notatki':
        freq=collections.Counter(w for w in re.findall(r'\w{5,}',fold(text)))
        keys=sorted(range(len(lines)),key=lambda i:-sum(freq[w] for w in set(re.findall(r'\w{5,}',fold(lines[i]))))/max(len(lines[i]),30)**.6)
        return '\n\n'.join('• '+lines[n] for n in sorted(keys[:12]))
    cards=[]
    for line in lines:
        halves=re.split(r'\s*(?:[:=]|\s[–—-]\s|\s+to\s+|\s+jest\s+)\s*',line,1)
        if len(halves)==2 and 2<len(halves[0])<90 and halves[1].strip():
            cards.append((halves[0].strip(),halves[1].strip()))
        else:
            words=re.findall(r'\b\w{4,}\b',line)
            if words:
                word=max(words,key=len)
                cards.append((line.replace(word,'_____'),word))
        if len(cards)>=30:break
    if not cards:raise ValueError("Użyj pełnych zdań lub zapisu „hasło – definicja”.")
    if action=='Fiszki':return "\n\n".join(f"{n}. {a}\n    → {b}" for n,(a,b) in enumerate(cards,1))
    return 'SPRAWDZIAN\n\n'+'\n\n'.join(f"{n}. {a}\n________________________" for n,(a,b) in enumerate(cards,1))+'\n\nKLUCZ ODPOWIEDZI\n'+'\n'.join(f"{n}. {b}" for n,(_,b) in enumerate(cards,1))

def document(title,body,author='',recipient=''):
    from docx import Document
    from docx.shared import Pt,Cm,RGBColor
    doc=Document()
    sec=doc.sections[0]
    sec.page_width,sec.page_height=Cm(21),Cm(29.7)
    sec.left_margin=sec.right_margin=Cm(2.2)
    normal=doc.styles['Normal']
    normal.font.name='Calibri'
    normal.font.size=Pt(11)
    doc.core_properties.author=author.splitlines()[0] if author else ''
    if author:doc.add_paragraph(author)
    if recipient:
        p=doc.add_paragraph(recipient);p.alignment=2
    doc.add_heading(title,0)
    for line in body.splitlines():
        if line.startswith('# '):doc.add_heading(line[2:],1)
        elif line.startswith('• '):doc.add_paragraph(line[2:],style='List Bullet')
        else:doc.add_paragraph(line)
    b=BytesIO();doc.save(b)
    return b.getvalue()

def digest(path,cancel=lambda:False):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''):
            if cancel():raise InterruptedError("Anulowano.")
            h.update(chunk)
    return h.hexdigest()

def files(folder,deep=False):
    for root,dirs,names in os.walk(folder,followlinks=False):
        root=Path(root)
        dirs[:]=[d for d in dirs if deep and organizer.regular(root/d,True) and not d.startswith('.') and d!='Wallfice - odłożone']
        for name in sorted(names):
            p=root/name
            try:
                if not name.startswith('.') and organizer.regular(p) and not getattr(p.lstat(),'st_file_attributes',0)&(0x1000|0x4):
                    yield p
            except OSError:continue

def scan(folder,deep,cancel,progress):
    data=[]
    for n,p in enumerate(files(folder,deep)):
        if cancel():raise InterruptedError("Anulowano.")
        if n>=20000:raise ValueError("Wybierz mniejszy katalog, do 20 tys. plików.")
        data.append([p,p.stat().st_size,'',False])
    sizes=collections.Counter(r[1] for r in data)
    seen=set()
    for i,r in enumerate(data):
        if sizes[r[1]]>1 and r[1]:
            progress(f"Porównywanie plików   ·   {i+1} z {len(data)}")
            r[2]=digest(r[0],cancel)
            r[3]=r[2] in seen
            seen.add(r[2])
    return sorted(data,key=lambda r:-r[1])

def transfer(db,root,rows,undo=False,cancel=lambda:False):
    batch=uuid.uuid4().hex
    moved=0
    for row in rows:
        if cancel():break
        if undo:
            ident,src,dst,expected=row
            src,dst=Path(src),Path(dst)
        else:
            src,length,expected,duplicate=row
            if src.stat().st_size!=length:raise ValueError('Plik zmienił się. Przeskanuj folder ponownie.')
            dst=root/('Wallfice - odłożone' if duplicate else quick.group(root,src))/src.name
        if src==dst:continue
        for path in (src,dst):
            if not path.is_relative_to(root) or any(x in ('.','..') for x in path.parts):raise ValueError("Plik poza folderem.")
            if any(os.path.lexists(p) and not organizer.regular(p,True) for p in path.parents):raise ValueError("Folder został zmieniony.")
        if not organizer.regular(src) or os.path.lexists(dst):raise ValueError(f'Kolizja nazw lub zmiana pliku. Pominięto {src.name}. Sprawdź listę i opcję Cofnij.')
        actual=digest(src,cancel)
        if expected and actual!=expected:raise ValueError("Zawartość zmieniła się. Przerwano, aby zachować obie kopie.")
        dst.parent.mkdir(exist_ok=True,parents=True)
        if not undo:
            with db:ident=db.execute('INSERT INTO dom_moves VALUES(NULL,?,?,?,?,?)',(batch,str(src),str(dst),actual,'pending')).lastrowid
        organizer.move_no_replace(src,dst)
        with db:db.execute('UPDATE dom_moves SET state=? WHERE id=?',('undone' if undo else 'done',ident))
        moved+=1
    return moved

def last_moves(db,root):
    rows=[];batch=None
    for i,b,src,dst,dig,state in db.execute("SELECT * FROM dom_moves WHERE state!='undone' ORDER BY id DESC"):
        if not Path(src).is_relative_to(root) or not Path(dst).is_relative_to(root):continue
        if state=='pending' and (not Path(dst).is_file() or Path(src).exists()):continue
        if not batch:batch=b
        if b==batch:rows.append((i,dst,src,dig))
    return rows

