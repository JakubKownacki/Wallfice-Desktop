"""Independent snapshots and copy-only web exports."""
import base64,collections,difflib,hashlib,html,io,json,re,zipfile
from pathlib import Path
from lxml import html as dom
from . import sites_local as sites,hub
def schema(db):
    db.execute('CREATE TABLE IF NOT EXISTS web_versions(id INTEGER PRIMARY KEY,name TEXT,created TEXT,content TEXT,project INTEGER NOT NULL DEFAULT 0)')
    if 'project' not in {r[1] for r in db.execute('pragma table_info(web_versions)')}:
        db.execute('ALTER TABLE web_versions ADD COLUMN project INTEGER NOT NULL DEFAULT 0')
    db.execute('CREATE INDEX IF NOT EXISTS site_project ON web_versions(project,id)')

def versions(store,project):
    with store.db as db:
        schema(db)
        return list(db.execute('SELECT id,name,created FROM web_versions WHERE project=? ORDER BY id DESC',(project,)))

def read_version(store,project,key):
    row=store.db.execute('SELECT content FROM web_versions WHERE project=? AND id=?',(project,key)).fetchone()
    if not row:raise ValueError('Nie znaleziono tej wersji w projekcie.')
    return json.loads(row[0])

def save_project(store,name,project=0):
    name=name.strip()
    if not name or len(name)>90:raise ValueError('Wpisz nazwę do 90 znaków.')
    raw=hub.get(store,project,'site_scratch')
    if not raw:raise ValueError('Brak szkicu.')
    with store.db as db:
        schema(db)
        db.execute("INSERT INTO web_versions(name,created,content,project) VALUES(?,datetime('now','localtime'),?,?)",(name,raw,project))
        db.execute('DELETE FROM web_versions WHERE project=? AND name=? AND id NOT IN (SELECT id FROM web_versions WHERE project=? AND name=? ORDER BY id DESC LIMIT 10)',(project,name,project,name))

def merge(base,manual,new):
    """Apply non-overlapping line edits only. Caller must resolve any conflict explicitly."""
    result=dict(new);conflicts=[];diff=[]
    for f,source in manual.items():
        old=base.get(f,'')
        if source==old:continue
        diff.extend(difflib.unified_diff(old.splitlines(),source.splitlines(),fromfile=f+' • wzór',tofile=f+' • własny kod',lineterm=''))
        if f not in new or new[f]==old or new[f]==source:result[f]=source;continue
        a,b,c=[v.splitlines(keepends=True) for v in (old,source,new[f])]
        changes=[]
        for lines in (b,c):
            for op,i,j,k,l in difflib.SequenceMatcher(None,a,lines,autojunk=False).get_opcodes():
                if op=='equal':continue
                patch=i,j,lines[k:l]
                if patch in changes:continue
                if any((max(i,x)<min(j,y) or i==x or i==j and x<i<y or x==y and i<x<j) for x,y,_ in changes):
                    conflicts.append(f);break
                changes.append(patch)
        for i,j,content in sorted(changes,reverse=True):a[i:j]=content
        result[f]=''.join(a)
    return result,sorted(set(conflicts)),'\n'.join(x[:260] for x in diff[:250])
def prices(path):
    import openpyxl
    if Path(path).stat().st_size>8_000_000:
        raise ValueError('Wybierz cennik do 8 MB.')
    with zipfile.ZipFile(path) as xlsx:
        if sum(item.file_size for item in xlsx.infolist())>40_000_000:
            raise ValueError('Plik jest zbyt duży. Wybierz arkusz z samym cennikiem.')
    book=openpyxl.load_workbook(path,data_only=True,read_only=True,keep_links=False)
    try:
        rows={}
        sheet=book.active
        if not hasattr(sheet,'iter_rows'):raise ValueError('Wybierz aktywny arkusz z danymi.')
        sheet.reset_dimensions()
        for i,(name,price) in enumerate(sheet.iter_rows(min_row=1,max_col=2,values_only=True)):
            if i>=20000:raise ValueError('Usuń puste wiersze lub podziel cennik.')
            if not name and price is None:continue
            if not rows and str(price).strip().lower() in ('cena','cena brutto','kwota','cena zł','cena (zł)','cena (pln)'):continue
            key=str(name or '').strip()
            if key in rows or not key or price is None or isinstance(price,bool) or not str(price).strip() or len(rows)>=500:raise ValueError('Sprawdź nazwę i cenę w wierszu '+str(i+1)+'. Limit 500 pozycji, nazwy muszą być unikalne.')
            rows[key]=('%.2f zł'%price).replace('.',',') if isinstance(price,(int,float)) else str(price).strip()
        if not rows:raise ValueError('Wypełnij kolumnę A nazwami, a B cenami.')
        return rows
    finally:book.close()
