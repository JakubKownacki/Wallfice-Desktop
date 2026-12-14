"""Local CRM, evidence, project journals and immutable offer families."""
import json,re
from datetime import date
from email.utils import parseaddr
from io import BytesIO
from decimal import Decimal
from wallfice.domain.language import fold
from wallfice.sheets.workspace import Draft
from . import catalog,prices,quotes

SCHEMA="""
CREATE TABLE IF NOT EXISTS hub_contact(project INTEGER,code TEXT,name TEXT,mail TEXT,terms TEXT,
 PRIMARY KEY(project,code));
CREATE TABLE IF NOT EXISTS hub_binding(project INTEGER,code TEXT,sid INTEGER,PRIMARY KEY(project,code,sid));
CREATE TABLE IF NOT EXISTS hub_note(id INTEGER PRIMARY KEY,project INTEGER,code TEXT,title TEXT,
 body TEXT,stamp TEXT DEFAULT(datetime('now','localtime')),kind TEXT DEFAULT 'note');
CREATE TABLE IF NOT EXISTS hub_deal(project INTEGER,sheet INTEGER,previous INTEGER,active INTEGER,
 client TEXT,recipe TEXT,logo BLOB,stamp TEXT DEFAULT(datetime('now','localtime')),PRIMARY KEY(project,sheet));
CREATE INDEX IF NOT EXISTS family_by_client ON hub_deal(project,client,active);
CREATE TABLE IF NOT EXISTS hub_log(id INTEGER PRIMARY KEY,project INTEGER,kind TEXT,description TEXT,
 stamp TEXT DEFAULT(datetime('now','localtime')));
CREATE TABLE IF NOT EXISTS hub_rule(id INTEGER PRIMARY KEY,project INTEGER,kind TEXT,text TEXT,config TEXT,
 enabled INTEGER DEFAULT 1,created TEXT DEFAULT(datetime('now','localtime')));
CREATE TABLE IF NOT EXISTS hub_event(id INTEGER PRIMARY KEY,project INTEGER,rule INTEGER,token TEXT,
 title TEXT,content TEXT,sid INTEGER,seen INTEGER DEFAULT 0,stamp TEXT DEFAULT(datetime('now','localtime')),
 UNIQUE(project,rule,token));
CREATE TABLE IF NOT EXISTS hub_setting(project INTEGER,key TEXT,value TEXT,PRIMARY KEY(project,key));
CREATE TABLE IF NOT EXISTS hub_rights(project INTEGER,input INTEGER,ai INTEGER DEFAULT 1,
 PRIMARY KEY(project,input));
"""

def init(db):
    db.execute("""CREATE TABLE IF NOT EXISTS contact_preferences(project INTEGER,code TEXT,margin TEXT,delivery TEXT,
        currency TEXT,place TEXT,signoff TEXT,until_day TEXT,PRIMARY KEY(project,code))""")
    db.execute("CREATE TABLE IF NOT EXISTS event_identity(reminder INTEGER PRIMARY KEY,uid TEXT UNIQUE)")
    db.execute("CREATE TABLE IF NOT EXISTS approved_photos(project INTEGER,code TEXT,token TEXT,w INTEGER,h INTEGER,data BLOB,PRIMARY KEY(project,code,token))")
    db.execute("CREATE TABLE IF NOT EXISTS artifact_evidence(project INTEGER,kind TEXT,draft INTEGER,sid INTEGER,PRIMARY KEY(project,kind,draft,sid))")
    db.execute("CREATE TABLE IF NOT EXISTS output_rights(project INTEGER,input INTEGER,allowed INTEGER,PRIMARY KEY(project,input))")
    db.execute("CREATE TABLE IF NOT EXISTS event_history(project INTEGER,reminder INTEGER,old TEXT,new TEXT,quote TEXT,sid INTEGER,stamp TEXT DEFAULT(datetime('now','localtime')))")
    db.execute("CREATE TABLE IF NOT EXISTS deck_links(project INTEGER,sheet INTEGER,client INTEGER,internal INTEGER,place TEXT,PRIMARY KEY(project,sheet))")
    db.execute("CREATE TABLE IF NOT EXISTS sheet_transform(draft INTEGER,sheet TEXT,options TEXT,PRIMARY KEY(draft,sheet))")
    db.execute("""CREATE TRIGGER IF NOT EXISTS new_event_identity AFTER INSERT ON reminders BEGIN
        DELETE FROM event_history WHERE project=NEW.project AND reminder=NEW.id;
        INSERT OR REPLACE INTO event_identity VALUES(NEW.id,lower(hex(randomblob(16))));
    END""")
    db.execute("""CREATE TRIGGER IF NOT EXISTS retire_event_identity AFTER DELETE ON reminders BEGIN
        DELETE FROM event_history WHERE project=OLD.project AND reminder=OLD.id;
        DELETE FROM event_identity WHERE reminder=OLD.id;
    END""")
    if not db.execute("SELECT 1 FROM sqlite_master WHERE name='hub_rights'").fetchone():
        db.executescript("BEGIN IMMEDIATE;\n"+SCHEMA+"\nCOMMIT;")

    if not db.execute("SELECT 1 FROM sqlite_master WHERE name='hub_lookup_v1'").fetchone():
        for table,columns in (("hub_note","project,kind,id"),("hub_log","project,id"),("hub_event","project,id"),("hub_rule","project,enabled"),("hub_binding","project,sid")):
            db.execute(f"CREATE INDEX IF NOT EXISTS idx_{table}_project ON {table}({columns})")
        db.execute("CREATE INDEX IF NOT EXISTS hub_lookup_v1 ON hub_deal(project,active,sheet)")

