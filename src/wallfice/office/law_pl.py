"""Local, explainable screening of Polish contract text. No external calls."""
from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256
from io import BytesIO
from html import escape
import re
from .intent import clean
from . import briefs as b

EDITION = "PL 1.1 • 13.12.2026"
LIMITS = ("Wstępny przegląd tekstu. Reguły nie rozstrzygają o ważności ani zgodności umowy. "
          "Sprawdź oryginał, załączniki, reprezentację, datę zawarcia i późniejsze zmiany prawa. "
          "Wynik może pominąć ryzyko lub źle odczytać wyjątek. W razie wątpliwości skonsultuj umowę z prawnikiem.")
SCOPE = ("Reguły działają lokalnie, bez aktualizacji online. Wykrywają wybrane polskie sformułowania "
         "w usługach, licencjach i powierzeniu danych. Nie badają podpisów, uprawnień, wszystkich tabel, "
         "rewizji, warstw skanów, nagłówków ani prawa obcego. Każdy materiał jest oceniany osobno.")
ACTS = {
 'kc':('Kodeks cywilny','https://eli.gov.pl/eli/DU/2026/795/ogl/pol'),
 'pa':('Prawo autorskie','https://eli.gov.pl/eli/DU/2025/24'),
 'up':('Prawa konsumenta','https://eli.gov.pl/eli/DU/2026/1244'),
 'th':('Opóźnienia w transakcjach handlowych','https://eli.gov.pl/api/acts/DU/2023/711/text.html'),
 'ro':('RODO','https://eur-lex.europa.eu/eli/reg/2016/679/oj/pol/pdf')
}
MODES = ['Ustal z treści / nie wiem','Firmy prywatne','Duży dłużnik i wierzyciel MŚP',
         'Dłużnik publiczny (poza leczniczym)','Publiczny podmiot leczniczy','Konsument / sprawdź ochronę JDG']
LEVELS = ('Pilne do weryfikacji','Do wyjaśnienia','Kontrola tekstu')
@dataclass(frozen=True)
class Finding:
    level:int
    code:str
    title:str
    why:str
    act:str=''
    art:str=''
    file:str=''
    where:str=''
    quote:str=''
    index:int=-1
    row:int=-1
    field:str=''
    @property
    def basis(self):
        return ACTS[self.act][0]+' • '+self.art if self.act else 'Kontrola redakcyjna lub techniczna'
    @property
    def url(self):return ACTS[self.act][1] if self.act else ''
    def text(self):
        return '\n'.join(x for x in (self.title,self.file+'   '+self.where,
             '„'+self.quote+'”' if self.quote else '',self.why,self.basis,self.url) if x.strip())

