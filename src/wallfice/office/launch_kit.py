"""Generate independent client materials offline. No delivery, uploads or edits to originals."""
from pathlib import Path
from decimal import Decimal, ROUND_HALF_UP
from io import BytesIO
import base64,json,re,os,shutil,tempfile
from .intent import clean
from . import hub

IMAGES={'.png','.jpg','.jpeg','.webp'}
def route(text,paths=()):
    q=clean(text)
    if re.match(r'^\s*(nie|anuluj|zatrzymaj)\b',q):return ''
    if ('kosztorys' in q or 'wycen' in q) and re.search(r'ostatni|ostatniego|ostatnia|zapisany|zapisanej',q) and ('%' in q or re.search('mail|wiadomosc',q)):return 'estimate'
    if re.search(r'\b(pakiet (?:na start|firm|dla|start|reklam|material)|materialy (?:na |do |dla )|start firmy|otwieram (?:firme|salon|warsztat|kawiarn)|profil firmy|zestaw dla firmy)',q) or ('wizytowk' in q and ('logo' in q or 'cennik' in q)):return 'kit'
    if paths and all(Path(p).suffix.lower() in IMAGES for p in paths) and re.search(r'\b(plakat|reklam|ogloszen|post\b|posty|ulotk|wizytowk)',q):return 'photo'
    return ''

def load(store,project):
    data=json.loads(hub.get(store,project,'brand_local') or '{}')
    return data if isinstance(data,dict) else {}

def apply_profile(data,profile,prompt):
    from .site_products import set_rows,parse_list
    if not profile:return data
    d=dict(data)
    if profile.get('brand') and not re.search('[„"«]|o nazwie',prompt,re.I):d['brand']=profile['brand']
    for k in ('phone','location','_mail'):
        if profile.get(k) and not d.get(k):d[k]=profile[k]
    if profile.get('_logo'):d['_logo']=profile['_logo']
    from .site_art import HUES
    if profile.get('hue') is not None and not any(k in clean(prompt) for k in HUES):
        d['_art']=dict(d['_art'],hue=profile['hue'])
        d['_button_hue']=profile['hue']
    if profile.get('offers') and not parse_list(prompt) and 'bez oferty' not in clean(prompt):
        d=set_rows(d,profile['offers'])
        if 'offer' not in d['_order']:d['_order']=['offer',*d['_order']]
        d['_suggested']=False
    return d

def suggested(prompt,profile):
    from .site_brief import compose
    text=prompt.strip()
    text=re.sub(r'(?i)^(?:przygotuj|zrób|stwórz|wygeneruj)?\s*(?:mi )?(?:pakiet (?:dla firmy|firmowy|na start|startowy)|profil firmy|plakat|post|ogłoszenie)\s*[:.,-]?\s*','',text)
    text=re.split(r'(?i)\.\s*(?:przygotuj|zrób|stwórz|wygeneruj) ',text)[0].strip()
    if not text:
        text=profile.get('brief','') or '„Moja firma”'
    d=apply_profile(compose('Strona internetowa dla '+text),profile,text)
    if not prompt.strip() or text==profile.get('brief'):
        for k in ('brand','line','intro','location','phone','_mail'):
            if profile.get(k):d[k]=profile[k]
    d['brief']=text
    return d

def adjusted(store,pid,prompt):
    from ..sheets.workspace import Draft
    from ..sheets.estimate import is_estimate
    from . import project_pack as pack
    q=clean(prompt)
    changes=re.findall(r'(\d+(?:[,.]\d{1,2})?)\s*%',q)
    plus=re.search(r'podnies|zwieksz|dolicz|dodaj|podwyz|\+',q)
    minus=re.search(r'zmniejsz|obniz|odejmij|rabat|-\s*\d',q)
    if '%' in q and (len(changes)!=1 or bool(plus)==bool(minus) or re.search('vat|tylko|wybran|marz|robociz|material|pozycj',q)):
        raise ValueError('Wskaż jedną zmianę wszystkich cen, np. „Podnieś ceny o 10%”.')
    pct=Decimal(changes[0].replace(',','.'))*(-1 if minus else 1) if changes else Decimal(0)
    if not -100<=pct<=1000:raise ValueError('Sprawdź wysokość zmiany cen.')
    for ident,title in store.db.execute("SELECT id,title FROM sheet_drafts WHERE project=? ORDER BY id DESC",(pid,)):
        draft=Draft.open(store,pid,ident)
        if not is_estimate(draft.book):continue
        rows,basis=pack.from_book(draft.book)
        original=pack.items(rows)
        result=pack.items([(x.name,x.qty,x.unit,(x.price*(1+pct/100)).quantize(Decimal('.01'),rounding=ROUND_HALF_UP),x.category) for x in original])
        return (title,basis,original,result,pct,ident)
    raise ValueError('W tym projekcie nie ma kosztorysu. Najpierw zapisz kosztorys w Arkuszu.')