def log(db,p,kind,text):
    db.execute("INSERT INTO hub_log(project,kind,description) VALUES(?,?,?)",(p,kind,text[:1000]))

def get(store,p,key,default=""):
    r=store.db.execute("SELECT value FROM hub_setting WHERE project=? AND key=?",(p,key)).fetchone()
    return r[0] if r else default

def put(store,p,key,value):
    with store.db:
        store.db.execute("INSERT OR REPLACE INTO hub_setting VALUES(?,?,?)",(p,key,str(value)))

def contact(db,p,name,mail="",terms="",code=None):
    name=name.strip()
    mail=mail.strip().casefold()
    code=code or mail or name.casefold()
    if not name or len(name)>200 or len(terms)>12000:raise ValueError("Sprawdź nazwę i długość notatki.")
    if mail and not re.fullmatch(r"[^\s@<>]+@[^\s@<>]+\.[^\s@<>]+",mail):raise ValueError("Sprawdź adres e-mail.")
    db.execute("INSERT OR REPLACE INTO hub_contact VALUES(?,?,?,?,?)",(p,code,name,mail,terms))
    return code

def contacts(store,p):
    result={r["code"]:dict(r) for r in store.db.execute("SELECT * FROM hub_contact WHERE project=?",(p,))}
    by_mail={r["mail"] for r in result.values() if r["mail"]}
    for (raw,) in store.db.execute(f"""SELECT DISTINCT json_extract(s.meta,'$.from')
        FROM sources s JOIN office_docs d ON s.id=d.sid WHERE d.project=? AND s.ext='.eml' AND {catalog.ACTIVE}""",(p,)):
        name,mail=parseaddr(raw or "")
        mail=mail.strip().casefold()
        if mail and '@' in mail and mail not in by_mail:
            result.setdefault(mail,dict(code=mail,name=name or mail,mail=mail,terms=""))
    return sorted(result.values(),key=lambda r:r["name"].casefold())

def bind(store,p,code,sid,enabled=True):
    if not store.db.execute("SELECT 1 FROM sources WHERE project=? AND id=?",(p,sid)).fetchone():raise ValueError("Brak źródła w projekcie.")
    with store.db:
        store.db.execute("INSERT OR IGNORE INTO hub_binding VALUES(?,?,?)" if enabled else
                         "DELETE FROM hub_binding WHERE project=? AND code=? AND sid=?",(p,code,sid))

def note(store,p,title,body,code="",kind="note"):
    if not body.strip():raise ValueError("Wpisz treść notatki.")
    with store.db:
        return store.db.execute("INSERT INTO hub_note(project,code,title,body,kind) VALUES(?,?,?,?,?)",
                                (p,code,title.strip()[:160] or "Notatka",body,kind)).lastrowid