# Each suggestion is conditional. Matched language may be quoted, negated or subject to a carve-out.
RULES=[
 ('penalty',0,r'\bkar\w* umown\w*.{0,115}(?:opozni|zwlok|brak|nietermin|nieuiszcz|zaleg)\w*.{0,55}(?:zapl|platno|oplat|faktur|wynagrodz)|(?:opozni|zwlok|brak|nietermin)\w*.{0,46}(?:zapl|platno|oplat|faktur|wynagrodz)\w*.{0,85}\bkar\w* umown',
  'Kara za spóźnioną płatność','Ustal, za co dokładnie nalicza się karę. Kara umowna dotyczy zobowiązań niepieniężnych. Przy opóźnieniu w zapłacie sprawdź właściwe odsetki i przepisy szczególne.','kc','art. 483 § 1 i art. 481'),
 ('intent',0,r'(?:nie (?:ponosi|odpowiada)|wylacza\w* odpowiedzialn|zwolnion\w* z odpowiedzialn).{0,145}\bumysln',
  'Odpowiedzialność za umyślne działanie','Sprawdź, czy umyślna szkoda jest wyjątkiem od ograniczenia. Nie można skutecznie wyłączyć z góry odpowiedzialności dłużnika za szkodę wyrządzoną wierzycielowi umyślnie.','kc','art. 473 § 2'),
 ('exit',0,r'(?:zrzeka\w*|wylacza\w*|nie mo[zż]\w*|zakaz|bez mozliwosci).{0,70}wypowiedz\w*.{0,55}(?:wazn\w* (?:powod|przyczyn)|w jakichkolwiek|w zadn)|(?:nie podlega|nie moze byc) wypowiedze\w*.{0,35}wazn',
  'Wypowiedzenie z ważnych powodów','Jeżeli do umowy stosuje się przepisy o zleceniu, strony nie mogą z góry zrzec się tego uprawnienia. Sprawdź rodzaj usługi i rozliczenia po zakończeniu.','kc','art. 746 § 3 i art. 750'),
 ('exclusive',1,r'\blicencj\w*\s+(?:jest |ma charakter |o charakterze )?wylaczn|\bwylaczn\w* licencj|\brodzaj licencji\W+wylaczn',
  'Forma licencji wyłącznej','Wymagana jest forma pisemna pod rygorem nieważności. Uzgodnij podpisy własnoręczne albo równoważną formę elektroniczną z podpisami kwalifikowanymi (KC art. 78 i 78¹). Sam plik lub zwykły e-mail nie wystarczy.','pa','art. 67 ust. 5'),
 ('transfer',1,r'(?<!nie )\b(?:przenos\w*|przeniesien\w*|zbywa\w*)\s+(?:(?:na rzecz |na )?[\w–-]+ ){0,7}(?:autorski\w* praw\w* majatkow|majatkow\w* praw\w* autorski|praw\w* autorski\w* majatkow)',
  'Przeniesienie praw majątkowych','Ustal, czy chodzi o przeniesienie praw, czy o licencję. Przeniesienie wymaga formy pisemnej pod rygorem nieważności. Sprawdź też art. 78¹ KC. Formularz licencyjny Wallfice pozostawia prawa u uprawnionego.','pa','art. 41 i 53'),
 ('personal',0,r'(?:zrzeka\w*|zbywa\w*|przenosi\w*).{0,85}(?:praw\w* osobist|osobist\w* praw\w* autorsk)',
  'Autorskie prawa osobiste','Co do zasady więzi twórcy z utworem nie można zbyć ani się jej zrzec. Oddziel ustalenia o podpisie i zmianach od majątkowych praw do korzystania. Sprawdź szczególne regulacje.','pa','art. 16'),
 ('fields',1,r'(?:wszystki\w*|wszelki\w*|przyszl\w*|nieznan\w*) (?:\w+ ){0,5}pol\w* eksploatac|pol\w* eksploatac\w*.{0,50}(?:przyszl|nieznan)',
  'Zbyt ogólne lub przyszłe pola eksploatacji','Wypisz znane w chwili zawarcia umowy sposoby korzystania. Sprawdź osobno druk, kopie cyfrowe i publiczne udostępnianie.','pa','art. 41 ust. 2 i 4, art. 50'),
 ('future',0,r'(?:wszystki|wszelki)\w*.{0,42}utwor\w*.{0,58}(?:powstan|przyszl|powstac)|wszystki\w* przyszl\w* utwor',
  'Przyszłe utwory jednego twórcy','Sprawdź, czy zapis obejmuje wszystkie przyszłe utwory autora albo wszystkie określonego rodzaju. W takim zakresie ustawa przewiduje nieważność. Sprecyzuj konkretne zamówienie.','pa','art. 41 ust. 3'),
 ('renew',1,r'(?:automatyczn\w*.{0,42}(?:przedluz|odnaw|odnow)|przedluza sie.{0,30}kolejn|(?:odnawia|przedluza) sie automatyczn)',
  'Odnowienie bez nowej decyzji','Zapisz ostatni dzień na sprzeciw, kanał doręczenia i koszt następnego okresu. Przy wzorcu konsumenckim oceń, czy termin na sprzeciw nie jest rażąco krótki.','kc','art. 385¹ oraz 385³ pkt 18'),
 ('change',1,r'(?:jednostronn\w*|w kazdym czasie|bez podania przyczyn).{0,46}(?:zmian|zmien|podwyz)|(?:zmian|zmien|podwyz)\w*.{0,50}(?:jednostronn|bez podania przyczyn)',
  'Zmiany ceny lub warunków','Kto i z jakiej przyczyny może zmienić warunki? Sprawdź mechanizm powiadomienia i prawo zakończenia umowy. We wzorcu konsumenckim zbadaj przesłanki niedozwolonego postanowienia.','kc','art. 385¹ i 385³ pkt 10, 20'),
 ('foreign',1,r'(?:prawo (?:niemieck|angielsk|francusk|siedziby|stanu)|prawu (?:niemieck|angielsk|francusk|siedziby|stanu)|governed by)',
  'Możliwe prawo obce','Ustal prawo właściwe i sąd. Ten przegląd ogranicza się do wybranych przepisów polskich i RODO.'),
 ('blank',2,r'\[(?:do uzgodnienia|uzupelnij|wpisz|do ustalenia)[^]]*\]|\{\{[^}]{1,140}\}\}|\b(?:todo|tbd|xxx)\b|_{4,}',
  'Pozostało pole robocze','Przeczytaj zdanie po uzupełnieniu. Sprawdź, czy to nie miejsce celowo przeznaczone na podpis.')
]
RULES=[(k,l,re.compile(p),*args) for k,l,p,*args in RULES]
DPA=[
 ('zakres','przedmiot i czas','przedmiot|zakres','czas trwania|przez okres|do dnia|na okres|czas obowiazywania'),
 ('cel','charakter i cel','charakter|operacj|czynnosci','cel\\w*'),
 ('osoby','rodzaje danych i kategorie osób','(?:rodzaj|kategori|zakres|typ)\\w* danych','kategori\\w* osob|osob,? ktorych dane|grupy osob'),
 ('admin','obowiązki i uprawnienia administratora','obowiazk\\w*.{0,40}administrator|administrator.{0,40}zobowiaz','(?:prawa|uprawnien)\\w*.{0,35}administrator|administrator.{0,35}(?:praw|uprawn)'),
 ('a','udokumentowane polecenia i przekazania poza EOG','udokumentowan\\w* (?:polecen|instrukcj)','panstw\\w* trzeci|organizacj\\w* miedzynarodow|poza eog'),
 ('b','poufność osób upoważnionych','poufn|tajemnic','upowazn|personel|pracowni'),
 ('c','bezpieczeństwo i środki z art. 32','bezpieczen|srodk\\w* techniczn|art\\.? 32\\b'),
 ('d','zgoda i warunki dalszego powierzenia','podproces|podwykonawc|dalsz\\w* powierze|inn\\w* podmiot\\w* przetwarzaj','zgod[aye]|upowaznie'),
 ('e','pomoc w realizacji praw osób','praw\\w* osob|zadan\\w* osob|wniosk\\w* osob|rozdzial\\w* iii','pomoc|pomaga|wspier'),
 ('f','pomoc przy bezpieczeństwie, naruszeniach, ocenie skutków i konsultacjach','naruszen|art\\.? 3[23]','ocen\\w* skutk|konsultacj|art\\.? 35|36\\b','pomoc|pomaga|wspier'),
 ('g','zwrot lub usunięcie danych oraz kopii po zakończeniu','usun|usuwa','zwr|zwrot','kopi'),
 ('h','informacje, audyty i sygnalizowanie sprzecznego z prawem polecenia','audyt|inspekcj|kontrol','informuje|informacj|powiadam','narusza|sprzeczn|niezgodn')
]
PAY=re.compile(r'(?:platnosci|platnosc|zaplata|zaplaty|zaplaci|platn[eya]|oplaci|faktur\w*|rozliczeni\w*)[^\n.!?;]{0,75}?\b(\d{1,4})\s*(?:dni|dzien)\b')
def sample(text,at,size=340):
    start=max(0,at-85)
    return ('…' if start else '')+text[start:start+size]+('…' if start+size<len(text) else '')

