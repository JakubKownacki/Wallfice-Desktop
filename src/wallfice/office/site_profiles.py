"""Domain-specific pages with a working local tool tailored to each brief."""
import re
from html import escape

# Search stems, auto layout, main heading, intro, headings, descriptions and follow-up.
PROFILES={
'Warsztat':(r'warsztat|mechanik\w* samochod|serwis\w* aut','split','Co się dzieje z Twoim autem?',
 'Opisz problem i wybierz, co chcesz sprawdzić. Zapisz zgłoszenie przed rozmową z mechanikiem.',
 ('Przegląd','Diagnostyka','Naprawa'),
 ('Podaj przebieg i termin ostatniego serwisu.','Kiedy pojawia się objaw i czy powtarza się na zimnym silniku?','Zaznacz, czy przed wymianą części oczekujesz wyceny.'),
 'Przygotuj zgłoszenie','Model samochodu','Objawy i przebieg'),
'Fryzjer':(r'fryzjer|salon\w* wlos','mirror','Zacznijmy od Twoich włosów',
 'Wybierz rodzaj wizyty. Opisz obecne włosy i efekt, jaki chcesz uzyskać.',
 ('Strzyżenie','Koloryzacja','Stylizacja'),
 ('Jaka długość zostaje? Zapisz, ile czasu masz rano na układanie.','Dodaj, jak dawno włosy były farbowane.','Podaj okazję i godzinę, na którą chcesz mieć gotową fryzurę.'),
 'Zaplanuj wizytę','Długość włosów','Preferowany termin'),
'Szkoła językowa':(r'szkol\w* jezyk|kurs\w* jezyk|kurs\w* angiel','schedule','Kiedy potrzebujesz języka?',
 'Wybierz swój cel i zaplanuj regularne spotkania z językiem.',
 ('Podróże','Praca','Egzamin'),
 ('Zacznij od zamówienia posiłku i zapytania o drogę.','Przynieś temat najbliższego spotkania. Przećwicz kilka zdań na głos.','Wybierz jeden typ zadania i zmierz czas pierwszej próby.'),
 'Policz czas nauki','Sesje w tygodniu','Minuty na sesję'),
'Kwiaciarnia':(r'kwiaciar|bukiet|floryst','poster','Kwiaty na tę jedną chwilę',
 'Dobierz nastrój i kolory. Przygotuj krótką notatkę dla florysty.',
 ('Pastelowy','Słoneczny','Leśny'),
 ('Pudrowy róż, biel i lawenda.','Ciepła żółć, brzoskwinia i koral.','Szałwia, głęboka zieleń i krem.'),
 'Ułóż paletę','Okazja','Termin odbioru'),
'Joga':(r'\bjog[aięe]\b|yoga','editorial','Odłóż telefon na chwilę',
 'Ustaw czas na praktykę. Minutnik działa w tej karcie, bez konta i powiadomień.',
 ('Poranek','W ciągu dnia','Wieczór'),
 ('Znajdź spokojne miejsce, rozłóż matę i wybierz intencję.','Zostaw sobie kilka minut między zadaniami.','Przygaś światło i odłóż sprawy na jutro.'),
 'Minutnik praktyki','Minuty',''),
'Rowery':(r'rower|kolar','catalog','Dokąd dziś jedziesz?',
 'Wybierz trasę, oszacuj czas przejazdu i zapytaj o rower odpowiedni do nawierzchni.',
 ('Miasto','Szuter','Długa trasa'),
 ('Zwróć uwagę na widoczność, bagażnik i wygodną pozycję.','Porozmawiajmy o przyczepności na luźnej nawierzchni.','Przygotuj listę bagażu i zaplanuj postoje.'),
 'Oszacuj czas jazdy','Dystans w km','Średnia prędkość w km/h'),
'Meble':(r'mebl|mebel|stolar','mag','Zacznij od wymiarów',
 'Wybierz rodzaj mebla i przygotuj wstępne wymiary do rozmowy o projekcie.',
 ('Stół','Regał','Biurko'),
 ('Ile osób powinno zmieścić się przy stole?','Zmierz najwyższy przedmiot, który stanie na półce.','Zostaw miejsce na kable i swobodne odsunięcie krzesła.'),
 'Sprawdź powierzchnię','Szerokość w cm','Głębokość w cm'),
'Fotografia':(r'fotograf|sesj\w* zdjec','portfolio','Co chcesz zapamiętać?',
 'Wybierz rodzaj sesji i ustal listę najważniejszych ujęć.',
 ('Portret','Reportaż','Produkt'),
 ('Znajdź miejsce, w którym czujesz się swobodnie.','Zaznacz momenty, które nie mogą umknąć.','Przygotuj listę detali i planowane formaty zdjęć.'),
 'Przygotuj listę ujęć','Miejsce sesji','Najważniejsze ujęcia'),
}

