"""Small offline visual index and compositional controls shared by Qt and HTML."""
from __future__ import annotations

import base64
import colorsys
import hashlib
import math
import re
from collections import Counter
from functools import lru_cache
from pathlib import Path

from .intent import clean

# Captions, subject annotations, hue and observable details of the bundled photos.
# No page structure is stored with a subject. Each photo can also be used independently.
PHOTOS = (
    ('piernik pierniki piernikami pierników pierniczki pierniczków pierniczkami piernikowych piernikowy gingerbread',
     'Pierniki', 'Pierniki z lukrem, cynamonem i plastrami pomarańczy', 26, 'zapach cynamonu'),
    ('pierniki gwiazdy gwiazdki śnieżynki lukier', 'Lukrowane gwiazdki',
     'Delikatne nitki lukru układają się w płatki śniegu.', 33, 'biały lukier'),
    ('pierniki ludzik ludziki piernikowe', 'Piernikowe ludziki',
     'Dwa uśmiechy, kokardka i rząd cukrowych guzików.', 24, 'słodkie detale'),
    ('pierniki pudełko prezent zestaw', 'Pudełko na prezent',
     'Serca i gwiazdki w pudełku z czerwoną kokardą.', 17, 'na prezent'),
    ('kawa kawy kawą kawiarni kawiarnia espresso cappuccino cafe coffee kawiarnię palarnia',
     'Kawa', 'Filiżanka kawy z mleczną rozetą w porannym świetle', 23, 'chwila przy kawie'),
    ('kwiatami kwiaty bukiet bukiety kwiaciarni kwiaciarnia kwiaty florystyka florystki kwiatów piwonie',
     'Kwiaty', 'Bukiet różowych i bordowych piwonii', 343, 'płatki piwonii'),
    ('pizza pizzeria pizzerii pizzą pizzy neapolitańska', 'Pizza',
     'Pizza z pomidorami, bazylią i mozzarellą', 12, 'listki bazylii'),
    ('gór góry górska górski tatry tatr górskich krajobraz krajobrazu pejzaże wyprawy trekking',
     'Góry', 'Warstwy skalistych szczytów i mgła nad górskim stawem', 209, 'pierwsze światło'),
    ('ceramika ceramiki ceramikę glina gliny ceramice garncarstwo kubki kubków kamionka',
     'Ceramika', 'Ceramiczne kubki z jasnym nakrapianym szkliwem', 30, 'faktura gliny'),
    ('domek domki domku domków noclegi noclegami noclegów drewnianych lesie chatka agroturystyka',
     'Domki', 'Drewniany dom z rozświetlonym oknem wśród drzew', 155, 'cisza lasu'),
    ('fotograf fotografia fotografa fotograficzne fotografii fotograficznego zdjęcia aparat fotograficzny sesje',
     'Fotografia', 'Aparat z obiektywem na ciemnym tle', 215, 'światło i cień'),
    ('koncerty koncert festiwal festiwalu muzyczny muzycznego zespół zespołu rockowy rockowego trasa koncertowa',
     'Muzyka', 'Scena w smugach fioletowego światła', 285, 'światła sceny'),
    ('piekarnia piekarni pieczywo pieczywa chleb chleba chleby zakwasie',
     'Pieczywo', 'Chrupiące bochenki chleba na drewnianej desce', 36, 'chrupiąca skórka'),
)
ASSETS = Path(__file__).resolve().parents[1] / 'resources' / 'studio'
TOPICS = {i: p[0] for i,p in enumerate(PHOTOS)}  # photo id -> training terms
for child in (1, 2, 3):
    TOPICS.pop(child)


def _features(word):
    word = '^' + word + '$'
    return Counter(word[i:i+n] for n in (3, 4) for i in range(len(word)-n+1))


@lru_cache(maxsize=1)
def _train():
    """Fit a character n-gram nearest-neighbour index. No large runtime or network."""
    rows = [(idx, _features(token)) for idx, tags in TOPICS.items() for token in clean(tags).split()]
    freq = Counter(f for _, vec in rows for f in vec)
    weights = {k: 1 + math.log((len(rows)+1)/(v+1)) for k, v in freq.items()}

    def vector(v):
        features = {k: weights.get(k, 4) * n for k,n in v.items()}
        norm = math.sqrt(sum(x*x for x in features.values())) or 1
        return {k:x/norm for k,x in features.items()}
    return vector, [(idx, vector(vec)) for idx, vec in rows]


@lru_cache(maxsize=256)
def match(text):
    """Rank distinct query terms. Abstain on weak matches instead of a stock icon."""
    vector, rows = _train()
    scores = Counter()
    for word in set(re.findall(r'[a-z]{3,}', clean(text))):
        x = vector(_features(word))
        score, idx = max((sum(v*x.get(k, 0) for k,v in y.items()), i) for i,y in rows)
        if score > .65:
            scores[idx] += score**3 * (0.74 if idx==10 else 1)
    return scores.most_common(1)[0][0] if scores else None


