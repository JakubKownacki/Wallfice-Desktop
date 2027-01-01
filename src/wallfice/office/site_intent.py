"""Plan sections from subject, audience and task. No HTML or saved layouts in the vocabulary."""
import re
from .site_products import set_rows,entries
from .site_art import HUES

# Topic, label, lead, editorial introduction, heading, editable suggestions.
LEXICON=(
 ('kancelari|prawnik','Kancelaria prawna','Od czego zacząć swoją sprawę?','Wybierz obszar sprawy. Na pierwszą rozmowę przygotuj daty i związane z nią dokumenty.','Obszary praktyki','Umowy|Jakie zobowiązania wynikają z podpisanej umowy?\nPrawo rodzinne|Jak uporządkować sprawy rodzinne i majątkowe?\nPrawo pracy|Co warto sprawdzić przed podpisaniem wypowiedzenia?'),
 ('pensjonat|pokoj\\w* goscinn','Pensjonat','Znajdź miejsce na odpoczynek','Wyjazd we dwoje czy z rodziną? Porównaj propozycje pokoi i zapytaj o wolny termin.','Pokoje','Pokój dla dwojga|Spokojna przestrzeń na krótki wypad.\nPokój rodzinny|Więcej miejsca na wspólny pobyt.\nStudio|Osobne miejsce do pracy lub lektury.'),
 ('budowlan|budow[ya] dom','Pracownia budowlana','Od planu do własnego domu','Zobacz przykłady prac. Do wstępnej wyceny przyda się metraż i opis tego, co chcesz zmienić.','Realizacje','Budowa domu|Od wykopu i fundamentów po konstrukcję dachu.\nPrzebudowa poddasza|Nowe miejsce do pracy pod skosami.\nRemont mieszkania|Nowy podział przestrzeni i wykończenie wnętrz.'),
 ('szkol\\w* jezyk|kurs\\w* jezyk','Szkoła językowa','Zacznij od rozmowy','Wybierz grupę i zastanów się, w jakich sytuacjach chcesz swobodniej mówić.','Kursy','Dzieci|Pierwsze słowa w grach, piosenkach i opowieściach.\nMłodzież|Rozmowy z rówieśnikami i przygotowanie do egzaminów.\nDorośli|Od zamówienia kawy w podróży po rozmowę o pracę.'),
 ('fotograf\\w* slubn','Fotografia ślubna','Wasz dzień w kadrach','Przygotowania, pierwsze spojrzenie i parkiet po zmroku. Które chwile chcecie zatrzymać?','Historie ślubne','Przygotowania|Drobne gesty i detale tuż przed ceremonią.\nReportaż|Przysięga, bliscy i wspólna zabawa.\nPlener|Czas tylko dla was, z dala od gości.'),
 ('festiwal\\w* muzycz','Festiwal muzyczny','Jedna scena, wiele brzmień','Zobacz kolejność występów i zaplanuj wieczór od pierwszego dźwięku aż po finał.','Program','17.00 · Otwarcie|Kameralny koncert akustyczny.\n19.00 · Scena główna|Gitary i żywa perkusja.\n22.00 · Finał|Elektroniczny set na zakończenie.'),
 ('aplikacj\\w* (?:komputerow|desktop)','Aplikacja komputerowa','Od pomysłu do gotowego pliku','Poznaj kolejne etapy pracy z projektem.','Możliwości','Zacznij|Utwórz projekt lub wybierz plik z dysku.\nEdytuj|Dopasuj zawartość w edytorze.\nZapisz|Wybierz format wyniku.'),
)
def develop(d,s,named,offered):
    a=d['_art']
    for pattern,name,title,intro,heading,examples in LEXICON:
        if not re.search(pattern,s):continue
        if not named and not a['media']:d['brand']=name
        d.update(tag=name,heading=heading)
        if not d['_ai']:
            d.update(line=title,intro=intro)
            if not offered and not d.get('_prices') and 'bez oferty' not in s:
                d=set_rows(d,[(*r.split('|'),'') for r in examples.splitlines()])
                d['_suggested']=True
        if 'pensjonat' in s and 'gorach' in s and not d.get('_photos'):
            a['media']=[7,9]
            d.update(tag='Pensjonat w górach')
        break
    if 'ceramiczn' in s and not offered and not named and not d.get('_prices') and not d['_ai']:
        d.update(brand='Pracownia ceramiki',tag='Ceramika',line='Z gliny na Twój stół',intro='Zobacz, jak kształt i szkliwo zmieniają przedmioty codziennego użytku.',heading='Kolekcja')
        if not d.get('_photos'):a['media']=[8]
        if 'bez oferty' not in s:
            d=set_rows(d,[('Kubki','Do porannej kawy.',''),('Miski','Do wspólnych posiłków.',''),('Wazony','Na pojedynczą gałązkę lub bukiet.','')])
            d['_suggested']=True
    if d.get('_gallery_wanted') and (a['media'] or d.get('_photos')) and 'gallery' not in d['_order']:d['_order'].append('gallery')
    if offered and not a['media'] and not d['_ai'] and not d.get('_suggested') and not a['shop'] and d['tag']=='Poznaj projekt':
        d.update(tag='Oferta',heading='Co wybierasz?',nav_offer='Oferta',intro=' · '.join(x[0] for x in offered[:4]))
        if len(offered)>1:d['line']='Wybierz coś dla siebie'
    if 'kontakt' in s and 'bez kontakt' not in s and not any(d.get(k) for k in ('phone','_mail')) and 'bez formularza' not in s:
        d.setdefault('_request','Wiadomość')
    if 'rezerwac' not in s and 'pensjonat' in s and 'bez formularza' not in s:
        d.setdefault('_request','Zapytaj o dostępność')
    if 'menu' in s and re.search('kawiarn|restaurac',s) and not offered:
        d.update(heading='Menu',nav_offer='Menu',_suggested=True)
    if d.get('_noform') or re.search(r'\b(?:bez|nie (?:dodawaj|chce|pokazuj)) (?:zadnego )?formularz',s):
        d.pop('_request',None)
        d['_noform']=True
    if re.search(r'szkol\w* jezyk|kurs\w* jezyk',s):
        if (d.get('_suggested') and not offered and re.search(r'dla (?:osob )?doroslych',s)
                and not re.search('dzieci|mlodzie|nastolat',s)):
            d=set_rows(d,[('W pracy','Przećwicz rozmowę z klientem i spotkanie z zespołem.',''),
                          ('W podróży','Zapytaj o drogę, zarezerwuj nocleg i zamów posiłek.',''),
                          ('Na co dzień','Opowiedz o sobie i swobodniej prowadź rozmowę.','')])
            d.update(heading='Język dla dorosłych',intro='Gdzie najczęściej brakuje Ci słów? Wybierz sytuację, którą chcesz przećwiczyć.')
        if d.get('_request') and re.search(r'zapis\w* na kurs|formularz\w* zapis',s):
            d['_request']='Zapytaj o kurs'
    order=d['_order']
    if (re.search(r'\bfaq\b|pytan',s) and not re.search(r'bez (?:faq|pytan)|nie dodawaj (?:faq|pytan)',s)
            and 'questions' not in order):
        # Answers describe existing content and the actual offline form.
        if d.get('hours'):
            d.update(faq1='Kiedy jest otwarte?',answer1=d['hours'])
        elif d.get('_request'):
            d.update(faq1='Jak wysłać zapytanie?',answer1='Wypełnij formularz poniżej. Skopiuj przygotowaną wiadomość i wyślij ją samodzielnie.')
        elif entries(d) and 'offer' in order:
            d.update(faq1='Co znajdę w ofercie?',answer1=', '.join(row[0] for row in entries(d)[:3])+'.')
        if d.get('faq1'):
            order.append('questions')
    if re.search(r'bez (?:zdjec|fotografii|ilustracji|grafik)|tylko tekst',s):
        a['media']=[]
        if 'gallery' in order and not d.get('_photos'):
            order.remove('gallery')
    if re.search('portfolio|zdjec|fotograf',s) and 'gallery' in order and not a['shop']:
        order.remove('gallery');order.insert(0,'gallery')
    if not any(k in s for k in HUES):
        for pat,hue in [('kancelari',162),('napraw|mechanik',211),('budow',26),('jezyk',209),('pensjonat',171),('aplikacj',220)]:
            if re.search(pat,s):a['hue']=hue;break
    if not re.search('jasn|ciem|czarn|bial|nocn|mrocz|pastel|kremow|neon',s) and not a['media']:
        a['dark']=bool(re.search('napraw|mechanik|programist',s))
    if re.search('kancelari|pensjonat|slubn',s) and not re.search('nowoczes|bezszeryf',s):a['serif']=True
    if not a['rhythm'] and re.search('krajobraz|portfolio|widok|scen|festiwal',s):a['rhythm']='panorama'
    if re.search('harmonogram|program imprez|plan dnia|terminarz',s):d.update(_timeline=True,nav_offer='Program')
    if 'kurs' in s and 'grup' in s:d.update(_audience=True,nav_offer='Grupy')
    if re.search('aplikacj|oprogramowani',s) and 'pobier' in s:d['_download_expected']=True
    # In a text-heavy brief, use the index of real links as a visual focal point.
    if not (a['media'] or d.get('_photos') or a['plain']) and len(entries(d))>1:d['_index']=True
    return d

