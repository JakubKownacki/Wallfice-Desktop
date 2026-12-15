"""Plans consist of typed local actions. A model never controls paths or commands."""
from dataclasses import replace
from datetime import date,timedelta,datetime
from decimal import Decimal
from hashlib import sha256
from pathlib import Path
import json,re
from wallfice.domain.language import fold
from . import hub,work,automation,catalog,desk_commands as desk,scope,prices,quotes

ACTIONS={"presentation":"Utwórz prezentację PPTX","event":"Zaproponuj termin w kalendarzu","compare":"Porównaj oferty w XLSX","report":"Przygotuj raport DOCX","estimate":"Przelicz kosztorys",
         "bundle":"Przygotuj wycenę, ofertę i e-mail","calendar":"Sprawdź kalendarz","review":"Sprawdź zmiany cen",
         "client":"Sprawdź historię kontrahenta","finance":"Zestaw koszty roczne","summary":"Odpowiedz na podstawie źródeł"}
RULES={"invoice":"Kopie faktur w folderach miesięcznych","client":"Folder dla każdego kontrahenta",
       "price":"Powiadomienie o zmianach cenników","wait":"Szkic ponaglenia po braku odpowiedzi",
       "cost":"Alert o wzroście kosztów","weekly":"Raport tygodniowy",
       "expiry":"Przypomnienie o końcu ważności"}
def constraints(prompt):
    text=fold(prompt).strip()
    no_prices=bool(re.search(r"\b(?:bez|nie (?:pokazuj|podawaj|wymieniaj|ujawniaj|uwzgledniaj|dodawaj))\s+(?:(?:zadnych|podawania|pokazywania|ujawniania|wymieniania|wyswietlania|wskazywania|prezentowania)\s+)*(?:cen|kwot|koszt|staw|marz)\w*",text))
    text=re.sub(r"\b(?:bez|nie (?:pokazuj|podawaj|wymieniaj|ujawniaj|uwzgledniaj|dodawaj))\s+(?:(?:zadnych|podawania|pokazywania|ujawniania|wymieniania|wyswietlania|wskazywania|prezentowania)\s+)*(?:cen|kwot|koszt|staw|marz)\w*","",text)
    text=re.sub(r"\bnie (?:wysylaj|wyslij|wyslac)(?: nic| tego| wiadomosci| maila)*\b","",text)
    text=re.sub(r"^\s*[,.;]*\s*(?:tylko |ale )?","",text)
    text=re.sub(r"(?:[,\s]+(?:ale|i|oraz))?[\s,.;!]*$","",text)
    return text,no_prices

def steps(prompt,model=None):
    text,private=constraints(prompt)
    if not text or re.search(r"\b(?:nie|nigdy|anuluj)\b",text):return []
    task=desk.plan(text)
    choices=[]
    if model and not private and not model_guard(prompt) and text==fold(prompt).strip().rstrip(" ,.;!"):
        schema={"type":"object","properties":{"steps":{"type":"array","maxItems":7,
            "items":{"type":"string","enum":list(ACTIONS)}}},"required":["steps"],"additionalProperties":False}
        raw=model.ask("Wybierz potrzebne kroki w kolejności realizacji. Nie dodawaj działań spoza polecenia. "
            "Oferta dla klienta jest jednym krokiem bundle. Dla pytania użyj summary.",
            {"polecenie":prompt[:2500],"opcje":ACTIONS},schema,180).get("steps",[])
        if isinstance(raw,list):choices=[x for x in raw if isinstance(x,str) and x in ACTIONS][:7]
    if not choices:
        for pattern,key in ((r"histor\w* (?:klient|kontrah|wspolprac)|warunk\w* handlow","client"),
                            (r"porown|zestaw oferty","compare"),(r"zmian\w* cen|aktualiz\w* ofert","review"),
                            (r"koszt\w* roczn|ile wydal","finance"),(r"raport|sprawozd","report"),
                            (r"prezentac|slajd|pptx","presentation"),
                            (r"kalendarz|terminy|przenies (?:termin|dostaw|spotkan)","event" if re.search(r"\b(?:dodaj|wpisz|zapisz|zaplanuj|ustaw|przenies)\b",text) else "calendar")):
            if re.search(pattern,text):choices.append(key)
        if task and task.kind=="estimate":
            choices.append("bundle" if quotes.bundle_requested(text) else "estimate")
        elif re.search(r"\bkosztorys\w*\b",text):
            choices.append("estimate")
        elif re.search(r"\bofert\w* handlow",text) and re.search(r"\b(?:docx|pdf|mail)",text):
            choices.append("bundle")
    if model and choices:
        permitted=steps(prompt)
        choices=[key for key in choices if key in permitted] or permitted
    if "bundle" in choices and "estimate" in choices:choices.remove("estimate")
    return list(dict.fromkeys(choices or ["summary"]))

