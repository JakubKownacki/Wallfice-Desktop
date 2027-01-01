"""Assemble an offline document from editable content and independent design decisions."""
from __future__ import annotations

from html import escape
import re
from .site_art import design, visuals
from .site_products import entries


def e(value):
    return escape(str(value).strip(),quote=True)


def headline(value):
    sentences = re.split(r'(?<=[.!?])\s+',value,maxsplit=1)
    if len(sentences)==1 and len(value.split())>=4:
        words = value.split()
        i = min(range(1, len(words)), key=lambda n: abs(len(' '.join(words[:n])) - len(value)*.5))
        sentences = [' '.join(words[:i]), ' '.join(words[i:])]
    return sentences


def compose_html(data, palette, email):
    from . import site_intent
    v = design(data,palette)
    index,modifiers=site_intent.composition(data,v)
    pics = [] if index else visuals(data)
    blocks = {}
    cards = entries(data)
    order = list(dict.fromkeys(data.get('_order',())))
    shop = v['sale'] and 'offer' in order and bool(cards)
    brand = e(data['brand'])
    label = e(data['tag'])
    title = '<br><span>'.join(map(e,headline(data['line'])))
    if '<span>' in title:
        title += '</span>'

    def img(i):
        if i>=len(pics):
            return ''
        content,alt = pics[i]
        media = 'png' if content.startswith('iVBORw0KGgo') else 'jpeg'
        attrs = 'loading="lazy"' if i else 'fetchpriority="high"'
        return f'\n<img alt="{e(alt)}" {attrs} src="data:image/{media};base64,{content}">\n'

    if cards:
        products=[]
        for i,(name,desc,price) in enumerate(cards):
            picture = img(i+1) if shop or not data.get('_photos') else ''
            marker = picture or f'<b class="ordinal">{i+1:02d}</b>'
            action = ''
            if shop:
                action = f'<button type="button" class="add" data-item="{i}" aria-label="Dodaj do koszyka · {e(name)}">Dodaj do koszyka <span>＋</span></button>'
            products.append(f'<article id="pozycja-{i+1}">{marker}<h3>{e(name)}</h3><p>{e(desc)}</p><strong>{e(price)}</strong>{action}</article>')
        search = ('<div class="product-search" hidden><label>Szukaj w ofercie <input type="search" placeholder="Nazwa lub opis"></label>'
                  '<span role="status"></span></div>') if shop and len(cards)>6 else ''
        content = f'<h2>{e(data["heading"])}</h2>{search}<div class="items">{"".join(products)}</div>'
        if data.get('_suggested'):
            content='<small class="example">Przykładowa oferta</small>'+content
        if data.get('_prices') and not shop and not data.get('_noform'):
            from .site_layouts import calculator
            content+=calculator(data['_prices'])
        blocks['offer'] = ('Produkty' if shop else 'Przegląd',content)
    if data['about']:
        blocks['story'] = ('O nas',f'<h2>{e(data["storytitle"])}</h2><p>{e(data["about"])}</p>')
    pairs = [(data['faq'+k],data['answer'+k]) for k in ('1','2') if data['faq'+k] and data['answer'+k]]
    if pairs:
        blocks['questions'] = ('Pytania','<h2>Pytania i odpowiedzi</h2>'+''.join(
            f'<details><summary>{e(q)}</summary><p>{e(a)}</p></details>' for q,a in pairs))
    if pics and 'gallery' in order:
        indices=range(1,len(pics)) if len(pics)>1 else (0,)
        blocks['gallery']=('Galeria','<h2>Galeria</h2><div class="items photos">'+''.join(
            '<figure>'+img(i)+'<figcaption>'+e(pics[i][1])+'</figcaption></figure>' for i in indices)+'</div>')
    contacts = []
    if email:
        contacts.append(f'<a href="mailto:{e(email)}">{e(email)}</a>')
    if data['phone']:
        contacts.append(f'<a href="tel:{e(data["phone"].replace(" ",""))}">{e(data["phone"])}</a>')
    contacts.extend(e(data[k]) for k in ('location','hours') if data[k])
    from . import site_tasks
    if data.get('_request') and not data.get('_noform'):
        blocks['zapytanie']=('Formularz',site_tasks.request_block(data,email))
        order.append('zapytanie')
    moved='_contact_at' in data and bool(contacts)
    if contacts:
        blocks['kontakt'] = ('Kontakt',f'<h2>{e(data["contact"])}</h2><div class="contact">{" · ".join(contacts)}</div>')
        order.insert(data.get('_contact_at',len(order)),'kontakt')
    sections = [key for key in order if key in blocks]
    body = ''.join(f'<section id="{key}" class="section"><div class="wrap">{blocks[key][1]}</div></section>\n'
                   for key in sections if moved or key!='kontakt')
    links = ''.join(f'<a href="#{key}">{e(data.get("nav_"+key) or blocks[key][0])}</a>' for key in sections)
    downloads = ''.join(f'<a class="cta" href="{e(data[k])}">{text} ↗</a>'
                        for k,text in (('weburl','Pobierz'),('usburl','Wersja USB')) if data.get(k))
    target = sections[0] if sections else ''
    action = {'offer':site_tasks.offer_action(data,shop),'kontakt':'Skontaktuj się',
              'gallery':'Obejrzyj zdjęcia','story':'Poznaj historię','questions':'Znajdź odpowiedź'}.get(target)
    call = downloads or (f'<a class="cta" href="#{target}">{action} <span>↓</span></a>' if target else '')
    basket = checkout = ''
    from .site_layouts import JS
    script = JS if data.get('_prices') and not shop else ''
    if shop:
        basket = ('<button type="button" id="basket" aria-haspopup="dialog"><svg width="20" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" aria-hidden="true">'
                  '<path d="M4 7h16l1 15H3ZM8 9V6a4 4 0 0 1 8 0v3"/></svg>Koszyk <b aria-live="polite">0</b></button>')
        send = f'<a data-mail="{e(email)}" id="send">Otwórz w poczcie</a>' if email else ''
        checkout = f"""<dialog aria-labelledby="cart-title"><button type="button" id="close" aria-label="Zamknij koszyk">×</button>
<h2 id="cart-title">Koszyk</h2><div id="rows"></div><p id="total" role="status"></p>
<div id="summary" hidden><label>Lista produktów<textarea readonly rows="4"></textarea></label>
<button type="button" class="cta" id="copy">Kopiuj listę</button> {send}
<p id="status" role="status">To lista zakupów. Strona nie przyjmuje płatności ani nie wysyła zamówień.</p></div></dialog>"""
        script = CART
    if 'gallery' in sections:script+=site_intent.GALLERY
    if data.get('_request') and not data.get('_noform'):
        script+='\n'+site_tasks.JS
        if not (data['_request']=='Wiadomość' and target and target!='zapytanie'):
            call='<a class="cta" href="#zapytanie">'+e(data['_request'])+'</a>'
    if data.get('_call') and data.get('phone'):
        call='<a class="cta" href="tel:'+e(data["phone"].replace(" ",""))+'">Zadzwoń</a>'
    nav = f'<nav aria-label="Sekcje">{links}</nav>' if links else ''
    extra = ''
    if len(cards)>=2 and shop and not data.get('_simple'):
        extra = '<div class="strip"><div class="wrap">'+''.join(
            f'<span><i aria-hidden="true">✦</i>{e(x[0])}</span>' for x in cards[:3])+'</div></div>'
    caption = ''
    if pics and v['editorial']:
        caption = f'<figcaption>{e(pics[0][1])}</figcaption>'
    photo = f'<figure>{img(0)}{caption}</figure>' if pics else ''
    if index and cards:
        photo='<div class="directory">'+''.join(f'<a href="#pozycja-{i}"><small>{i:02}</small>{e(row[0])}</a>' for i,row in enumerate(cards[:5],1))+'</div>'
    eyebrow = f'<b class="tag">✳ &nbsp; {label}</b>' if label else ''
    words = ' '.join(x for x,yes in [('mirror',v['mirror']),('stack',v['stack']),('center',v['center']),
             ('arch',v['arch']),('editorial',v['editorial']),('bare',not photo),('shop',shop),('listing',not shop and v['seed']%2==1)] if yes)
    if data.get('_simple'):
        words+=' simple'
    if data.get('_mobile'):
        words+=' touch'
    words+=' '+modifiers
    seo=e(data.get('seo_title') or '') or brand+' · '+e(data['line'])
    description=e(data.get('seo_description') or data['intro'])
    foot = blocks['kontakt'][1] if contacts and not moved else ''
    mark = '<span class="mark" aria-hidden="true">✽</span>'
    if data.get('_logo'):
        logo=e(data['_logo'])
        typ='png' if logo.startswith('iVBOR') else 'jpeg'
        mark=f'<img alt="" class="symbol" src="data:image/{typ};base64,{logo}">'
    end_id='koniec' if moved else 'kontakt'
    page = f"""<!doctype html>
<html lang="pl"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{seo}</title><meta name="description" content="{description}">
<meta property="og:title" content="{seo}"><meta property="og:description" content="{description}">
<link rel="stylesheet" href="style.css"><script defer src="app.js"></script>
</head><body class="{words}">
<header><div class="wrap"><a class="brand" href="#start">{mark}{brand}</a>{nav}{basket}</div></header>
<main><section class="hero" id="start"><div class="wrap">
<div class="intro">{eyebrow}<h1>{title}</h1><p>{e(data['intro'])}</p>{call}</div>
{photo}</div>{extra}</section>
{body}</main>
<footer id="{end_id}"><div class="wrap">{foot}<div class="fine"><strong>{brand}</strong><a href="#start">Na górę ↑</a></div></div></footer>
{checkout}</body></html>"""
    face = 'Georgia, "Times New Roman", serif' if v['serif'] else '"Segoe UI", Arial, sans-serif'
    css = (':root{\n'+''.join('--'+k+':'+v[k]+';\n' for k in ('bg','fg','accent','highlight','panel','rule','button'))+
           f'--font:{face};--radius:{v["radius"]}px;--ratio:{v["ratio"]}%;--size:{v["size"]/16:.3f}rem;\n'+'}\n')
    focus=data.get('_focus_section','')
    if focus in ('offer','story','questions','gallery'):
        css+='#'+focus+'{background:var(--panel);border-block:2px solid var(--highlight)}'
    return {'index.html':page,'style.css':css+CSS+site_tasks.CSS+site_intent.CSS,'app.js':script or "'use strict';\n"}


