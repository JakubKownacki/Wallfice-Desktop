"""Semantic variants shared by the visual editor and standalone HTML export."""
from decimal import Decimal
from html import escape
import re

LAYOUTS = {'Strona aplikacji':'app','Klasyczny':'split','Odwrócony':'mirror','Magazyn':'mag','Plakat':'poster',
           'Karta menu':'menu','Galeria prac':'portfolio','Program wydarzenia':'schedule',
           'Czytelnia':'editorial','Katalog z kalkulatorem':'catalog'}
AUTO = {'Aplikacja':'app','Książka':'editorial','Portfolio':'portfolio','Pracownia':'mirror',
        'Wydarzenie':'schedule','Restauracja':'menu','Kawiarnia':'menu','Noclegi':'mag'}


from .site_profiles import AUTO as business_layouts
AUTO.update(business_layouts)

def resolve(data):
    fallback = 'catalog' if data.get('_prices') and data.get('_style') not in ('Restauracja','Kawiarnia') else AUTO.get(data.get('_style'),'split')
    return LAYOUTS.get(data.get('_layout'),fallback)


def offer(layout, items, fallback):
    if not items:
        return ''
    if layout=='menu':
        return '<dl class="dishes">'+''.join(f'<div><dt>{name}</dt><dd>{desc}</dd></div>' for _,name,desc in items)+'</dl>'
    if layout=='schedule':
        return '<ol class="timeline">'+''.join(f'<li><h3>{name}</h3><p>{desc}</p></li>' for _,name,desc in items)+'</ol>'
    if layout=='portfolio':
        return '<div class="exhibit">'+''.join(f'<details><summary><span>0{i}</span> {name}</summary><p>{desc}</p></details>' for i,name,desc in items)+'</div>'
    if layout=='editorial':
        return '<div class="chapters">'+''.join(f'<article><h3>{name}</h3><p>{desc}</p></article>' for _,name,desc in items)+'</div>'
    return '<div class="grid">'+fallback+'</div>'


def calculator(prices):
    fields=[]
    for i,(name,raw) in enumerate(prices.items()):
        m=re.fullmatch(r'(\d{1,7}(?:[.,]\d{1,2})?)\s*(?:zł|pln)',str(raw).strip(),re.I)
        # Exclude incomplete ranges, unspecified currencies and "from" prices.
        if not m or len(fields)>=200:
            continue
        cents=int(Decimal(m[1].replace(',','.'))*100)
        fields.append(f'<label>{escape(str(name))}<input name="qty{i}" type="number" min="0" max="9999" step="1" value="0" data-grosze="{cents}"></label>')
    if not fields:
        return ''
    return ('<fieldset class="estimate" hidden><legend>Policz wartość</legend>'
            '<p>Wpisz ilości dla pozycji ze stałą ceną w złotych. Obliczenie odbywa się na tym urządzeniu.</p>'
            +''.join(fields)+'<output aria-live="polite"></output><button type="button">Wyzeruj</button></fieldset>')


def masthead(layout, t, art, button, event):
    intro=f'<small class="tag">{t["tag"]}</small>\n<h1>{t["line"]}</h1>'
    action=f'<p>{t["intro"]}</p>{button}{event}'
    image=f'<div class="art">{art}</div>'
    if layout=='app':
        return f'<div class="lead">{intro}{action}</div>{image}'
    if layout=='portfolio':
        return f'<div class="folio-title">{intro}</div><div class="showcase">{image}<div>{action}</div></div>'
    if layout=='schedule':
        return f'<div class="lead">{intro}{action}</div><aside class="ticket" aria-label="Informacje o wydarzeniu">{image}<strong>{t["hours"]}</strong><span>{t["location"]}</span></aside>'
    if layout=='menu':
        return f'<div class="menu-title">{intro}{action}</div>{image}'
    if layout=='editorial':
        return f'<div class="jacket">{image}</div><div class="lead">{intro}{action}</div>'
    if layout=='catalog':
        return f'<div class="price-lead">{intro}{action}</div>'
    return f'<div class="lead">{intro}{action}</div>{image}'


