"""Reviewed dates from personal files, never background ingestion or mail."""
from datetime import datetime,date,timedelta
import calendar,re,hashlib
from . import events,intent
KINDS=['Termin','Licencja','Gwarancja','Subskrypcja','Rachunek','Umowa','Spotkanie','Paragon','Notatka']
def init(db):
    with db:
        db.execute("CREATE TABLE IF NOT EXISTS home_lead(item INTEGER PRIMARY KEY, extra TEXT DEFAULT '')")
        db.execute("CREATE TRIGGER IF NOT EXISTS home_lead_clear AFTER DELETE ON dom_items BEGIN DELETE FROM home_lead WHERE item=old.id; END")
        db.execute("""CREATE TABLE IF NOT EXISTS home_alarm(item INTEGER PRIMARY KEY,stamp TEXT,lead INTEGER,at_time TEXT,cycle INTEGER,anchor INTEGER,done INTEGER DEFAULT 0,later TEXT DEFAULT '',last TEXT DEFAULT '')""")
        db.execute("CREATE TRIGGER IF NOT EXISTS home_clear AFTER DELETE ON dom_items BEGIN DELETE FROM home_alarm WHERE item=old.id; END")
        db.execute("CREATE TRIGGER IF NOT EXISTS home_change AFTER UPDATE OF day ON dom_items WHEN new.day!=old.day BEGIN DELETE FROM home_alarm WHERE item=old.id; END")
def candidates(text,today=None):
    today=today or date.today();out=[]
    for raw in text.splitlines():
        t=intent.clean(raw);dates=events.dates(re.sub(r'\b(\d{1,2})-(\d{1,2})-(20\d\d)\b',r'\1.\2.\3',raw))
        if not dates:
            m=re.search(r'\bza (\d{1,3}) (dni|dzien|tygodnie|tygodni)\b',t)
            if m:dates=[today+timedelta(days=int(m[1])*(7 if 'tyg' in m[2] else 1))]
            elif re.search(r'\b(pojutrze|jutro|dzis|dzisiaj)\b',t):dates=[today+timedelta(days=2 if 'pojutrze' in t else 1 if 'jutro' in t else 0)]
        kind=next((k for stem,k in [('licenc','Licencja'),('gwaranc','Gwarancja'),('subskry','Subskrypcja'),('odnow','Subskrypcja'),('abonam','Subskrypcja'),('platno','Rachunek'),('zaplac','Rachunek'),('umow','Umowa'),('spotkan','Spotkanie')] if stem in t),'Termin')
        clock=re.search(r'\b([01]?\d|2[0-3]):([0-5]\d)\b',raw)
        at=f'{int(clock[1]):02}:{clock[2]}' if clock else '09:00'
        for day in dates:
            rec=(day.isoformat(),kind,raw.strip()[:620],at)
            if rec not in out:out.append(rec)
        notice=re.search(r'(?:wypowied\w*|rezygn\w*|odwol\w*)[^\n\d]{0,55}(\d{1,3})\s+dni\b',t) or re.search(r'(\d{1,3})\s+dni\w*[^0-9]{0,25}wypowied\w*',t)
        if notice and len(dates)==1 and 0<int(notice[1])<=365:
            delta=int(notice[1]);out.append(((dates[0]-timedelta(days=delta)).isoformat(),'Termin',f'Propozycja wypowiedzenia ({delta} dni wcześniej) · '+raw.strip()[:510],at))
    return out
def entries(db):
    return [dict(r) for r in db.execute("""SELECT d.id,d.title,d.cents,coalesce((SELECT extra FROM home_lead WHERE item=d.id),'') AS extra,d.kind,d.path,substr(d.body,1,1600) AS body,d.day,coalesce(a.lead,1) AS lead,
         coalesce(a.at_time,'09:00') AS at_time,coalesce(a.cycle,0) AS cycle,coalesce(a.done,0) AS done,
         coalesce(a.later,'') AS later,coalesce(a.last,'') AS last,a.anchor FROM dom_items d LEFT JOIN home_alarm a ON a.item=d.id AND a.stamp=d.day
         WHERE d.day<>'' ORDER BY d.day,at_time,d.id""")]