@lru_cache(maxsize=16)
def photo(idx):
    if type(idx) is not int or not 0 <= idx < len(PHOTOS):
        return None
    path = ASSETS / f'photo-{idx:02d}.jpg'
    if path.is_file():
        return base64.b64encode(path.read_bytes()).decode('ascii'), PHOTOS[idx][2]


def images(data):
    ids = data.get('_art', {}).get('media', [])
    # Explicitly attached photos always win, including on a later edit.
    return data.get('_photos') or [p for i in ids[:4] if (p := photo(i))]


def seed(text):
    return int.from_bytes(hashlib.sha256(text.encode()).digest()[:4], 'big')


def tint(hue, light, saturation):
    rgb = colorsys.hls_to_rgb((hue % 360)/360, light, saturation)
    return '#' + ''.join(f'{round(x*255):02x}' for x in rgb)


HUES = {'braz':24, 'karmel':31, 'czekolad':21, 'cynamon':26, 'rudy':18, 'zlot':39,
        'pomaranczow':25, 'czerw':354, 'bordow':346, 'rozow':330, 'zielon':147,
        'lawend':263, 'fiolet':270, 'purpur':295, 'niebies':212, 'blekit':207,
        'kobalt':232, 'granat':223, 'morski':178, 'turkus':173, 'zolt':46, 'oliwk':64}


def direction(text, answer, media, shop, style):
    s = clean(text)
    idx = media[0] if media else None
    value = seed(text)
    hue = next((h for word,h in HUES.items() if word in s), None)
    if hue is None:
        hue = PHOTOS[idx][3] if idx is not None else next(
            (h for word,h in HUES.items() if word in clean(answer.get('kolor',''))), value % 360)
    model_hue = next((h for word,h in HUES.items() if word in clean(answer.get('kolor',''))),None)
    if idx is not None and model_hue is not None and not any(k in s for k in HUES):
        offset = (model_hue - hue + 180) % 360 - 180
        hue = (hue + max(-9,min(9,round(offset*.22))))%360
    serif = bool(re.search(r'klasycz|elegan|retro|vintage|magazyn|przytul|romant|ciastecz|rustyk|luksus',s))
    serif |= idx in (0,4,5,6,7,8,9,12) and not re.search(r'nowoczes|technolog|sport|bezszeryf',s)
    light = bool(re.search(r'jasn|bial|pastel|kremow|skandyn',s))
    dark = not light and (bool(re.search(r'ciem|czarn|nocn|mrocz|ciastecz|neon',s))
                         or idx in (0,6,7,9,10,11) or (idx is None and value%2==0))
    mood = clean(answer.get('rytm',''))
    if mood == 'panorama' and not re.search(r'widok|krajobraz|pejzaz|panoram|szerok',s):
        mood = ''
    if re.search(r'panoram|szerok|krajobraz',s):
        mood = 'panorama'
    elif re.search(r'plakat|centraln|posrodku',s):
        mood = 'plakat'
    elif re.search(r'asymetr|magazyn|redakcyjn',s):
        mood = 'asymetria'
    elif shop and media and not mood:
        mood = 'kolumny'
    return dict(media=media, hue=hue, dark=dark, serif=serif, shop=shop,
                seed=value, rhythm=mood, style=style,
                curve=bool(re.search(r'zaokrag|przytul|ciastecz|retro|lukiem',s)),
                plain=bool(re.search(r'bez (?:zdjec|ilustrac|grafik)|tylko tekst',s)))


