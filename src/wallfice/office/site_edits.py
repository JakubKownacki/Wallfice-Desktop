"""Small, reversible edits to an existing composition, with no network or new facts."""
import re
from .intent import clean
from .site_art import HUES

CITIES = {
    'lublincu':'Lubliniec','boronowie':'Boronów','chorzowie':'Chorzów','kaletach':'Kalety',
    'krakowie':'Kraków','warszawie':'Warszawa','poznaniu':'Poznań','wroclawiu':'Wrocław',
    'gdansku':'Gdańsk','gdyni':'Gdynia','lodzi':'Łódź','sopocie':'Sopot','toruniu':'Toruń',
    'lublinie':'Lublin','rzeszowie':'Rzeszów','katowicach':'Katowice','olsztynie':'Olsztyn',
    'szczecinie':'Szczecin','zakopanem':'Zakopane','bydgoszczy':'Bydgoszcz','opolu':'Opole',
    'bialymstoku':'Białystok','czestochowie':'Częstochowa','kielcach':'Kielce','radomiu':'Radom',
    'zielonej gorze':'Zielona Góra','bielsku-bialej':'Bielsko-Biała',
    'rybniku':'Rybnik','plocku':'Płock','sosnowcu':'Sosnowiec','gliwicach':'Gliwice','kaliszu':'Kalisz','tarnowie':'Tarnów','zabrzu':'Zabrze','koszalinie':'Koszalin','elblagu':'Elbląg','legnicy':'Legnica','tychach':'Tychy','slupsku':'Słupsk','wloclawku':'Włocławek','nowym saczu':'Nowy Sącz','siedlcach':'Siedlce','bielsku':'Bielsko','ostrowie':'Ostrów','kolobrzegu':'Kołobrzeg',
}


def place(prompt):
    for match in re.finditer(r'\bwe?\s+([\w-]+(?:\s+[\w-]+)?)',clean(prompt)):
        words=match[1]
        city=CITIES.get(words) or CITIES.get(words.split()[0])
        if city:
            return city
    return ''


def _action(text):
    s=clean(text).strip(' .!?')
    s=re.sub(r'^(?:prosze |ai\s*:\s*)+', '',s)
    if re.fullmatch(r'cofnij(?: ostatnia)?(?: zmiane| operacje| edycje)?',s):return 'undo'
    if re.fullmatch(r'(?:ponow|przywroc)(?: ostatnia)?(?: zmiane| operacje| edycje)?',s):return 'redo'
    if re.match(r'^(uprosc|odchudz|zminimalizuj)\b',s):return 'simple'
    if re.match(r'^(dodaj|pokaz|wstaw|wlacz)\b.*\bgaleri',s):return 'gallery'
    if re.match(r'^(ukryj|usun|wylacz)\b.*\bgaleri',s):return 'no_gallery'
    if re.match(r'^(popraw|dostosuj|ulepsz|zoptymalizuj|przystosuj)\b',s) and re.search(r'telefon|smartfon|mobiln|komork',s):return 'mobile'
    if re.match(r'^(?:zmien|ustaw)\s+(?:nazwe|tytul|naglowek|opis)(?: na |\s*:)',s):return 'copy'
    if re.match(r'^zrob\b',s) and not re.match(r'^zrob (?:inny |nowy |nowe |bardziej )?(?:uklad|kolor|tlo|styl|motyw)',s):
        return ''
    if re.match(r'^(zmien|ustaw|daj|wybierz|zrob|dopasuj|zamien|nadaj)\b',s):
        if re.search(r'\b(uklad|kompozycj)',s):return 'layout'
        if re.search(r'\b(kolor|barw|palet|motyw|tlo|styl)',s):return 'color'
    return ''