def put(db,title,kind,day,at='09:00',lead=1,cycle=0,body='',path='',ident=None,anchor=None):
    day=date.fromisoformat(day).isoformat();title=title.strip()
    if not title:raise ValueError('Wpisz nazwę terminu.')
    datetime.strptime(at,'%H:%M')
    if cycle not in [0,1,3,12] or not 0<=lead<=365:raise ValueError('Sprawdź powtarzanie i wyprzedzenie.')
    with db:
        if db.execute('SELECT id FROM dom_items WHERE day=? AND lower(title)=lower(?) AND id!=?',(day,title,ident or -1)).fetchone():
            raise ValueError('Taki wpis jest już w kalendarzu. Zmień tytuł lub edytuj istniejący wpis.')
        if ident is not None:
            if not db.execute("UPDATE dom_items SET title=?,kind=?,day=? WHERE id=?",(title,kind,day,ident)).rowcount:raise ValueError('Wpis już nie istnieje.')
        else:
            ident=db.execute('INSERT INTO dom_items VALUES(NULL,?,?,?,?,?,?,?)',(title,kind,str(path),body,day,0,date.today().isoformat())).lastrowid
        db.execute("INSERT OR REPLACE INTO home_alarm(item,stamp,lead,at_time,cycle,anchor) VALUES(?,?,?,?,?,?)",(ident,day,lead,at,cycle,anchor or int(day[-2:])))
    return ident
def complete(db,r):
    if r['cycle']:
        d=date.fromisoformat(r['day']);y,m=divmod(d.year*12+d.month-1+r['cycle'],12)
        nxt=date(y,m+1,min(r['anchor'] or d.day,calendar.monthrange(y,m+1)[1]))
        put(db,r['title'],r['kind'],nxt.isoformat(),r['at_time'],r['lead'],r['cycle'],ident=r['id'],anchor=r['anchor'])
    else:
        with db:
            db.execute("INSERT OR IGNORE INTO home_alarm(item,stamp,lead,at_time,cycle,anchor) VALUES(?,?,?,?,0,?)",(r['id'],r['day'],r['lead'],r['at_time'],int(r['day'][-2:])))
            db.execute("UPDATE home_alarm SET done=1-done,later='',last='' WHERE item=?",(r['id'],))
def time_conflicts(db, day, at, kind, ident=None):
    """Match active appointments by start time. A bill's alert is not a meeting."""
    if kind not in ("Spotkanie", "Termin"):
        return [], None
    slots = list(db.execute("""
        SELECT d.title, coalesce(a.at_time, '09:00') AS start
        FROM dom_items d LEFT JOIN home_alarm a ON a.item=d.id AND a.stamp=d.day
        WHERE d.day=? AND d.id!=? AND d.kind IN ('Spotkanie','Termin')
          AND coalesce(a.done, 0)=0 ORDER BY d.id
        """, (day, ident or -1)))
    conflicts = [title for title, start in slots if start == at]
    if not conflicts:
        return [], None
    occupied = {start for _, start in slots}
    hour, minute = map(int, at.split(":"))
    for offset in range(hour * 60 + minute + 30, 24 * 60, 30):
        later = f"{offset // 60:02}:{offset % 60:02}"
        if later not in occupied:
            return conflicts, later
    return conflicts, None


def snooze(db, r, now=None, *, minutes=60):
    """Change only the alarm. The event, cycle and early warnings stay intact."""
    now = now or datetime.now()
    if minutes is None:
        until = (now + timedelta(days=1)).replace(hour=9, minute=0, second=0, microsecond=0)
    elif minutes in (15, 60, 180):
        until = now + timedelta(minutes=minutes)
    else:
        raise ValueError("Wybierz dostępny czas odłożenia przypomnienia.")
    with db:
        current = db.execute("""
            SELECT d.day, coalesce(a.done,0)
            FROM dom_items d LEFT JOIN home_alarm a ON a.item=d.id AND a.stamp=d.day
            WHERE d.id=?
            """, (r["id"],)).fetchone()
        if not current or current[0] != r["day"] or current[1]:
            raise ValueError("Termin zmienił się lub jest załatwiony. Odśwież kalendarz.")
        db.execute("INSERT OR IGNORE INTO home_alarm(item,stamp,lead,at_time,cycle,anchor) VALUES(?,?,?,?,0,?)",
                   (r['id'], r['day'], r['lead'], r['at_time'], int(r['day'][-2:])))
        db.execute("UPDATE home_alarm SET later=?,last='' WHERE item=?",
                   (until.isoformat(timespec='minutes'), r['id']))