def design(data, palette):
    """Compute independent typography, color, placement, image and spacing decisions."""
    a = data['_art']
    n = (a['seed'] + 197 * data.get('_variation', 0)) % 1000003
    h = a['hue']
    dark = a['dark']
    sat = .55 if a['serif'] else .48
    ink = tint(h,.115 if dark else .15,sat)
    paper = tint(h+6,.956 if dark else .969,.8 if a['serif'] else .37)
    accent = tint(h+(-10 if h<50 else 48), .59 if dark else .39, .79)
    if data.get('_palette_override'):
        from .sites_local import PALETTES
        ink,paper,accent = PALETTES[palette]
    bg,fg = (ink,paper) if dark else (paper,ink)
    if data.get('_black'):bg='#000000';fg='#ffffff'
    def luminance(c):
        def linear(n):
            x = int(n,16)/255
            return x/12.92 if x<=.04045 else ((x+.055)/1.055)**2.4
        return sum(w*linear(c[i:i+2]) for w,i in ((.2126,1),(.7152,3),(.0722,5)))
    def legible(c):
        return '#14100f' if luminance(c)>.17 else '#ffffff'
    def mix(a,b,x):
        return '#' + ''.join(f'{round(int(a[i:i+2],16)*(1-x)+int(b[i:i+2],16)*x):02x}' for i in (1,3,5))
    highlight = mix(fg,accent,.37)
    if not dark and not data.get('_palette_override'):
        highlight = tint(h,.314,.68)
    name = a['rhythm']
    stacked = name in ('panorama','plakat') or (not name and n%5==1)
    mirror = name=='asymetria' or (not name and n%3==1)
    curve = a['curve'] or (a['serif'] and n%3==0)
    if data.get('_variation',0):
        # Alternate a panorama with a split lead even if the original already was panoramic.
        base_stack=name in ('panorama','plakat') or (not name and a['seed']%5==1)
        stacked = (data['_variation']%3==(2 if base_stack else 1))
        mirror = not stacked and (data['_variation']%3==2 or bool(base_stack))
        if data.get('_index') and data['_variation']%2:stacked=False;mirror=True
        curve = n%2==1
    # Manual arrangement remains an option, but AI never selects a saved layout.
    choice = data.get('_layout')
    if choice and choice!='Automatyczny':
        stacked = choice in ('Plakat','Studio produktu','Scena','Pierwsza strona gazety','Katalog z kalkulatorem')
        mirror = choice in ('Odwrócony','Magazyn','Atlas prac')
    if '_button_hue' in data:accent=tint(data['_button_hue'],.35,.76)
    return dict(bg=bg, fg=fg, accent=accent, button=legible(accent), highlight=highlight,
                panel=mix(bg,fg,.08), rule=mix(bg,fg,.23), ink=ink, paper=paper,
                editorial=name=='asymetria' and not stacked, serif=a['serif'], stack=stacked, mirror=mirror, arch=curve, center=name=='plakat',
                ratio=45+n%6, radius=(6+n%18 if a['serif'] else (n%4)*9), seed=n,
                size=min(88,max(48,102-len(data['line']))), sale=a['shop'])



@lru_cache(maxsize=12)
def print_art(seed_value, hue, dark, monogram):
    """Render a compact, unique duotone print when no matching photograph exists."""
    from PIL import Image, ImageDraw, ImageFont
    import io
    import random
    gen = random.Random(seed_value)
    surface = Image.new('RGB',(960,760),tint(hue, .18 if dark else .82,.56))
    pen = ImageDraw.Draw(surface)
    h2 = hue + gen.choice((-63,42,99,148))
    for j in range(760):
        pen.line((0,j,960,j),tint(hue+32*j/760, (.23 if dark else .82)-.14*j/760,.54))
    # Layered contour fields are seeded by the brief. Draw at export and preview resolution.
    base = gen.randint(165,300)
    period = gen.uniform(70,170)
    slope = gen.choice((-1,1))
    if seed_value % 3 == 0:
        pen.ellipse((360-base,90,360+base,90+base*2), tint(h2,.71,.88))
    elif seed_value % 3 == 1:
        for i in range(20):
            x=120+44*i
            y=250+98*math.sin(i/3)
            pen.rounded_rectangle((x,y-180,x+30,y+280),15,fill=tint(hue+(h2-hue)*i/20,.64,.92))
    else:
        for i in range(9):
            x=580-gen.randrange(110)
            pen.ellipse((x-48*i,50+34*i,x+48*i+130,176+34*i),tint(h2+6*i,.66-i*.044,.86))
    for j in range(145):
        q = j/144
        points = [(x, int(250+q*530 + math.sin(x/period+q*3)*111 +
                         slope*(x-350)*.17 + math.cos(x/238-q*9)*60)) for x in range(-10,975,6)]
        pen.polygon(points+[(980,820),(-10,820)],tint(hue+(h2-hue)*q,.24+.26*q,.76))
        pen.line(points, tint(hue+(h2-hue)*(1-q),.8-.25*q,.85),2 if j%5==0 else 1)
    if monogram:
        path = ASSETS.parent/'DMSans_700Bold.ttf'
        font = ImageFont.truetype(str(path),162)
        pen.text((50,30),monogram[:2],anchor='lt',font=font,fill='#ffffff' if dark else '#10152a')
    out = io.BytesIO()
    surface.save(out,'JPEG',quality=84)
    return base64.b64encode(out.getvalue()).decode('ascii'), 'Grafika generatywna · '+monogram


def visuals(data):
    a = data['_art']
    if a['plain']:
        return []
    chosen=images(data)
    if chosen:
        return chosen
    initials = ''.join(v[0].upper() for v in re.findall(r'\w+',data['brand'])[:2])
    return [print_art(a['seed'],a['hue'],a['dark'],initials)]
