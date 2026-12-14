"""Local calendar. A date extracted from prose stays a proposal until reviewed."""
from datetime import date
import re
from wallfice.domain.language import fold
from . import hub

MONTHS="stycznia lutego marca kwietnia maja czerwca lipca sierpnia wrzesnia pazdziernika listopada grudnia".split()
DATE=re.compile(r"\b(?:(20\d\d)-(\d\d)-(\d\d)|(\d{1,2})[./](\d{1,2})[./](20\d\d)|(\d{1,2})\s+("+"|".join(MONTHS)+r")(?:\s+(20\d\d))?)\b")

def dates(text,year=None):
    found=[]
    for m in DATE.finditer(fold(text)):
        try:
            if m[1]:value=date(int(m[1]),int(m[2]),int(m[3]))
            elif m[4]:value=date(int(m[6]),int(m[5]),int(m[4]))
            elif m[9] or year:value=date(int(m[9] or year),MONTHS.index(m[8])+1,int(m[7]))
            else:continue
            if value not in found:found.append(value)
        except ValueError:pass
    return found

def proposed_dates(text,previous):
    found=dates(text,int(previous[:4]))
    if len(found)==2:
        low=fold(text)
        if re.search(r"\bodpada\b|\bz\s+\d+.*\bna\b",low):
            if found[1].isoformat()==previous:
                raise ValueError("Wpis ma już zaproponowaną datę.")
            return found[1:]
        if "zamiast" in low and DATE.search(low) and DATE.search(low).start()<low.index("zamiast"):
            return [d for d in found[:1] if d.isoformat()!=previous]
    return [d for d in found if d.isoformat()!=previous]

def excerpts(text):
    seen=set()
    for line in text.splitlines():
        folded=fold(line)
        for match in DATE.finditer(folded):
            q=line[max(0,match.start()-120):match.end()+110].strip()
            if q not in seen:
                seen.add(q)
                yield q

def sections(text,limit=4600):
    while text:
        cut=min(len(text),limit)
        if cut<len(text):
            split=max(text.rfind(c,cut//2,cut) for c in ("\n",". "," "))
            if split>0:cut=split+1
        yield text[:cut]
        text=text[cut:]

def history(store,p,ident):
    return [dict(r) for r in store.db.execute("SELECT * FROM event_history WHERE project=? AND reminder=? ORDER BY rowid",(p,ident))]

def apply(store,p,title,day,quote="",ident=None,previous=None,sid=None):
    day=date.fromisoformat(day).isoformat()
    title=title.strip()
    if not title:raise ValueError("Podaj nazwę terminu.")
    db=store.db
    with db:
        db.execute("BEGIN IMMEDIATE")
        if sid and not db.execute("SELECT 1 FROM sources WHERE project=? AND id=?",(p,sid)).fetchone():
            raise ValueError("Brak dokumentu w projekcie.")
        if ident:
            old=db.execute("SELECT day FROM reminders WHERE project=? AND id=?",(p,ident)).fetchone()
            if not old:raise ValueError("Nie znaleziono terminu.")
            if old[0]==day:return ident
            if old[0]!=previous:raise ValueError("W międzyczasie zmieniono termin. Sprawdź bieżącą datę.")
            db.execute("UPDATE reminders SET day=? WHERE id=? AND project=?",(day,ident,p))
        else:
            other=db.execute("SELECT id FROM reminders WHERE project=? AND title=? AND day=?",(p,title,day)).fetchone()
            if other:return other[0]
            ident=db.execute("INSERT INTO reminders(project,title,day) VALUES(?,?,?)",(p,title,day)).lastrowid
        if sid:
            db.execute("INSERT OR REPLACE INTO reminder_sources VALUES(?,?,?,?)",(ident,sid,"Korekta terminu",quote))
        db.execute("INSERT INTO event_history(project,reminder,old,new,quote,sid) VALUES(?,?,?,?,?,?)",
                   (p,ident,previous,day,quote[:800],sid))
        hub.log(db,p,"Kalendarz",title+" · "+((previous+" → ") if previous else "")+day)
        return ident

def corrections(store,p):
    from . import desk_commands as desk
    for doc in desk.sources(store,p,lambda:False):
        for part in doc["parts"]:
            text=part["text"]
            for sentence in excerpts(text):
                if re.search(r"\b(?:odpada|odwol\w*|zamiast|przenies\w*|przeklad\w*|korekt\w*|zmian\w*)\b",fold(sentence)):
                    yield doc["id"],doc["name"],sentence