CSS="""
.menu .hero{background:var(--paper);color:var(--ink);border-block:3px double;justify-content:center;text-align:center;padding-block:4vw}
.menu .menu-title{max-width:740px}.menu .hero .art{width:min(27%,285px)}
.menu .tag{justify-content:center;color:inherit}.menu .tag:before{display:none}
.menu .menu-title p{margin-inline:auto}.menu #offer{max-width:1120px;margin:auto;padding-inline:6vw}
.menu #offer h2{text-align:center}.dishes>div{border-top:1px dashed;padding:26px 0;display:grid;grid-template-columns:1fr 1.6fr;gap:18px}
.dishes dt{font:normal clamp(27px,3vw,48px)/1.08 Georgia,serif}.dishes dd{margin:0}
.portfolio .hero{display:block}.portfolio .folio-title{max-width:1020px}
.portfolio h1{font-size:clamp(44px,7vw,114px);font-weight:760}
.showcase{display:grid;grid-template-columns:1.55fr 1fr;gap:6vw;align-items:end}
.showcase .art{width:100%;max-width:none}.showcase .art>*{border-radius:16px;aspect-ratio:1.7;object-fit:cover}
.exhibit summary{font-size:clamp(28px,4.2vw,58px);letter-spacing:-.025em}.exhibit summary span{font-size:.46em;vertical-align:top}
.exhibit p{font-size:1.16em}.portfolio .photos{grid-template-columns:2fr 1fr}
.schedule .hero{background:var(--accent);color:var(--ink);gap:8vw}
.schedule .tag{color:inherit}.schedule .cta{color:var(--paper);background:var(--ink);border-radius:6px}
.ticket{display:grid;gap:10px;width:min(355px,42%);padding:24px;color:var(--paper);background:var(--ink);border-radius:22px}
.ticket .art{width:100%}.ticket strong:not(:empty){border-top:2px dashed;padding-top:18px;font-size:1.38em}
.ticket :empty:not(svg *){display:none}
.timeline{list-style:none;padding-left:22px;border-left:2px solid}.timeline li{position:relative;padding-left:18px}
.timeline li:before{content:"";position:absolute;top:.5em;left:-32px;width:18px;height:18px;border:1px solid;border-radius:50%;background:var(--accent)}
.editorial .hero{background:var(--paper);color:var(--ink);justify-content:center;gap:9vw}
.editorial .tag{color:inherit}.jacket{width:32%;background:var(--ink);padding:11% 1%;box-shadow:10px 12px 0 var(--accent)}
.jacket .art{width:100%}.jacket img{border-radius:0}.chapters{columns:2;column-gap:5vw}.chapters article{break-inside:avoid}
.catalog .hero{display:block;background:var(--accent);color:var(--ink);padding-block:3vw}
.catalog .tag{color:inherit}.catalog .cta{background:var(--ink);color:var(--paper)}
.estimate{min-width:0;margin:38px 0 0;padding:24px;border:1px solid;border-radius:16px}
.estimate legend{padding-inline:10px;font-size:1.5em;font-weight:650}
.estimate label{display:flex;align-items:center;justify-content:space-between;gap:1em;padding-block:8px}
.estimate input{background:var(--paper);color:var(--ink);font:inherit;padding:5px;width:6em;border:1px solid;border-radius:6px}
.estimate output{display:block;font-weight:650;font-size:1.4em;background:var(--accent);padding:14px;margin:12px 0}
.estimate button{text-decoration:underline}
@media(max-width:730px){
 .menu .hero,.schedule .hero,.editorial .hero{align-items:center;padding-block:36px}
 .menu .hero .art{width:min(54%,190px)}.showcase,.dishes>div,.portfolio .photos{grid-template-columns:1fr}
 .ticket{width:100%}.ticket .art{max-width:175px;margin:auto}.jacket{width:56%}.chapters{columns:1}
}
"""

JS="""
document.querySelectorAll('.estimate').forEach(box=>{
  const inputs = [...box.querySelectorAll('input[data-grosze]')];
  const output = box.querySelector('output');
  const zloty = new Intl.NumberFormat('pl-PL',{style:'currency',currency:'PLN'});
  function calculate(){
    const valid = inputs.every(i=>i.value==='' || (i.validity.valid && Number.isInteger(i.valueAsNumber)));
    const cents = inputs.reduce((sum,i)=>sum + Number(i.dataset.grosze)*Number(i.value),0);
    output.textContent = valid && Number.isSafeInteger(cents) ? 'Razem   '+zloty.format(cents/100) : 'Podaj całkowite ilości od 0 do 9999.';
  }
  box.addEventListener('input',calculate);
  box.querySelector('button').onclick=()=>{inputs.forEach(i=>i.value=0);calculate();inputs[0].focus();};
  box.hidden=false;
  calculate();
});
"""

CSS+='''
.app .hero{background:radial-gradient(ellipse at 87% 45%,color-mix(in srgb,var(--accent) 23%,var(--ink)),var(--ink) 65%);gap:5%;padding-block:clamp(54px,8vw,130px)}
.app .lead{width:49%;max-width:680px}.app h1{font-size:clamp(2.4rem,4.7vw,5.1rem);letter-spacing:-.05em;line-height:1.04}
.app .art{width:46%;flex:none;aspect-ratio:auto;overflow:visible;border-radius:20px;transform:none}
.app .art img{border-radius:18px;object-fit:contain;display:block;width:100%;height:auto}
.app .cta{display:inline-flex;align-items:center;margin:8px 8px 0 0;padding:14px 22px;border-radius:12px}
.app .alt-download{background:none;color:var(--paper);border:1px solid currentColor}
.app .screen{border-radius:16px;box-shadow:0 40px 90px #0004;background:var(--paper);color:var(--ink);padding:clamp(15px,2.4vw,36px);text-align:left}
.app .screen b{font-size:1.4rem;letter-spacing:-.04em}.app .screen b:before{content:'✦';padding-right:12px}
.app .screen details{border-radius:12px;background:white;padding:13px 18px;margin-top:12px}
.app .screen summary{cursor:pointer;font-weight:650}.app .screen p{font-size:1rem;margin:10px 0 0;color:inherit}
.app #offer article{border-radius:20px;background:white;padding:30px;box-shadow:0 4px 24px #0000000a}
@media(max-width:850px){.app .hero{flex-direction:column;gap:40px}.app .lead,.app .art{width:100%;max-width:none}.app .cta{justify-content:center}}
'''
