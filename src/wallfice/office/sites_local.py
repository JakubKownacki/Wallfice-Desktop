"""Static sites. The language model supplies structured copy. The renderer owns the HTML."""
import html,re,zipfile,io,json
from .intent import clean
from . import site_profiles as profiles

PALETTES={'Sosna':('#133e38','#f5f4e9','#d6f694'),'Atrament':('#192755','#f0f3ff','#98e4ee'),
          'Terakota':('#502b30','#fff6e8','#ffb17a'),'Śliwka':('#362446','#faf3fb','#f2b1dd')}
FILES=('index.html','style.css','app.js')
SCHEMA={'type':'object','properties':{k:{'type':'string'} for k in ('brand','line','intro','first','second','third','contact')}}
SCHEMA.update(required=list(SCHEMA['properties']),additionalProperties=False)
STYLES={
'Kawiarnia':('Mała kawiarnia','Czas na chwilę przy kawie','Wpadnij na espresso albo usiądź przy oknie z książką. W naszym menu znajdziesz kawy, herbaty i domowe wypieki.','Kawa z ekspresu','Herbaty liściaste','Ciasta dnia','Zapytaj o dzisiejsze menu'),
'Portfolio':('Moje portfolio','Projekty, z których jestem dumny','Zobacz wybrane realizacje i sprawdź, jak pracuję od pierwszego szkicu aż po gotowy projekt.','Projekty','Doświadczenie','O mnie','Porozmawiajmy o współpracy'),
'Usługi':('Pracownia','Od pomysłu do realizacji','Opowiedz nam o swoim projekcie. Ustalimy zakres prac i przygotujemy propozycję dopasowaną do potrzeb.','Konsultacja','Projekt','Realizacja','Poproś o wycenę'),
'Wydarzenie':('Spotkanie','Spotkajmy się na żywo','Poznaj program spotkania i przygotuj się na wspólny dzień.','Program','Goście','Dojazd','Zapytaj o udział'),
'Restauracja':('Restauracja','Przy wspólnym stole','Sprawdź naszą kartę i wybierz coś dla siebie.','Przystawki','Dania główne','Desery','Zapytaj o wolny stolik')}
STYLES.update({
 'Noclegi':('Na skraju lasu','Tu kończy się pośpiech','Zacznij dzień od spaceru. Wybierz pokój, zaplanuj trasę i zapytaj o wolny termin.','Pokoje','W okolicy','Dojazd','Zapytaj o termin'),
 'Książka':('Pierwsze strony','Poznaj historię od środka','Zajrzyj za kulisy powstawania książki. Poznaj bohaterów, przeczytaj fragment i porozmawiaj z autorem.','Fabuła','Fragment','Autor','Napisz do autora'),
 'Pracownia':('Forma','Rzeczy do życia','Odkryj przedmioty, które powstają od pierwszego szkicu po ostatni detal.','Kolekcja','Materiały','Na zamówienie','Opowiedz o swoim pomyśle')})
PALETTES.update({'Bałtyk':('#0c3443','#eaf5f3','#ffbd89'),'Papier':('#201f22','#fbf7f0','#ffc449'),'Róża':('#40182c','#fff0e8','#ffadb3')})
STYLES.update(profiles.STYLES)
STYLES['Aplikacja']=('Studio','Od pierwszej notatki do gotowego projektu',
     'Zbierz materiały, przygotuj projekt i udostępnij wynik w jednym miejscu.',
     'Zacznij od pomysłu','Nadaj mu formę','Podziel się efektem','Zapytaj o aplikację')
PALETTES.update({'Północ':('#101C35','#F5F8FF','#96F3CE'),'Kobalt':('#182577','#F6F7FF','#BFCDFE')})

def plan(prompt,kind='Automatycznie'):
    c=clean(prompt)
    if kind not in STYLES and re.search(r'\b(?:wallfice|aplikacj\w*|oprogramowani\w*|programu|saas|pakietu biurowego)\b',c):
        kind='Aplikacja'
    if kind not in STYLES:
        kind=profiles.choose(c) or next((k for word,k in [('domk','Noclegi'),('domek','Noclegi'),('nocleg','Noclegi'),('apartament','Noclegi'),('ksiazk','Książka'),('powies','Książka'),('pracowni','Pracownia'),('ceramik','Pracownia'),('kawiar','Kawiarnia'),('cafe','Kawiarnia'),('portfolio','Portfolio'),('wydarz','Wydarzenie'),('koncert','Wydarzenie'),('restaur','Restauracja'),('pizz','Restauracja')] if word in c),'Usługi')
    data=dict(zip(SCHEMA['required'],STYLES[kind]))
    m=re.search(r'[„"«](.{2,65}?)[”"»]',prompt)
    if m:data['brand']=m[1]
    elif prompt.strip():
        name=re.sub(r'^.*?\b(?:dla|pod nazwą|o nazwie|www|internetową|stronę|strone)\s+', '',prompt.strip(),flags=re.I)
        name=re.sub(r'^(?:dla |kawiarni |restauracji |firmy |www |o nazwie |pod nazwą )+', '',name,flags=re.I)
        name=re.split(r'[,;\n]|\s+(?:z sekcj|w kolor|z galeri|w stylu|z formularz)',name,flags=re.I)[0].strip(' .')
        if name and clean(name) not in ('kawiarni','restauracji','strone','strona','portfolio','www','stworz strone www','zrob strone www','stworz strone','zrob strone','internetowa'):
            data['brand']=name[0].upper()+name[1:62]
    if data['brand'].lower().endswith(' www'):data['brand']=STYLES[kind][0]
    data['_style']=kind
    if 'bez formularza' in c and clean(data['brand']).startswith('bez formularza'):data['brand']=STYLES[kind][0]
    return facts(prompt,data)