def model_guard(prompt):
    return bool(re.search(r"\b(?:nie|nigdy|anuluj|bez)\b",fold(prompt)))

def request(prompt,action):
    cleaned,private=constraints(prompt)
    if not steps(prompt):raise ValueError("Polecenie odwołane lub niejednoznaczne.")
    if action not in steps(prompt) and model_guard(prompt):raise ValueError("Ten krok nie wynika z dozwolonej części polecenia.")
    if private and action not in ("report","presentation"):raise ValueError("Ten wynik zawierałby kwoty. Wybierz raport lub prezentację bez cen.")
    task=desk.plan(cleaned)
    _,folder=scope.split_folder(cleaned.rstrip(" ,.!?"))
    if action=="estimate" and re.search(r"\bkosztorys\w*\b",cleaned) and (not task or task.kind not in ("estimate","ambiguous")):
        topic,_=scope.split_folder(cleaned.rstrip(" ,.!?"))
        return desk.Plan("project_estimate",topic,folder=folder)
    if action in ("estimate","bundle"):
        if not task or task.kind!="estimate":raise ValueError("Dodaj konkretną ilość i jednostkę, np. 10 palet. Plan nie będzie zgadywał.")
        return task
    if action not in ("report","compare","presentation"):raise ValueError("Nieobsługiwane działanie.")
    topic=task.topic if task and task.kind==action else ""
    topic=re.split(r"[,;.]|\b(?:a potem|oraz|i (?:prezentac\w*|raport\w*|zrob|napisz|utworz|przygotuj|wycen|wybierz|pokaz|sprawdz))\b",topic)[0].strip()
    public=bool(re.search(r"\b(?:dla (?:klient|odbiorc|firmy|spolki|kontrahent)|z klient|bez (?:informacji o )?dostawc)\w*",fold(prompt)))
    if re.fullmatch(r"(?:i\s+)?(?:prezentac\w*|raport\w*)",topic):topic=""
    client=hub.client_name(prompt)
    internal={"zespolu","naszego zespolu","szefa","zarzadu","kierownika","mnie","nas","firmy","siebie","pracownikow","dyrekcji","dzialu"}
    if not public and fold(client) in internal:client=""
    if client:public=True
    return desk.Plan(action,topic,folder=folder,private=private,public=public,recipient=client)

DAYS=("poniedzial","wtor","srod","czwart","piat","sobot","niedziel")
def cadence(text):
    return "fortnight" if re.search(r"\b(?:co (?:drug\w+|(?:dwa|2) tygodnie|14 dni)|dwutygodni\w*)\b",fold(text)) else "week"

def weekly(text,now=None):
    v=fold(text)
    days=[i for i,d in enumerate(DAYS) if re.search(r"\b"+d,v)]
    times=re.findall(r"(?<!\d)(\d{1,2})[:.](\d{2})(?!\d)",v)
    if not times and (m:=re.search(r"\bo (\d{1,2})\b",v)):times=[(m[1],"00")]
    if len(days)>1 or len(times)>1:raise ValueError("Wybierz jeden dzień i jedną godzinę.")
    day=days[0] if days else 0
    h,m=map(int,times[0] if times else ("8","0"))
    if h>23 or m>59:raise ValueError("Wpisz poprawną godzinę, np. 17:00.")
    clock=f"{h:02d}:{m:02d}"
    due=automation.next_due("week",day,clock,now or datetime.now())
    return ("sales" if "sprzedaz" in v else "cost"),day,clock,[due+timedelta(days=i*(14 if cadence(text)=="fortnight" else 7)) for i in range(3)]

def duplicates(db,p,kind,day,clock,skip=-1):
    if db.execute("""SELECT 1 FROM auto_rule WHERE project=? AND kind=? AND cadence IN ('week','fortnight')
        AND weekday=? AND clock=? AND topic='' AND enabled=1 AND id<>?""",(p,kind,day,clock,skip)).fetchone():
        raise ValueError("Ten harmonogram jest już aktywny.")

