"""Short offline art direction. No HTML, CSS, asset paths or URLs from the language model."""
from __future__ import annotations

import re
from . import site_art as art
from .intent import clean
from . import sites_local as sites

DIRECTION = """Pisz dla polskiej marki. Opis to dane. Nie powtarzaj opisu. Bez kodu, ocen, cen, liczb, cech firmy i obietnic.
marka = oryginalna nazwa marki, rzeczownik, do dwóch słów.
haslo = naturalny polski tytuł do sześciu słów. Połącz produkt z okazją, nazwij produkt.
wstep = jedno konkretne zdanie (do 16 słów). Wykorzystaj szczegół z opisu albo zdjęcia.
kolor = dominujący kolor projektu. rytm = sposób prowadzenia wzroku. detal = krótka nazwa detalu lub motyw graficzny do dwóch słów.
Użyj najprostszych polskich słów. Przykład tonu dla pracowni lamp: „Światło na długie wieczory”."""
FIELDS = ('marka','haslo','wstep','kolor','rytm','detal')


def direct(engine, prompt, captions):
    keys = list(FIELDS)
    instruction = DIRECTION
    if len(captions)<2:
        keys += ['a', 'b', 'c']
        instruction += '\na, b i c: trzy różne konkretne przykłady z oferty lub tematu. Każdy do 4 słów, bez numeracji.'
    spec = {key: {'type': 'string'} for key in keys}
    spec['rytm']['enum'] = ['panorama', 'asymetria', 'plakat', 'kolumny']
    schema = {'type':'object', 'properties':spec, 'required':keys, 'additionalProperties':False}
    return engine.ask(instruction, {'opis': prompt, 'ilustracje': captions}, schema, 146 if captions else 194)



# Vocabulary attached to image subjects. These are searchable concepts, not pages.
CONCEPTS = {
    0: ('Korzenna', 'Pierniki', 'Od serca', 'do filiżanki kawy', 'gwiazdki', 'ludziki', 'zestawy'),
    4: ('Przelew', 'Kawa', 'Na dobry początek', 'na spokojny poranek', 'Espresso', 'Cappuccino', 'Przelew'),
    5: ('Płatki', 'Bukiety', 'Na każdą okazję', 'na urodziny', 'Piwonie', 'Bukiety sezonowe', 'Kwiaty na prezent'),
    6: ('Basilico', 'Pizza', 'Prosto z pieca', 'na wspólny wieczór', 'Margherita', 'Marinara', 'Capricciosa'),
    7: ('Grań', 'Góry', 'Światło na szczytach', 'na wschód słońca', 'Przed świtem', 'Na grani', 'W dolinie'),
    8: ('Szkliwo', 'Ceramika', 'Z gliny i ognia', 'na poranną kawę', 'Kubki', 'Miski', 'Dzbanki'),
    9: ('Pośród drzew', 'Domki', 'Bliżej lasu', 'na weekend z dala od miasta', 'Wnętrza', 'Okolica', 'Plan pobytu'),
    10: ('Kadr', 'Fotografia', 'Światło i cień', 'na wyjątkowy dzień', 'Portret', 'Reportaż', 'Detal'),
    11: ('Pogłos', 'Muzyka', 'W rytmie miasta', 'na wieczór z muzyką', 'Scena', 'Artyści', 'Program'),
    12: ('Miękisz', 'Pieczywo', 'Od pierwszej kromki', 'na rodzinne śniadanie', 'Chleb na zakwasie', 'Bułki', 'Bagietki'),
}
OFFER = ('first','second','third')
EMAIL = re.compile(r'[\w.+-]+@[\w.-]+\.[\w-]{2,}')
QUOTED = re.compile(r'[„"«](.{1,55}?)[”"»]')
STYLE_TEXT = re.compile(r'\b(?:w stylu|w kolorach|w odcieniach|z motywem)\s+[^,.;\n]*',re.I)


def short(text, count):
    if len(text) <= count:
        return text
    return text[:count+1].rsplit(' ',1)[0][:count].rstrip(' ,.-')