def pending(db,now=None):
    now=now or datetime.now();arr=[]
    for r in entries(db):
        when=datetime.fromisoformat(r['day']+'T'+r['at_time'])
        if r['done']:continue
        if r['later']:
            if datetime.fromisoformat(r['later'])>now:continue
            phase='odłożone'
        elif now>=when:phase='termin'
        else:
            periods=sorted(set([r['lead']]+leads(r.get('extra',''))))
            active=next((v for v in periods if now>=when-timedelta(days=v)),None)
            if active is None:continue
            phase='przed' if active==r['lead'] else 'przed-'+str(active)
        if phase=='odłożone' and now>=when:phase='termin'
        if r['last']!=phase:arr.append((r,phase))
    return arr
def acknowledge(db,arr):
    with db:
        for r,phase in arr:
            db.execute("INSERT OR IGNORE INTO home_alarm(item,stamp,lead,at_time,cycle,anchor) VALUES(?,?,?,?,0,?)",(r['id'],r['day'],r['lead'],r['at_time'],int(r['day'][-2:])))
            db.execute("UPDATE home_alarm SET last=?,later='' WHERE item=?",('przed' if phase=='odłożone' else phase,r['id']))
def ics(rows):
    def safe(t):return t.replace('\\','\\\\').replace('\r','').replace('\n','\\n').replace(',','\\,').replace(';','\\;')
    lines=['BEGIN:VCALENDAR','VERSION:2.0','PRODID:-//Wallfice//Dom//PL']
    for r in rows:
        digest=hashlib.sha256(f"{r['id']}:{r['title']}".encode()).hexdigest()[:28]
        start=datetime.fromisoformat(r['day']+'T'+r['at_time'])
        from datetime import timezone
        lines+=['BEGIN:VEVENT','UID:'+digest+'@wallfice.local','DTSTAMP:'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ'),
            'DTSTART:'+start.strftime('%Y%m%dT%H%M%S'),'SUMMARY:'+safe(r['title'])]
        if r['cycle']:lines.append('RRULE:FREQ=MONTHLY;INTERVAL='+str(r['cycle']))
        for lead in sorted(set([r['lead']]+leads(r.get('extra','')))-{0},reverse=True):lines+=['BEGIN:VALARM','ACTION:DISPLAY','DESCRIPTION:Wallfice','TRIGGER:-P'+str(lead)+'D','END:VALARM']
        lines.append('END:VEVENT')
    lines.append('END:VCALENDAR');output=[]
    for line in lines:
        part=''
        for char in line:
            if len((part+char).encode())>74:output.append(part);part=' '
            part+=char
        output.append(part)
    return ('\r\n'.join(output)+'\r\n').encode()


def amount(raw):
    from decimal import Decimal
    if not raw.strip():return 0
    v=raw.strip().replace(' ','').replace('\xa0','').replace(',','.')
    if not re.fullmatch(r'\d{1,9}(?:\.\d{1,2})?',v):raise ValueError('Podaj kwotę np. 79,99 bez symbolu waluty.')
    return int(Decimal(v)*100)
def budget(rows):
    month=annual=once=0
    for r in rows:
        if r['done']:continue
        if r['cycle']:annual+=r['cents']*(12//r['cycle'])
        else:once+=r['cents']
    return annual/1200,annual/100,once/100
def leads(value):
    if not value.strip():return []
    times=[int(v.strip()) if v.strip().isdigit() else -1 for v in value.split(',')]
    if len(times)>10 or not all(1<=n<=365 for n in times):raise ValueError('Podaj do 10 wyprzedzeń w dniach, np. 30, 7, 1.')
    return sorted(set(times),reverse=True)
def pick_service(rows,text):
    words={w for w in re.findall(r'[\w-]+',intent.clean(text)) if len(w)>2 and not w.startswith(('umow','licenc','koncz','kiedy','czasu','mnie','jak','wygas','odnow','moj','gwaranc','subskry','jaki','jest','sie','mam','dla','rachun','termin'))}
    return [r for r in rows if words and words<=set(re.findall(r'[\w-]+',intent.clean(r['title']+' '+r['body'])))]
def claim(db,now=None):
    """Deduplicate simultaneous wake-ups. Store counts and dates, no notification payloads."""
    db.execute('BEGIN IMMEDIATE')
    try:
        due=pending(db,now)
        acknowledge(db,due)
        return len(due)
    finally:
        if db.in_transaction:db.rollback()