CART = r"""'use strict';
(() => {
  const find = id => document.getElementById(id);
  const items = [...document.querySelectorAll('.items article')];
  const cart = document.querySelector('dialog[aria-labelledby=cart-title]');
  const basket = find('basket');
  if (!items.length || !cart || !basket) {
    if (basket) basket.hidden = true;
    return;
  }
  const filter = document.querySelector('.product-search');
  if (filter) {
    const input=filter.querySelector('input'), counter=filter.querySelector('span');
    const fold=s=>s.toLocaleLowerCase('pl').normalize('NFD').replace(/[\u0300-\u036f]/g,'').replace(/ł/g,'l');
    const index=items.map(el=>fold(el.querySelector('h3').textContent+' '+el.querySelector('p').textContent));
    const show=()=>{
      const words=fold(input.value.trim()).split(/\s+/);
      let found=0;
      items.forEach((item,i)=>{
        item.hidden=!words.every(word=>index[i].includes(word));
        if (!item.hidden) found++;
      });
      counter.textContent=found ? found+' z '+items.length : 'Brak wyników. Zmień wyszukiwanie.';
    };
    input.addEventListener('input',show);
    filter.hidden=false;
    show();
  }
  const qty = items.map(() => 0);
  const names = items.map(item => item.querySelector('h3').textContent);
  const prices = items.map(item => {
    const m = item.querySelector('strong').textContent.match(/^(\d{1,7})(?:[,.](\d{1,2}))?\s*(?:zł|pln)$/i);
    return m ? Number(m[1])*100 + Number((m[2]||'').padEnd(2,'0')) : null;
  });
  const money = n => (n/100).toLocaleString('pl-PL',{style:'currency',currency:'PLN'});
  const area = cart.querySelector('textarea');
  const initial = find('status').textContent;
  function refresh() {
    const list = [], rows = find('rows');
    rows.replaceChildren();
    let sum = 0, known = true;
    qty.forEach((amount,i) => {
      if (!amount) return;
      const line = document.createElement('div'), label = document.createElement('span');
      label.textContent = names[i] + ' × ' + amount;
      if (prices[i] == null) known = false;
      else {
        sum += prices[i]*amount;
        label.textContent += ' · ' + money(prices[i]*amount);
      }
      list.push(label.textContent);
      line.append(label);
      for (const step of [-1,1]) {
        const button = document.createElement('button');
        button.type = 'button';
        button.textContent = step>0 ? '+' : '−';
        button.setAttribute('aria-label',(step>0?'Dodaj · ':'Odejmij · ')+names[i]);
        button.onclick = () => {
          change(i,step);
          const again = [...rows.querySelectorAll('button')].find(b => b.getAttribute('aria-label') === button.getAttribute('aria-label'));
          (again || find('close')).focus();
        };
        line.append(button);
      }
      rows.append(line);
    });
    const total = find('total');
    total.textContent = !list.length ? 'Twój koszyk jest pusty.' : known ? 'Razem '+money(sum) : 'Brak stałej ceny dla części produktów. Potwierdź kwotę ze sprzedawcą.';
    find('summary').hidden = !list.length;
    find('status').textContent = initial;
    basket.querySelector('b').textContent = qty.reduce((a,b)=>a+b,0);
    area.value = list.join('\n') + (total.textContent ? '\n'+total.textContent : '');
    if (find('send')) find('send').href='mailto:'+find('send').dataset.mail+'?subject=Zapytanie&body='+encodeURIComponent(area.value);
  }
  function change(i,step) {
    qty[i] = Math.max(0, Math.min(99, qty[i]+step));
    refresh();
  }
  items.forEach((item,i) => {
    const button = item.querySelector('.add');
    if (button) button.onclick=()=>{ change(i,1); cart.showModal(); };
  });
  find('copy').onclick = async () => {
    try { await navigator.clipboard.writeText(area.value); find('status').textContent='Skopiowano listę.'; }
    catch { area.focus(); area.select(); find('status').textContent='Lista jest zaznaczona. Naciśnij Ctrl+C, aby ją skopiować.'; }
  };
  basket.onclick = () => cart.showModal();
  find('close').onclick = () => cart.close();
  refresh();
})();
"""