def package(files,multi=True):
    from PIL import Image
    out={};full=files['index.html'];used={}
    def photo(m):
        raw=base64.b64decode(m[1],validate=True)
        im=Image.open(io.BytesIO(raw),formats=('PNG','JPEG'))
        if im.width*im.height>20000000:raise ValueError('Za duże zdjęcie.')
        key='obrazy/'+hashlib.sha256(raw).hexdigest()[:20]
        from .decks import _clean_image
        im=_clean_image(im);im.info.clear()
        suffix,fmt=('png','PNG') if im.mode=='RGBA' else ('jpg','JPEG')
        variants={}
        for n in (520,1600):
            pic=im.copy();pic.thumbnail((n,n*2));buf=io.BytesIO();pic.save(buf,fmt,quality=87)
            name=f'{key}-{n}.{suffix}';out[name]=buf.getvalue();variants[pic.width]=name
        sources=', '.join(f'{name} {px}w' for px,name in variants.items())
        return 'src="'+name+'" srcset="'+sources+'" sizes="(max-width:620px) 90vw, 50vw"' 
    full=re.sub(r'src="data:image/(?:jpeg|png);base64,([A-Za-z0-9+/=]+)"',photo,full)
    out.update({f:files[f].encode() for f in sites.FILES[1:]})
    if not multi:out['index.html']=full.encode()
    else:
        htmls={'start':'index.html','offer':'oferta.html','story':'o-nas.html','gallery':'galeria.html','questions':'pytania.html','kontakt':'kontakt.html','zapytanie':'zapytanie.html'}
        root=dom.fromstring(full)
        if not root.xpath('//main/section[@class="hero"]'):raise ValueError('Wielostronicowy eksport wymaga strony utworzonej w kreatorze.')
        tabs={k:v for k,v in htmls.items() if root.xpath('//*[@id=$id]',id=k)}
        labels={'start':'Start','offer':'Oferta','story':'O nas','gallery':'Galeria','questions':'Pytania','kontakt':'Kontakt'}
        if not root.xpath('//*[@id="kontakt"]//h2'):tabs.pop('kontakt',None)
        labels['zapytanie']='Formularz'
        for node in root.xpath('//nav/a[starts-with(@href,"#")]'):
            labels[node.get('href')[1:]]=node.text_content()
        for key,file in tabs.items():
            obj=dom.fromstring(full)
            for x in obj.xpath('//main/section'):
                if (x.get('id') or 'start')!=key:x.drop_tree()
            if key!='offer':
                for x in obj.xpath('//*[@id="basket"]|//dialog[@aria-labelledby="cart-title"]'):x.drop_tree()
            if key!='kontakt':
                for x in obj.xpath('//footer/*[not(@class="fine")]'):x.drop_tree()
            for a in obj.xpath('//a[starts-with(@href,"#")]'):
                dest=a.get('href')[1:]
                if dest.startswith('pozycja-') and 'offer' in tabs and key!='offer':
                    a.set('href',tabs['offer']+'#'+dest)
                if dest in tabs:
                    a.set('href',tabs[dest])
                    if dest==key:a.set('aria-current','page')
            if key!='start':
                obj.find('.//title').text=labels[key]+' · '+root.find('.//title').text
                for h in obj.xpath('//main//h2|//footer//h2')[:1]:h.tag='h1'
            else:
                for a in obj.xpath('//main//a[@href="index.html"]'):a.set('href',tabs.get('offer','kontakt.html'))
            out[file]=b'<!doctype html>\n'+dom.tostring(obj,encoding='utf-8',method='html')
    return zipped(out)
def zipped(files):
    stream=io.BytesIO()
    with zipfile.ZipFile(stream,'w',zipfile.ZIP_DEFLATED) as z:
        for name,value in files.items():z.writestr(name,value)
    return stream.getvalue()
def folder(path):
    path=Path(path);out={};size=0
    for p in path.rglob('*'):
        if p.suffix.lower() not in {'.html','.css','.js','.png','.jpg','.jpeg','.ico','.webp','.avif','.gif','.woff','.woff2','.svg'}:continue
        rel=p.relative_to(path)
        if any(c.startswith('.') for c in rel.parts) or p.is_symlink() or not p.resolve().is_relative_to(path.resolve()) or not p.is_file():continue
        size+=p.stat().st_size
        if size>80_000_000 or len(out)>=500:raise ValueError('Limit 500 plików i 80 MB.')
        out[rel.as_posix()]=p.read_bytes()
    if 'index.html' not in out:raise ValueError('Wskaż katalog z index.html.')
    return out



def localized(first,second,lang):
    """Connect independently approved localized projects without replacing manual HTML."""
    if lang not in ('en','uk','de','fr','es','it','cs'):raise ValueError('Wybierz język drugiej wersji.')
    out={}
    for code,files in [('pl',first),(lang,second)]:
        if set(files)!=set(sites.FILES):raise ValueError('Ta funkcja łączy dwa projekty z index.html, style.css i app.js.')
        page=dom.fromstring(files['index.html'])
        head=page.find('head');body=page.find('body')
        if head is None or body is None:raise ValueError('Sprawdź strukturę HTML.')
        page.set('lang',code)
        import lxml.etree as et
        links=et.Element('nav',{'aria-label':'Language','style':'display:flex;justify-content:flex-end;gap:14px;padding:12px 5%;font:600 16px system-ui'})
        for dest in ['pl',lang]:
            href=('' if code=='pl' else '../')+('' if dest=='pl' else dest+'/')+'index.html'
            et.SubElement(head,'link',rel='alternate',hreflang=dest,href=href)
            a=et.SubElement(links,'a',href=href,lang=dest,hreflang=dest);a.text=dest.upper()
            if code==dest:a.set('aria-current','page')
        body.insert(0,links)
        prefix='' if code=='pl' else lang+'/'
        out[prefix+'index.html']=b'<!doctype html>\n'+dom.tostring(page,encoding='utf-8',method='html')
        for f in ('style.css','app.js'):out[prefix+f]=files[f].encode('utf-8')
    return zipped(out)

