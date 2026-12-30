"""Static, offline-ready website renderer. Model output is treated as plain text."""
import html,re,io,base64
from . import site_profiles as profiles
from . import sites_local as sites, site_layouts as variants

COPY={
 'Kawiarnia':('Przy naszym stole','Karta dnia','U nas','Kawa, która ma swój czas.',
    ['Espresso na stojąco czy spokojny przelew przy oknie? Zapytaj o ziarna dostępne dziś na młynku.','Liście do zaparzenia w dzbanku. Wybierz lekki napar albo coś mocniejszego, z przyprawami.','To, co wyszło dziś z pieca. O skład i alergeny zapytaj przed wyborem.'],
    'Przy porannym stoliku jest miejsce na gazetę i na rozmowę. Wpadnij po drodze albo zostań do ostatniej strony rozdziału.'),
 'Portfolio':('Wybrane prace','Projekty','O mnie','Za kulisami.',
    ['Od pierwszego szkicu do kompletnej realizacji. Zajrzyj do szczegółów wybranego projektu.','Jak dobieram formę, kolor i materiał do konkretnego zadania.','Nad czym pracuję i w jakich projektach możemy spotkać się w przyszłości.'],
    'Pracę zaczynam od pytań. Co ma zostać w pamięci, a co powinno pozostać w tle? Jeśli masz już zarys pomysłu, chętnie go poznam.'),
 'Restauracja':('Sezon na smak','Nasza karta','Kuchnia','Przy wspólnym stole.',
    ['Małe porcje na otwarcie kolacji i do dzielenia się przy stole.','Zapytaj o dzisiejszy wybór kuchni i skład wybranej potrawy.','Coś słodkiego na zakończenie, z kawą albo herbatą.'],
    'Lubimy długie kolacje. Jeśli planujesz spotkanie w większym gronie, podaj w wiadomości liczbę osób, dzień i godzinę.'),
 'Wydarzenie':('Spotkajmy się','Program','Organizacja','Zaplanuj swój udział.',
    ['Pierwsze spotkanie, wprowadzenie do tematu i czas na poznanie pozostałych uczestników.','Zabierz ze sobą pytania i pomysły do wspólnej pracy.','Podsumowanie i przestrzeń na rozmowy po zakończeniu programu.'],
    'Zanim zaplanujesz podróż, potwierdź datę, miejsce i warunki udziału u organizatora.'),
 'Noclegi':('Blisko natury','Pobyt','Okolica','Własnym tempem.',
    ['Podaj liczbę gości i preferowany układ łóżek. Zapytaj o dostępność przed przyjazdem.','Krótki spacer o poranku czy całodzienna wyprawa? Poproś o podpowiedzi przy rezerwacji.','Napisz, jak planujesz podróż. Ustalmy miejsce spotkania i godzinę przyjazdu.'],
    'Zostaw jeden poranek bez planu. Otwórz okno i zobacz, gdzie najdłużej utrzymuje się mgła.'),
 'Pracownia':('Ręczna praca','Kolekcja','Proces','Od szkicu do przedmiotu.',
    ['Wybór form do codziennego użytku. Zapytaj o dostępne warianty.','Faktury, kolory i wykończenia, które zmieniają się wraz ze światłem.','Podaj wymiary, kolory i sposób użycia. Ustalimy, co jest możliwe.'],
    'Najwięcej czasu zajmują nam detale. Sprawdzamy, jak przedmiot leży w dłoni, wygląda na półce i pasuje do otoczenia.'),
 'Książka':('Półka autora','O książce','Od autora','Zanim zaczniesz czytać.',
    ['Co zmienia codzienny rytm bohaterów i każe im podjąć decyzję?','Tu znajdziesz miejsce na kilka akapitów otwierających opowieść.','Kilka słów o drodze od pierwszej notatki do zamknięcia rękopisu.'],
    'Najpierw był jeden obraz. Potem pytanie, kto stał tuż poza kadrem. W poszukiwaniu odpowiedzi powstała ta opowieść.'),
 'Usługi':('Co możemy zrobić','Oferta','Jak pracujemy','Od rozmowy do realizacji.',
    ['Opowiedz o swoim celu i terminie. Wspólnie określimy zakres prac.','Ustalamy kolejne kroki i przekazujemy propozycję do oceny.','Omawiamy uwagi, uzgadniamy szczegóły i przekazujemy rezultat.'],
    'Przy pierwszym kontakcie wystarczy kilka zdań. Napisz, na czym najbardziej Ci zależy i co już zostało zrobione.')}
