"""Ordered, editable offers shared by the designer, HTML and price import."""
import re

FIELDS = ('first', 'second', 'third')
PRICE = re.compile(r'(?<![\d.,])(?:od\s+)?\d{1,7}(?:[.,]\d{1,2})?\s*(?:zł|pln)\b', re.I)
LIST = re.compile(r'\b(?:w ofercie\b\s*:?|(?:ofert[aą]|produkty|usługi|cennik(?:iem)?|menu|ceny|usługami|produktami)\s*:)\s*',re.I)
END = re.compile(r'(?:[.!?](?=\s|$)|\b(?:kontakt|telefon|adres|e-?mail|o nas|godziny(?: otwarcia)?)\s*:|\bw stylu\b)', re.I)


def parse_list(prompt):
    """Split only explicit offers. Keep decimal commas and names like 'Chleb i sól'."""
    start=LIST.search(prompt)
    text=prompt[start.end():] if start else prompt
    if not start and not PRICE.search(text):
        return []
    if start:
        text=END.split(text,maxsplit=1)[0]
    parts=re.split(r'(?:[,\.](?!\d)|[;\n]|(?<=zł)\s+(?:i|oraz)\s+|(?<=pln)\s+(?:i|oraz)\s+)', text, flags=re.I)
    rows=[]
    for part in parts:
        part=part.strip(' •\t–-')
        if not part:
            continue
        if not start:
            part=part.rsplit(':',1)[-1].strip()
        match=PRICE.search(part)
        if match:
            name=re.sub(r'\s+za$', '',part[:match.start()].strip(' \t:–—-'), flags=re.I)
            name=re.sub(r'^(?:oraz|i)\s+', '',name, flags=re.I)
            if not name or len(name)>85 or re.search(r'[@]|\b(?:kontakt|telefon|zrób|stwórz|wygeneruj|przygotuj|zaprojektuj|dostawa)\b',name,re.I):
                continue
            if re.search(r'\d\s*[-–—]\s*$',part[:match.start()]):
                continue
            rows.append((name,match.group()))
        elif start and len(part)<=85 and not re.search(r'@|https?://|\b(?:zł|pln|tel|dodaj|pokaż|bez|ma być)\b',part,re.I):
            for name in re.split(r'\s+(?:i|oraz)\s+',part,flags=re.I):
                name=name.strip(' \t:–—-')
                if name:
                    rows.append((name[0].upper()+name[1:],''))
    result={}
    for name,value in rows:
        key=name.casefold()
        if key in result and value and result[key][1] and value!=result[key][1]:
            raise ValueError(f'Podano dwie ceny dla „{name}”. Dodaj wariant do nazwy produktu.')
        if value or key not in result:
            result[key]=(name,value)
    return list(result.values())


def set_rows(project, rows):
    """Keep old three-slot documents readable, storing extra rows separately."""
    if len(rows)>500:
        raise ValueError('Jedna oferta może zawierać do 500 pozycji.')
    d=dict(project)
    prices={}
    seen=set()
    for name,description,price in rows:
        if not name.strip() or name.casefold() in seen:
            raise ValueError('Każda pozycja musi mieć inną, niepustą nazwę.')
        if len(name)>185 or len(description)>1500 or len(price)>65:
            raise ValueError('Skróć nazwę, opis lub cenę pozycji.')
        seen.add(name.casefold())
        if price:
            if re.fullmatch(r'\d{1,7}(?:[.,]\d{1,2})?',price):
                price=price.replace('.',',')+' zł'
            prices[name]=price
    for i,field in enumerate(FIELDS):
        name,desc,_=rows[i] if i<len(rows) else ('','','')
        d[field],d['desc'+str(i+1)]=name,desc
    d['_more_offers']=[[name,desc] for name,desc,_ in rows[3:]]
    d['_prices']=prices
    order=list(d.get('_order',[]))
    if rows and 'offer' not in order:
        order.insert(0,'offer')
    if not rows and 'offer' in order:
        order.remove('offer')
    d['_order']=order
    return d


def entries(data):
    prices=data.get('_prices',{})
    cards=[(data[k],data.get('desc'+str(i),'')) for i,k in enumerate(FIELDS,1) if data.get(k)]
    cards.extend(data.get('_more_offers',[]))
    known={name for name,_ in cards}
    # Legacy XLSX imports stored only the price mapping.
    cards.extend((name,'') for name in prices if name not in known)
    return [(name,desc,prices.get(name,'')) for name,desc in cards]


def keep_prices(old, new):
    # Assign the previous price to its edited product, including when names are swapped.
    changed={old[k]:new[k] for k in FIELDS if old.get(k) and old[k]!=new.get(k)}
    if not changed:
        return
    names=[new[k].casefold() for k in FIELDS if new.get(k)]
    names.extend(name.casefold() for name,_ in old.get('_more_offers',[]))
    if len(names)!=len(set(names)):
        raise ValueError('Wpisz różne nazwy pozycji, żeby zachować ich ceny.')
    new['_prices']={changed.get(k,k):v for k,v in old.get('_prices',{}).items() if changed.get(k,k)}