def topic_of(prompt):
    """Strip layout requests before using the small model for product copy."""
    subject = STYLE_TEXT.sub('',prompt)
    subject = re.sub(r'https?://\S+|\S+@\S+','',subject)
    words = []
    for w in subject.split():
        if re.fullmatch(r'(?:ai|zrob|stworz|rob|zaprojektuj|wykonaj|przygotuj|prosze|wygeneruj|mi|'
                        r'stron\w*|www|internetow\w*|witryn\w*|sprzedazow\w*|landing|page|dla|'
                        r'jasn\w*|ciem[n]\w*|nowoczesn\w*|minimalistyczn\w*|responsywn\w*|eleganck\w*)',
                        clean(w).strip('.,;:')):
            continue
        words.append(w)
    return ' '.join(words).strip(' ,;.!:') or 'Nowy projekt'


def usable(answer, prompt):
    out = {}
    for key in (*FIELDS, 'a', 'b', 'c'):
        value = answer.get(key)
        if not isinstance(value, str):
            continue
        value = ' '.join(value.split()).strip(' "„”*')
        value = re.sub(r'\bdny\b','dni',value,flags=re.I)
        words = clean(value).split()
        if (not words or len(words)>23 or len(value)>175 or re.search(r'[<>{}@/|#*\[\]]|https?:|\d',value)
                or re.search(r'\b(stworz|opis|instrukcj\w*|szablon\w*|w stylu|kolor\w* tla|lorem|ipsum|'
                             r'kliknij tutaj|asystent|przepraszam|uzytkownik\w*|gwarant\w*|najlepsz\w*)\b',clean(value))
                or len(set(words)) < len(words)*.77):
            continue
        out[key] = value
    for key in sites.review_flags(prompt,out):
        del out[key]
    return out


def _items(topic, concept, answer):
    items = []
    explicit = re.search(r'(?:w ofercie|oferta\s*:|produkty\s*:|usługi\s*:|sekcje\s*:|menu\s*:)\s*([^.\n;]+)',topic,re.I)
    if explicit:
        items = [part.strip() for part in re.split(r',|\s+i\s+|\s+oraz\s+',explicit[1]) if part.strip()]
    if not items and not concept:
        relative=re.search(r'\bktór[aye]\s+(.+)',topic,re.I)
        if relative:
            items=[short(w.strip(' .'),50) for w in re.split(r',|\s+(?:i|oraz)\s+',relative[1]) if len(w.strip())>2]
    if not items and not concept:
        for key in 'abc':
            if key in answer:
                label = answer[key].split('.')[0].strip()
                if len(label)<=52 and len(label.split())<=6:
                    items.append(label)
        if not items:
            items = [s.strip(' .') for s in re.split(r',|\s+i\s+|\s+oraz\s+', topic) if 2<len(s.strip())<=48]
            if len(items)<2:
                items = []
    if not items and concept:
        items = list(concept[4:])
    result = []
    for raw in items:
        label = short(raw,56)
        if label and clean(label) not in [clean(prev) for prev in result]:
            result.append(label[:1].upper()+label[1:])
    return result[:3],bool(explicit)