COPY.update(profiles.COPY)
COPY['Aplikacja']=('Aplikacja','Jak to działa','Pierwsze kroki','Twój pierwszy projekt',
    ['Zacznij od własnych materiałów i zaplanuj efekt, którego potrzebujesz.',
     'Wybierz układ i dopracuj najważniejsze szczegóły.','Sprawdź gotowy projekt przed przekazaniem go dalej.'],
    'Przejdź przez najważniejsze funkcje na małym przykładzie, zanim otworzysz większy projekt.')
SECTIONS={'offer':'Oferta','story':'Historia','questions':'Pytania','gallery':'Galeria'}
def defaults(data):
    kind=data.get('_style','Usługi')
    if kind not in COPY:kind='Usługi'
    tag,heading,section,story,desc,about=COPY[kind]
    values={'weburl':'','usburl':'','tag':tag,'heading':heading,'storytitle':story,'about':about,'phone':'','location':'','hours':'','faq1':'Jak uzyskać więcej informacji?','answer1':'W wiadomości podaj temat i szczegóły pytania. Dane do kontaktu znajdziesz poniżej.','faq2':'Co warto przygotować?','answer2':'Jeśli zależy Ci na konkretnym terminie, uwzględnij go w pierwszej wiadomości.',**{'desc'+str(i+1):t for i,t in enumerate(desc)}}
    if kind=='Kawiarnia':values.update(faq1='Czy można zapytać o skład wypieków?',answer1='Tak. Przed zamówieniem poproś o informacje o składzie i alergenach konkretnego wypieku.',faq2='Jak umówić spotkanie dla grupy?',answer2='Podaj termin i liczbę osób. Zaczekaj na potwierdzenie dostępności stolika.')
    if kind=='Książka':values.update(desc2='Zacznij od pierwszego akapitu i poznaj perspektywę bohatera.')
    return {**values,**data,'_style':kind,'_order':data.get('_order',list(SECTIONS)),'_photos':data.get('_photos',[])}
def photo(p,alt):
    from PIL import Image,ImageOps
    if not alt.strip():raise ValueError('Opisz zdjęcie dla czytelnika.')
    if p.stat().st_size>30_000_000:raise ValueError('Wybierz zdjęcie do 30 MB.')
    with Image.open(p) as raw:
        if raw.width*raw.height>30_000_000:raise ValueError('Zmniejsz obraz przed dodaniem.')
        from .decks import _clean_image
        im=_clean_image(raw);im.thumbnail((1300,1300));im.info.clear()
        f=io.BytesIO();im.save(f,'PNG' if im.mode=='RGBA' else 'JPEG',quality=84,optimize=True)
        while f.tell()>120000 and max(im.size)>300:
            im.thumbnail((int(im.width*.8) or 1,int(im.height*.8) or 1))
            f=io.BytesIO();im.save(f,'PNG' if im.mode=='RGBA' else 'JPEG',quality=78,optimize=True)
        if f.tell()>620000:raise ValueError('Wybierz mniej szczegółowe zdjęcie lub zmniejsz wymiary.')
        return [base64.b64encode(f.getvalue()).decode(),alt.strip()[:145]]