def scan(lines, name='Tekst', index=0, mode=0, dpa=False):
    """No joins between files. One example per rule and document, retaining a location."""
    found={}; normalized=[clean(x.text) for x in lines]; alltext=' '.join(normalized)
    if not alltext.strip():return [Finding(0,'empty','Brak tekstu','Wybierz tekst lub wykonaj OCR.',file=name,index=index)]
    consumer=mode==5 or (mode==0 and re.search(r'\bkonsument\w*\b',alltext))
    for j,r in enumerate(lines):
        line=normalized[j]
        carry=j+1<len(lines) and not re.search(r'[.!?;]$',line) and not normalized[j+1].startswith('§') and not lines[j+1].field
        extra=lines[j+1].text[:200] if carry else ''
        raw=r.text+(' '+extra if extra else '')
        t=line+(' '+normalized[j+1][:200] if extra else '')
        def hit(code,level,title,why,act='',art='',at=0,end=0):
            if code in found:return
            where=r.label
            if end>len(line) and extra:where+=' → '+lines[j+1].label
            found[code]=Finding(level,code,title,why,act,art,name,where,sample(raw if end>len(line) else r.text,at),index,j,r.field)
        for key,level,rx,*msg in RULES:
            if key in found:continue
            for m in rx.finditer(t):
                if m.start()>=len(line):break
                if key=='intent' and re.search('z wyjatkiem|poza szkoda|nie dotyczy|nie obejmuje',m[0]):continue
                if key=='penalty' and re.search(r'nie zastrzega|nie nalicza|nie stosuje|nie przewiduje|nie podlega',t[max(0,m.start()-22):m.end()]):continue
                if key=='exclusive' and re.search(r'nie jest |nie udziela |nie przewiduje ',t[max(0,m.start()-24):m.end()]):continue
                if key=='transfer' and re.search(r'nie obejmuje|bez |nie dochodzi do |nie stanowi ',t[max(0,m.start()-20):m.start()]):continue
                hit(key,level,*msg,at=m.start(),end=m.end());break
        for match in re.finditer(b.DATE,line):
            date=match[0]
            try:datetime.strptime(date,'%Y-%m-%d' if len(date.split('-')[0])==4 else '%d.%m.%Y' if '.' in date else '%d/%m/%Y' if '/' in date else '%d-%m-%Y')
            except ValueError:hit('date',2,'Nieistniejąca data','Porównaj z oryginałem i popraw datę '+date+'.',at=match.start())
        if mode!=5:
            for m in PAY.finditer(t):
                if m.start()>=len(line):break
                if re.search('wypowiedzen|odstapien|poufnosc|gwarancj|reklamacj',m[0]):continue
                days=int(m[1])
                if days<=(30 if mode==3 else 60):continue
                if mode==2:reason='Jeżeli duży przedsiębiorca płaci MŚP, termin nie może przekraczać 60 dni.'
                elif mode in (3,4):reason='Dłużnik publiczny ma co do zasady limit 30 dni, a publiczny podmiot leczniczy 60 dni.'
                else:reason='Jeśli obowiązuje ustawa i chodzi o transakcję między firmami, termin ponad 60 dni wymaga wyraźnego uzgodnienia i nie może być rażąco nieuczciwy wobec wierzyciela. Przy płatności dużej firmy na rzecz MŚP obowiązuje limit 60 dni. Sprawdź odrębne limity publiczne.'
                hit('time',0 if mode in (2,3,4) else 1,f'Termin płatności • {days} dni',reason+' Sprawdź zakres ustawy i bieg terminu od doręczenia faktury lub rachunku, datę dostawy i ewentualne badanie świadczenia.','th','art. 7–9',m.start(),m.end())
        if consumer and re.search(r'odstapieni|na odleglosc|poza lokalem|nieumowion\w* wizyt|wycieczk',line):
            hit('return',1,'Odstąpienie od umowy','Dla umów na odległość lub poza lokalem zwykle 14 dni. Przy nieumówionej wizycie w domu konsumenta lub wycieczce objętej ustawą może być 30 dni. Sprawdź początek terminu, obowiązki informacyjne, wyjątki i zakres ochrony JDG.','up','art. 7aa, 27–29 i 38')
        if re.search('powierz\\w*.{0,42}przetwarz|przetwarz\\w*.{0,50}w imieniu administratora|podmiot przetwarzaj',line):
            hit('roles',1,'Czy dochodzi do powierzenia?','Ustal faktyczne role, podstawę i instrukcje. Sprawdź wiążącą pisemną umowę lub inny instrument, także elektroniczny. Sama wymiana kontaktów nie przesądza o powierzeniu. Przejrzyj również osobny załącznik.','ro','art. 28 ust. 1–4, 9')
    if consumer:
        found['consumer']=Finding(1,'consumer','Sprawdź ochronę konsumencką','Ustal cel zakupu, indywidualne negocjacje i przejrzystość warunków. Niektóre przepisy obejmują też osobę fizyczną prowadzącą działalność przy zakupie bez charakteru zawodowego. Nie używaj bez dostosowania wzoru B2B.','kc','art. 385¹–385³ i 385⁵',name,index=index)
    if 'roles' in found or dpa:
        missing=[]
        for code,desc,*checks in DPA:
            if not all(re.search(q,alltext) for q in checks):missing.append(('lit. '+code+' • ' if len(code)==1 else '')+desc)
        intro='W tekście nie rozpoznano pełnego zestawu haseł dla poniższych obszarów. Porównaj z załącznikiem i sprawdź każde wymaganie.\n\n' if missing else 'Znaleziono słowa kluczowe. Przeczytaj zakres i warunki każdego obowiązku, również w załącznikach.\n\n'
        found['dpa']=Finding(1,'dpa','Powierzenie • przegląd art. 28',intro+'\n'.join('• '+k for k in (missing or [r[1] for r in DPA]))+'\n\nSprawdź dalsze powierzenie, konkretne środki ochrony i wyjątki dotyczące przechowywania. Obecność słów nie dowodzi spełnienia wymogu.','ro','art. 28 ust. 2–4 i 9',name,index=index)
    return list(found.values())

