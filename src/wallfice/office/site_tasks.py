"""Small independent design decisions, contact forms and requirements for local sites."""
import re
from html import escape
from .intent import clean
from .site_products import set_rows,entries
from .site_edits import place

# Vocabulary for inflected occupations. No layouts, contact details or price data.
TRADES=[
 ('hydraul','Hydraulika','Cieknący kran czy nowa instalacja?','Naprawa przecieków|Montaż armatury|Instalacje wodne'),
 ('elektryk|elektryczn','Usługi elektryczne','Od gniazdka po oświetlenie domu','Oświetlenie|Montaż osprzętu|Naprawa instalacji'),
 ('fryzjer|salon fryzur','Salon fryzjerski','Znajdź swoje cięcie','Strzyżenie|Koloryzacja|Stylizacja'),
 ('barber','Barber','Włosy i broda w dobrym stylu','Strzyżenie|Trymowanie brody|Włosy i broda'),
 ('detailing|pielegnacj\\w* aut','Auto detailing','Nowy blask Twojego auta','Mycie ręczne|Pielęgnacja wnętrza|Polerowanie lakieru'),
 ('warsztat\\w* samochod|mechanik','Warsztat samochodowy','Co dzieje się z Twoim autem?','Diagnostyka|Wymiana oleju|Serwis hamulców'),
 ('stolar|meble na wymiar','Stolarnia','Drewno na miarę Twojego domu','Kuchnie na wymiar|Szafy|Stoły'),
 ('kosmetycz|paznok','Studio urody','Chwila tylko dla Ciebie','Manicure|Pedicure|Stylizacja brwi'),
 ('sprzata','Usługi porządkowe','Porządek w domu i w biurze','Mieszkania|Biura|Sprzątanie po remoncie'),
 ('ogrodni|ogrodow','Pracownia ogrodów','Twój ogród przez cały rok','Projekt ogrodu|Nasadzenia|Pielęgnacja'),
 ('fotograf','Fotografia','Historie opowiedziane światłem','Portrety|Sesje rodzinne|Reportaż'),
 ('remont|wykonczeni','Remonty wnętrz','Zaplanuj metamorfozę mieszkania','Malowanie|Układanie podłóg|Prace wykończeniowe'),
]
def enhance(d,prompt,offered,named):
    s=clean(prompt)
    for pattern,name,line,items in TRADES:
        if not re.search(r'\b(?:'+pattern+')',s):continue
        if not named:d['brand']=name
        if not d['_ai']:
            d['line']=line
            d['intro']='Wybierz usługę i opisz, czego potrzebujesz. Ustalmy razem zakres prac i dogodny termin.'
        d['tag']=place(prompt) or name
        d['heading']='Zakres usług'
        if not re.search('bez (formularza|kontaktu|zapytania)',s) and not re.search('sklep|koszyk|portfolio|fotograf',s):
            d.setdefault('_request','Opisz problem' if 'warsztat' in pattern else 'Zapytaj o usługę')
        elif not d.get('_ai'):
            d['intro']='Sprawdź ofertę i wybierz usługę dla siebie.'
        if not offered and not d.get('_prices') and not d['_ai'] and 'bez oferty' not in s:
            d=set_rows(d,[(x,'','') for x in items.split('|')])
            d['_suggested']=True
            if 'offer' not in d['_order']:d['_order'].insert(0,'offer')
        if not re.search(r'\b(sklep|koszyk)',s):d['_art']['shop']=False
        break
    if not named and re.search(r'\b(?:z|i|oraz|dodaj|dla)$',clean(d['brand'])):
        d['brand']=re.sub(r'\s+(?:z|i|oraz|dodaj|dla)$','',d['brand'],flags=re.I)
    if 'cennik' in s and 'bez cennika' not in s:
        d['heading']='Cennik';d['_costs']=True
    if re.search('zadzwo|przycisk\\w* telefon',s):d['_call']=True
    if re.search(r'rezerwac|umow (?:termin|wizyte)|zapisy na',s) and 'bez rezerwacji' not in s:d['_request']='Termin wizyty'
    elif re.search('wycen|formularz|zapytani',s) and 'bez formularza' not in s:d['_request']='Zapytanie o wycenę' if 'wycen' in s else 'Wiadomość'
    if 'galeri' in s and 'bez galerii' not in s:d['_gallery_wanted']=True
    from .site_intent import develop
    return develop(d,s,named,offered)