def art(kind,colors):
    ink,paper,accent=colors
    mountain='<path d="M-20 312L130 115L275 300L385 135L570 332V455H-20Z" fill="INK"/><path d="M-20 346L220 208L455 324L560 182V455H-20Z" fill="PAPER"/><path d="M-20 374Q225 240 550 388V460H-20Z" fill="INK"/>'
    paths={
    'Kawiarnia':'''<path d="M80 320H437Q403 359 258 359Q120 359 80 320Z" fill="INK"/>
    <path d="M366 213Q457 184 436 246Q421 286 348 280" stroke="INK" fill="none" stroke-width="16"/>
    <path d="M122 180Q126 306 208 318H297Q377 307 382 180Z" fill="PAPER" stroke="INK" stroke-width="9"/>
    <ellipse cx="252" cy="183" rx="130" ry="33" fill="PAPER" stroke="INK" stroke-width="9"/>
    <ellipse cx="252" cy="190" rx="112" ry="22" fill="INK"/><path d="M256 199Q198 185 223 181Q241 176 252 185Q263 173 285 181Q301 189 256 199Z" fill="PAPER"/>
    <path d="M221 126C178 94 269 94 224 54M275 116C237 96 320 79 277 42" stroke="INK" fill="none" stroke-width="9" stroke-linecap="round"/>
    <path d="M155 229Q170 295 221 301" stroke="ACCENT" stroke-width="17" stroke-linecap="round" fill="none"/>''',
    'Portfolio':'''<g transform="rotate(-12 255 220)"><rect x="101" y="58" width="316" height="310" rx="9" fill="PAPER" stroke="INK" stroke-width="8"/><rect x="126" y="82" width="267" height="219" fill="INK"/><circle cx="306" cy="154" r="52" fill="ACCENT"/><path d="M126 265L212 174L308 259L364 212L393 249V301H126Z" fill="PAPER"/><path d="M126 332H216" stroke="INK" stroke-width="9"/></g>''',
    'Noclegi':mountain+'<path d="M178 262V213L249 134L320 213V262Z" fill="ACCENT" stroke="INK" stroke-width="7"/><path d="M156 227L248 126L344 227" stroke="INK" fill="none" stroke-width="14"/><path d="M224 260V210H260V260Z" fill="INK"/>',
    'Wydarzenie':''.join(f'<rect transform="rotate({i*15} 260 210)" x="244" y="36" width="32" height="116" rx="14" fill="INK"/>' for i in range(24))+'<circle cx="260" cy="210" r="30" fill="PAPER"/>',
    'Usługi':''.join(f'<path d="M80 {v}l180 -95 180 95 -180 95Z" fill="{c}" stroke="INK" stroke-width="10"/>' for v,c in [(258,'INK'),(202,'PAPER'),(146,'ACCENT')]),
    'Pracownia':'<path d="M193 59H326Q316 182 369 219T331 355H190Q96 263 155 219T193 59Z" fill="INK"/><path d="M149 243Q206 304 260 240T371 243M151 280Q211 338 260 280T373 280" stroke="ACCENT" fill="none" stroke-width="13"/><ellipse cx="259" cy="60" rx="66" ry="11" fill="PAPER" stroke="INK" stroke-width="6"/>',
    'Książka':'<path d="M65 100Q180 80 260 149Q341 81 454 100V317Q338 302 260 367Q170 304 65 317Z" stroke="INK" fill="PAPER" stroke-width="10"/><path d="M260 146V361M96 148L213 174M96 188L213 214M96 228L213 254M306 175L420 147M306 215L420 185M306 255L420 225" stroke="INK" stroke-width="8"/>',
    'Restauracja':'<circle cx="260" cy="210" r="136" fill="PAPER" stroke="INK" stroke-width="7"/><circle cx="260" cy="210" r="107" fill="none" stroke="INK" stroke-width="4"/><path d="M255 208Q235 93 316 144Q343 208 255 208Q129 156 203 242Q269 299 255 208M257 214Q357 198 317 259Q261 289 257 214" fill="INK"/><circle cx="256" cy="211" r="19" fill="ACCENT"/><path d="M80 83V334M56 83V141Q79 175 103 141V83M442 330V89Q411 144 415 213H442" stroke="INK" fill="none" stroke-width="10"/>'}
    paths.update(profiles.ART)
    paths['Aplikacja']='<rect x="76" y="88" width="368" height="245" rx="17" fill="PAPER" stroke="INK" stroke-width="8"/><path d="M76 147H444M174 147V333M219 194H395M219 236H362M219 278H331" fill="none" stroke="INK" stroke-width="9"/><circle cx="111" cy="118" r="10" fill="INK"/>'
    raw='<svg viewBox="0 0 520 420" aria-hidden="true" xmlns="http://www.w3.org/2000/svg"><defs><clipPath id="window"><rect width="520" height="420" rx="204"/></clipPath></defs><g clip-path="url(#window)"><path fill="ACCENT" d="M0 0H520V420H0Z"/><circle cx="263" cy="213" r="184" fill="none" stroke="INK" stroke-opacity=".22" stroke-width="2"/>'+paths[kind]+'</g></svg>'
    return raw.replace('INK',ink).replace('PAPER',paper).replace('ACCENT',accent)
