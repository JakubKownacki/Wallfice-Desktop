"""Small, explicit, project-local hand-offs. No background scan, uploads or duplicate file store."""
from pathlib import Path
from datetime import date
from email.message import EmailMessage
from email import policy
from mimetypes import guess_type
import re

IMAGES = {'.png','.jpg','.jpeg','.webp','.bmp'}
VIDEO = {'.mp4','.mov','.avi','.webm','.mkv'}
SOUND = {'.mp3','.wav','.m4a','.flac','.ogg'}
OFFICE = {'.pdf','.pptx','.xlsx','.docx'}
SPEAK = {'.pdf','.docx','.pptx','.txt','.srt','.vtt'}
ACCEPT = IMAGES | VIDEO | SOUND | OFFICE | SPEAK | {'.htm','.html','.zip','.csv','.md','.epub','.eml'}
LIMIT = 16_000_000

def choices(path):
    from .transfer import ACTIONS
    ext = Path(path).suffix.lower()
    actions = {}
    if ext in OFFICE:
        actions["open"]="Otwórz w edytorze"
        actions["translate_file"]="Przetłumacz dokument"
        if ext in ('.pdf','.docx'):actions["signature"]="Podpis graficzny"
    if ext in IMAGES or ext=='.pdf':actions['sheets']='Drukuj na A4'
    if ext in IMAGES:actions.update(mend='Usuń obiekt',restore='Odnów stare zdjęcie',tint='Koloryzuj zdjęcie',upscale='Powiększ 2×')
    if ext in VIDEO | SOUND:actions['soundfix']='Wyczyść głos'
    if ext in {'.jpg','.jpeg','.png','.webp'}:
        actions['site_photo']='Użyj zdjęcia na stronie WWW'
    if ext in {'.srt','.vtt'}:
        actions['cards']='Utwórz fiszki z napisów'
    if ext in {'.txt','.epub','.md'}:
        actions['reader']='Otwórz w czytniku'
    if ext=='.zip':
        actions['unzip']='Rozpakuj pliki'
    if ext in IMAGES:
        actions.update(ad='Zrób reklamę',product='Przygotuj zdjęcie produktu',print='Przygotuj do druku',
                       movie='Dodaj do filmu',retouch='Edytuj zdjęcie')
    if ext in VIDEO:
        actions.update(captions='Dodaj napisy',timeline='Otwórz w montażu',movie='Dodaj do reklamy')
    if ext in SOUND:
        actions.update(fala='Odtwórz w Fali',audio='Przygotuj napisy')
    if ext in {'.html','.htm'}:
        actions['repair']='Sprawdź i popraw stronę'
    if ext in {'.docx','.pptx','.txt','.pdf','.csv','.xlsx','.md','.epub'}:
        actions['cards']='Utwórz fiszki'
    if ext in SPEAK:
        actions['voice']='Przeczytaj lektorem'
    for k,(_,title,allowed,_) in ACTIONS.items():
        if ext in allowed.split():
            actions[k]=title
    if ext in OFFICE | IMAGES | {'.txt','.csv'}:
        actions['order']='Dołącz do zlecenia…'
    if ext in ACCEPT - {'.eml'}:
        actions['mail']='Przygotuj e-mail z załącznikiem…'
    if ext in ACCEPT:
        actions['attach']='Dołącz do polecenia'
    return actions

def export_files(folder, page=None):
    """Only call with a new folder returned by a successful local exporter."""
    root=Path(folder)
    names={0:['Oferta.docx','Prezentacja.pptx','Oferta.pdf','Logo.png','Strona.html'],
           2:['Wycena.pdf','kalkulator.html'],3:['Rozliczenie.pdf'],4:['index.html'],5:['Produkt-01.png'],
           6:['Druk.pdf'],7:['Reklama.mp4'],8:['Lektor.wav','Napisy.srt'],9:['Strona/index.html']}
    first=[root/x for x in names.get(page,[])]
    files=sorted(root.iterdir(),key=lambda p:p.name)
    if page==9:files=[]  # never list the user's site assets
    if page==6:files=[p for p in files if p.suffix.lower()=='.pdf']
    return [p for p in dict.fromkeys(first+files) if p.suffix.lower() in ACCEPT and not p.is_symlink() and p.is_file()]