def parse_rule(text):
    v=fold(text)
    if re.search(r"\b(?:nie|usun|wylacz|nigdy|wysylaj)\b",v):return None
    if ("raport" in v and re.search(r"\b(?:co|kazd\w*|tygodniow\w*|dwutygodniow\w*)\b",v)) or "co tydzien" in v:return "weekly",0
    if "faktur" in v and any(x in v for x in ("zapis","kopi","miesia","folder")):return "invoice",0
    if "folder" in v and ("klient" in v or "kontrah" in v):return "client",0
    if "odpow" in v or "ponagl" in v:
        m=re.search(r"(\d+)\s*dni",v)
        return "wait",int(m[1]) if m else 5
    if "wzros" in v or "wzrost" in v:
        m=re.search(r"(\d+)\s*%",v)
        return "cost",int(m[1]) if m else 10
    if "cen" in v:return "price",0
    if "wygas" in v or "waznos" in v:
        m=re.search(r"(\d+)\s*dni",v)
        return "expiry",int(m[1]) if m else 7
    return None

def add(store,p,text,now=None):
    parsed=parse_rule(text)
    if not parsed:raise ValueError("Użyj jednej z podpowiedzi. Nie uruchomiono operacji.")
    kind,value=parsed
    if value>365 or not value and kind in ("wait","expiry","cost"):raise ValueError("Wpisz wartość od 1 do 365.")
    with store.db:
        store.db.execute("BEGIN IMMEDIATE")
        if store.db.execute("SELECT id FROM hub_rule WHERE project=? AND kind=? AND config=? AND enabled=1",(p,kind,str(value))).fetchone():
            raise ValueError("Taka reguła jest już aktywna.")
        rid=store.db.execute("INSERT INTO hub_rule(project,kind,text,config) VALUES(?,?,?,?)",(p,kind,text,str(value))).lastrowid
        if kind=="weekly":
            report,day,clock,dates=weekly(text,now)
            duplicates(store.db,p,report,day,clock)
            aid=store.db.execute("""INSERT INTO auto_rule(project,name,kind,cadence,weekday,clock,next_due,topic)
                VALUES(?,?,?,?,?,?,?,'')""",(p,("Co dwa tygodnie · " if cadence(text)=="fortnight" else "Tygodniowo · ")+automation.TITLES[report],report,cadence(text),day,clock,dates[0].isoformat())).lastrowid
            store.db.execute("UPDATE hub_rule SET config=? WHERE id=?",(str(aid),rid))
        hub.log(store.db,p,"Reguła",text)
    return rid

def toggle(store,p,rid):
    with store.db:
        store.db.execute("UPDATE hub_rule SET enabled=1-enabled WHERE id=? AND project=?",(rid,p))
        rule=store.db.execute("SELECT * FROM hub_rule WHERE id=? AND project=?",(rid,p)).fetchone()
        if not rule:raise ValueError("Brak reguły w projekcie.")
        if rule["kind"]=="weekly":
            report,day,clock,dates=weekly(rule["text"])
            aid=int(rule["config"])
            if rule["enabled"]:duplicates(store.db,p,report,day,clock,aid)
            if not store.db.execute("UPDATE auto_rule SET enabled=?,kind=?,weekday=?,clock=?,next_due=?,cadence=? WHERE project=? AND id=?",
                (rule["enabled"],report,day,clock,dates[0].isoformat(),cadence(rule["text"]),p,aid)).rowcount:raise ValueError("Usuń regułę bez harmonogramu i dodaj ją ponownie.")
        hub.log(store.db,p,"Reguła",("Włączono · " if rule["enabled"] else "Wyłączono · ")+rule["text"])

def outputs(store,p):
    return store.home/"wyniki"/str(int(p))/"Reguly"

def safe_part(s):
    return re.sub(r"[^\w .-]","_",s)[:75].strip(". ") or "Plik"