def validate(d,mail):
    from urllib.parse import urlsplit
    for field in ('weburl','usburl'):
        url=d.get(field,'')
        if not url:continue
        parsed=urlsplit(url)
        if not (parsed.scheme=='https' and parsed.hostname and not parsed.username and not parsed.password
                and re.fullmatch(r'https://[^\s"<>\\\x00-\x1f]+',url)):
            raise ValueError('Podaj pełny adres HTTPS pobierania lub wyczyść pole.')
    if mail and not re.fullmatch(r'[\w.+-]+@[\w.-]+\.[\w-]{2,}',mail):raise ValueError('Sprawdź adres e-mail.')
    if d['phone'] and not re.fullmatch(r'\+?[\d ()-]{6,23}',d['phone']):raise ValueError('Sprawdź numer telefonu.')
    if not all(str(d[k]).strip() for k in ('brand','line','intro')):raise ValueError('Wypełnij nazwę, nagłówek i opis.')
    if len(d['_photos'])>12 or sum(len(s) for s,t in d['_photos'])>2050000:raise ValueError('Maksymalnie 12 zdjęć, łącznie około 1,5 MB po kompresji.')
    for raw,alt in d['_photos']:
        if not re.fullmatch('[a-zA-Z0-9+/]+=*',raw) or not alt:raise ValueError('Sprawdź pliki zdjęć.')
def audit(files):
    from lxml import html as lh
    try:doc=lh.fromstring(files['index.html'])
    except Exception:return ['Nie można odczytać HTML.']
    problems=[]
    if not doc.xpath('//title/text()'):problems.append('Brak tytułu strony.')
    if not doc.xpath('//meta[@name="description"]/@content'):problems.append('Brak opisu dla wyszukiwarek.')
    if len(doc.xpath('//h1'))!=1:problems.append('Strona powinna mieć jeden nagłówek główny.')
    if doc.xpath('//img[not(@alt)]'):problems.append('Obrazy bez opisu alternatywnego.')
    if not doc.xpath('//*[@href and (starts-with(@href,"tel:") or starts-with(@href,"mailto:"))]'):problems.append('Brak telefonu i e-maila. Dodaj kontakt przed publikacją.')
    ids=doc.xpath('//@id')
    if len(ids)!=len(set(ids)):problems.append('Identyfikatory elementów powtarzają się.')
    for ref in doc.xpath('//@href|//@src'):
        if ref.startswith('#') and ref[1:] not in ids:problems.append('Brak sekcji '+ref[:60])
        elif not ref.startswith(('#','data:','tel:','mailto:','https://','http://')) and ref not in sites.FILES:problems.append('Brak w ZIP · '+ref[:80])
    if doc.xpath('//*[@src and (starts-with(@src,"http") or starts-with(@src,"//"))]'):problems.append('Zasoby zewnętrzne wymagają sieci.')
    viewport=' '.join(doc.xpath('//meta[@name="viewport"]/@content'))
    if 'width=device-width' not in viewport.replace(' ',''):problems.append('Brak dopasowania szerokości do telefonu.')
    if 'user-scalable=no' in viewport:problems.append('Umożliw powiększanie strony na telefonie.')
    for form in doc.xpath('//form'):
        mailform=form.get('id')=='compose' and form.get('data-mail') and 'form.onsubmit' in files.get('app.js','') and 'form.dataset.mail' in files.get('app.js','') and doc.xpath('//script[@src="app.js"]')
        if form.get('id')=='request' and 'form.onsubmit' in files.get('app.js','') and doc.xpath('//script[@src="app.js"]'):mailform=True
        if not mailform and not form.get('action') and not form.get('onsubmit'):problems.append('Sprawdź dokąd trafiają dane formularza i jak obsługiwany jest błąd wysyłki.')
        if form.xpath('.//input[@type="password"]') and form.get('method','get').lower()!='post':problems.append('Hasło może pojawić się w adresie strony.')
        for field in form.xpath('.//textarea | .//select | .//input[not(@type="hidden" or @type="submit" or @type="button")]'):
            if not field.get('name'):problems.append('Pole bez nazwy może zostać pominięte w formularzu.')
            if not (field.get('aria-label') or field.get('aria-labelledby') or field.xpath('ancestor::label') or (field.get('id') and doc.xpath('//label[@for=$id]',id=field.get('id')))):
                problems.append('Brakuje etykiety pola • '+(field.get('name') or field.tag)[:60])
    if not files['style.css'].strip():problems.append('Brak stylów CSS.')
    return list(dict.fromkeys(problems))