def choose(text):
    return next((k for k,v in PROFILES.items() if re.search(v[0],text)),None)


STYLES={k:(k,v[2],v[3],*v[4],'Porozmawiajmy') for k,v in PROFILES.items()}
COPY={k:(k,'Wybierz temat','Przygotowania','Przed spotkaniem',list(v[5]),
         'Przygotuj notatkę za pomocą narzędzia powyżej. Zapytaj o szczegóły i potwierdź dostępność przed ustaleniem terminu.')
      for k,v in PROFILES.items()}
AUTO={k:v[1] for k,v in PROFILES.items()}
ICONS={
'Warsztat':'M95 250L120 170H396L427 250V306H95ZM159 170L188 123H330L363 170M147 246H186M336 246H375M130 306V331M390 306V331',
'Fryzjer':'M163 270L365 88M359 270L148 88M190 300A48 48 0 1 1 94 300A48 48 0 1 1 190 300M426 300A48 48 0 1 1 330 300A48 48 0 1 1 426 300',
'Szkoła językowa':'M92 100H317V246H213L165 294V246H92ZM350 163H422V304H385V350L331 304H268M155 157H254M155 192H220',
'Kwiaciarnia':'M260 205C100 77 395 35 260 205C411 46 437 333 260 205C429 321 125 380 260 205C123 382 69 84 260 205V364M258 344Q310 267 368 294Q339 353 258 344',
'Joga':'M260 253Q144 148 260 60Q376 148 260 253M260 299Q96 303 88 164Q223 177 260 299Q297 177 432 164Q424 303 260 299M129 341H390',
'Rowery':'M198 260A70 70 0 1 1 58 260A70 70 0 1 1 198 260M462 260A70 70 0 1 1 322 260A70 70 0 1 1 462 260M128 260L213 152H346L260 260H128M260 260L188 106H151M392 260L330 98H373',
'Meble':'M90 182L219 94H420L310 182ZM90 182V324M310 182V324M420 94V250M219 182V249',
'Fotografia':'M89 142H178L213 99H301L338 142H431V318H89ZM338 226A78 78 0 1 1 182 226A78 78 0 1 1 338 226M366 177H392'
}
ART={k:'<path d="'+v+'" fill="none" stroke="INK" stroke-width="14" stroke-linecap="round" stroke-linejoin="round"/>' for k,v in ICONS.items()}

def widget(kind,items):
    if kind=='Noclegi':title,a,b='Policz noclegi','Przyjazd','Wyjazd'
    elif kind in PROFILES:title,a,b=PROFILES[kind][-3:]
    else:return ''
    numeric=kind in ('Meble','Rowery','Szkoła językowa','Joga')
    typ='date' if kind=='Noclegi' else 'number' if numeric else 'text'
    props=' min="0.01" max="100000" step="any"' if numeric else ' maxlength="100"'
    params=''.join(f'<label>{caption}<input type="{typ}"{props} id="brief-{i}"></label>' for i,caption in enumerate((a,b)) if caption)
    choices=''.join(f'<option>{name}</option>' for _,name,_ in items if name)
    field=f'<label>Temat<select id="brief-choice">{choices}</select></label>' if choices else ''
    action='Start / Stop' if kind=='Joga' else 'Przygotuj notatkę'
    return f'''<div class="brief" data-kind="{escape(kind)}"><h3>{title}</h3>
    <div>{field}{params}</div><div id="swatches" aria-hidden="true"></div>
    <button class="cta" id="brief-action" type="button">{action}</button>
    <output id="brief-output" aria-live="polite"></output><small>Wynik pozostaje na tej stronie. Nic nie jest wysyłane.</small></div>'''