def render(data,palette,mail=''):
    from .webcraft import build
    return build(data,palette,mail)

def standalone(files):
    """Combine the Studio stylesheet and deferred script without changing the saved project."""
    page, css, js = (files[name] for name in ('index.html','style.css','app.js'))
    style = re.compile(r'<link\s+rel=["\']stylesheet["\']\s+href=["\']style\.css["\']\s*/?>', re.I)
    script = re.compile(r'<script\s+defer\s+src=["\']app\.js["\']\s*>\s*</script>', re.I)
    if (len(style.findall(page))!=1 or len(script.findall(page))!=1
            or len(re.findall(r'</body\s*>',page,re.I))!=1
            or re.search(r'</style\b',css,re.I) or re.search(r'</script\b',js,re.I)):
        raise ValueError('Zmieniono strukturę plików strony. Użyj „Zapisz ZIP”, żeby zachować własny kod.')
    page=script.sub('',page)
    page=re.sub(r'</body\s*>',lambda m:'<script>\n'+js+'\n</script>\n'+m[0],page,flags=re.I)
    page=style.sub(lambda m:'<style>\n'+css+'\n</style>',page,count=1)
    return page.encode('utf-8')


def archive(files):
    out=io.BytesIO()
    with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED,compresslevel=2) as z:
        for f in FILES:z.writestr(f,files[f].encode('utf-8'))
    return out.getvalue()

def preview(files):
    # No remote subresources, file reads, navigation of the parent, pop-ups or form submission.
    page=re.sub(r'<link\b[^>]*style\.css[^>]*>', '',files['index.html'],flags=re.I)
    page=re.sub(r'<script\b[^>]*app\.js[^>]*>\s*</script>', '',page,flags=re.I)
    safe="""<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:; form-action 'none'; base-uri 'none'">"""
    content=safe+'<style>'+files['style.css']+'</style>'+page+'<script>'+files['app.js']+'</script>'
    return '<!doctype html><meta charset="utf-8"><title>Wallfice · Podgląd lokalny</title><style>body{margin:0}iframe{border:0;width:100vw;height:100vh;display:block}</style><iframe sandbox="allow-scripts" referrerpolicy="no-referrer" srcdoc="'+html.escape(content,quote=True)+'"></iframe>'


def review_flags(prompt,data):
    """Flag high-impact claims absent from the source brief for human review."""
    source=clean(prompt)
    terms=(r"rejestr\w*|zarejestr\w*|zalog\w*|logowan\w*|kont[oa]",
           r"android\w*|ios|windows\w*|macos|linux\w*|telefon\w*|mobiln\w*",
           r"bezplatn\w*|darmow\w*|gratis",r"gwaran\w*",r"certyf\w*",
           r"subskrypc\w*|abonament\w*",r"wysylk\w*|dostaw\w*")
    absent=[r"\b(?:"+term+r")\b" for term in terms if not re.search(r"\b(?:"+term+r")\b",source)]
    flags=set()
    for key,value in data.items():
        if not isinstance(value,str) or key.startswith('_'):continue
        text=clean(value)
        if (any(re.search(pattern,text) for pattern in absent)
            or any(num not in re.findall(r"\d+",source) for num in re.findall(r"\d+",text))
            or any(ref not in prompt for ref in re.findall(r"https?://\S+|\S+@\S+",value))):
            flags.add(key)
    return flags