def build(data,palette,mail=''):
    src=defaults(data);validate(src,mail)
    if src.get('_art'):
        from .site_composer import compose_html
        return compose_html(src,palette,mail)
    ink,paper,accent=colors=sites.PALETTES[palette];kind=src['_style']
    e=lambda x:html.escape(str(x),quote=True)
    t={k:e(v.strip()) for k,v in src.items() if not k.startswith('_') and isinstance(v,str)}
    style=list(COPY).index(kind)
    serif=kind in ('Kawiarnia','Restauracja','Książka','Noclegi','Pracownia')
    layout=variants.resolve(src)
    hero=art(kind,colors);photos=src['_photos']
    def photo_tag(i):
        b64,alt=photos[i]
        fmt='png' if b64.startswith('iVBORw0KGgo') else 'jpeg'
        return f'<img src="data:image/{fmt};base64,{b64}" alt="{e(alt)}">'
    if photos:hero=photo_tag(0)
    cards='';items=[]
    for i,k in enumerate(['first','second','third'],1):
        desc=t.get('desc'+str(i),'')
        if not t[k] and not desc:continue
        items.append((i,t[k],desc))
        cards+=f'<article><span class="num">0{i}</span><div><h3>{t[k]}</h3><p>{desc}</p></div></article>\n'
    blocks={'offer':(t['heading'],f'<h2>{t["heading"]}</h2>{variants.offer(layout,items,cards)}'),
        'story':(COPY[kind][2],f'<div class="stamp" aria-hidden="true">✳</div><div><h2>{t["storytitle"]}</h2><p>{t["about"]}</p></div>')}
    if src.get('_prices'):
        prices=''.join('<tr><th scope="row">'+e(k)+'</th><td>'+e(v)+'</td></tr>' for k,v in src['_prices'].items())
        blocks['offer']=(blocks['offer'][0],blocks['offer'][1]+'<table class="prices"><caption>Cennik</caption>'+prices+'</table>'+(variants.calculator(src['_prices']) if layout=='catalog' else ''))
    elif not cards:blocks.pop('offer',None)
    if 'offer' in blocks and not src.get('_noform'):
        title,body=blocks['offer']
        blocks['offer']=(title,body+profiles.widget(kind,items))
    if not t['about']:blocks.pop('story',None)
    if len(photos)>1:
        blocks['gallery']=('Galeria','<h2>Galeria</h2><div class="photos">'+''.join(f'<button type="button" class="photo" aria-label="Powiększ zdjęcie {i}">{photo_tag(i)}</button>' for i in range(1,len(photos)))+'</div>')
    qa=''.join(f'<details><summary>{t["faq"+k]}</summary><p>{t["answer"+k]}</p></details>' for k in ('1','2') if t['faq'+k] and t['answer'+k])
    if qa:blocks['questions']=('Pytania','<h2>Pytania i odpowiedzi</h2>'+qa)
    order=[k for k in dict.fromkeys(src['_order']) if k in blocks]
    links=''.join(f'<a href="#{key}">{blocks[key][0]}</a>' for key in order)
    sections='\n'.join(f'<section id="{key}">{blocks[key][1]}</section>' for key in order)
    contact=''.join('<p>'+t[k]+'</p>' for k in ['location','hours'] if t[k])
    if t['phone']:
        phone=re.sub(r'[^+\d]','',t['phone']);contact+=f'<a href="tel:{phone}">{t["phone"]}</a>'
    form=''
    if mail:
        contact+=f'<a href="mailto:{e(mail)}">{e(mail)}</a>'
        form=f'''<form id="compose" data-mail="{e(mail)}">
<label for="msg">Treść wiadomości</label><textarea id="msg" name="message" rows="3" maxlength="850" required placeholder="Napisz, w czym możemy pomóc"></textarea>
<button type="submit" class="cta">Otwórz pocztę ↗</button>
<small>Wiadomość wyślesz w swoim programie pocztowym.</small></form>'''
    if src.get('_noform'):form=''
    button=f'<a class="cta" href="#{order[0]}">{blocks[order[0]][0]} &nbsp; ↓</a>' if order else '<a class="cta" href="#kontakt">Kontakt ↓</a>'
    if layout=='app' or kind=='Aplikacja' or layout=='product':
        downloads=''.join(f'<a class="cta {style_class}" href="{t[k]}">{title} ↓</a>'
                      for k,title,style_class in [('weburl','Pobierz',''),('usburl','Wersja USB','alt-download')] if t.get(k))
        if downloads:button=downloads
        if layout=='app' and not photos and items and 'offer' in order:
            preview=''.join(f'<details {"open" if i==1 else ""}><summary>{name}</summary><p>{desc}</p></details>' for i,name,desc in items)
            hero=f'<div class="screen"><b>{t["brand"]}</b>{preview}</div>'
    logo='<svg class="logo" viewBox="0 0 42 42" aria-hidden="true"><rect width="42" height="42" rx="14" fill="currentColor"/><path d="M8 21Q21 -2 34 21Q21 44 8 21Z" fill="'+accent+'"/><circle cx="21" cy="21" r="5" fill="currentColor"/></svg>'
    page=f'''<!doctype html>
<html lang="pl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{t["brand"]} · {t["line"]}</title>
<meta name="description" content="{t['intro'][:400]}">
<meta name="theme-color" content="{ink}">
<meta property="og:title" content="{t['brand']}">
<meta property="og:description" content="{t['intro'][:400]}">
<link rel="stylesheet" href="style.css">
<script defer src="app.js"></script>
</head>
<body class="{layout} k{style} {'serif' if serif else 'sans'}" id="start">
<a class="skip" href="#glowna">Przejdź do treści</a>
<header><a class="brand" href="#start">{logo}<b>{t['brand']}</b></a>
<button id="menu" aria-controls="nav" aria-expanded="false">Menu</button>
<nav id="nav" aria-label="Główna">{links}<a href="#kontakt">Kontakt ↗</a></nav></header>
<main id="glowna">
<section class="hero">{variants.masthead(layout,t,hero,button,calendar_link(src))}</section>
{sections}
</main>
<footer id="kontakt"><div><h2>{t['contact']}</h2>{contact}</div>{form}
<div class="fine"><span>© <span id="year"></span> {t['brand']}</span><a href="#start">Do góry ↑</a></div>
</footer>
<dialog id="light"><button type="button" id="close">Zamknij ×</button><div></div></dialog>
</body></html>'''
    css=CSS.replace('PAPER',paper).replace('INK',ink).replace('ACCENT',accent)
    return dict(zip(sites.FILES,(page,css+variants.CSS+profiles.CSS,JS+variants.JS+"\n"+profiles.JS)))