def composition(d,v):
    alt=int(d.get('_variation',0))
    index=d.get('_index') and not (d.get('_photos') or d['_art']['media'] or d.get('_simple')) and 'offer' in d['_order'] and alt%2==0
    if v is None:return bool(index),''
    flags=['agenda' if d.get('_timeline') else '', 'segments' if d.get('_audience') else '',
           'feature-index' if index else '', 'panoramic' if v['stack'] else '',
           'editor' if alt%2 else '']
    return bool(index),' '.join(x for x in flags if x)

CSS="""
nav a[aria-current]{text-decoration:underline;text-decoration-thickness:2px}
.example{display:inline-block;font-size:.95rem;margin-bottom:12px;color:var(--highlight)}
.directory{display:grid;align-content:center;min-width:0}
.directory a{display:flex;align-items:baseline;gap:18px;border-top:1px solid var(--rule);padding:22px 4px;font:clamp(1.34rem,2.4vw,2.7rem)/1.15 var(--font);text-decoration:none}
.directory small{font:600 .85rem Arial;color:var(--highlight)}
.directory a:after{content:'↓';margin-left:auto}
.directory a:hover,.directory a:focus-visible{color:var(--highlight)}
.section:target,article:target{scroll-margin:20px}
article:target{outline:2px solid currentColor;outline-offset:7px}
.agenda .items:not(.photos){grid-template-columns:1fr}
.agenda .items article{display:grid;grid-template-columns:auto minmax(0,1fr);column-gap:22px;border-top:1px solid var(--rule);padding-block:20px}
.agenda article p{grid-column:2}.segments .items article{background:var(--panel);padding:22px;border-radius:var(--radius)}
@media(min-width:850px){
.editor #offer>.wrap{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,2fr);gap:22px}
.editor #offer>.wrap>*{grid-column:2}.editor #offer>.wrap>h2{grid-column:1;grid-row:1/4;position:sticky;top:24px;align-self:start}
.editor #offer .items{display:flex;flex-direction:column;gap:25px}
.editor #offer article{display:grid;grid-template-columns:minmax(0,30%) minmax(0,1fr);gap:12px 24px;padding-top:24px;border-top:1px solid var(--rule)}
.editor #offer article>*{grid-column:2}.editor #offer article>:first-child{grid-column:1;grid-row:1/5}
.editor .photos figure:first-child{grid-column:span 2}
.panoramic:not(.editor) figure img{aspect-ratio:2.55;object-position:center}
.segments:not(.editor) .items:not(.photos){display:grid;grid-template-columns:repeat(3,minmax(0,1fr))}
.segments:not(.editor) article{display:flex;flex-direction:column;align-items:flex-start}
}
@media(prefers-reduced-motion:no-preference){
.cta,.add,.directory a{transition:transform .18s ease,filter .18s ease}
.cta:hover,.add:hover,.directory a:hover{transform:translateY(-2px);filter:brightness(.92)}
}
@media(prefers-reduced-motion:reduce){*{scroll-behavior:auto!important;transition:none!important;animation:none!important}}
@media print{.cta,nav,form,#basket,.directory{display:none!important}article,figure{break-inside:avoid}}
"""