def checks(d,mail):
    issues=[]
    if d.get('_call') and not d.get('phone'):issues.append('Uzupełnij telefon w karcie Kontakt, aby pokazać przycisk Zadzwoń.')
    if d.get('_request') and not mail:issues.append('Formularz pozwala skopiować wiadomość. Dodaj e-mail, aby otwierał także pocztę.')
    if d.get('_gallery_wanted') and 'gallery' not in d['_order']:issues.append('Do galerii brakuje zdjęć. Przeciągnij je na projekt.')
    if d.get('_costs') and any(not p for n,t,p in entries(d)):issues.append('Uzupełnij brakujące ceny w ofercie.')
    if d.get('_download_expected') and not (d.get('weburl') or d.get('usburl')):issues.append('Dodaj link do pobrania na karcie Kontakt.')
    if d.get('_art',{}).get('shop') and not mail:issues.append('Koszyk zapisuje listę zakupów. Wpisz e-mail w karcie Kontakt, aby klienci mogli przygotować wiadomość.')
    if not d.get('_request') and (d.get('_art') or {}).get('shop') and not entries(d):issues.append('Dodaj produkty do koszyka przed publikacją.')
    if d.get('_suggested'):issues.append('Sprawdź proponowany zakres usług przed publikacją.')
    return issues

def request_block(d,mail):
    heading=d.get('_request')
    if not heading:return ''
    date='<label>Proponowana data<input name="Data" type="date" required></label>' if heading=='Termin wizyty' else ''
    options=''.join('<option>'+escape(n)+'</option>' for n,t,p in entries(d))
    label='Temat' if heading=='Zapytaj o kurs' else 'Usługa'
    service=f'<label>{label}<select name="{label}">{options}</select></label>' if options else ''
    note='Termin wymaga potwierdzenia.' if date else 'Możesz go skopiować.'
    link='<a id="letter">Otwórz w poczcie</a>' if mail else ''
    return f'''<h2>{escape(heading)}</h2><form id="request" data-mail="{escape(mail)}">
{service}{date}<label>Jak się z Tobą skontaktować?<input required maxlength="120" name="Kontakt"></label>
<label>Wiadomość<textarea name="Treść" rows="3" maxlength="700" required></textarea></label>
<p>Formularz tworzy szkic do samodzielnego wysłania. {note}</p>
<button type="submit" class="cta" disabled>Przygotuj wiadomość</button>
<div hidden id="response"><label>Gotowa wiadomość<textarea readonly name="Szkic" rows="5"></textarea></label>
<button class="cta" type="button" id="clip">Kopiuj</button> {link}<p role="status"></p></div></form>'''

CSS="""
#request{max-width:680px}#request label{display:block;margin:18px 0}
#request :is(input,textarea,select){display:block;font:inherit;width:100%;margin-top:7px;min-height:44px;padding:12px;border:1px solid var(--fg);color:var(--fg);background:var(--bg);border-radius:8px}
#letter{display:inline-block;margin:12px}.brand img.symbol{width:38px;height:38px;object-fit:contain}
"""
JS="""
;(()=>{
const form=document.getElementById('request');if(!form)return;const res=form.querySelector('#response'), box=res.querySelector('textarea'),
link=res.querySelector('a'),status=res.querySelector('[role=status]'), date=form.querySelector('[type=date]');
if(date){const now=new Date(); now.setMinutes(now.getMinutes()-now.getTimezoneOffset());date.min=now.toISOString().slice(0,10)}
form.querySelector('[type=submit]').disabled=false;
form.oninput=()=>{res.hidden=true;status.textContent=''};
form.onsubmit=e=>{
 e.preventDefault(); const data=new FormData(form);data.delete('Szkic');
 box.value=Array.from(data,([k,v])=>k+': '+v.trim()).join('\\n');
 if(link)link.href='mailto:'+form.dataset.mail+'?subject='+encodeURIComponent(form.previousElementSibling.textContent)+'&body='+encodeURIComponent(box.value);
 res.hidden=false;box.focus();
};
res.querySelector('button').onclick=async()=>{try{await navigator.clipboard.writeText(box.value);status.textContent='Skopiowano.'}
 catch(e){box.select();status.textContent='Użyj Ctrl+C, aby skopiować zaznaczoną wiadomość.'}};
})();
"""

def offer_action(d,shop=False):
    if shop:return 'Zobacz produkty'
    if d.get('_timeline'):return 'Sprawdź program'
    if d.get('_audience'):return 'Wybierz grupę'
    s=clean(' '.join(d.get(k,'') for k in ('heading','nav_offer','tag','brand')))
    for pattern,label in [('menu|karta kaw','Przejrzyj menu'),('cennik','Sprawdź ceny'),('napraw|mechanik|warsztat','Sprawdź zakres napraw'),('pokoje|pensjonat','Porównaj pokoje'),('prawna|praktyk','Wybierz obszar sprawy'),('aplikac|mozliwosc','Poznaj funkcje'),('kurs|szkol','Przejrzyj kursy'),('jog|zajec','Wybierz zajęcia'),('kwiat|bukiet','Obejrzyj bukiety'),('cerami|kolekcj','Zobacz kolekcję'),('uslug','Przejrzyj usługi'),('tresc','Przeczytaj dokument')]:
        if re.search(pattern,s):return label
    return 'Zobacz więcej'
