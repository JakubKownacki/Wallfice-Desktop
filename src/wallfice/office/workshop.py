"""Small offline workflows. Inputs are project-local. Export is always into a fresh folder."""
from pathlib import Path
from datetime import datetime, date
from decimal import Decimal, ROUND_HALF_UP, InvalidOperation
from html import escape
import json, tempfile, shutil, re, os, uuid, base64
from .intent import clean

NAMES=('Studio marki','Studio reklamy','Kalkulator wyceny','Centrum firmy','Aplikacje WWW',
       'Studio produktu','Studio druku','Montaż reklamy','Lektor polski','Naprawa strony')
ACTIONS=('Zapisz zestaw marki','Zapisz grafiki','Zapisz PDF i kalkulator','Zapisz rozliczenie',
         'Zapisz aplikację','Zapisz zdjęcia i opisy','Zapisz do druku','Zmontuj MP4','Zapisz nagranie WAV','Zapisz poprawioną kopię')
STATUSES=['Oferta','Przyjęte','W realizacji','Gotowe','Rozliczone','Anulowane']
FORMATS=['Post kwadratowy','Relacja 9:16','Facebook','Miniatura YouTube','Baner WWW','Plakat A4','Ulotka A5']
SIZES=[(1080,1080),(1080,1920),(1200,630),(1280,720),(1600,500),(2480,3508),(1748,2480)]
PRINTS={'Wizytówki':(90,50),'Etykiety':(65,40),'Naklejki':(48,48),'Opaska na opakowanie':(190,60),'Menu':(148,210),'Katalog':(148,210),'Vouchery':(175,80),'Zaproszenia':(148,105)}
PURPOSES={'Rezerwacje':['Klient','Termin','Godzina','Usługa'],'Zlecenia':['Klient','Termin','Opis','Kwota'],
 'Magazyn':['Produkt','Kod','Ilość','Lokalizacja'],'Obecność':['Osoba','Data','Grupa'],
 'Wydatki':['Wydatek','Kategoria','Data','Kwota'],'Fiszki':['Pytanie','Odpowiedź','Temat'],
 'Zamówienia':['Zamawiający','Produkt','Ilość','Kwota','Termin']}
PATTERNS=(r'studio marki|identyfikacj\w* (?:wizualn|mark)|wariant\w* logo|(?:stworz|zrob|zaprojektuj|wygeneruj) (?:mi )?(?:\d+ )?logo',
 r'studio reklam|reklam\w* (?:na|do|z[e ]|graficzn)|grafik\w* (?:na |do )?(?:instagram|facebook|youtube)|post na (?:instagram|facebook)',
 r'kalkulator\w* (?:wycen|malow|uslug|robot|cen|koszt|remont|dla)|wycen\w* interaktywn',
 r'centrum firmy|rejestr zlecen|moje zlecenia|panel (?:zlecen|klient)|^crm\b',
 r'aplikacj\w* (?:www|webow|offline|do |dla |rezerwac|magazyn)|apke do |generator aplikacji',
 r'studio produkt|wizualizacj\w* produkt|logo na (?:kub|koszul|pudel)|zdjeci\w* produktow',
 r'studio druku|arkusz etykiet|do druku.*(?:etykiet|naklej|wizytow)|(?:etykiet|naklej|wizytow|voucher|zaproszen)\w* do druku',
 r'montaz reklam|zmontuj|rolk\w* (?:na|z )|(?:spot|film) reklamow|reklam\w* (?:wideo|video)',
 r'lektor polski|studio lektor|slownik wymowy|nagraj lektor|przeczytaj na glos',
 r'napraw\w* (?:moja |te |mi )?(?:stron|witryn|html)|audyt stron|popraw (?:mobiln\w* |widok )?stron\w* (?:html|na telefon)')
def route(text,paths=()):
    q=clean(text).strip()
    if re.match(r'^(?:nie|anuluj|zatrzymaj)\b',q):return None
    if re.search(PATTERNS[7],q):return 7
    for i,pat in enumerate(PATTERNS):
        if q==clean(NAMES[i]) or re.search(pat,q):return i