def timeline(store,p,c):
    from email.utils import getaddresses
    rows=[]
    for r in store.db.execute(f"""SELECT s.id,s.meta,s.name,s.ext,d.signals,f.facts,b.sid
        FROM sources s JOIN office_docs d ON d.sid=s.id LEFT JOIN project_facts f ON f.sid=s.id
        LEFT JOIN hub_binding b ON b.sid=s.id AND b.code=? AND b.project=d.project
        WHERE d.project=? AND {catalog.ACTIVE} AND (s.ext='.eml' OR b.sid IS NOT NULL) ORDER BY s.id DESC""",(c["code"],p)):
        m=json.loads(r["meta"])
        people={v.casefold() for _,v in getaddresses([str(m.get(k) or "") for k in ("to","from","cc")])}
        if not r["sid"] and (not c["mail"] or c["mail"] not in people):continue
        sid=r["id"]
        day=(m.get("date") or "")[:10]
        rows.append((day,"Poczta" if r["ext"]==".eml" else "Dokument",m.get("subject") or r["name"],"źródło",sid,0))
        for sig in json.loads(r["signals"]):
            if sig["kind"]=="invoice":
                status="Opłacono wg dokumentu" if sig.get("paid") else "Sprawdź płatność"
                desc=f'{sig["key"]} · {sig["amount"]} {sig["currency"]} · {status}'
                rows.append((sig.get("due") or sig.get("issued") or day,"Faktura",desc,"źródło",sid,sig["idx"]))
            elif sig["kind"] in ("renew","reply","offer"):
                rows.append((sig.get("date") or day,{"renew":"Termin","reply":"Odpowiedź","offer":"Oferta"}[sig["kind"]],
                             sig.get("quote","")[:350],"źródło",sid,sig["idx"]))
        for fact in json.loads(r["facts"] or "[]"):
            if fact["kind"]=="price":
                rows.append((day,"Cena",f'{fact["name"]} · {fact["price"]} {fact["currency"]} {fact["basis"]} / {fact["unit"]}',"źródło",sid,fact["idx"]))
    for r in store.db.execute("SELECT * FROM hub_deal WHERE project=? AND client=? ORDER BY sheet DESC",(p,c["code"])):
        spec=json.loads(r["recipe"])
        rows.append((r["stamp"][:10],"Wycena" if r["active"] else "Archiwum",f'{spec["name"]} · {spec["value"]} {spec["currency"]} netto',"pakiet",r["sheet"],0))
    for r in store.db.execute("SELECT * FROM hub_note WHERE project=? AND code=? ORDER BY id DESC",(p,c["code"])):
        rows.append((r["stamp"][:10],"Notatka",r["title"],"notatka",r["id"],0))
    return sorted(rows,key=lambda x:x[0],reverse=True)

def client_name(prompt):
    m=re.search(r"\bdla\s+(?:(?:firmy|klienta|spółki|odbiorcy|kontrahenta)\s+)?(.{1,100}?)(?=\s+(?:na\s+\d+|z\s+(?:folderu|katalogu|transportem|dostawą|marżą|narzutem)|za\s+\d|bez|oraz|i\s+(?:marż\w*|dolicz|transport\w*|dodaj|napisz|wybierz|zrób|przygotuj)|(?:nie\s+)?pokazuj|do\s+\d|w\s+(?:cenie|formacie))\b|[,;!?]|\.(?:\s|$)|$)",prompt,re.I)
    name=m[1].strip(' „”"') if m else ""
    if not name or fold(name) in ("klienta","firmy","odbiorcy","mnie","nas","spolki"):return ""
    from .quotes import check_recipient
    try:check_recipient(name)
    except ValueError:return ""
    return name

def remember_deal(db,p,sheet,previous,client,rows,selected,values,folder,logo,custom,target_margin=None,public_files=None):
    if previous:
        cur=db.execute("UPDATE hub_deal SET active=0 WHERE project=? AND sheet=? AND active=1",(p,previous))
        if cur.rowcount!=1:raise ValueError("Wycena została już zaktualizowana.")
    name=client.strip()
    key=name.casefold()
    if key:
        existing=db.execute("SELECT code FROM hub_contact WHERE project=? AND (name=? COLLATE NOCASE OR code=?)",(p,name,key)).fetchall()
        if len(existing)==1:key=existing[0][0]
        elif not existing:contact(db,p,name)
    row=rows[selected]
    spec=dict(name=name or row["name"],recipient=name,rows=rows,selected=selected,margin=str(target_margin if target_margin is not None else values.margin),
              transport=str(values.delivery),value=str(values.value),currency=row["currency"],folder=folder,custom=bool(custom),public_files=public_files)
    db.execute("INSERT INTO hub_deal(project,sheet,previous,active,client,recipe,logo) VALUES(?,?,?,1,?,?,?)",
               (p,sheet,previous,key,json.dumps(spec,ensure_ascii=False),logo))
    log(db,p,"Oferta",f'Pakiet {sheet} · {spec["name"]} · {values.value} {row["currency"]} netto')

def pending(store,p):
    return store.db.execute("""SELECT h.sheet,h.recipe,h.stamp FROM hub_deal h WHERE project=? AND active=1
        AND EXISTS(SELECT 1 FROM cost_links l WHERE l.draft=h.sheet AND l.project=h.project
          AND NOT EXISTS (SELECT 1 FROM sources s JOIN office_docs d ON d.sid=s.id
            WHERE s.hash=l.source_hash AND s.project=l.project AND """+catalog.ACTIVE+"""))""",(p,)).fetchall()

def manual_place(db,p,draft,current):
    from docx import Document
    from zipfile import ZipFile
    old=db.execute("SELECT data FROM file_versions WHERE project=? AND draft=? AND kind='docx' AND revision=0",(p,draft)).fetchone()
    if not old:return None
    def normalize(data):
        d=Document(BytesIO(data))
        fields=[par for par in d.paragraphs if par.text.startswith("Miejsce dostawy · ")]
        if len(fields)!=1:return None
        place=fields[0].text.split(" · ",1)[1]
        fields[0].text="Miejsce dostawy"
        with ZipFile(BytesIO(data)) as z:
            extra={n:z.read(n) for n in z.namelist() if n.startswith("word/") and n!="word/document.xml"}
        return place,d.element.xml,extra
    before,after=normalize(old[0]),normalize(current)
    if before and after and before[1:]==after[1:]:return after[0]
    return None