# Independent of labelled form fields. Treat the two documents symmetrically.
ANCHOR=re.compile(r'(?P<date>'+b.DATE+r')|(?P<money>'+b.MONEY+r')|(?P<rate>(?<!\w)\d+(?:[,.]\d+)?\s*%)|(?P<period>(?<!\w)\d{1,5}\s+(?:dni(?: roboczych| kalendarzowych)?|miesięcy|miesiące|tygodni|tygodnie|lat|lata)\b)',re.I)
def anchors(source):
    out={}
    for i,r in enumerate(source.lines):
        for m in ANCHOR.finditer(r.text):
            key=re.sub(r'\s+','',m[0].casefold()).replace(',','.').replace('pln','zł')
            if m.lastgroup=='money':
                key=re.sub(r'\.(?=\d{3}(?:\D|$))','',key)
                key=re.sub(r'\.00(?=\D)','',key)
            if m.lastgroup=='date':
                parts=re.split(r'[./-]',key)
                if len(parts[0])!=4:parts.reverse()
                key='-'.join(z.zfill(2) for z in parts)
            out.setdefault((m.lastgroup,key),[]).append((i,m[0],m.start()))
    return out

def compare_numbers(items):
    if len(items)!=2:return []
    maps=[anchors(s) for s in items];result=[]
    for i,s in enumerate(items):
        changed=0
        for key,occ in maps[i].items():
            other=len(maps[1-i].get(key,()))
            if len(occ)<=other:continue
            changed+=1
            if changed>15:continue
            j,token,pos=occ[0];r=s.lines[j]
            result.append(Finding(2,'number','Porównaj zapis • '+token,
                f'Wystąpienia w tym pliku: {len(occ)}. W drugim ({items[1-i].name}): {other}. '
                'Porównaj kontekst w oryginałach. Różnica może wynikać z formatowania, odczytu lub tego, że pliki dotyczą różnych spraw. Kontrola liczb nie ocenia znaczenia zdań.',
                file=f'{i+1:02} · {s.name}',where=r.label,quote=sample(r.text,pos),index=i,row=j))
        if changed>15:
            result.append(Finding(1,'limit','Dalsze różnice liczbowe',f'Pokazano 15 z {changed} różnych zapisów. Porównaj oryginały w całości.',file=s.name))
    return result