def _apply(data,command):
    mode=action(command)
    if not data.get('_art'):
        raise ValueError('Najpierw utwórz stronę przyciskiem „Zrób z AI”. W starszym projekcie użyj kart Treść i Układ.')
    art=dict(data['_art'])
    order=list(data['_order'])
    d=dict(data,_art=art,_order=order)
    s=clean(command)
    if mode=='color':
        hue=next((v for k,v in HUES.items() if k in s),None)
        elegant=bool(re.search('elegan|luksus|klasycz|stonowan',s))
        art['hue']=hue if hue is not None else (213 if elegant else (art['hue']+61)%360)
        if elegant:art.update(serif=True,curve=False)
        if 'jasn' in s or 'bial' in s:art['dark']=False
        elif elegant or re.search('ciemn|czar|nocn',s):art['dark']=True
        d.pop('_palette_override',None)
        return d,'Zmieniono kolory strony. Treść została zachowana.'
    if mode=='layout':
        d['_variation']=(d.get('_variation',0)+1)%6
        d['_layout']='Automatyczny'
        return d,'Nowy układ jest gotowy.'
    if mode=='simple':
        d['_order']=[k for k in order if k in ('offer','story')]
        d.update(_simple=True,_layout='Automatyczny',_variation=0)
        art.update(curve=False,rhythm='kolumny')
        return d,'Uproszczono układ. Ukryte sekcje możesz włączyć na karcie Układ.'
    if mode=='mobile':
        d['_mobile']=True
        return d,'Powiększono przyciski i dopasowano zdjęcia, menu oraz tekst na telefonie.'
    if mode=='gallery':
        if not (d.get('_photos') or art.get('media')):
            raise ValueError('W tym projekcie nie ma zdjęć. Przeciągnij je do studia, a dodam galerię.')
        art['plain']=False
        if 'gallery' not in order:
            order.insert(order.index('questions') if 'questions' in order else len(order),'gallery')
        return d,'Galeria korzysta ze zdjęć projektu. Przeciągnij kolejne zdjęcie, żeby ją uzupełnić.'
    if mode=='no_gallery':
        d['_order']=[k for k in order if k!='gallery']
        return d,'Ukryto galerię. Zachowano zdjęcia w projekcie.'
    if mode=='copy':
        m=re.search(r'(nazwę|nazwe|tytuł|tytul|nagłówek|naglowek|opis)(?:\s+na |\s*:)\s*(.+)',command.strip(),re.I)
        if m:
            key={'nazwe':'brand','opis':'intro'}.get(clean(m[1]),'line')
            value=m[2].strip(' „”"')
            if not value or len(value)>{'brand':100,'line':140,'intro':950}[key]:
                raise ValueError('Podaj krótszą treść po słowie „na”.')
            d[key]=value
            return d,'Zmieniono treść. Pozostałe elementy są bez zmian.'
    raise ValueError('Spróbuj „Zmień kolory na granatowe”, „Dodaj galerię zdjęć” lub „Zmień nagłówek na Poranna kawa”.')

SPLIT=r'(?:\s+(?:i|oraz|potem|następnie|a potem)\s+|[.;,]\s*)(?=(?:dodaj|usuń|usun|zmień|zmien|przenieś|przenies|ustaw|popraw|uprość|uprosc|wstaw|zwiększ|podnieś|obniż)\b)'

def action(text):
    s=clean(text).strip(' .!?')
    if re.match(r'^(popraw|odswiez|ulepsz|zmien).*?(wyglad|kompozycj|uklad|aranzacj)',s) and not re.search('telefon|mobiln|smartfon',s):return 'layout'
    if re.match(r'^(zmien|popraw|wyrozn) (tylko )?(druga|2[.]?) sekcj',s):return 'second'
    if re.match(r'^(ustaw|zmien) .*przycisk',s) and re.search('kolor|barw',s):return 'button'
    if re.match(r'^(zmien|ustaw) cene ',s):return 'price'
    if re.match(r'^przenies (kontakt|galeri|oferte|cennik|pytania)',s):return 'move'
    if re.match(r'^usun .*zdjecie',s):return 'remove_photo'
    if re.match(r'^(dodaj|wstaw|usun|ukryj) ',s) and re.search(r'formularz|wycen|rezerwac|cennik|zadzwo',s):return 'extra'
    return _action(text)