def preview(store,p,sheet,*,preserve=False):
    row=store.db.execute("""SELECT h.*,q.mail AS original_mail,d.data AS doc,d.id AS did,s.revision AS sr,d.revision AS dr,b.revision AS pr
        FROM hub_deal h JOIN quote_exports q ON q.sheet=h.sheet AND q.project=h.project
        JOIN sheet_drafts s ON s.id=h.sheet AND s.project=h.project
        JOIN editor_files d ON d.id=q.document AND d.project=h.project
        JOIN editor_files b ON b.id=q.pdf AND b.project=h.project
        WHERE h.project=? AND h.sheet=? AND h.active=1""",(p,sheet)).fetchone()
    if not row:raise ValueError("Brak aktywnej wyceny.")
    spec=json.loads(row["recipe"])
    link=store.db.execute("SELECT * FROM deck_links WHERE project=? AND sheet=?",(p,sheet)).fetchone()
    place=link["place"] if link else ""
    if row["dr"]:place=manual_place(store.db,p,row["did"],row["doc"])
    deck_changed=link and store.db.execute("SELECT 1 FROM editor_files WHERE project=? AND id IN (?,?) AND revision>0",
        (p,link["client"],link["internal"])).fetchone()
    if any((row["sr"],place is None,row["pr"],spec["custom"] and not preserve,deck_changed)):
        raise ValueError("W pakiecie są ręczne zmiany. Przygotuj nową ofertę po ich sprawdzeniu.")
    changes=prices.review(store,p,Draft.open(store,p,sheet).book)
    if not changes:raise ValueError("Wycena nie wymaga aktualizacji.")
    differences=[]
    for change in changes:
        new=change.replacement
        if not new:raise ValueError("Nie można jednoznacznie dopasować nowej stawki. Sprawdź źródło.")
        source=spec["rows"][int(change.row)-5]
        if source["name"]!=change.name or new["price"]<=0:raise ValueError("Sprawdź pozycję cennika.")
        differences.append(f'{change.file} · {change.price} → {new["price"]} {change.currency} · {new["quote"][:150]}')
        for field in ("price","file","label","quote","digest","idx"):source[field]=new[field]
    cost=quotes.calculate(spec["rows"][spec["selected"]],spec["transport"],spec["margin"])
    fixed=quotes.fixed_price(spec["rows"][spec["selected"]],spec["transport"],spec["value"])
    result=dict(sheet=sheet,spec=spec,cost=cost,changes=differences,logo=row["logo"],fixed=fixed,place=place)
    if spec["custom"] and preserve:
        from email import policy
        from email.parser import BytesParser
        original=BytesParser(policy=policy.default).parsebytes(row["original_mail"]).get_body(preferencelist=("plain",)).get_content().replace("\r\n","\n").rstrip("\n")
        product=spec["rows"][spec["selected"]]
        before=quotes.body(product,fixed)
        result["draft"]=quotes.refresh_text(original,before,quotes.body(product,cost))
        result["original"]=original
        quotes.validate_mail(result["draft"],product,cost)
    return result

def regenerate(store,p,plan,render,keep=False):
    if preview(store,p,plan["sheet"],preserve="draft" in plan)!=plan:raise ValueError("Ceny zmieniły się ponownie. Odśwież zestawienie.")
    s=plan["spec"]
    calc=plan["fixed" if keep else "cost"]
    return quotes.save(store,p,s["rows"],s["selected"],calc,s["recipient"],plan["logo"],
                       plan.get("original" if keep else "draft",quotes.body(s["rows"][s["selected"]],calc)),render,s["folder"],previous=plan["sheet"],place=plan["place"],target_margin=s["margin"])

def rollback(store,p,sheet):
    with store.db:
        store.db.execute("BEGIN IMMEDIATE")
        row=store.db.execute("SELECT previous FROM hub_deal WHERE project=? AND active=1 AND sheet=?",(p,sheet)).fetchone()
        if not row or not row[0]:raise ValueError("Nie znaleziono wcześniejszego aktywnego pakietu.")
        store.db.execute("UPDATE hub_deal SET active=0 WHERE project=? AND sheet=?",(p,sheet))
        store.db.execute("UPDATE hub_deal SET active=1 WHERE project=? AND sheet=?",(p,row[0]))
        log(store.db,p,"Cofnięto",f"Pakiet {sheet} → {row[0]}")
        return row[0]

