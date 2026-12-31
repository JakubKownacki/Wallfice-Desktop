"""Read cached project mail and resume an attachment's independent working copy."""
from dataclasses import dataclass
from email import policy
from email.parser import BytesParser
from hashlib import sha256
from pathlib import PureWindowsPath
import json
from wallfice.domain.language import fold
from wallfice.editors.files import DocumentDraft,read_file
from wallfice.sheets.workspace import Draft
from .catalog import ACTIVE

SCHEMA="""CREATE TABLE IF NOT EXISTS mail_working_files(
    project INTEGER NOT NULL, sid INTEGER NOT NULL, part INTEGER NOT NULL, digest TEXT NOT NULL,
    kind TEXT NOT NULL, draft INTEGER NOT NULL, PRIMARY KEY(project,sid,part,digest));"""


def senders(store,project):
    from email.utils import parseaddr
    rows=store.db.execute("""SELECT DISTINCT json_extract(s.meta,'$.from') FROM sources s
        JOIN office_docs d ON d.sid=s.id AND d.project=s.project
        WHERE s.project=? AND s.ext='.eml' AND """+ACTIVE,(project,))
    addresses={parseaddr(r[0] or "")[1].casefold() for r in rows}
    return sorted(a for a in addresses if a)


def messages(store,project,query='',limit=100,*,sender=None):
    from email.utils import parseaddr
    required=sender
    rows=store.db.execute("""
        SELECT s.id,s.name,s.meta FROM sources s JOIN office_docs d ON d.sid=s.id AND d.project=s.project
        WHERE s.project=? AND s.ext='.eml' AND """+ACTIVE+"""
        ORDER BY coalesce(json_extract(s.meta,'$.date'),'') DESC,s.id DESC""",(project,))
    term=fold(query.strip())
    result=[]
    for row in rows:
        meta=json.loads(row['meta'])
        subject=meta.get('subject') or row['name']
        sender=meta.get('from','')
        if required and parseaddr(sender)[1].casefold()!=required:
            continue
        if term and term not in fold(subject+' '+sender):
            continue
        result.append((row['id'],subject,sender,meta.get('date','')))
        if len(result)>=limit:break
    return result


@dataclass(frozen=True)
class Attachment:
    number:int
    name:str
    kind:str
    data:bytes


def read(store,project,sid):
    src=store.source(sid)
    if not src or src['project']!=project or src['ext']!='.eml':
        raise ValueError('Wiadomość poza projektem.')
    path=store.files/(src['hash']+'.eml')
    raw=read_file(path)
    if sha256(raw).hexdigest()!=src['hash']:raise ValueError('Kopia wiadomości jest uszkodzona.')
    msg=BytesParser(policy=policy.default).parsebytes(raw)
    body='\n\n'.join(part['text'] for part in src['parts'] if part['label']=='Treść wiadomości' and not part.get('attachment_hash'))
    items=[]
    for n,item in enumerate(msg.iter_attachments()):
        name=PureWindowsPath(item.get_filename() or 'Załącznik').name
        kind=PureWindowsPath(name).suffix.lower()[1:]
        data=item.get_payload(decode=True)
        if isinstance(data,bytes):
            items.append(Attachment(n,name,kind,data))
    return src['meta'],body,items


def attachment_draft(store,project,sid,number):
    _,_,files=read(store,project,sid)
    item=next((x for x in files if x.number==number),None)
    if item is None or item.kind not in ('xlsx','xlsm','docx','pdf'):
        raise ValueError('Obsługiwane edytory: DOCX, PDF, XLSX i XLSM.')
    kind,data=item.kind,item.data
    key=(project,sid,number,sha256(data).hexdigest())
    db=store.db
    def mapped():
        return db.execute('SELECT draft FROM mail_working_files WHERE project=? AND sid=? AND part=? AND digest=?',key).fetchone()
    row=mapped()
    sheet=kind in ('xlsx','xlsm')
    if row is None:
        if sheet:
            from wallfice.sheets.book import Book
            Book(data)
        elif kind=='docx':
            from wallfice.editors.word import load
            load(data)
        else:
            from wallfice.editors.pdf import reader
            reader(data)
        title=PureWindowsPath(item.name).stem
        with db:
            claim=db.execute('INSERT OR IGNORE INTO mail_working_files VALUES(?,?,?,?,?,0)',(*key,kind))
            if claim.rowcount:
                if sheet:
                    cur=db.execute('INSERT INTO sheet_drafts(project,title,original) VALUES(?,?,?)',(project,title,data))
                else:
                    cur=db.execute('INSERT INTO editor_files(project,kind,title,data) VALUES(?,?,?,?)',(project,kind,title,data))
                db.execute('UPDATE mail_working_files SET draft=? WHERE project=? AND sid=? AND part=? AND digest=?',(cur.lastrowid,*key))
            row=mapped()
    return (kind,Draft.open(store,project,row[0]) if sheet else DocumentDraft.open(store,project,kind,row[0]))


def working_id(store,project,sid,item):
    return store.db.execute('SELECT draft FROM mail_working_files WHERE project=? AND sid=? AND part=? AND digest=?',
                            (project,sid,item.number,sha256(item.data).hexdigest())).fetchone()