def single(d,command):
    from .site_products import set_rows,entries
    from .site_art import images
    mode=action(command)
    s=clean(command).strip(' .!?')
    if mode=='second':
        if not d.get('_order'):raise ValueError('Dodaj sekcję poniżej nagłówka.')
        key=d['_order'][0]
        d['_focus_section']='' if d.get('_focus_section')==key else key
        return d,'Zmieniono wyróżnienie drugiej sekcji bez zmiany tekstu i zdjęć.'
    if mode=='button':
        h=next((v for k,v in HUES.items() if k in s),None)
        if h is None:raise ValueError('Podaj kolor przycisków, np. zielony.')
        d['_button_hue']=h
        return d,'Zmieniono kolor przycisków.'
    if mode=='price':
        m=re.fullmatch(r'(?:zmien|ustaw) cene (.+?) na (\d{1,7}(?:[.,]\d{1,2})?)\s*(?:zl|pln)?',s)
        rows=entries(d)
        if not m or not any(clean(n)==m[1] for n,t,p in rows):
            raise ValueError('Podaj nazwę pozycji z oferty i cenę, np. „Zmień cenę Espresso na 13 zł”.')
        return set_rows(d,[(n,t,m[2].replace('.',',')+' zł' if clean(n)==m[1] else p) for n,t,p in rows]),'Zmieniono cenę.'
    if mode=='remove_photo':
        match=re.search(r'\b(pierwsze|drugie|trzecie|czwarte|ostatnie|\d+)\b',s)
        if not match:raise ValueError('Podaj numer zdjęcia.')
        pics=list(images(d));word=match[1]
        idx=int(word)-1 if word.isdigit() else ['pierwsze','drugie','trzecie','czwarte'].index(word) if word!='ostatnie' else len(pics)-1
        if not 0<=idx<len(pics):raise ValueError('Nie ma zdjęcia o tym numerze.')
        pics.pop(idx);d['_photos']=pics;d['_art']['media']=[]
        if not pics:d['_order']=[k for k in d['_order'] if k!='gallery']
        return d,'Usunięto zdjęcie.'
    if mode=='move':
        keys={'kontakt':'kontakt','galeri':'gallery','ofert':'offer','cennik':'offer','pytan':'questions'}
        words=[keys[x] for x in re.findall(r'kontakt|galeri|ofert|cennik|pytan',s)]
        order=[x for x in d['_order'] if x!='kontakt']+['kontakt']
        if len(set(words))!=2 or len(words)!=2 or not all(k in order for k in words) or not re.search(' (pod|nad|za|przed|po) ',s):raise ValueError('Wskaż dwie różne sekcje, np. „Przenieś kontakt pod galerię”.')
        a,b=words;order.remove(a);order.insert(order.index(b)+int(bool(re.search(' (pod|po|za) ',s))),a)
        d['_contact_at']=order.index('kontakt');order.remove('kontakt');d['_order']=order
        return d,'Zmieniono kolejność sekcji.'
    if mode=='extra':
        off=s.startswith(('usun','ukryj'))
        if 'zadzwo' in s:d['_call']=not off
        elif 'cennik' in s:
            d['_costs']=not off;d['heading']='Oferta' if off else 'Cennik'
            if not off and 'offer' not in d['_order']:d['_order'].append('offer')
        else:d['_request']='' if off else 'Termin wizyty' if 'rezerwac' in s else 'Zapytanie o wycenę' if 'wycen' in s else 'Wiadomość'
        return d,'Zaktualizowano stronę.'
    d,message=_apply(d,command)
    if mode=='color':d['_black']='czarn' in s and 'tlo' in s
    if mode in ('no_gallery','simple'):d['_gallery_wanted']=False
    return d,message

def apply(data,command):
    from copy import deepcopy
    if not data.get('_art'):return _apply(data,command)
    d=deepcopy(data)
    messages=[]
    for part in re.split(SPLIT,command.strip(),flags=re.I):
        d,msg=single(d,part)
        messages.append(msg)
    return d,' '.join(messages)
