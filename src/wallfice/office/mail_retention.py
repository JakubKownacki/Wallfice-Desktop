"""Manage local subscriptions only. No server API or caller-provided file path."""
from dataclasses import dataclass
import json
import hashlib
import re
from .memory import SHIFT

SCHEMA="""
CREATE TABLE IF NOT EXISTS mail_archive(project INTEGER,input INTEGER,address TEXT,sid INTEGER,
 PRIMARY KEY(project,input,sid));
CREATE TABLE IF NOT EXISTS mail_kept_draft(project INTEGER,sid INTEGER,body TEXT,
 PRIMARY KEY(project,sid,body));
CREATE TABLE IF NOT EXISTS mail_gc(project INTEGER,digest TEXT,PRIMARY KEY(project,digest));
CREATE TABLE IF NOT EXISTS retired_source(id INTEGER PRIMARY KEY);
"""

@dataclass(frozen=True)
class Scope:
    project: int
    account: int
    address: str
    detached: bool
    rows: tuple
    protected: int
    bytes: int

def archives(store,project):
    return store.db.execute("SELECT DISTINCT input,address FROM mail_archive WHERE project=? ORDER BY input",(project,)).fetchall()

def drafts(store,project):
    return [r[0] for r in store.db.execute(
        'SELECT body FROM mail_kept_draft WHERE project=? ORDER BY sid DESC,rowid DESC',(project,))]

def _file(store,digest):
    if not re.fullmatch('[a-f0-9]{64}',digest) or store.files.is_symlink() or store.files.resolve().parent!=store.home.resolve():
        raise ValueError('Nie można potwierdzić ścieżki kopii poczty.')
    p=store.files/(digest+'.eml')
    if p.is_symlink() or (p.exists() and not p.is_file()):
        raise ValueError('Nie można potwierdzić pliku kopii poczty.')
    return p

def inspect(store,project,account):
    db=store.db
    live=db.execute("SELECT address FROM office_inputs WHERE id=? AND project=? AND kind IN ('google','gmail')",
                    (account,project)).fetchone()
    name=live or db.execute('SELECT address FROM mail_archive WHERE input=? AND project=?',(account,project)).fetchone()
    if not name:raise ValueError('Konto nie należy do wybranego projektu.')
    # A manually added source, another origin or explicit project evidence takes precedence.
    rows=db.execute("""SELECT s.id,s.hash,d.managed,
      EXISTS(SELECT 1 FROM office_origins WHERE sid=s.id AND input<>?)
      OR EXISTS(SELECT 1 FROM mail_archive WHERE sid=s.id AND input<>?)
      OR EXISTS(SELECT 1 FROM old_origins WHERE sid=s.id)
      OR EXISTS(SELECT 1 FROM work_decisions WHERE sid=s.id)
      OR EXISTS(SELECT 1 FROM artifact_evidence WHERE sid=s.id)
      OR EXISTS(SELECT 1 FROM hub_binding WHERE sid=s.id)
      OR EXISTS(SELECT 1 FROM dl_attach WHERE sid=s.id)
      OR EXISTS(SELECT 1 FROM dl_line WHERE sid=s.id)
      OR EXISTS(SELECT 1 FROM dl_event WHERE sid=s.id)
      OR EXISTS(SELECT 1 FROM dl_constraint WHERE sid=s.id)
      OR EXISTS(SELECT 1 FROM reminder_sources WHERE source=s.id),
      EXISTS(SELECT 1 FROM sources t WHERE t.hash=s.hash AND t.ext=s.ext AND t.id<>s.id)
      FROM sources s JOIN office_docs d ON d.sid=s.id AND d.project=s.project
      WHERE s.project=? AND s.ext='.eml' AND s.id IN (
        SELECT sid FROM office_origins WHERE input=? UNION SELECT sid FROM mail_archive WHERE input=? AND project=?
      ) ORDER BY s.id""",(account,account,project,account,account,project))
    items=[]
    size=protected=0
    for sid,digest,managed,pinned,shared in rows:
        remove=bool(managed and not pinned)
        if not remove:protected+=1
        elif not shared:
            path=_file(store,digest)
            if path.exists():size+=path.stat().st_size
        items.append((sid,digest,remove,shared))
    return Scope(project,account,name[0],not live,tuple(items),protected,size)