CSS = """
*{box-sizing:border-box}
.product-search{display:flex;flex-wrap:wrap;align-items:center;gap:12px;margin:0 0 24px}
.product-search label{display:flex;flex-wrap:wrap;align-items:center;gap:12px;max-width:100%}
.product-search input{font:inherit;color:inherit;background:var(--panel);border:1px solid var(--rule);border-radius:8px;padding:10px 12px;max-width:100%;min-width:0}
[hidden]{display:none!important}
:root{color-scheme:light}
body{margin:0;background:var(--bg);color:var(--fg);font:17px/1.6 "Segoe UI",Arial,sans-serif;overflow-wrap:anywhere}
h1,h2,h3,p,figure{margin:0}
a,button{color:inherit;text-underline-offset:.2em}
button{border:none;background:none;cursor:pointer;padding:0;font:inherit}
:focus-visible{outline:3px solid currentColor;outline-offset:5px}
img{display:block;width:100%;height:auto;object-fit:cover}
.wrap{width:min(1220px,88%);margin:auto}
header{border-bottom:1px solid var(--rule)}
header .wrap,nav,.brand,#basket,.fine,.strip .wrap,#rows>div,.cta{
  display:flex;align-items:center;justify-content:space-between;gap:clamp(16px,3vw,48px)}
header .wrap{padding:21px 0;font-weight:600;min-height:84px;font-size:.95rem;flex-wrap:wrap;row-gap:14px}
header a,.cta{text-decoration:none}
nav{flex-wrap:wrap;gap:18px 34px}
nav a:hover,.fine a:hover{text-decoration:underline}
.brand{font:700 clamp(1.45rem,2.1vw,2rem)/1.07 var(--font);letter-spacing:-.045em;gap:12px;max-width:60%}
.mark{color:var(--highlight);font:2.7rem/.8 Georgia}
#basket{border:1px solid var(--rule);padding:9px 14px;border-radius:12px;gap:10px;font-weight:600}
#basket b{background:var(--accent);color:var(--button);min-width:25px;border-radius:50%}
.hero>.wrap{display:grid;grid-template-columns:minmax(0,var(--ratio)) minmax(0,1fr);align-items:center;
gap:5%;padding-block:clamp(50px,5.1vw,90px)}
.intro{min-width:0}
.tag,.ordinal{display:block;color:var(--highlight);font-weight:700;text-transform:uppercase;letter-spacing:.13em;font-size:.82rem}
h1,h2,h3{font-family:var(--font);line-height:1.034;letter-spacing:-.047em;text-wrap:balance}
h1{font-size:clamp(2.6rem,min(5.5vw,var(--size)),6rem);margin-block:24px}
h1 span{color:var(--highlight)}
h2{font-size:clamp(2.05rem,3.8vw,3.7rem);margin-bottom:32px}
h3{font-size:clamp(1.45rem,2.1vw,2rem);letter-spacing:-.032em}
p{max-width:58ch;line-height:1.65;text-wrap:pretty}
.intro p{font-size:clamp(1rem,1.3vw,1.22rem);max-width:47ch}
.cta,.add{font-weight:700;background:var(--accent);color:var(--button);border-radius:clamp(6px,var(--radius),18px)}
.cta{display:inline-flex;justify-content:center;gap:18px;margin:27px 12px 0 0;padding:14px 23px;font-size:1rem}
.cta span{font-size:1.3em;line-height:1}
.cta:hover,.add:hover,#basket:hover{box-shadow:0 0 0 2px var(--bg),0 0 0 3px var(--fg)}
figure{position:relative}
figcaption{font-size:.875rem;padding-top:15px;color:var(--highlight)}
.editorial h1{font-style:italic}
.editorial figure img{aspect-ratio:1.04}
.editorial #offer .items{display:block}
.editorial:not(.shop) article{flex-direction:row;align-items:center;gap:24px;padding:20px 0;border-top:1px solid var(--rule)}
.editorial:not(.shop) .ordinal{width:auto;border:0;padding:0;margin:0}
.editorial.shop #offer .items{display:grid}
@media(max-width:600px){.editorial:not(.shop) article{display:grid;gap:10px}}
figure img{border-radius:var(--radius);aspect-ratio:1.3}
.arch figure img{border-radius:50% 50% var(--radius) var(--radius)/21% 21% var(--radius) var(--radius);border:4px solid var(--highlight)}
.mirror:not(.stack) figure{order:-1}
.stack .hero>.wrap,.bare .hero>.wrap{grid-template-columns:100%;gap:38px}
.stack .intro,.bare .intro{display:grid;grid-template-columns:1.5fr 1fr;column-gap:5%;align-items:center;justify-items:start}
.stack .tag,.bare .tag{grid-column:span 2}
.stack h1,.bare h1{grid-row:span 2;margin-bottom:0}
.stack .intro p,.bare .intro p{align-self:end}
.stack .intro .cta,.bare .intro .cta{align-self:start;margin-top:18px}
.stack figure img{aspect-ratio:2.9;border-radius:var(--radius)}
.center .hero .intro{display:block;text-align:center;max-width:910px;margin:auto}
.center h1{margin-bottom:18px}
.center p{margin-inline:auto}
.strip{background:var(--panel);border-block:1px solid var(--rule)}
.strip .wrap{justify-content:space-around;padding-block:21px;font-weight:600;font-size:1rem;gap:12px 24px;flex-wrap:wrap}
.strip i{font-style:normal;color:var(--highlight);margin-right:12px}
.section{padding:clamp(42px,5vw,82px) 0}
.section+.section,footer{border-top:1px solid var(--rule)}
.items{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,290px),1fr));gap:clamp(18px,2.2vw,40px)}
.items img{aspect-ratio:1.42;border-radius:var(--radius)}
article{display:flex;flex-direction:column;align-items:flex-start;gap:13px}
article img{margin-bottom:8px}
article p{font-size:1rem}
article strong{margin-top:auto}
.ordinal{padding-bottom:22px;border-bottom:1px solid var(--rule);width:100%;margin-bottom:10px}
.listing .items{display:block}
.listing article{flex-direction:row;align-items:center;gap:22px;padding:24px 0;border-top:1px solid var(--rule)}
.listing .ordinal{width:auto;border:none;padding:0;margin:0}
.add{display:flex;justify-content:space-between;align-items:center;gap:18px;padding:11px 18px;font-size:1rem}
.add span{font-weight:400;font-size:1.2em}
.estimate{min-width:0;margin:30px 0;padding:16px;border:1px solid var(--rule)}
.estimate label{display:flex;justify-content:space-between;margin-block:10px}
.estimate input{font:inherit;width:80px}
.estimate output{display:block;color:var(--highlight);font-weight:bold}
.estimate button{text-decoration:underline}
details{border-top:1px solid var(--rule);padding:18px 0}
summary{font-weight:700;cursor:pointer}
details p{padding:12px 0}
.fine{padding-block:30px}
footer .wrap:has(h2){padding-top:48px}
.contact{margin-bottom:28px}
dialog{background:var(--bg);color:var(--fg);width:min(490px,93vw);padding:28px;border:none;border-radius:18px}
dialog::backdrop{background:#090806ac}
#close{float:right;font-size:2rem;width:42px}
dialog h2{font-size:2.1rem;margin:10px 0 25px}
#rows>div{padding-block:14px;border-top:1px solid var(--rule);gap:8px}
#rows span{margin-right:auto}
#rows button{min-width:40px;border:1px solid var(--rule);font-size:1.5rem;border-radius:8px}
#total{margin-block:16px;font-weight:bold}
textarea{width:100%;background:var(--panel);color:var(--fg);border:1px solid var(--rule);padding:12px;font:inherit}
dialog .cta{margin-top:8px}
#status{font-size:.875rem;margin-top:20px}
body{overflow-wrap:anywhere}
.photos{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,250px),1fr));gap:22px}
.photos figure{margin:0;max-width:100%}
.photos img{width:100%;aspect-ratio:1.55;object-fit:cover}
.photos figure:only-child img{aspect-ratio:2}
.photos figcaption{margin-top:10px;font-size:.95rem;line-height:1.45}
.simple .mark,.simple .tag,.simple .ordinal{display:none}
.simple .section{padding-block:42px}
.simple figure img,.simple article,.simple .cta{border-radius:6px}
.simple h1{font-size:clamp(2rem,4.6vw,4.1rem);letter-spacing:-.035em}
@media(max-width:850px){
  .touch .wrap{width:min(92%,640px)}
  .touch nav{width:100%;justify-content:flex-start;gap:8px 18px;flex-wrap:wrap}
  .touch :is(button,.cta,nav a,input){min-height:48px;display:inline-flex;align-items:center;justify-content:center}
  .touch :is(.cta,.add){width:100%;padding-inline:10px}
  .touch :is(p,label,input){font-size:1.0625rem;line-height:1.6}
  .touch .items{display:grid;grid-template-columns:minmax(0,1fr);gap:22px}
  .touch .items article{min-width:0}
  .touch .hero>.wrap{padding:28px 0;gap:22px}
  .touch .hero h1{font-size:clamp(2rem,8vw,3.8rem);line-height:1.12}
  .touch figure img{aspect-ratio:1.25}
  .touch dialog{max-width:96vw;padding:20px}
  .touch .strip{display:none}
}
@media(max-width:850px){
  .wrap{width:90%}
  header .wrap{min-height:68px;padding-block:15px}
  .shop nav{order:3;justify-content:center;flex-basis:100%}
  nav{font-size:.88rem;gap:14px}
  .hero>.wrap,.stack .hero>.wrap,.bare .hero>.wrap{grid-template-columns:100%;gap:30px;padding:38px 0}
  .stack .intro,.bare .intro{display:block}
  h1,.stack h1,.bare h1{font-size:clamp(2.15rem,9.3vw,4.6rem);margin-block:17px}
  .intro p{font-size:1.02rem}
  .mirror:not(.stack) figure{order:0}
  figure img,.stack figure img{aspect-ratio:1.46}
  .strip .wrap{padding-block:16px;font-size:.86rem}
  .listing article{flex-wrap:wrap}
  #basket{gap:7px;padding:7px 10px;font-size:.92rem}
  .brand{gap:8px;max-width:100%}
  .shop .brand{max-width:calc(100% - 135px)}
  .mark{font-size:1.9rem}
  .section{padding:40px 0}
  .items{gap:34px}
  .items>article:only-child{max-width:520px}
}
@media(max-width:550px){
  .strip .wrap{display:grid;gap:7px;justify-content:start}
  .shop .brand{font-size:1.21rem;gap:5px}
  .shop .mark{font-size:1.4rem}
  #basket svg{display:none}
  .shop .brand{max-width:calc(100% - 116px)}
  .cta{margin-top:22px}
  .listing article{display:grid;gap:10px}
}
"""