def from_prompt(i,text):
    if not text or clean(text).strip()==clean(NAMES[i]):return {}
    if i==8 and clean(text).strip() in ('slownik wymowy','studio lektora'):return {}
    d={};q=clean(text)
    quoted=re.search('[„"«]([^"”»]+)',text)
    if i==0:
        name=quoted[1] if quoted else re.split(r'(?i)logo\s*(?:dla (?:firmy |marki )?)?',text)[-1].split(',')[0].strip()
        if name!=text:d['brand']=name[:80]
        if ',' in text:d['line']=text.split(',',1)[1].strip()
    if i in (1,5,6,7):
        if quoted:d['title']=quoted[1]
        m=re.search(r'(\d+(?:[,.]\d+)?)\s*(zł|pln)',text,re.I)
        if m:d['price']=m[1]+' zł'
        if i==1:
            if not quoted:
                name=re.sub(r'(?i)^(?:(?:stwórz|zrób|przygotuj|wygeneruj) )?(?:(?:reklamę|post|grafikę) )?(?:na )?(?:instagram|facebook|youtube)[: ,.-]*','',text)
                name=re.sub(r'(?i)\d+(?:[,.]\d+)?\s*(zł|pln)','',name).strip(' ,.-')
                if name and name!=text:d['title']=name
            for a,b in [('relac',1),('facebook',2),('youtube',3),('baner',4),('plakat',5),('ulotk',6)]:
                if a in q:d['format']=b
        if i==5:d['surface']=1 if 'kub' in q else 2 if 'koszul' in q else 3 if 'pudel' in q else 0
        if i==6:
            for j,label in enumerate(PRINTS):
                if clean(label)[:5] in q:d['paper']=j
    if i==2:
        label=re.split(r'[.;,\n]',re.split(r'(?i)kalkulator\w*\s*(?:wyceny )?',text)[-1])[0].strip()
        if label:d['title']=re.sub('^malowania','malowanie',label,flags=re.I).capitalize()
        for key,p in [('vat','vat'),('discount','rabat'),('fee','dojazd|oplata stala'),('extra','gruntowanie|opcja|dodatek'),('area','powierzchnia|ilosc'),('rate','cena za metr|stawka|cena|za m2|za m²|metr|stawka za godzine')]:
            m=re.search(r'(?:'+p+r')\s*[:=]?\s*(\d+(?:[.,]\d+)?)',q)
            if m:d[key]=m[1]
        if 'rate' not in d:
            m=re.search(r'(\d+(?:[.,]\d+)?)\s*(?:zl|pln)',q)
            if m:d['rate']=m[1]
        m=re.search(r'(\d+(?:[.,]\d+)?)\s*m[²2]\b',q)
        if m:d['area']=m[1]
        if 'gruntowan' in q:d['option']='Gruntowanie'
        if 'godzin' in q:d['unit']='godz.'
        if 'sztuk' in q:d['unit']='szt.'
    if i==4:
        for j,k in enumerate(['rezerw','zlecen','magazyn','obecn','wydatk','fiszk','zamow']):
            if k in q:d['purpose']=j;break
        if quoted:d['title']=quoted[1]
    if i==8:d['text']=re.split(r'(?i)na głos[: ]*|lektora?[: ]*',text)[-1].strip()
    return d

def amount(v,cap=1000000):
    try:
        n=Decimal(str(v or '0').strip().replace(',','.'))
        if n.is_finite() and 0<=n<=cap and n.as_tuple().exponent>=-2:return n
    except (InvalidOperation,ValueError):pass
    raise ValueError(f'Wpisz liczbę od 0 do {cap} z najwyżej dwoma miejscami po przecinku.')
def rnd(n):return n.quantize(Decimal('.01'),rounding=ROUND_HALF_UP)
def cash(n):return f'{n:.2f} zł'.replace('.',',')
def quote(d):
    if not d.get('rate'):raise ValueError('Podaj cenę za jednostkę.')
    count=amount(d.get('area','1'));r=amount(d['rate']);e=amount(d.get('extra'))
    if count==0:raise ValueError('Ilość musi być większa od zera.')
    base=rnd(count*(r+(e if d.get('include') else 0)))+amount(d.get('fee'))
    disc=rnd(base*amount(d.get('discount'),100)/100)
    net=base-disc;tax=rnd(net*amount(d.get('vat'),100)/100)
    return [('Przed rabatem',base),('Rabat',disc),('Netto',net),('VAT',tax),('Do zapłaty',net+tax)]
def widget(d):
    title=escape(d.get('title') or 'Wycena'); esc=lambda k:escape(str(d.get(k) or ''))
    fields=''
    for k,l in [('area','Ilość ('+esc('unit')+')'),('rate','Cena za jednostkę (zł)'),('extra',esc('option')+' za jednostkę (zł)'),('fee','Opłata stała (zł)'),('discount','Rabat (%)'),('vat','VAT (%)')]:
        fields+=f'<label>{l}<input name="{k}" type="number" step=".01" required min="{0.01 if k=="area" else 0}" max="{100 if k in ("vat","discount") else 1000000}" value="{amount(d.get(k,"1" if k=="area" else 0))}"></label>'
    return (f'''<!doctype html><html lang="pl"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{title}</title>
<style>body{{font:16px system-ui;color:#173646;margin:0 auto;padding:18px;max-width:620px}}form{{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:15px}}input[type=number]{{box-sizing:border-box;width:100%;padding:10px;border:1px solid #8198a3;border-radius:4px;font:inherit}}output{{display:block;white-space:pre-line;background:#e5f5f2;padding:18px;margin:18px 0;font-weight:600;line-height:1.75}}button{{background:#00695e;color:white;font:inherit;padding:12px;border:0}}@media print{{button{{display:none}}}}</style>
<h2>{title}</h2><form>{fields}<label><input type="checkbox" name="inc" {"checked" if d.get("include") else ""}> {esc("option") or "Dodatek"}</label></form><output aria-live="polite"></output><button onclick="print()">Drukuj / zapisz PDF</button>'''+'''
<script>
const form=document.forms[0],out=document.querySelector("output");
function calc(){
 if(!form.checkValidity()){out.textContent="Sprawdź kwoty i ilość.";return}
 const v=k=>BigInt(Math.round(form.elements[k].valueAsNumber*100)),
 price=v('rate')+(form.elements.inc.checked?v('extra'):0n),
 base=(price*v('area')+50n)/100n+v('fee'),disc=(base*v('discount')+5000n)/10000n,
 net=base-disc,tax=(net*v('vat')+5000n)/10000n;
 out.textContent=[['Przed rabatem',base],['Rabat',disc],['Netto',net],['VAT',tax],['Do zapłaty',net+tax]].map(([k,n])=>k+'   '+(n/100n)+','+String(n%100n).padStart(2,'0')+' zł').join('\\n')
}
form.oninput=calc;form.onsubmit=e=>e.preventDefault();calc();
</script></html>''').encode()