def _keep(db,p,sid,account,remove):
    clause='project=? AND sid=?'
    args=(p,sid)
    if not remove:
        clause+=' AND account=?'
        args+=(account,)
    bodies=set()
    for table,extra in [('desk_replies',' AND edited=1'),('thread_edits','')]:
        bodies.update(r[0] for r in db.execute(f'SELECT draft FROM {table} WHERE {clause}'+extra,args))
        db.execute(f'DELETE FROM {table} WHERE {clause}',args)
    if remove:
        slot='mail-reply/'+str(sid)
        row=db.execute('SELECT draft FROM local_drafts WHERE project=? AND slot=?',(p,slot)).fetchone()
        if row:
            value=json.loads(row[0])
            if not isinstance(value.get('body'),str):
                raise ValueError('Sprawdź szkic przed usunięciem wiadomości.')
            bodies.add(value['body'])
            db.execute('DELETE FROM local_drafts WHERE project=? AND slot=?',(p,slot))
    db.executemany('INSERT OR IGNORE INTO mail_kept_draft VALUES(?,?,?)',((p,sid,text) for text in bodies if text.strip()))

def _erase(db,p,sid,digest,shared):
    db.execute('DELETE FROM memory_text WHERE rowid BETWEEN ? AND ?',(sid<<SHIFT,((sid+1)<<SHIFT)-1))
    db.execute('DELETE FROM memory_attachment WHERE mail=?',(sid,))
    for table in ('desk_notes','desk_attempts','desk_revisions','auto_mail','project_facts','today_import',
                  'office_pages','office_docs','work_links','work_case_index','dl_fragment','dl_page','hub_event','mail_working_files'):
        db.execute(f'DELETE FROM {table} WHERE sid=?',(sid,))
    db.execute('INSERT OR IGNORE INTO retired_source VALUES(?)',(sid,))
    db.execute("DELETE FROM sources WHERE id=? AND project=? AND hash=? AND ext='.eml'",(sid,p,digest))
    if not shared:db.execute('INSERT OR IGNORE INTO mail_gc VALUES(?,?)',(p,digest))

def cleanup(store,project):
    # Commit the index change first. A locked file can then be removed on a later retry.
    db=store.db
    if db.in_transaction:raise ValueError('Trwa zapis projektu. Spróbuj ponownie.')
    with db:
        db.execute('BEGIN IMMEDIATE')
        for digest, in db.execute('SELECT digest FROM mail_gc WHERE project=?',(project,)).fetchall():
            if not db.execute("SELECT 1 FROM sources WHERE hash=? AND ext='.eml'",(digest,)).fetchone():
                try:
                    path=_file(store,digest)
                    if path.exists():
                        with path.open("rb") as stream:
                            if hashlib.file_digest(stream,"sha256").hexdigest()!=digest:continue
                        path.unlink()
                except (OSError,ValueError):continue
            db.execute('DELETE FROM mail_gc WHERE project=? AND digest=?',(project,digest))
    return db.execute('SELECT count(*) FROM mail_gc WHERE project=?',(project,)).fetchone()[0]

def apply(store,scope,*,erase):
    db=store.db
    p,i=scope.project,scope.account
    if db.in_transaction:raise ValueError('Trwa zapis projektu. Spróbuj ponownie.')
    with db:
        db.execute('BEGIN IMMEDIATE')
        if inspect(store,p,i)!=scope:
            raise ValueError('Lista wiadomości zmieniła się. Sprawdź ją ponownie.')
        if scope.detached and not erase:raise ValueError('Konto już odłączono.')
        if erase:db.execute('DELETE FROM mail_archive WHERE project=? AND input=?',(p,i))
        else:
            db.executemany('INSERT OR IGNORE INTO mail_archive VALUES(?,?,?,?)',
                           ((p,i,scope.address,sid) for sid,*_ in scope.rows))
        for sid,digest,remove,shared in scope.rows:
            if erase:
                _keep(db,p,sid,i,remove)
                if remove:_erase(db,p,sid,digest,shared)
        if not scope.detached:
            for table in ('work_api_state','work_api_queue','work_api_seen','work_oauth','office_pending',
                          'office_mail_state','office_origins','mail_success','hub_rights','output_rights'):
                db.execute(f'DELETE FROM {table} WHERE input=?',(i,))
            db.execute('DELETE FROM office_inputs WHERE id=? AND project=?',(i,p))
    return cleanup(store,p) if erase else 0