def proposal(change):
    from . import project_pack as pack
    title,basis,original,result,pct,ident=change
    total='Razem '+basis+'   '+pack.cash(sum(x.cost for x in result))+' zł'
    subject='Oferta · '+title[:68]
    mail=f'Temat: {subject}\n\nDzień dobry,\n\nprzesyłam ofertę w załączniku. {total}.\nW razie pytań chętnie wyjaśnię poszczególne pozycje.\n\nPozdrawiam\n[Podpis]'
    return {'Oferta.pdf':pack.pdf(subject,[],result,total),'Kosztorys.xlsx':pack.spreadsheet(result,basis),'Szkic-maila.txt':mail.encode('utf-8-sig')}

def design_picture(d,logo,poster=False):
    from PIL import Image,ImageDraw,ImageFont,ImageOps
    from .site_art import design
    v=design(d,'Sosna')
    W,H=(1080,1350) if poster else (1120,640)
    im=Image.new('RGB',(W,H),v['bg']);pen=ImageDraw.Draw(im)
    photos=d.get('_photos')
    if poster and photos:
        with Image.open(BytesIO(base64.b64decode(photos[0][0]))) as photo:
            im.paste(ImageOps.fit(photo.convert('RGB'),(W,610),method=Image.Resampling.LANCZOS),(0,0))
    y=660 if poster and photos else 64
    def write(value,y,size,maxlines,bold=False,width=W-136,x=68):
        fontfile=Path(__file__).parents[1]/'resources'/('DMSans_700Bold.ttf' if bold else 'DMSans_400Regular.ttf')
        for n in range(size,15,-2):
            font=ImageFont.truetype(str(fontfile),n);lines=['']
            for word in value.split():
                test=(lines[-1]+' '+word).lstrip()
                if lines[-1] and font.getlength(test)>width:lines.append(word)
                else:lines[-1]=test
            if len(lines)<=maxlines and max(map(font.getlength,lines))<=width:break
        else:raise ValueError('Skróć tekst na wizytówce lub plakacie.')
        for line in lines:
            pen.text((x,y),line,font=font,fill=v['fg'],anchor='lt');y+=int(n*1.25)
        return y
    mark=Image.open(BytesIO(logo)).convert('RGBA');mark.thumbnail((103,103))
    im.paste(mark,(68,y),mark)
    y=max(y+132,write(d['brand'],y+12,68,2,True,W-270,209)+32)
    pen.rectangle((68,y,229,y+8),fill=v['accent'])
    y=write(d['line'],y+44,68 if poster else 48,3 if poster else 2,True)
    if poster and not photos:y=write(d['intro'],y+45,42,6)
    contact='   ·   '.join(str(d.get(k)) for k in ('location','phone','_mail') if d.get(k))
    if contact:write(contact,H-123,34,2)
    stream=BytesIO();im.save(stream,'PNG',compress_level=3)
    return stream.getvalue()