def due(d):
    if d.get('deadline'):
        try:v=date.fromisoformat(d['deadline'])
        except ValueError:raise ValueError('Podaj termin w formacie RRRR-MM-DD.')
        days=(v-date.today()).days
        if d.get('status',0)<3:
            if days<0:return 'Po terminie'
            if days<=2:return ['Na dziś','Na jutro','Za dwa dni'][days]
    return ''
def balance(d):
    due(d)
    value,deposit,paid,cost=[amount(d.get(k),3000000000000) for k in ('value','deposit','paid','cost')]
    if deposit+paid>value:raise ValueError('Wpłaty przewyższają kwotę zlecenia.')
    if d.get('status')==4 and value!=deposit+paid:raise ValueError('Została należność. Uzupełnij wpłaty przed rozliczeniem.')
    return [('Wartość',value),('Wpłacono',deposit+paid),('Pozostało',value-deposit-paid),('Koszty',cost),('Wynik przed podatkiem',value-cost)]
def order(d):
    if not d.get('client','').strip() or not d.get('title','').strip():raise ValueError('Wpisz nazwę klienta i tytuł zlecenia.')
    balance(d)
    return dict(d,id=d.get('id') or uuid.uuid4().hex,updated=datetime.now().isoformat(timespec='minutes'))
def status(d,i):
    data=quote(d) if i==2 else balance(d)
    return '\n'.join(k+'   '+cash(n) for k,n in data)
def financial(folder,i,d,profile):
    from .project_pack import pdf
    if i==2:
        lines=[d.get('client',''),f"{d.get('area','1')} {d.get('unit','')} × {cash(amount(d.get('rate')))}"]
        if d.get('include'):lines.append(d.get('option','Dodatek')+' za jednostkę • '+cash(amount(d.get('extra'))))
        lines+=['Opłata stała • '+cash(amount(d.get('fee'))),'Rabat '+str(d.get('discount') or 0)+'%   /   VAT '+str(d.get('vat') or 0)+'%']
        (folder/'kalkulator.html').write_bytes(widget(d))
        (folder/'Osadzenie.txt').write_text('<iframe src="kalkulator.html" title="Kalkulator wyceny" width="100%" height="720"></iframe>',encoding='utf8')
        name='Wycena'
    else:
        order(d);name='Rozliczenie'
        lines=[d['client'],STATUSES[d['status']],d.get('deadline',''),'Zaliczka • '+cash(amount(d.get('deposit'))),'Dalsze wpłaty • '+cash(amount(d.get('paid')))]
    data=quote(d) if i==2 else balance(d)[:3]
    lines=[profile.get('brand',''),*lines,*(k+' • '+cash(v) for k,v in data)]
    logo=base64.b64decode(profile['_logo']) if profile.get('_logo') else None
    (folder/(name+'.pdf')).write_bytes(pdf(name+' · '+(d.get('title') or 'Usługa'),[x for x in lines if x],[],'',logo))

def export(folder,i,d,profile,stop,progress):
    root=Path(folder).resolve()
    if i==9:
        source=Path(d['paths'][0]).resolve()
        if source.is_dir() and root.is_relative_to(source):raise ValueError('Wybierz folder poza naprawianą stroną.')
    temp=Path(tempfile.mkdtemp(prefix='.wf-',dir=root))
    try:
        stop()
        if i in (0,1,5,6):
            from .atelier_art import save
            save(temp,i,d,profile,stop,progress)
        elif i in (2,3):financial(temp,i,d,profile)
        elif i==4:
            from .atelier_web import app
            app(temp,d,profile)
        elif i in (7,8):
            from .atelier_media import movie,speak
            (movie if i==7 else speak)(temp,d,profile,stop,progress)
        else:
            from .atelier_web import site
            site(temp,d,stop,progress)
        stop()
        if not any(temp.iterdir()):raise ValueError('Nie ma plików do zapisania.')
        target=root/(NAMES[i]+' '+datetime.now().strftime('%Y-%m-%d %H.%M.%S')+' '+uuid.uuid4().hex[:5])
        temp.rename(target)
        return target
    finally:
        if temp.exists():shutil.rmtree(temp,ignore_errors=True)