def reply_headers(store,project,sid):
    from email.parser import BytesHeaderParser
    from email.utils import parseaddr
    src=store.source(sid)
    if not src or src['project']!=project or src['ext']!='.eml':
        raise ValueError('Wiadomość poza projektem.')
    path=store.files/(src['hash']+'.eml')
    with path.open('rb') as f:
        msg=BytesHeaderParser(policy=policy.default).parse(f,headersonly=True)
    subject=' '.join(str(msg.get('Subject','')).splitlines())
    if not subject.lower().startswith(('re:','odp:')):subject='Re: '+subject
    recipient=parseaddr(str(msg.get('Reply-To') or msg.get('From') or ''))[1]
    return recipient,subject,msg


def make_reply(store,project,sid,to,subject,body,selected):
    """Export a local unsent reply. Each attachment is an explicitly chosen project version."""
    import re
    from email.message import EmailMessage
    from email.utils import getaddresses
    from wallfice.sheets.advanced import baked
    if not body.strip():raise ValueError('Wpisz treść odpowiedzi.')
    if any(c in to+subject for c in '\r\n') or not subject.strip():raise ValueError('Sprawdź adres i temat.')
    addresses=getaddresses([to])
    if not addresses or any(not re.fullmatch(r'[^\s@<>]+@[^\s@<>]+',a) for _,a in addresses):
        raise ValueError('Wpisz poprawny adres odbiorcy.')
    _,_,files=read(store,project,sid)
    _,_,original=reply_headers(store,project,sid)
    msg=EmailMessage(policy=policy.SMTP)
    msg['X-Unsent']='1'
    msg['To']=to
    msg['Subject']=subject
    # Retain message IDs only, including for messages with folded references.
    ids=re.findall(r'<[^<>\s]+>',str(original.get('Message-ID','')))
    if ids:
        msg['In-Reply-To']=ids[-1]
        chain=re.findall(r'<[^<>\s]+>',str(original.get('References','')))
        msg['References']=' '.join((chain+[ids[-1]])[-25:])
    msg.set_content(body)
    media={'docx':'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
           'pdf':'application/pdf','xlsx':'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
           'xlsm':'application/vnd.ms-excel.sheet.macroEnabled.12'}
    total=0
    by_part={a.number:a for a in files}
    for number in dict.fromkeys(selected):
        item=by_part.get(number)
        if item is None:raise ValueError('Brak wybranego załącznika.')
        row=working_id(store,project,sid,item)
        payload=item.data
        if row:
            if item.kind in ('xlsx','xlsm'):
                payload=baked(Draft.open(store,project,row[0]).book)
            else:
                payload=DocumentDraft.open(store,project,item.kind,row[0]).data
        total+=len(payload)
        if total>64*1024*1024:raise ValueError('Suma załączników przekracza 64 MB.')
        main,sub=media.get(item.kind,'application/octet-stream').split('/',1)
        msg.add_attachment(payload,maintype=main,subtype=sub,filename=item.name)
    return msg.as_bytes()


def reply_state(store,project,sid):
    row=store.db.execute('SELECT signature,draft FROM local_drafts WHERE project=? AND slot=?',
                         (project,'mail-reply/'+str(sid))).fetchone()
    return (row[0],json.loads(row[1])) if row else ('',{})


def save_reply_state(store,project,sid,previous,values):
    blob=json.dumps(values,ensure_ascii=False,sort_keys=True)
    signature=sha256(blob.encode('utf8')).hexdigest()
    if signature==previous:return signature
    slot='mail-reply/'+str(sid)
    with store.db:
        changed=store.db.execute("""
            INSERT INTO local_drafts(project,slot,signature,draft) VALUES(?,?,?,?)
            ON CONFLICT(project,slot) DO UPDATE SET signature=excluded.signature,draft=excluded.draft
            WHERE local_drafts.signature=? OR local_drafts.signature=excluded.signature""",
            (project,slot,signature,blob,previous))
        if not changed.rowcount:raise ValueError('Szkic zmienił się w innym oknie. Zapisz swoją wersję do EML.')
    return signature


def follow_up(store,p,sid,day):
    from datetime import date
    if day < date.today():raise ValueError("Wybierz dzisiejszy lub późniejszy termin.")
    meta,_,_=read(store,p,sid)
    title="Wróć do wiadomości · "+(meta.get("subject") or "Bez tematu")[:120]
    iso=day.isoformat()
    with store.db:
        store.db.execute("BEGIN IMMEDIATE")
        row=store.db.execute("""SELECT r.id FROM reminders r JOIN reminder_sources rs ON r.id=rs.reminder
            WHERE r.project=? AND rs.source=? AND r.day=? AND r.title=?""",(p,sid,iso,title)).fetchone()
        if row:return row[0]
        ident=store.db.execute("INSERT INTO reminders(project,title,day) VALUES(?,?,?)",(p,title,iso)).lastrowid
        store.db.execute("INSERT INTO reminder_sources VALUES(?,?,?,?)",(ident,sid,"Treść wiadomości",meta.get("from","")[:180]))
    return ident