def source_review(items,errors=(),mode=0,dpa=False):
    result=[]
    for i,s in enumerate(items):
        name=f'{i+1:02} · {s.name}'
        result+=scan(s.lines,name,i,mode,dpa)
        if s.warnings or any('OCR' in r.label for r in s.lines):
            result.append(Finding(0,'ocr','Sprawdź kompletność odczytu','Porównaj z oryginałem, zwłaszcza liczby, daty i przeczenia. '+' • '.join(s.warnings[:15]),file=name,index=i))
    for name,err in errors:result.append(Finding(0,'skip','Pominięty materiał',err,file=name))
    for key in b.differences(items):
        variants=b.options(items,key)
        result.append(Finding(2,'diff','Różne wartości • '+b.NAMES[key],'Porównaj wersje i zakresy. Możliwe, że to odrębne umowy.\n'+'\n'.join(f'{items.index(s)+1:02} · {s.name} / {r.label}   {b.short(r.value,160)}' for s,j,r in variants[:12])))
    return result+compare_numbers(items)

def project(kind,values,items=(),mode=0,dpa=False):
    keys=b.LICENSE if kind==2 else b.SERVICE
    missing,notes=b.legal_checks(kind,values)
    rows=[b.Quote(b.party(kind,k)+': '+values[k],b.party(kind,k),k,values[k]) for k in keys if values.get(k,'').strip()]
    result=scan(rows,'Projekt',-1,mode,dpa) if rows else []
    if missing:result.append(Finding(2,'required','Uzupełnij ustalenia','Pola wzoru, które wymagają decyzji stron. Nie wszystkie są ustawowo obowiązkowe.\n'+', '.join(missing),file='Projekt',field=next(k for k in keys if not values.get(k,'').strip())))
    for note in notes:
        if 'Licencja wyłączna' in note and any(f.code=='exclusive' for f in result):continue
        result.append(Finding(2,'form','Sprawdź formularz',note,file='Projekt'))
    if kind==2 and re.search(r'\bprzenosi\b.{0,55}praw',clean(' '.join(values.values()))):
        result.append(Finding(0,'conflict','Licencja czy przeniesienie?','Własny tekst może przeczyć klauzuli wzoru, która wyklucza przeniesienie praw. Uzgodnij jeden model.','pa','art. 41, 53 i 67',file='Projekt'))
    if items:
        body=' '.join(' '.join(values.get(k,'').split()).casefold() for k in keys)
        for i,s in enumerate(items):
            lost=[];n=0;different=[]
            for j,r in enumerate(s.lines):
                if r.field in keys:
                    if ' '.join(r.value.split())!=' '.join(values.get(r.field,'').split()):
                        different.append((j,r))
                elif ' '.join((r.value or r.text).split()).casefold() not in body:
                    n+=1
                    if len(lost)<5:lost.append((j,r))
            if len(different)>12:result.append(Finding(1,'limit','Dalsze różnice w polach',f'Pokazano 12 z {len(different)} różnic. Sprawdź całość.',file=s.name))
            for j,r in different[:12]:
                v=values.get(r.field,'')
                result.append(Finding(1,'delta','Zmiana • '+b.party(kind,r.field),'W projekcie wpisano '+('„'+b.short(v,280)+'”' if v else 'puste pole')+'. Potwierdź różnicę w źródle. Pokazujemy do 12 różnic na plik.',file=s.name,where=r.label,quote=b.short(r.text,280),index=i,row=j,field=r.field))
            if lost:
                result.append(Finding(1,'omitted',f'Poza formularzem • {n} fragmentów','Nie znaleziono dosłownej treści tych wierszy w polach projektu. Mogą to być nagłówki albo ważne warunki. Sprawdź wszystkie w oryginale. Pierwsze przykłady\n'+'\n'.join(r.label+'   '+b.short(r.text,155) for j,r in lost),file=s.name,index=i,row=lost[0][0]))
    return result