CSS="""
.brief{margin:2rem auto 0;background:var(--ink);color:var(--paper);padding:clamp(18px,4vw,48px);border-radius:24px;min-width:0;grid-column:1/-1}
.brief>div{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,190px),1fr));gap:16px;margin-block:16px}
.brief input,.brief select{display:block;width:100%;margin-top:8px;min-width:0;background:var(--paper);color:var(--ink);border:0;border-radius:8px;font:inherit;padding:.7rem}
.brief label{min-width:0}.brief .cta{color:var(--ink);background:var(--accent);border:0;cursor:pointer;white-space:normal}
.brief output{display:block;margin:16px 0;font-size:1.3rem;overflow-wrap:anywhere}
#swatches b{height:36px;border-radius:8px}#swatches:empty{display:none}
"""
JS="""
(() => {
 const panel=document.querySelector('.brief'); if (!panel) return;
 const kind=panel.dataset.kind, find=id=>document.getElementById('brief-'+id);
 const inputs=[find('0'),find('1')].filter(Boolean), out=find('output'), choice=find('choice');
 const swatch=document.getElementById('swatches');
 let timer=0;
 function palette(){
   if(kind!=='Kwiaciarnia'||!choice)return;
   const colors=[['#f5cbdb','#fffcf4','#c4bcfe'],['#ffdf69','#ffbd97','#fb857f'],['#9aba9d','#30644c','#ffefd7']];
   swatch.replaceChildren();
   for(const color of colors[choice.selectedIndex%3]){const b=document.createElement('b');b.style.background=color;swatch.append(b);}
 }
 if(choice)choice.onchange=palette;
 palette();
 find('action').onclick=()=>{
   if(timer){clearInterval(timer);timer=0;out.textContent='Minutnik zatrzymany';return;}
   for(const f of inputs){
     if(!f.value.trim()||!f.checkValidity()){out.textContent='Uzupełnij pole zgodnie z opisem.';f.focus();return;}
   }
   const [x,y]=inputs.map(f=>f.value.trim()), a=Number(x), b=Number(y);
   let result='';
   switch(kind){
     case 'Meble': result=x+' × '+y+' cm · '+(a*b/10000).toLocaleString('pl-PL',{maximumFractionDigits:4})+' m²';break;
     case 'Rowery': result='Czas jazdy bez postojów · '+Math.ceil(60*a/b)+' min';break;
     case 'Szkoła językowa': result=Number.isInteger(a)?(a*b).toLocaleString('pl-PL')+' min nauki w tygodniu':'Wpisz pełną liczbę sesji.';break;
     case 'Noclegi': result=y>x?'Liczba nocy · '+((Date.parse(y)-Date.parse(x))/86400000):'Wyjazd musi być po przyjeździe.';break;
     case 'Joga': {
       if(a>180){out.textContent='Wpisz do 180 minut.';return;}
       const end=Date.now()+a*60000;
       const tick=()=>{const n=Math.ceil((end-Date.now())/1000);out.textContent=n>0?Math.floor(n/60)+':'+String(n%60).padStart(2,'0'):'Koniec praktyki';if(n<=0){clearInterval(timer);timer=0;}};
       timer=setInterval(tick,250);tick();return;
     }
     default: result=inputs.map(f=>f.parentElement.firstChild.textContent+' · '+f.value.trim()).join(' / ');
   }
   out.textContent=(choice?choice.value+' — ':'')+result;
   const msg=document.getElementById('msg');
   if(msg&&!msg.value)msg.value=out.textContent;
 };
})();
"""