def facts(prompt,data):
    """Retain explicit facts in editable fields, even when no LLM is installed."""
    out=dict(data)
    find=lambda pat:re.search(pat,prompt,re.I)
    title=find(r'[„"«](.{2,65}?)[”"»]')
    if title:out['brand']=title[1]
    addr=find(r'\b(?:adres[:\s]+|ul\.\s*|ulica\s+)([\w -]{2,52}?\s+\d{1,5}[a-z]?(?:/\d+)?)\b')
    # Keep weekday ranges with the time they qualify. Do not invent opening times.
    days=r'(?:pon|pn|wt|śr|czw|cz|pt|sob|sb|ndz|nd)\.?'
    clock=r'(?:[01]?\d|2[0-3])(?::[0-5]\d)?'
    hours=find(r'\b(?:otwart\w*|godziny(?: otwarcia)?|czynne|czynny|czynna)\s*:?\s*'
               rf'((?:{days}(?:\s*[–—-]\s*{days})?\s*:?\s+)?{clock}\s*[–—-]\s*{clock})(?![\d:])')
    date=find(r'\b(\d{1,2}\s+(?:stycznia|lutego|marca|kwietnia|maja|czerwca|lipca|sierpnia|września|października|listopada|grudnia)\s+20\d\d|\d\d\.\d\d\.20\d\d)\b')
    phone=find(r'(?<!\d)((?:\+48[ -]?)?\d{3}[ -]?\d{3}[ -]?\d{3})(?!\d)')
    if phone:out['phone']=phone[1]
    if addr:out['location']=addr[1]
    if hours:out['hours']=hours[1]
    takeaway=find(r'\bna wynos\b') and not find(r'\b(?:bez|nie)\s+(?:\w+ )?na wynos')
    prices={}
    for m in re.finditer(r'(?:^|[,.;\n]\s*)([\w -]{2,48}?)\s+((?:od )?\d{1,6}(?:[.,]\d\d)?\s*(?:zł|pln))\b',prompt,re.I):
        prices[m[1].strip()]=m[2]
    if takeaway:
        out.update(line='Kawa na wynos' if out['_style']=='Kawiarnia' else 'Na wynos',
            intro='Tylko na wynos.' if find(r'tylko|wyłącznie') else 'Możesz zamówić na wynos.',
            contact='Odbiór zamówienia',_layout='Plakat',_order=['gallery'])
    if prices:
        out['_prices']=prices
        name,price=next(iter(prices.items()))
        out.update(line=name[0].upper()+name[1:]+' '+price,heading='Oferta',
          intro='  ·  '.join(v for v in [out.get('location'),out.get('hours'),'Na wynos' if takeaway else '',out.get('phone')] if v) or 'Sprawdź ceny w '+out['brand']+'.',
          _order=['offer','gallery'],contact='Kontakt')
        for k in ['first','second','third','desc1','desc2','desc3']:out[k]=''
    if date and out['_style']=='Wydarzenie':
        time=find(r'\b([01]?\d:[0-5]\d|2[0-3]:[0-5]\d)\b')
        place=re.search(r'^[ ,;–-]*([^\n,;.]{2,75}?)(?=\s+o\s+\d|[,.;\n]|$)',prompt[date.end():])
        out.update(line=out['brand'],hours=date[1]+('  ·  '+time[1] if time else ''),tag='Wydarzenie')
        if place and not addr:out['location']=place[1].strip()
        out['intro']='  ·  '.join(v for v in (out['hours'],out.get('location')) if v)
    if find(r'\b(kalkulator\w*|katalog\w*|wycen\w*)\b'):
        out['_layout']='Katalog z kalkulatorem'
    elif find(r'\b(karta menu|jadłospis|menu restauracji)\b'):
        out['_layout']='Karta menu'
    elif find(r'\bgaleri\w* (prac|realizacji)\b'):
        out['_layout']='Galeria prac'
    elif find(r'\b(gazet\w*|dziennik\w*|prasow\w*)\b'):
        out['_layout']='Pierwsza strona gazety'
    elif find(r'\b(atlas prac|mozaik\w*|wystaw\w* sztuki)\b'):
        out['_layout']='Atlas prac'
    elif find(r'\b(scena|festiwal\w*|line[- ]?up)\b'):
        out['_layout']='Scena'
    elif find(r'\b(studio produktu|landing page|stron\w* produktow\w*|stron\w* produktu)\b'):
        out['_layout']='Studio produktu'
    if out.get('_layout')=='Katalog z kalkulatorem' and 'offer' not in out.get('_order',['offer']):
        out['_order']=['offer',*out['_order']]
    if re.search(r'\b(?:bez formularza|nie dodawaj formularza)',clean(prompt)):
        out['_noform']=True
    if 'bez galerii' in clean(prompt):
        out['_order']=[k for k in out.get('_order',['offer','story','questions']) if k!='gallery']
    if out.get('_style')=='Aplikacja':
        if not title and 'wallfice' in clean(prompt):out['brand']='Wallfice'
        for key,pattern in [('weburl',r'(?:pobierz|pobieranie|instalator|link)'),('usburl',r'(?:usb|wersja przenośna)')]:
            m=find(pattern+r'\s*[:=]?\s*(https://[^\s"<>]+)')
            if m:out[key]=m[1].rstrip('.,)')
    return out