def book(rows):
    import xlsxwriter
    buf=BytesIO()
    with xlsxwriter.Workbook(buf,{'in_memory':True,'strings_to_formulas':False,'strings_to_urls':False}) as wb:
        for name,headers in [('Cennik',['Pozycja','Cena','Opis']),('Koszty',['Wydatek','Ilość','Koszt jedn. (zł)','Razem (zł)'])]:
            tab=wb.add_worksheet(name);tab.freeze_panes(1,1);tab.set_column(0,0,42);tab.set_column(1,3,22)
            tab.write_row(0,0,headers,wb.add_format({'bold':True,'bg_color':'#153D49','font_color':'white'}))
            if name=='Cennik':
                for i,(n,t,p) in enumerate(rows,1):tab.write_row(i,0,[n,p,t])
            else:
                for i in range(2,102):tab.write_formula(i-1,3,f'=IF(COUNT(B{i}:C{i})=2,ROUND(B{i}*C{i},2),"")',None,'')
                tab.write(101,0,'Suma kosztów (zł)');tab.write_formula(101,3,'=SUM(D2:D101)')
    return buf.getvalue()

def branded_slides(name,line,intro,prices,closing,mark):
    from . import decks
    from pptx.util import Pt
    from PIL import Image
    from textwrap import wrap
    deck=decks.new()
    first=decks.add(deck,0,name,[line])
    with Image.open(BytesIO(mark)) as img:
        scale=min(114/img.width,55/img.height)
        w,h=img.width*scale,img.height*scale
    first.shapes.add_picture(BytesIO(mark),Pt(910-w),Pt(24),Pt(w),Pt(h))
    if intro:
        for i,chunk in enumerate(wrap(intro,255)):
            decks.add(deck,1,'Oferta' if not i else 'Oferta · ciąg dalszy',[chunk])
    for offset in range(0,len(prices),4):
        rows=prices[offset:offset+4]
        decks.add(deck,11,'Cennik',rows,footer=name+'   /   '+str(1+offset//4))
    if closing:decks.add(deck,10,'Kontakt',closing)
    return decks.dump(deck)

def materials(d,stop,progress):
    from . import site_products,sites_local,webcraft,site_tasks,business_kit,project_pack as pack
    from PIL import Image
    from .site_art import tint
    d=dict(d)
    selected=set(d.get('_deliver',()))
    def want(name):return not selected or name in selected
    stop();progress('1 z 4  ·  Strona i oferta')
    if d.get('_local_paths'):
        photos=[]
        for path in d['_local_paths']:
            stop();photos.append(webcraft.photo(path,d['brand']+' · zdjęcie '+str(len(photos)+1)))
        art=dict(d['_art'],plain=False)
        if d.pop('_sample_color',False):
            import colorsys
            sample=Image.open(BytesIO(base64.b64decode(photos[0][0]))).convert('RGB')
            sample.thumbnail((64,64))
            colors=sample.getcolors(4096)
            values=[(weight*sat,hue) for weight,rgb in colors for hue,sat,v in [colorsys.rgb_to_hsv(*[c/255 for c in rgb])] if sat>.16 and v>.16]
            if values:art['hue']=round(max(values)[1]*360)
        d=dict(d,_photos=photos,_art=art)
        if len(photos)>1 and 'gallery' not in d['_order']:d['_order']=[*d['_order'],'gallery']
    rows=site_products.entries(d);mail=d.get('_mail','')
    files={}
    if d.get('_logo'):
        buf=BytesIO()
        with Image.open(BytesIO(base64.b64decode(d['_logo']))) as logo:logo.save(buf,'PNG')
        mark=buf.getvalue()
    else:
        svg,mark=business_kit.identity(d['brand'],tint(d['_art']['hue'],.38,.68))
        files['Logo.svg']=svg
    d=dict(d,_logo=base64.b64encode(mark).decode('ascii'))
    page=sites_local.render(d,'Sosna',mail)
    warnings=webcraft.audit(page)+site_tasks.checks(d,mail)
    name=pack.plain(d['brand'],90);line=pack.plain(d['line'],140)
    contact=' · '.join(v for v in (d.get('location'),d.get('phone'),mail) if v)
    closing=[contact] if contact else []
    prices=[' – '.join(x for x in (n,p or 'Do ustalenia') if x) for n,t,p in rows]
    if d.get('_suggested'):warnings.append('Oferta zawiera propozycje programu. Potwierdź nazwy produktów i ceny.')
    if not rows:warnings.append('Brak pozycji cennika. Uzupełnij ofertę przed publikacją.')
    if any(not p for n,t,p in rows):warnings.append('Sprawdź ceny oznaczone jako „Do ustalenia”.')
    files['Strona.html']=sites_local.standalone(page)
    files['Logo.png']=mark
    stop();progress('2 z 4  ·  Wizytówka i grafika do publikacji')
    if want('Wizytówka.png'):files['Wizytówka.png']=design_picture(d,mark)
    if want('Plakat.png'):files['Plakat.png']=design_picture(d,mark,True)
    stop();progress('3 z 4  ·  Dokumenty i arkusz')
    info=[line,d['intro'],*prices,*closing]
    if want('Oferta.pdf'):files['Oferta.pdf']=pack.pdf(name,info,[],'',mark)
    if want('Oferta.docx'):files['Oferta.docx']=pack.document(name,info,[],'')
    if want('Cennik.pdf'):files['Cennik.pdf']=pack.pdf('Cennik · '+name,prices+closing if prices else ['Ceny do ustalenia',*closing],[],'')
    if want('Cennik i koszty.xlsx'):files['Cennik i koszty.xlsx']=book(rows)
    if want('Prezentacja.pptx'):files['Prezentacja.pptx']=branded_slides(name,line,d['intro'],prices,closing,mark)
    topic=', '.join(n for n,t,p in rows[:3])
    posts=[f'{name} · {line}\n{d["intro"]}',f'Co znajdziesz w {name}?\n{topic}.' if topic else line,f'{line}\nMasz pytania? Porozmawiajmy o szczegółach.']
    files['Posty.txt']='\n\n'.join(x+'\n'+contact for x in posts).encode('utf-8-sig')
    if not d.get('phone') and not mail:warnings.append('Uzupełnij dane kontaktowe na wizytówce.')
    if d.get('_check_name'):warnings.append('Sprawdź sugerowaną nazwę firmy „'+name+'”. Zastąp ją własną przed publikacją.')
    if d.get('brand')=='Moja firma':warnings.append('Zastąp przykładową nazwę firmy własną nazwą.')
    files['Przed publikacją.txt']=('\n'.join('• '+x for x in dict.fromkeys(warnings)) or 'Sprawdź poprawność danych i prawa do zdjęć przed publikacją.').encode('utf-8-sig')
    if selected:
        if not selected.issubset(files):raise ValueError('Sprawdź zaznaczone materiały.')
        files={k:v for k,v in files.items() if k in selected or k=='Przed publikacją.txt'}
    if rows:
        from .quality import verify_offer
        checked=verify_offer(files,rows,stop)
        if checked:
            files['Przed publikacją.txt']+=('\nSprawdzono nazwy i ceny ('+str(len(rows))+' poz.) w plikach '+', '.join(checked)+'. Przed wysłaniem obejrzyj układ stron.').encode()
    return files

def export(folder,data,cancel,progress,estimate=False):
    from .business_kit import review
    from PIL import Image
    def check():
        if cancel.is_set():raise ValueError('Anulowano. Oryginał pozostał bez zmian.')
    check()
    result=proposal(data) if estimate else materials(data,check,progress)
    progress('Sprawdzanie i zapis plików')
    root=Path(folder)
    temp=Path(tempfile.mkdtemp(prefix='.wallfice-',dir=root))
    try:
        for name,raw in result.items():
            check()
            ext=name.split('.')[-1]
            if not raw:raise ValueError('Pusty wynik. Sprawdź dane.')
            if ext in ('xlsx','pdf','docx','pptx'):review(ext,raw)
            if ext=='png':Image.open(BytesIO(raw)).verify()
            path=temp/name
            path.write_bytes(raw)
            if path.read_bytes()!=raw:raise OSError('Niepełny zapis.')
        check()
        for i in range(1,10000):
            target=root/(('Oferta' if estimate else 'Materiały firmy')+(f' ({i})' if i>1 else ''))
            if target.exists():continue
            try:temp.rename(target)
            except FileExistsError:continue
            return target
        raise ValueError('Wybierz inny folder.')
    finally:
        if temp.exists():shutil.rmtree(temp)
