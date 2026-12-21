"""Small, explainable checks over author notes and prose. No silent rewriting."""
import re
from .intent import clean


def facts(book):
    sources=[('Opis',book.get('prompt','')),('Założenia',book.get('bible',''))]
    sources.extend((str(i),c.get('body','')) for i,c in enumerate(book['chapters'],1))
    for place,text in sources:
        last=''
        for sentence in re.split(r'(?<=[.!?…])\s+|\n+',text):
            sentence=sentence.strip(' \t–—„”')
            q=clean(sentence)
            if not q or len(q)>750:continue
            subject=re.match(r'(?:bohater\w* )?([A-ZĄĆĘŁŃÓŚŹŻ][a-ząćęłńóśźż]{2,})\b',sentence)
            if subject and clean(subject[1]) not in ('nigdy','przez','od','wciaz','zawsze','cala','cale','caly','nie','byl','byla','mial','miala','mieszkal','mieszkala','urodzil','urodzila','wedlug','napisz','stworz','zrob','przygotuj','jeszcze','gdy','teraz','jednak','kiedy','ma','jego','jej','ona','on'):
                last=subject[1]
            name=last
            if re.search(r'\bnigdy (?:jeszcze )?nie (?:byl[ao]?|mieszkal[ao]?|przebywal[ao]?) (?:w|we) (\w+)',q):
                for city in re.findall(r'\bnigdy (?:jeszcze )?nie (?:byl[ao]?|mieszkal[ao]?|przebywal[ao]?) (?:w|we) (\w+)',q):
                    yield name,'miejsce',city,False,place,sentence
            elif re.search(r'\b(?:od (?:dnia )?urodzenia|cale zycie|od zawsze|od dziecka)\b',q):
                for city in re.findall(r'\b(?:mieszka(?:l[ao]?)?|dorasta[lł][ao]?|wychowa[lł][ao]? sie)\s+(?:\w+\s+){0,4}?(?:w|we) (\w+)',q):
                    yield name,'miejsce',city,True,place,sentence
            for noun in re.findall(r'\bzamiast (?:zwyklych |normalnych |wlasnych )?([a-z]{4,})\b',q):
                yield name,'cecha',noun[:4],False,place,sentence
            if not re.search(r'\b(?:nie|gdyby|zamiast|udawal|marzyl)\b',q):
                for noun in re.findall(r'\b(?:zwyczajn|normaln|zwykl|naturaln)\w* ([a-z]{4,})\b',q):
                    yield name,'cecha',noun[:4],True,place,sentence
            if name:
                m=re.search(r'\burodzil[a]? sie w (?:roku )?(\d{4})\b',q)
                if m:yield name,'rok urodzenia','rok',m[1],place,sentence


def warnings(book):
    seen={}
    for who,kind,key,value,place,sentence in facts(book):
        group=seen.setdefault((kind,key),{})
        match=group.get(clean(who)) or group.get('')
        if not who and len(group)==1:match=next(iter(group.values()))
        if match and match[0]!=value and place!=match[1]:
            label=who or match[3] or 'postać'
            yield f'{place}   ·   {label} · sprawdź {kind} i chronologię. {match[1]} „{match[2][:110]}” / {place} „{sentence[:110]}”'
        if len(group)<200:group.setdefault(clean(who),(value,place,sentence,who))