GALLERY="""
;(() => {
 const images = [...document.querySelectorAll('.photos img')];
 if (!images.length || !window.HTMLDialogElement) return;
 const zoom = document.createElement('dialog');
 zoom.className = 'zoom';
 zoom.setAttribute('aria-label','Powiększenie zdjęcia');
 const close=document.createElement('button'), photo=document.createElement('img'), note=document.createElement('p');
 close.textContent='Zamknij ×'; close.onclick=()=>zoom.close();
 photo.src=images[0].src;photo.alt=images[0].alt;zoom.append(close,photo,note);document.body.append(zoom);
 let current=0;
 function show(i){
  current=(i+images.length)%images.length;
  const pic=images[current]; photo.src=pic.src; photo.alt=pic.alt;
  note.textContent=(current+1)+' / '+images.length+'   '+pic.alt;
 }
 if(images.length>1){
  for(const [step,name] of [[-1,'Poprzednie'],[1,'Następne']]){
   const b=document.createElement('button');b.textContent=name;b.onclick=()=>show(current+step);zoom.append(b);
  }
  zoom.onkeydown=e=>{if(e.key==='ArrowRight')show(current+1);if(e.key==='ArrowLeft')show(current-1)};
 }
 images.forEach((pic,i)=>{
  const b=document.createElement('button');b.className='enlarge';
  b.setAttribute('aria-label','Powiększ · '+pic.alt);
  pic.replaceWith(b);b.append(pic);b.onclick=()=>{show(i);zoom.showModal()};
 });
})();
"""
CSS+="""
.zoom{width:min(94vw,960px);padding:16px}
.zoom img{max-height:64vh;object-fit:contain}
.zoom button{min-height:44px;padding-inline:12px;text-decoration:underline}
.enlarge{display:block;width:100%;cursor:zoom-in}
@media(max-width:620px){.directory{display:none}.feature-index .hero>.wrap{display:block}.segments .items article{margin-block:9px}}
"""