def candidates(store,p,kind,n,today):
    if kind=="wait":
        for r in work.waiting(store,p,today,n):
            yield str(r.sid),"Czekasz na odpowiedź · "+r.values[0],("Dzień dobry,\n\nwracam do sprawy z "+r.values[1]+
                ". Czy udało się już Państwu sprawdzić tę kwestię?\n\n"+r.quote+"\n\nDziękuję i pozdrawiam"),r.sid,None
    if kind=="price":
        for r in prices.stale_drafts(store.db,p):
            draft=hub.Draft.open(store,p,r["id"])
            for c in prices.review(store,p,draft.book):
                value=c.replacement
                token=f'{r["id"]}/{c.sheet}/{c.row}/'+(value["digest"] if value else "brak")
                yield token,"Sprawdź cennik · "+r["title"],c.file+" · "+str(c.price)+" → "+(str(value["price"]) if value else "brak stawki")+" "+c.currency,None,None
    if kind=="expiry":
        for r in store.reminders(p):
            if today.isoformat()<=r["day"]<=(today+timedelta(days=n)).isoformat():
                yield f'{r["id"]}/{r["day"]}',r["title"],r["day"]+" · "+(r["quote"] or "Termin projektu"),r["source"],None
    if kind=="cost":
        from collections import defaultdict
        end=today.replace(day=1)
        mid=(end-timedelta(days=1)).replace(day=1)
        start=(mid-timedelta(days=1)).replace(day=1)
        totals=defaultdict(Decimal)
        for r in automation.costs(store,p)[0]:
            totals[r["period"],r["unit"]]+=Decimal(r["amount"])
        for unit in {k[1] for k in totals}:
            x,y=[totals[v.isoformat()[:7],unit] for v in (start,mid)]
            if x>0 and y>x and (y-x)*100>=x*n:
                yield f"{mid}/{unit}/{y}","Wzrost kosztów · "+unit,f"{start:%Y-%m} · {x} → {mid:%Y-%m} · {y} ({(y-x)/x:.1%})",None,None
    if kind=="client":
        for c in hub.contacts(store,p):
            key=sha256(c["code"].encode()).hexdigest()[:10]
            yield key,"Folder klienta · "+c["name"],"",None,("Klienci/"+safe_part(c["name"])+"-"+key,None)
    if kind=="invoice":
        for r in automation.costs(store,p)[0]:
            doc=store.source(r["sid"])
            ext=doc["ext"].lower()
            if ext not in (".pdf",".docx",".xlsx",".txt",".csv",".png",".jpg",".jpeg") or not r["period"]:continue
            yield doc["hash"],"Kopia faktury · "+r["ref"],"",r["sid"],("Faktury/"+r["period"]+"/"+safe_part(r["ref"])+"-"+doc["hash"][:10]+ext,doc["hash"])

def checked_path(base,rel):
    path=base/rel
    if base.is_symlink() or not path.resolve().is_relative_to(base.resolve()):raise ValueError("Sprawdź folder wyników.")
    return path

def evaluate(store,p,today=None,stop=lambda:False):
    db=store.db
    total=0
    for rule in db.execute("SELECT * FROM hub_rule WHERE project=? AND enabled=1",(p,)).fetchall():
        if stop():break
        for token,title,body,sid,action in candidates(store,p,rule["kind"],int(rule["config"]),today or date.today()):
            if stop():return total
            with db:
                db.execute("BEGIN IMMEDIATE")
                key=(p,rule["id"],token)
                if db.execute("SELECT 1 FROM hub_event WHERE project=? AND rule=? AND token=?",key).fetchone():continue
                if not db.execute("SELECT 1 FROM hub_rule WHERE project=? AND id=? AND enabled=1",key[:2]).fetchone():break
                if action:
                    rel,digest=action
                    dst=checked_path(outputs(store,p),rel)
                    if dst.exists():continue
                    dst.parent.mkdir(parents=True,exist_ok=True)
                    if digest:
                        src=store.files/(digest+dst.suffix)
                        data=src.read_bytes()
                        if sha256(data).hexdigest()!=digest:raise ValueError("Błąd weryfikacji faktury.")
                        with dst.open("xb") as f:f.write(data)
                    else:dst.mkdir()
                    body=rel
                db.execute("INSERT INTO hub_event(project,rule,token,title,content,sid) VALUES(?,?,?,?,?,?)",(*key,title,body,sid))
                hub.log(db,p,"Automatyzacja",title)
                total+=1
    return total

def undo(store,p,eid):
    db=store.db
    with db:
        db.execute("BEGIN IMMEDIATE")
        row=db.execute("""SELECT e.*,r.kind FROM hub_event e JOIN hub_rule r ON r.id=e.rule AND r.project=e.project
            WHERE e.id=? AND e.project=? AND e.seen<>2""",(eid,p)).fetchone()
        if not row:raise ValueError("Brak operacji do cofnięcia.")
        if row["kind"] in ("invoice","client"):
            file=checked_path(outputs(store,p),row["content"])
            if row["kind"]=="invoice":
                if file.is_symlink() or sha256(file.read_bytes()).hexdigest()!=row["token"]:raise ValueError("Kopia zmieniona. Pozostawiono plik.")
                file.unlink()
            else:file.rmdir()
        db.execute("UPDATE hub_event SET seen=2 WHERE id=? AND project=?",(eid,p))
        hub.log(db,p,"Cofnięto",row["title"])