CSS=""":root{--paper:PAPER;--ink:INK;--accent:ACCENT;--margin:max(6vw,(100vw - 1260px)/2);--font:system-ui,"DejaVu Sans",Arial,sans-serif}
*{box-sizing:border-box}
.prices{border-collapse:collapse;width:100%;margin-top:42px}
.prices caption{font-size:1.55em;text-align:left;font-weight:bold}
.prices td,.prices th{text-align:left;padding:14px 0;border-bottom:1px solid currentColor}
.prices td{text-align:right}nav a[aria-current]{text-decoration:underline}
body{margin:0;color:var(--ink);background:var(--paper);font:17px/1.6 var(--font);overflow-wrap:anywhere}
a{color:inherit;text-underline-offset:.26em}
a:hover{text-decoration:underline}
a,button{touch-action:manipulation}
button,textarea{font:inherit;color:inherit}
button{border:0;background:transparent;cursor:pointer}
a:focus-visible,button:focus-visible,textarea:focus-visible,summary:focus-visible{outline:3px dashed currentColor;outline-offset:5px}
.skip{position:absolute;left:8px;top:-150px;background:var(--paper);padding:15px;z-index:5}
.skip:focus{top:8px}
header,section,footer{padding:clamp(54px,7vw,100px) var(--margin)}
header,.brand,nav,.hero,.fine,.tag,#story{display:flex;align-items:center;justify-content:space-between;gap:24px}
header{padding-block:22px;position:relative;flex-wrap:wrap}
.brand,nav a,.cta{text-decoration:none}
.brand{font-size:clamp(20px,1.65vw,28px);line-height:1.13;letter-spacing:-.04em;justify-content:flex-start;gap:12px;min-width:0}
.logo{width:42px;flex-shrink:0}
nav{flex-wrap:wrap;font-size:15px;font-weight:550}
nav a:last-child,#menu,#close{border:1px solid currentColor;padding:9px 18px;border-radius:32px}
#menu{display:none}
.hero,footer{background:var(--ink);color:var(--paper)}
.hero{padding-block:clamp(55px,6.4vw,112px);gap:5%;position:relative}
.lead{width:51%}.art{width:44%;min-width:0}
.art>*{display:block;width:100%}.art img{aspect-ratio:1.18;object-fit:cover;border-radius:49% 49% 18px 18px}
.tag{text-transform:uppercase;letter-spacing:.18em;font-size:12px;font-weight:700;color:var(--accent);justify-content:flex-start;gap:14px}
.tag:before{content:"";width:28px;height:2px;background:currentColor}
h1,h2,h3{line-height:1.02;letter-spacing:-.048em;text-wrap:balance;margin:0;font-weight:670}
.serif :is(h1,h2,h3){font-family:Georgia,'Times New Roman',serif;font-weight:400}
h1{font-size:clamp(46px,6.2vw,98px);margin:.29em 0}
h2{font-size:clamp(36px,4.2vw,66px);margin-bottom:.75em}
h3{font-size:clamp(26px,2.4vw,42px);margin:.7em 0 .45em}
p{max-width:28em;margin:1em 0;white-space:pre-line}
.lead p{font-size:clamp(17px,1.35vw,22px);max-width:23em}
.cta{display:inline-block;background:var(--accent);color:var(--ink);padding:.84em 1.65em;margin-top:12px;font-weight:650;border-radius:40px;line-height:1.35}
.cta:hover{background:white}
.grid,.photos{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:26px}
article{border-top:1px solid;padding-block:22px}.num{font-variant-numeric:tabular-nums;font-weight:650}
#story{background:var(--accent);gap:7%;justify-content:center}
#story div:last-child{max-width:800px}#story h2{margin-bottom:20px}#story p{font-size:clamp(18px,2vw,28px);line-height:1.48}
.stamp{font-size:clamp(88px,16vw,280px);line-height:1}
details{border-top:1px solid;padding:18px 0}details:last-child{border-bottom:1px solid}
summary{font-size:clamp(18px,1.5vw,25px);cursor:pointer;font-weight:600}
.photo{padding:0}.photo img{border-radius:18px;width:100%;display:block;aspect-ratio:4/5;object-fit:cover}
dialog{background:var(--paper);color:var(--ink);max-width:90vw;border:none;border-radius:18px}
dialog::backdrop{background:#121923cc}#close{display:block;margin:0 0 12px auto}dialog img{max-width:100%;max-height:70vh}
footer{display:grid;grid-template-columns:1.2fr 1fr;gap:32px;padding-bottom:32px}
footer>div:first-child:nth-last-child(2){grid-column:1/-1}
footer a{color:var(--accent);display:block;width:fit-content;margin:6px 0}
form small{display:block;margin-top:16px}
textarea{display:block;background:var(--paper);color:var(--ink);padding:12px;width:100%;margin-top:7px;border-radius:9px;resize:vertical}
.fine{grid-column:1/-1;font-size:14px;border-top:1px solid;padding-top:24px;flex-wrap:wrap}
.mirror .hero{flex-direction:row-reverse}.mirror article{border:1px solid;border-radius:18px;padding:24px}
.mag .hero{background:var(--paper);color:var(--ink);border-block:1px solid}
.mag .tag{color:var(--ink)}.mag h1{font-style:italic}
.mag .grid,.k2 .grid{grid-template-columns:1fr;gap:0}.mag article,.k2 article{display:flex;align-items:baseline;gap:5vw;padding-block:14px}
.mag article>div{display:grid;grid-template-columns:1fr 1.2fr;gap:3vw;width:100%;align-items:center}
.poster .hero{background:var(--accent);color:var(--ink)}.poster h1{text-transform:uppercase}
.poster .cta{background:var(--ink);color:var(--paper);border-radius:0}.poster .tag{color:var(--ink)}
.poster .grid{gap:0}.poster article{padding:24px;border:2px solid}
.k0 h1{font-style:italic}.k0 .cta,.k4 .cta{border-radius:10px}
@media(max-width:900px){
 header{gap:14px}.brand{max-width:calc(100% - 104px)}.logo{width:34px}
 nav{width:100%;justify-content:flex-start;gap:18px}
 .js #menu{display:block}.js nav:not(.open){display:none}
 .js nav.open{display:grid;grid-template-columns:1fr;padding-block:15px}
 nav a:last-child{width:fit-content}
}
@media(max-width:730px){
 .hero,.mirror .hero,#story{flex-direction:column;align-items:flex-start;gap:34px}
 .lead,.art{width:100%}.art{max-width:450px;align-self:center}.art svg{max-height:300px}
 .stamp{font-size:68px}.grid,.photos,footer,.mag article>div{grid-template-columns:1fr}
 .grid{gap:6px}.photos{gap:12px}.photo img{aspect-ratio:4/3}
 .fine{gap:8px}article p,.mag article p{margin-block:0}.lead p{max-width:none}
 h1{font-size:clamp(39px,12vw,66px)}
}
@media print{header nav,form,.cta,.fine,#menu{display:none!important}header,section,footer{padding:16px}article,details{break-inside:avoid}}
"""
JS="""document.documentElement.classList.add('js');
const get = id => document.getElementById(id);
get('year').textContent = new Date().getFullYear();
function menu(open) {
  get('nav').classList.toggle('open', open);
  get('menu').setAttribute('aria-expanded', String(open));
}
get('menu').onclick = () => menu(!get('nav').classList.contains('open'));
get('nav').onclick = () => menu(false);
document.addEventListener('keydown', e => { if(e.key === 'Escape' && get('nav').classList.contains('open')) {menu(false);get('menu').focus();} });
const light = get('light');
document.querySelectorAll('.photo').forEach(button => button.onclick = () => {
  light.querySelector('div').replaceChildren(button.querySelector('img').cloneNode(true));
  light.showModal();
});
get('close').onclick = () => light.close();
const form = get('compose');
if (form) form.onsubmit = e => {
  e.preventDefault();
  const msg = get('msg').value.trim();
  if (msg) location.href = 'mailto:' + form.dataset.mail + '?subject=' + encodeURIComponent(document.title) + '&body=' + encodeURIComponent(msg);
};
"""


