"""Generate stand-alone local apps. Repair only local static resources. Never execute page code."""
import json,re,shutil,hashlib,os
from html import escape
from pathlib import Path
from urllib.parse import urlsplit,unquote
from .workshop import PURPOSES
from .intent import clean

def fields(d):
    purpose=list(PURPOSES)[d.get('purpose',0)]
    keys=[v.strip() for v in re.split('[,\n]',d.get('fields','')) if v.strip()] or PURPOSES[purpose]
    if len(keys)>20 or any(len(k)>60 for k in keys) or len(set(map(clean,keys)))!=len(keys):raise ValueError('Podaj do 20 różnych nazw pól, każda do 60 znaków.')
    kinds=['date' if clean(k) in ('data','termin','od','do') else 'time' if clean(k)=='godzina' else 'number' if clean(k) in ('ilosc','kwota','cena','suma','koszt') else 'text' for k in keys]
    return purpose,keys,kinds

def app(root,d,profile):
    from PIL import Image,ImageDraw
    from .atelier_art import symbol,blend
    purpose,keys,kinds=fields(d);title=d.get('title') or purpose
    statuses=[['Plan','Potwierdzono','Odwołano'],['Nowe','W toku','Gotowe'],['Dostępny','Zamówić','Brak'],['Obecność','Nieobecność','Spóźnienie'],['Plan','Opłacono','Do zapłaty'],['Nowa','Powtórka','Umiem'],['Nowe','W realizacji','Wysłane']][d.get('purpose',0)]
    opts=json.dumps([title,keys,kinds,statuses,purpose],ensure_ascii=False).replace('<','\\u003c')
    color=profile.get('accent','#05675e')
    if not re.fullmatch('#[0-9a-fA-F]{6}',color):color='#05675e'
    slug=hashlib.sha256(opts.encode()).hexdigest()[:14]
    html=re.sub(r'ACCENT|DATA_JSON|APP_KEY|PAGE_TITLE',lambda m:{'ACCENT':color,'DATA_JSON':opts,'APP_KEY':slug,'PAGE_TITLE':escape(title)}[m[0]],PAGE)
    (root/'index.html').write_text(html,encoding='utf8')
    manifest={'name':title,'short_name':title[:18],'display':'standalone','start_url':'./index.html','scope':'./','theme_color':color,'background_color':'#ffffff','icons':[]}
    for size in (192,512):
        im=Image.new('RGB',(size,size),color);pen=ImageDraw.Draw(im)
        if profile.get('_logo'):
            im.paste('white',(size//8,size//8,size*7//8,size*7//8));blend(im,symbol(profile),size*.16,size*.16,size*.68,size*.68)
        else:
            for y in (28,46,64):pen.rounded_rectangle((size*.2,size*y/100,size*(.6 if y==64 else .8),size*(y+8)/100),size/40,'white')
        file=f'icon-{size}.png';im.save(root/file)
        manifest['icons'].append(dict(src=file,sizes=f'{size}x{size}',type='image/png'))
    (root/'app.webmanifest').write_text(json.dumps(manifest,ensure_ascii=False),encoding='utf8')
    (root/'sw.js').write_text('''const key='wallfice-'''+hashlib.sha256(html.encode()).hexdigest()[:18]+'''-'+self.registration.scope;
const urls=['./','./index.html','./icon-192.png','./icon-512.png','./app.webmanifest'].map(x=>new URL(x,self.registration.scope).href);
self.oninstall=e=>e.waitUntil(caches.open(key).then(c=>c.addAll(urls)));
self.onfetch=e=>{if(e.request.method==='GET' && urls.includes(e.request.url))e.respondWith(caches.open(key).then(c=>c.match(e.request)).then(r=>r||fetch(e.request)))};
''',encoding='utf8')
    (root/'Uruchomienie.txt').write_text('Otwórz index.html. Dane pozostają w tej przeglądarce i lokalizacji. Eksportuj JSON przed przeniesieniem, publikacją lub czyszczeniem danych. Nie udostępniaj kopii z danymi klientów.\nAby zainstalować jako aplikację WWW, umieść te pliki we własnym katalogu na HTTPS lub localhost, otwórz stronę online i wybierz instalację w obsługującej ją przeglądarce. Nie synchronizuje danych pomiędzy urządzeniami.',encoding='utf8')
PAGE=r'''<!doctype html><html lang="pl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>PAGE_TITLE</title><link id="manifest" rel="manifest"><style>
*{box-sizing:border-box}body{font:16px/1.5 system-ui;background:#f4f7f8;color:#112e40;max-width:980px;padding:20px;margin:auto;border-top:5px solid ACCENT}
header,form,nav,article{display:flex;align-items:end;flex-wrap:wrap;gap:12px;padding:16px 0}
h1{font-size:26px;margin:0 auto 0 0;overflow-wrap:anywhere}input,button,select{font:inherit;border:1px solid #879ba6;border-radius:5px;padding:9px;min-width:0;max-width:100%;background:white;color:inherit}
input,select{display:block;width:100%}label{flex:1 1 175px}button{cursor:pointer}form,article{background:white;padding:18px;border-radius:8px;margin-bottom:10px}
button:first-of-type{background:#124456;color:white;border:1px solid #124456}article{align-items:center}article div{flex:1 1 126px;overflow-wrap:anywhere}small{display:block;color:#46606e}#feedback{color:#943118}button:focus-visible,input:focus-visible,select:focus-visible{outline:3px solid #008879}
</style></head><body><header><h1>PAGE_TITLE</h1><button id="backup">Kopia JSON</button><button id="csv">CSV</button><button id="load">Wczytaj kopię</button><input id="file" type="file" accept=".json" hidden style="display:none"></header>
<form id="edit"><button id="save">Dodaj</button><button type="reset">Wyczyść</button></form>
<p id="feedback" role="alert"></p>
<nav><label>Szukaj<input type="search" id="query"></label><label>Filtr<select id="filter"><option value="">Wszystkie</option></select></label><button id="undo" disabled>Cofnij</button></nav>
<p id="sum" role="status"></p><section id="rows"></section><button id="more" hidden>Pokaż więcej</button>
<script>
'use strict';
const [title,fields,types,states,purpose]=DATA_JSON;
const key="wf-APP_KEY:"+location.pathname,$=id=>document.getElementById(id),edit=$('edit'),feedback=$('feedback');
let items=[],previous=null,index=-1,limit=60,bad=false;
function el(tag,txt){let a=document.createElement(tag);a.textContent=txt;return a}
let inputs=[...fields,'Status'].map((name,i)=>{
 let l=el('label',name),x=i===fields.length?document.createElement('select'):document.createElement('input');
 if(i===fields.length)states.forEach(s=>{x.add(new Option(s,s));$('filter').add(new Option(s,s))});
 else{x.type=types[i];x.required=i===0||types[i]==='date'||types[i]==='time';x.maxLength=500;x.step='0.01';if(x.type==='number')x.min='0'}
 l.append(x);edit.insertBefore(l,$('save'));return x});
function ok(a){return Array.isArray(a)&&a.length<=30000&&a.every(r=>Array.isArray(r)&&r.length===inputs.length&&r.every(v=>typeof v==='string'&&v.length<=500)&&states.includes(r.at(-1))&&r[0].trim()&&types.every((t,i)=>t!=='number'||r[i]===''||/^\d{1,12}(\.\d{1,2})?$/.test(r[i])))}
try{items=JSON.parse(localStorage.getItem(key)||'[]');if(!ok(items))throw Error()}catch{bad=true;items=[];feedback.textContent='Nie można odczytać danych. Zapis trwały wyłączony. Użyj kopii JSON.'}
function commit(a,undo=false){
 if(!ok(a)){feedback.textContent='Sprawdź dane i liczby.';return}
 try{if(bad)throw Error();if(JSON.stringify(items)!==(localStorage.getItem(key)||'[]')){feedback.textContent='Dane zmieniono w innej karcie. Odśwież stronę.';return}
 localStorage.setItem(key,JSON.stringify(a));feedback.textContent='Zapisano na tym urządzeniu.'}
 catch{feedback.textContent='Brak zapisu trwałego. Zrób kopię JSON przed zamknięciem.'}
 previous=undo?null:items;items=a;$('undo').disabled=!previous;edit.reset();render()
}
edit.onreset=()=>{index=-1;$('save').textContent='Dodaj'};
edit.onsubmit=e=>{e.preventDefault();let r=inputs.map(x=>x.value.trim());
 if(purpose==='Rezerwacje'&&types.includes('date')&&types.includes('time')&&r.at(-1)!==states[2]&&items.some((v,i)=>i!==index&&v.at(-1)!==states[2]&&['date','time'].every(t=>r[types.indexOf(t)]===v[types.indexOf(t)]))){feedback.textContent='Ten termin jest już zajęty.';return}
 let a=items.slice();if(index<0)a.unshift(r);else a[index]=r;commit(a)};
function render(){
 let results=[],sums=fields.map(()=>0),box=$('rows');box.replaceChildren();
 items.forEach((r,i)=>{
 if(($('filter').value&&r.at(-1)!==$('filter').value)||!r.join(' ').toLowerCase().includes($('query').value.toLowerCase()))return;
 results.push(r);types.forEach((t,j)=>{if(t==='number')sums[j]+=Math.round(100*Number(r[j]))});
 if(results.length>limit)return;
 let card=el('article','');box.append(card);
 r.forEach((v,j)=>{let b=el('div','');b.append(el('small',fields[j]||'Status'));
 if(purpose==='Fiszki'&&j===1){let f=el('details','');f.append(el('summary','Odkryj'),v);b.append(f)}else b.append(v);card.append(b)});
 let fix=el('button','Edytuj'),del=el('button','Usuń');card.append(fix,del);
 fix.onclick=()=>{inputs.forEach((x,j)=>x.value=r[j]);index=i;$('save').textContent='Zapisz';inputs[0].focus()};
 del.onclick=()=>commit(items.filter((v,j)=>i!==j))});
 $('more').hidden=results.length<=limit;$('sum').textContent='Wyniki '+results.length+' / '+items.length+types.map((t,i)=>t==='number'?' • '+fields[i]+' '+(sums[i]/100).toLocaleString('pl-PL'):'').join('')
}
$('undo').onclick=()=>previous&&commit(previous,true);$('filter').onchange=$('query').oninput=()=>{limit=60;render()};$('more').onclick=()=>{limit+=60;render()};
function pack(body,type,suffix){let a=el('a','');a.href=URL.createObjectURL(new Blob([body],{type}));a.download='Dane.'+suffix;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),3000)}
$('backup').onclick=()=>pack(JSON.stringify({schema:"APP_KEY",items}),'application/json','json');
$('csv').onclick=()=>pack('\ufeff'+[[...fields,'Status'],...items].map(r=>r.map(v=>'"'+(/^\s*[=+@-]/.test(v)?"'":"")+v.replaceAll('"','""')+'"').join(';')).join('\r\n'),'text/csv','csv');
$('load').onclick=()=>$('file').click();$('file').onchange=async e=>{try{let f=e.target.files[0];if(!f||f.size>12000000)throw Error();let a=JSON.parse(await f.text());if(a.schema!=="APP_KEY"||!ok(a.items))throw Error();if(!items.length||confirm('Zastąpić bieżące wpisy kopią?'))commit(a.items)}catch{feedback.textContent='Niezgodna kopia danych.'}e.target.value=''};
if(location.protocol!=='file:'){$('manifest').href='app.webmanifest';if('serviceWorker'in navigator)navigator.serviceWorker.register('./sw.js').catch(()=>feedback.textContent='Instalacja offline niedostępna.')}
render()
</script></body></html>'''

def site(root,d,stop,progress):
    from lxml import html,etree
    from PIL import Image,ImageOps
    src=Path(d['paths'][0]).resolve()
    if not src.is_dir() and src.suffix.lower() not in ('.html','.htm'):raise ValueError('Wskaż dokument HTML lub katalog strony.')
    folder=src if src.is_dir() else src.parent
    dest=root/'Strona' if root else None
    if dest:dest.mkdir()
    report=[];docs=[];seen=set();total=0
    def load(f):
        nonlocal total
        if f in seen:return
        if len(seen)>3000:raise ValueError('Wybierz mniejszy folder strony.')
        if f.is_symlink() or not f.resolve().is_relative_to(folder) or not f.is_file():return
        ext=f.suffix.lower()
        if ext not in '.htm .html .css .js .mjs .svg .webp .png .jpg .jpeg .avif .ico .gif .woff .woff2 .otf .ttf .mp4 .webm .json .webmanifest .xml .txt .pdf .mp3 .wav'.split():return
        rel=f.relative_to(folder)
        if any(s.startswith('.') or s in ('node_modules','__pycache__') for s in rel.parts):return
        seen.add(f);stop();total+=f.stat().st_size
        if total>500000000:raise ValueError('Wskaż folder do 500 MB.')
        if ext in ('.htm','.html'):
            if f.stat().st_size>5000000:raise ValueError('Plik HTML jest większy niż 5 MB.')
            docs.append(f)
        elif dest:
            to=dest/rel;to.parent.mkdir(exist_ok=True,parents=True);shutil.copyfile(f,to)
    if src.is_dir():
        for path,dirs,files in os.walk(folder):
            dirs[:]=[k for k in dirs if not k.startswith('.') and k!='node_modules' and not (Path(path)/k).is_symlink() and not getattr(Path(path)/k,'is_junction',lambda:False)()]
            for k in files:load(Path(path)/k)
    else:load(src)
    if not docs:raise ValueError('Wybierz folder z plikami HTML.')
    def find(f,url):
        try:
            u=urlsplit(url)
            if u.scheme or u.netloc or not u.path or '\\' in url:return None
            name=unquote(u.path)
            if ':' in name or '\\' in name:return None
            file=((folder if name.startswith('/') else f.parent)/name.lstrip('/')).resolve()
            if not file.is_relative_to(folder):return None
            return file/'index.html' if file.is_dir() else file
        except (ValueError,OSError):return None
    for f in docs:
        stop();progress(f.name)
        rel=f.relative_to(folder);notes=[];fixes=[]
        text=f.read_bytes()
        try:s=text.decode('utf-8-sig')
        except UnicodeDecodeError:raise ValueError(f'Zapisz {rel} w UTF-8.')
        doc=html.document_fromstring(s,parser=html.HTMLParser(no_network=True))
        head=doc.find('head')
        if head is None:head=etree.Element('head');doc.insert(0,head)
        if not doc.get('lang'):doc.set('lang',d.get('lang') or 'pl');fixes.append('język')
        if not head.xpath('./meta[@charset]'):head.insert(0,etree.Element('meta',charset='utf-8'))
        if not head.xpath('./meta[@name="viewport"]'):etree.SubElement(head,'meta',name='viewport',content='width=device-width, initial-scale=1');fixes.append('widok telefonu')
        heading=' '.join(doc.xpath('//h1[1]//text()')).strip()
        if not heading:notes.append('Brak nagłówka H1')
        if not head.xpath('./title/text()'):
            if heading:etree.SubElement(head,'title').text=heading[:85];fixes.append('tytuł z H1')
            else:notes.append('Uzupełnij tytuł')
        if not head.xpath('./meta[@name="description"]'):
            intro=' '.join(' '.join(doc.xpath('(//p)[1]//text()')).split())[:155]
            if intro:etree.SubElement(head,'meta',name='description',content=intro);fixes.append('opis z pierwszego akapitu')
            else:notes.append('Dodaj opis strony')
        for node in doc.xpath('//*[@src or @href]'):
            attr='src' if node.get('src') else 'href';url=node.get(attr,'');target=find(f,url)
            if not target:continue
            if not target.is_file():notes.append('Brak pliku • '+url[:120]);continue
            if not src.is_dir():
                if node.tag=='a' or target.suffix.lower() in ('.htm','.html','.pdf','.txt','.json','.xml'):
                    notes.append('Sprawdź odnośnik po przeniesieniu • '+url[:100]);continue
                load(target)
            if node.tag=='img' and target in seen and target.suffix.lower() in ('.jpg','.jpeg','.png','.webp') and target.stat().st_size>450000:
                notes.append('Duże zdjęcie • '+target.name)
                if dest and d.get('opt',True):
                    with Image.open(target) as im:
                        if im.width*im.height>40000000:continue
                        if getattr(im,'is_animated',False):continue
                        im.thumbnail((2100,2100));im=ImageOps.exif_transpose(im)
                        new=dest/target.relative_to(folder);new=new.with_name(new.name+'.wf-'+hashlib.sha256(target.read_bytes()).hexdigest()[:10]+'.webp')
                        im.save(new,'WEBP',quality=84)
                        if new.stat().st_size<target.stat().st_size:
                            node.set('src',url.split('?')[0].split('#')[0]+new.name[len(target.name):]);fixes.append('WebP • '+target.name)
                        else:new.unlink()
        for img in doc.xpath('//img'):
            if img.get('alt') is None:
                if img.get('title') or img.get('aria-hidden')=='true':img.set('alt',img.get('title',''));fixes.append('tekst alternatywny')
                else:notes.append('Opisz zdjęcie • '+img.get('src','')[:64])
        css='\n'.join(doc.xpath('//style/text()')+doc.xpath('//*[@style]/@style'))
        for url in head.xpath('./link[@rel="stylesheet"]/@href'):
            fcss=find(f,url)
            if fcss in seen and fcss.stat().st_size<2000000:css+='\n'+fcss.read_text(encoding='utf8',errors='ignore')
        if re.search(r'\bwidth\s*:\s*[4-9]\d\dpx|width\s*:\s*\d{4}px',css):notes.append('Sprawdź stałe szerokości powyżej 399 px')
        if re.search(r'font-size\s*:\s*(?:1[0-4]|[1-9])px',css):notes.append('Mały tekst poniżej 15 px')
        for block in re.split('[{}\\n]',css):
            colors=dict(re.findall(r'(?:^|;)\s*(color|background(?:-color)?)\s*:\s*#([a-fA-F0-9]{6}|[a-fA-F0-9]{3})\b',block))
            def lum(x):
                rgb=bytes.fromhex(x if len(x)==6 else ''.join(c+c for c in x))
                return .05+sum(a*(n/3294.6 if n<11 else ((n/255+.055)/1.055)**2.4) for a,n in zip((.2126,.7152,.0722),rgb))
            bg=colors.get('background-color',colors.get('background'))
            if bg and 'color' in colors:
                r=lum(colors['color'])/lum(bg)
                if max(r,1/r)<4.5:notes.append('Sprawdź kontrast tekstu #'+colors['color']+' na #'+bg)
        if not head.xpath('./style[@id="wf-mobile"]'):
            etree.SubElement(head,'style',id='wf-mobile').text='@media(max-width:760px){body{overflow-wrap:anywhere}img,video,iframe,canvas,main,section,article,form,input,textarea{max-width:100%;box-sizing:border-box}img,video{height:auto}p,li,label,input,select,textarea{font-size:max(1em,16px)}pre{overflow:auto}table{display:block;overflow-x:auto}}'
            fixes.append('reguły mobilne')
        report.append(str(rel)+'\n'+('Zastosowano' if dest else 'Proponowane poprawki')+' • '+(', '.join(fixes) or 'brak')+'\n'+'\n'.join(dict.fromkeys(notes)))
        if dest:
            out=dest/rel;out.parent.mkdir(exist_ok=True,parents=True)
            out.write_bytes(html.tostring(doc,method='html',encoding='utf-8',doctype='<!doctype html>'))
    result='\n\n'.join(report)+'\n\nAnaliza statyczna. Sprawdź skrypty i układ w przeglądarce. Dla pełnej kopii zasobów wskaż osobny folder witryny. Przed wysłaniem sprawdź jego zawartość.'
    if root:(root/'Raport.txt').write_text(result,encoding='utf8')
    return result
