"""Isolated simulation. No HTTP, DNS or SMTP. No user's inbox or email address."""
from pathlib import Path
from unittest.mock import patch
from email.message import EmailMessage
from email.parser import BytesParser
from email import policy
from urllib.error import HTTPError
from hashlib import sha256
from io import BytesIO
from base64 import urlsafe_b64encode
from docx import Document
import tempfile,os
from wallfice.storage.workspace import Workspace
from wallfice.office import catalog,google_mail as api,inbox
def replay(s,p):
    db=s.db
    email='konto@example.test'
    i=catalog.subscribe(db,p,'google',email)
    src=db.execute('SELECT * FROM office_inputs WHERE id=?',(i,)).fetchone()
    labels={'primary':'INBOX','trash':'TRASH','junk':'SPAM','skip':'DRAFT','large':'INBOX'}
    changes=[]
    count=[]
    def fetch(uri,**kw):
        if uri=='profile':return {'historyId':'1','emailAddress':email}
        if uri=='messages':return {'messages':[{'id':k} for k in labels]}
        if uri=='history':
            if changes and changes[0]=='expired':
                changes.clear()
                raise HTTPError('https://example.test/',404,'expired',{},None)
            history=list(changes);changes.clear()
            return {'history':history,'historyId':'2'}
        key=uri.split('/')[-1]
        if kw.get('format')=='raw':
            count.append(key)
            m=EmailMessage();m['Subject']='Sprawa 18';m['From']='firma@example.test'
            m.set_content('Cena pozycji 99 zł.')
            return {'raw':urlsafe_b64encode(m.as_bytes()).decode()}
        return dict(id=key,threadId='t'+key,labelIds=[labels[key]],internalDate='1300000000000',
                    sizeEstimate=(30<<20) if key=='large' else 500,
                    payload={'headers':[{'name':'Subject','value':'Duża przesyłka '+key},{'name':'From','value':'info@example.test'}]})
    def sync(stop=False):return api.synchronize(s,src,None,lambda:stop,lambda _:None,fetch=fetch,limit=2)
    def queue():return db.execute('SELECT COUNT(*) FROM work_api_queue where input=?',(i,)).fetchone()[0]
    def state():return [tuple(r) for r in db.execute('select item,sid,active,issue from office_origins where input=? order by item',(i,))]
    try:sync(True)
    except InterruptedError:pass
    else:raise AssertionError
    assert queue()==5
    for remaining in (3,1,0):
        sync();assert queue()==remaining
    before=state()
    assert count==['primary'] and len(before)==2 and any('25 MB' in str(row[-1]) for row in before),before
    print('M05 5 queued, then 3/1/0. Downloaded body only for INBOX, 30 MiB header only.',flush=True)
    for label,active in [('TRASH',0),('INBOX',1)]:
        labels['primary']=label
        changes.append({'labelsAdded':[{'message':{'id':'primary'}}]})
        sync()
        assert next(row[2] for row in state() if row[0].endswith('/primary'))==active
    changes.append('expired');assert sync()
    for _ in range(8):
        if not sync():break
    assert queue()==0 and state()==before and count==['primary']
    print('M05 trash/restore/404 full refresh, no duplicate origin or redownload',flush=True)

def main(path):
    home=path/'test'
    store=Workspace(home)
    p=store.new_project('Konto A');other=store.new_project('Konto B')
    replay(store,p)
    for project,number in [(p,11),(other,18)]:
        m=EmailMessage();m['Subject']='Łódź sekcja dokumentów'
        m['From']=f'firma{number}@example.test';m['To']='biuro@example.test'
        m['Reply-To']=f'oferta{number}@example.test';m['Message-ID']=f'<case-{number}@example.test>'
        m.set_content(f'Cena {number} zł');m.add_alternative(f'<p>Cena {number} zł</p><img src="https://example.test/test">',subtype='html')
        for k in (0,1):
            d=Document();d.add_paragraph(f'Wariant {number}/{k}');data=BytesIO();d.save(data)
            m.add_attachment(data.getvalue(),maintype='application',subtype='vnd.openxmlformats-officedocument.wordprocessingml.document',filename='Oferta.docx')
        f=path/f'oferta-{number}.eml';f.write_bytes(m.as_bytes())
        for _ in range(2):store.import_path(project,f)
        messages=inbox.messages(store,project,'sekcja')
        assert len(messages)==1
        sid=messages[0][0]
        meta,body,items=inbox.read(store,project,sid)
        assert f'Cena {number}' in body and len(items)==2 and items[0].name==items[1].name
        assert items[1].data==data.getvalue() and items[0].data!=items[1].data
        recipient,subject,raw=inbox.reply_headers(store,project,sid)
        assert recipient==m['Reply-To']
        doc=dict(to=recipient,subject=subject,body='Treść poprawiona ręcznie\nAnna',selected=[items[1].number])
        sig=inbox.save_reply_state(store,project,sid,'',doc)
        store.db.close();store=Workspace(home)
        assert inbox.reply_state(store,project,sid)==(sig,doc)
        answer=BytesParser(policy=policy.default).parsebytes(inbox.make_reply(store,project,sid,**doc))
        assert answer['To']==recipient and answer['In-Reply-To']==m['Message-ID'] and answer['X-Unsent']=='1'
        assert next(answer.iter_attachments()).get_payload(decode=True)==data.getvalue()
        try:inbox.read(store,other if project==p else p,sid)
        except ValueError:pass
        else:raise AssertionError
        print('M06/M07/M08 project',number,'OK, duplicate EML, two DOCX, Reply-To, reopen, X-Unsent, selected bytes, isolation',flush=True)
    store.db.close()
if __name__=='__main__':
    with tempfile.TemporaryDirectory() as work,patch('socket.socket.connect',side_effect=AssertionError('network')) as connect:
        os.environ['WALLFICE_HOME']=work
        main(Path(work));connect.assert_not_called()
