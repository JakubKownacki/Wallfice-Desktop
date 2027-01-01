"""Small deterministic photo commands. Never execute arbitrary text or paths."""
import re
from .intent import clean

LABELS={'photo_auto':'Popraw zdjęcia','photo_cut':'Usuń tło','photo_raw':'Wywołaj RAW',
        'photo_den':'Odszum zdjęcia','photo_neg':'Negatyw na pozytyw','photo_pan':'Połącz panoramę'}


def detect(text):
    q=clean(text)
    if re.search(r'\b(nie|anuluj|film|filmu|wideo|nagranie|strone|prezentacje|dzwiek|pdf|audio)\b',q):return
    if re.search('panoram',q) and re.search('polacz|sklej|utworz|zrob|zdjec|fot|panorame|^panorama$',q):return 'photo_pan'
    if re.search(r'\b(raw|raf|cr2|nef)\b',q):return 'photo_raw'
    if re.search(r'(usun|wytnij|usunac|pozbadz|usuniecie|wytnijcie|bez)\b.*?\bt[lł](o|a)\b',q):return 'photo_cut'
    if re.search('negatyw|pozytyw ze',q):return 'photo_neg'
    if re.search('zdjec|obraz|fotk|fotograf',q) and re.search('odszum|szum|ziarn',q):return 'photo_den'
    if re.search('popraw|rozjasnij|ulepsz|podrasuj',q) and re.search('fotk|zdjec|fotograf|obraz',q) and not re.search('skan|star|wyblak|zniszcz|porys',q):return 'photo_auto'


def plan(key,text):
    q=clean(text)
    ops=[]
    if key=='photo_neg' or 'negatyw' in q:ops.append(('negative',None))
    if key=='photo_den' or re.search('odszum|usun szum|zredukuj szum',q):ops.append(('denoise',None))
    if key=='photo_auto' or re.search('popraw|rozjasnij|podrasuj',q):ops.append(('auto_photo',None))
    if key=='photo_cut' or re.search(r'\bt[lł](o|a)\b',q):ops.append(('cut',['auto',32,None]))
    fmt='JPEG' if re.search(r'\bjpe?g\b',q) or (key=='photo_raw' and not ops) else 'PNG'
    if 'png' in q:fmt='PNG'
    if 'webp' in q:fmt='WEBP'
    return ops,fmt


def to_cv(text):
    q=clean(text)
    if re.search(r'\b(?:nie|bez cv|anuluj|zamiast|pomin|wyslij|opublikuj)\b',q):
        return False
    return bool(re.search(r'\b(?:do|w)\s+(?:(?:mojego|moim|nowego|nowym)\s+)?(?:cv|zyciorys\w*)\b',q))