def script_for(name,raw,stop,for_cards=False):
    from ..readers import files
    if Path(name).suffix.lower() in ('.srt','.vtt'):
        rows=raw.decode('utf-8-sig').splitlines()
        text='\n'.join(re.sub('<[^>]{1,120}>','',s).strip() for i,s in enumerate(rows)
                       if s.strip() and '-->' not in s and not s.startswith('WEBVTT')
                       and not (s.isdecimal() and i+1<len(rows) and '-->' in rows[i+1]))
    else:
        parts=files.read_bytes(name,raw,cancel=stop)['parts']
        text='\n'.join(p['text'].strip() for p in parts if p['text'].strip())
    if not text.strip():raise ValueError('Brak czytelnej treści. Sprawdź tekst lub użyj OCR.')
    if not for_cards and (len(text)>5000 or len(text.splitlines())>180):
        raise ValueError('Zaznacz krótszy fragment w dokumencie. Lektor obsługuje do 5000 znaków i 180 wierszy.')
    return text

def eml(path,raw,to,subject,body):
    """Produce an unsent local draft. Do not copy any internal order data."""
    if len(raw)>LIMIT:raise ValueError('Dołącz plik o wielkości do 16 MB.')
    if any(c in str(to)+str(subject)+Path(path).name for c in '\r\n\0'):
        raise ValueError('Sprawdź adres, temat i nazwę pliku.')
    if to and not re.fullmatch(r'[^@\s<>,;]+@[^@\s<>,;]+',to):
        raise ValueError('Sprawdź adres odbiorcy lub zostaw go pusty.')
    msg=EmailMessage(policy=policy.SMTP)
    msg['X-Unsent']='1'
    if to:msg['To']=to
    msg['Subject']=subject
    msg.set_content(body)
    mime=guess_type(Path(path).name)[0] or 'application/octet-stream'
    main,sub=mime.split('/',1)
    msg.add_attachment(raw,maintype=main,subtype=sub,filename=Path(path).name)
    return msg.as_bytes()

def pending_order(d):
    if not any(d.get(k) for k in ('id','client','title','contact','history','paths','deadline','status')) and all(
            d.get(k,'0') in ('','0',0) for k in ('value','deposit','paid','cost')):
        return False
    if not d.get('id'):return True
    from .workshop import order
    try:order(d)
    except ValueError:return True
    return False

def unsaved_quote(d,orders):
    if not d:return False
    defaults=dict(title='',client='',area='1',unit='m²',rate='',option='Dodatek',extra='0',include=True,
                  fee='0',discount='0',vat='0')
    prior=next((x.get('quotation') for x in orders if x.get('id') and x['id']==d.get('order_id')),None)
    base=prior or defaults
    return any(d.get(k,v)!=base.get(k,v) for k,v in defaults.items())

def order_from_quote(state,data,amount,accepted,fingerprint,summary):
    # Link by recorded id only. Two similar projects may belong to different people.
    old=next((x for x in state['orders'] if x.get('id')==data.get('order_id')),None)
    if data.get('order_id') and not old:raise ValueError('Brak powiązanego zlecenia. Wybierz „Nowa wycena”.')
    order=dict(old or {})
    if old and (old['status'] in (4,5) or old['client']!=data.get('client','')):
        raise ValueError('To zlecenie jest zamknięte lub zmieniono klienta. Wybierz „Nowa wycena”.')
    order.update(title=data.get('title') or 'Wycena',client=data.get('client',''),value=str(amount),
                 status=max(order.get('status',0),int(accepted)),quotation=dict(data))
    if not old or any(old[k]!=order[k] for k in ('title','status','value')):
        entry=date.today().isoformat()+' • '+('Przyjęto wycenę' if accepted else 'Oferta')+'\n'+summary
        order['history']=(order.get('history','')+'\n'+entry).strip()
    if data.get('pdf') and data.get('quote_hash')==fingerprint:
        order['paths']=list(dict.fromkeys([data['pdf'],*order.get('paths',[])]))
    from .workshop import balance
    balance(order)
    return order

def schedule(store,project,order):
    """Explicit export to the shared calendar. Match the originating project AND order."""
    from . import planner
    if not order.get('deadline'):raise ValueError('Podaj termin zlecenia, np. 2027-01-15.')
    if order['status'] in (4,5):raise ValueError('To zlecenie jest już zamknięte.')
    db=store.db
    planner.init(db)
    marker=f"Wallfice • projekt {project} • zlecenie {order['id']}"
    old=db.execute("""SELECT d.id,d.title,d.day,a.at_time,a.cycle,a.lead,a.done
        FROM dom_items d LEFT JOIN home_alarm a ON a.item=d.id WHERE d.body=?""",(marker,)).fetchone()
    title=(order['client']+' · '+order['title'])[:200]
    if old:
        if old['title']==title and old['day']==order['deadline']:return old['id']
        if old['done'] or old['cycle']:raise ValueError('To wydarzenie ma powtórzenia lub zostało zakończone. Zmień je w kalendarzu.')
    return planner.put(db,title,'Termin',order['deadline'],(old['at_time'] or '09:00') if old else '09:00',
                       old['lead'] if old and old['lead'] is not None else 1,body=marker,ident=old['id'] if old else None)