def calendar_link(src):
    """Emit a Warsaw local time event only for one explicit, valid calendar date."""
    import datetime,hashlib
    if src.get('_style')!='Wydarzenie':return ''
    s=src.get('hours','');clock=re.findall(r'\b([01]?\d|2[0-3]):([0-5]\d)\b',s)
    match=re.search(r'\b(\d{1,2})[ .](\w+)[ .](20\d\d)\b',s)
    if not match or len(clock)!=1:return ''
    months='stycznia lutego marca kwietnia maja czerwca lipca sierpnia września października listopada grudnia'.split()
    try:
        month=int(match[2]) if match[2].isdigit() else months.index(match[2].lower())+1
        day=datetime.datetime(int(match[3]),month,int(match[1]),*map(int,clock[0]))
    except ValueError:return ''
    def escape(v):return str(v).replace('\\','\\\\').replace('\r','').replace('\n','\\n').replace(';','\\;').replace(',','\\,')
    ident=hashlib.sha256((src['brand']+s+src.get('location','')).encode()).hexdigest()[:20]
    lines=['BEGIN:VCALENDAR','VERSION:2.0','PRODID:-//Wallfice//Studio WWW//PL','BEGIN:VTIMEZONE','TZID:Europe/Warsaw','BEGIN:DAYLIGHT','DTSTART:19960331T020000','RRULE:FREQ=YEARLY;BYMONTH=3;BYDAY=-1SU','TZOFFSETFROM:+0100','TZOFFSETTO:+0200','END:DAYLIGHT','BEGIN:STANDARD','DTSTART:19961027T030000','RRULE:FREQ=YEARLY;BYMONTH=10;BYDAY=-1SU','TZOFFSETFROM:+0200','TZOFFSETTO:+0100','END:STANDARD','END:VTIMEZONE','BEGIN:VEVENT','UID:'+ident+'@wallfice.local','DTSTAMP:'+datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ'),'DTSTART;TZID=Europe/Warsaw:'+day.strftime('%Y%m%dT%H%M%S'),'SUMMARY:'+escape(src['brand']),'LOCATION:'+escape(src.get('location','')),'END:VEVENT','END:VCALENDAR']
    out=[]
    for line in lines:
        seg=''
        for c in line:
            if len((seg+c).encode())>74:out.append(seg);seg=' '
            seg+=c
        out.append(seg)
    content=base64.b64encode(('\r\n'.join(out)+'\r\n').encode('utf8')).decode()
    return f'<p><a download="wydarzenie.ics" href="data:text/calendar;base64,{content}">Dodaj do kalendarza · czas polski</a></p>'