def verify_docx(data,kind,values):
    """Verify all exported field labels and values by re-opening the real package."""
    from docx import Document
    doc=Document(BytesIO(data))
    expected=[b.party(kind,k)+'   '+(values.get(k,'').strip() or '[do uzgodnienia]') for k in
              (('first','second','subject','term','accept','data','price','pay','stop') if kind==1 else
               ('first','second','subject','exclusive','scope','area','term','sub','credit','price','pay','stop'))]
    paragraphs=[]
    for p in doc.paragraphs:
        if p.text.startswith('Karta kontroli •'):break
        paragraphs.append(p.text)
    pos=0
    for v in expected:
        try:pos=paragraphs.index(v.replace('\r\n','\n').replace('\r','\n'),pos)+1
        except ValueError:raise ValueError('Nie potwierdzono pola po zapisie • '+v.partition('   ')[0]) from None
    return sha256(data).hexdigest()

def report(results,docs,mode,dpa):
    h=escape
    parts=['<!DOCTYPE html><html lang="pl"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'"><title>Kontrola umowy • Wallfice</title><style>body{margin:6% auto;padding:0 6%;max-width:780px;font:16px/1.53 system-ui;color:#183748}article{border-top:1px solid #bacdce;padding:16px 0;break-inside:avoid}h1,h2{line-height:1.15}h2{font-size:21px}small,a,b{color:#006d65}blockquote{margin:10px 0;border-left:4px solid #d38b46;padding:12px;background:#faf5ec}p{white-space:pre-wrap;overflow-wrap:anywhere}body{overflow-wrap:anywhere}</style><small>WALLFICE  /  RAPORT WEWNĘTRZNY  /  '+EDITION+'</small><h1>Przegląd umowy</h1>',
           '<p>'+h(MODES[mode])+(' • sprawdź powierzenie' if dpa else ' • powierzenie wykrywane w tekście')+'<br>'+h(datetime.now().strftime('%d.%m.%Y • %H:%M'))+'</p>',
           '<p>'+h(LIMITS)+'</p><p>'+h(SCOPE)+'</p><p>'+h(docs)+'</p><h2>Uwagi • '+str(len(results))+'</h2><p>Pierwszy przykład dla danej reguły w każdym dokumencie. Raport może zawierać dane poufne.</p>']
    for f in sorted(results,key=lambda f:f.level):
        parts.append('<article><small>'+h(LEVELS[f.level])+' • '+h(f.file+' '+f.where)+'</small><h2>'+h(f.title)+'</h2>'+
           ('<blockquote>'+h(f.quote)+'</blockquote>' if f.quote else '')+'<p>'+h(f.why)+'</p>'+
           ('<a href="'+h(f.url)+'">'+h(f.basis)+'</a>' if f.url else '<b>'+h(f.basis)+'</b>')+'</article>')
    return (''.join(parts)+'</html>').encode('utf-8')