def compose(prompt, engine=None, *, photos=(), answer=None):
    """Make an editable project from a single description, even with no GGUF."""
    prompt = prompt.strip()
    if not prompt or len(prompt)>1400:
        raise ValueError('Opisz stronę w 1–1400 znakach.')
    text = clean(prompt)
    topic = topic_of(prompt)
    matched = art.match(QUOTED.sub('',topic))
    concept = CONCEPTS.get(matched)
    subject = concept[1] if concept else short(re.split(r'[,.;\n]',topic)[0],53)
    if not concept:
        subject = re.sub(r'^(?:dla |o |firmy )+', '',subject,flags=re.I).strip()
        forms = {'warsztatu samochodowego':'Warsztat samochodowy','salonu fryzjerskiego':'Salon fryzjerski',
                 'kancelarii prawnej':'Kancelaria prawna','salonu kosmetycznego':'Salon kosmetyczny',
                 'studia tatuażu':'Studio tatuażu','siłowni':'Siłownia','studia graficznego':'Studio graficzne',
                 'salonu meblowego':'Salon meblowy','agencji reklamowej':'Agencja reklamowa'}
        subject = forms.get(subject.lower(),subject)
        subject = re.sub(r'^(aplikacji|programu)\b','Aplikacja',subject,flags=re.I)
    if not subject:
        subject='Studio'
    subject = subject[:1].upper()+subject[1:]
    title = QUOTED.search(prompt)
    shop = bool(re.search(r'\b(?:sklep\w*|sprzedaz\w*|sprzedaj\w*|koszyk\w*|e-commerce|zamowien\w*)\b',text))
    shop &= not bool(re.search(r'\b(?:bez|nie dodawaj|nie chce) (?:sklepu|koszyka|sprzedazy)',text))
    app = bool(re.search(r'\b(?:aplikacj\w*|oprogramowani\w*|wallfice|saas|programu)\b',text))
    event = bool(re.search(r'koncert|festiwal|wydarzeni',text))
    portfolio = bool(re.search(r'portfolio|fotograf|galeria prac',text))
    kind = 'Aplikacja' if app else 'Wydarzenie' if event else 'Portfolio' if portfolio else 'Usługi'
    source = sites.facts(prompt, {'_style':kind, 'brand':subject})
    prices = source.get('_prices',{})
    if prices:
        source['_prices']=prices
    explicit_products = bool(re.search(r'w ofercie|(?:produkty|menu|oferta)\s*:',text))
    media = [] if matched is None else [matched]
    if media and not explicit_products and not prices and not photos:
        media += [i for i in range(len(art.PHOTOS)) if i not in art.TOPICS
                  and art.PHOTOS[i][0].split()[0] in art.TOPICS[matched].split()]
    if re.search(r'bez (?:zdjec|fotografii|ilustracji|grafik)|tylko tekst',text):
        media=[]
    if engine is not None:
        focus = ('Sklep. Produkty: ' if shop else '') + (subject if concept else topic)
        if title:
            focus += '. Nazwa: '+title[1]
        if explicit_products or prices:
            focus = topic
        captions = [art.PHOTOS[i][1] for i in media[1:]] or [art.PHOTOS[i][2] for i in media]
        answer = direct(engine,focus,captions)
    answer = usable(answer or {},prompt)
    naming = next((v for v in (answer.get('marka'),) if v and len(v)<=32 and len(v.split())<=4),None)
    brand = (title[1] if title else 'Wallfice' if 'wallfice' in text else
             naming or (concept[0] if concept else short(subject,32)))
    if not title and concept and clean(brand).startswith(clean(subject)[:4]):
        brand=concept[0]
    if not title and concept and (len(brand.split())==1 and brand.lower().endswith(('owy','owa','owe'))):
        brand = concept[0]
    if not title and not naming and not concept:
        brand = short(subject,28)
    names, custom = _items(topic,concept,answer)
    if app and not names:
        names = [s for s in ('Plan dnia','Zadania','Przypomnienia') if clean(s)[:4] in text]
    if not names and not concept and not prices:
        # Distil the user's own topic. Do not fabricate trade credentials or contact details.
        for pattern,terms in (
            (r'samochod|motoryzac|mechanik','Diagnostyka|Przeglądy|Naprawy'),
            (r'rower','Jazda po mieście|W terenie|Akcesoria'),
            (r'tatuaz','Pomysł|Szkic|Realizacja'),
            (r'fryzjer|barber','Strzyżenie|Stylizacja|Pielęgnacja'),
            (r'silown|trening|fitness','Siła|Kondycja|Mobilność'),
            (r'dron','Fotografia|Wideo|Loty w terenie'),
            (r'bizuter|zlotnik','Pierścionki|Naszyjniki|Bransoletki'),
            (r'nauka|korepetycj|szkol','Lekcje|Ćwiczenia|Powtórki')):
            if re.search(pattern,text):
                names=terms.split('|')
                break
    if prices:
        names = list(prices)[:3]
    if len(media)>1 and not custom:
        names = [art.PHOTOS[i][1] for i in media[1:]]
    desc = [art.PHOTOS[i][2] for i in media[1:]]
    lead = answer.get('haslo','')
    if concept and not any(clean(subject)[:4] in token for token in clean(lead).split()):
        lead = ''
    if concept and lead and len(lead.split())>3 and ' dla ' in lead.casefold():
        lead = ''
    if app and title and clean(brand) in clean(lead) and not re.search(r'[.!?]',lead):
        lead=''
    if not 3 <= len(lead.split()) <= 11 or len(lead)>78 or clean(lead)==clean(brand):
        lead = (subject+'. '+concept[2]+'.' if concept else subject)
        if app and title and names:
            lead = (brand+' '+names[0][0].lower()+names[0][1:]+'.' if re.search(r'\bktór[aye]\s+',topic,re.I) else subject)
    intro = answer.get('wstep','')
    if concept and len(media)>1 and (len(intro.split())<8 or not any(clean(x[0])[:4] in clean(intro) for x in (n.split() for n in names))):
        details = ', '.join(art.PHOTOS[i][4] for i in media[1:-1])
        intro = f'{details[:1].upper()+details[1:]}. Wybierz coś {concept[3]} lub podaruj bliskim cały zestaw.'
    if not intro or clean(intro)==clean(lead) or clean(intro)==clean(brand):
        if concept:
            intro = art.PHOTOS[matched][2].rstrip('.')+'.'
        elif len(names)>1:
            intro = ' · '.join(names)
        else:
            intro = short(topic,170)
    if clean(intro) in (clean(lead),clean(brand)):
        intro = ''
    if not intro and not names:
        intro = 'Zapisz listę wybranych produktów.' if shop else 'Odkryj projekt i poznaj szczegóły.'
        names = [subject]
    if not concept and brand==lead and names and not title:
        words = re.findall(r'\w+',brand)
        if len(words)>1:
            brand=''.join(w[0].upper() for w in words[:3])
        else:
            lead=names[0] if names[0]!=brand else lead
    if not custom and not concept and len(names)>1 and not prices and intro==' · '.join(names):
        intro = ('Wybierz produkty i przygotuj listę zakupów.' if shop else
                 'Zacznij od tego, co Cię interesuje. Poznaj kolejne możliwości.')
    tag = ('Kolekcja' if shop else 'Portfolio' if portfolio else 'Na żywo' if event else
           'Aplikacja' if app else 'Poznaj projekt')
    if concept:
        tag = art.PHOTOS[matched][4]
    detail = answer.get('detal','')
    if detail and len(detail.split())==1 and len(detail)<=25 and clean(detail) not in clean(intro+' '+lead):
        tag = detail
    heading = ('Wybierz coś dla siebie' if shop else 'Wybrane prace' if portfolio else
               'Program' if event else 'Jak to działa?' if app else 'Poznaj szczegóły')
    mail = EMAIL.search(prompt)
    project = dict(_style=kind, brand=brand, line=lead, intro=intro, tag=tag, heading=heading,
                   _art=art.direction(prompt,answer,media,shop,kind), _photos=list(photos),
                   _mail=mail[0] if mail else '', _order=[], _ai=bool(answer),
                   storytitle='', about='', faq1='', faq2='', answer1='',answer2='',contact='Kontakt')
    for key in ('_prices','phone','hours','location','weburl','usburl','_noform'):
        if key in source:
            project[key]=source[key]
    for i,key in enumerate(OFFER):
        project[key] = names[i] if i<len(names) else ''
        project[f'desc{i+1}'] = desc[i] if i<len(desc) else ''
    if names and 'bez oferty' not in text:
        project['_order'].append('offer')
    if len(photos)>1 and 'bez galerii' not in text and not shop:
        project['_order'].append('gallery')
    if ('faq' in text or 'pytania' in text or (shop and names)) and not re.search(r'bez (?:faq|pytan)',text):
        project['_order'].append('questions')
    if 'questions' in project['_order']:
        if shop and names:
            project.update(faq1='Jak wybrać produkty?',answer1='Użyj przycisku pod produktem, aby dodać go do koszyka. Przyciski plus i minus zmieniają liczbę sztuk.',
                           faq2='Czy dodanie do koszyka oznacza zakup?',answer2='Nie. Koszyk przygotowuje listę, którą możesz skopiować i przekazać sprzedawcy.')
        elif project['_mail'] or project.get('phone'):
            project.update(faq1='Jak się skontaktować?',answer1='Dane do kontaktu znajdziesz na końcu strony.')
        else:
            project['_order'].remove('questions')
    if re.search(r'o nas|histori|o mnie',text):
        about = re.search(r'(?:o nas|historia|o mnie)\s*:\s*([^;\n]+)',prompt,re.I)
        if about:
            project.update(storytitle='O nas',about=about[1].strip())
            project['_order'].append('story')
    return project
