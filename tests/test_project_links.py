"""Cross-tool contracts, project isolation and output privacy."""
from types import SimpleNamespace
import sqlite3
from email.parser import BytesParser
from email import policy
from decimal import Decimal
import pytest
from wallfice.office import planner,project_links as links

@pytest.mark.parametrize('ext,action',[
    ('DOCX','doc_slides'),('docx','doc_site'),('pdf','cards'),('pdf','voice'),
    ('pptx','slides_pdf'),('xlsx','chart_slides'),('xlsx','report'),('JPEG','ad'),
    ('png','product'),('webp','movie'),('mp4','captions'),('mov','timeline'),
    ('wav','audio'),('vtt','voice'),('srt','voice'),('html','repair'),('txt','reader'),
    ('epub','reader'),('zip','unzip'),('csv','order'),('jpg','photo_site')])
def test_routes(ext,action):
    result=links.choices('plik.'+ext)
    assert action in result and 'mail' in result and 'attach' in result

def test_unsuitable_routes():
    assert not links.choices('plik.exe')
    assert 'mail' not in links.choices('plik.eml')
    assert 'ad' not in links.choices('Opis.txt')
    assert 'order' not in links.choices('film.mp4')

def test_result_is_image_first(tmp_path):
    for name in ['Opis.txt','Produkt-02.png','Produkt-01.png','ukryty.dat']:
        (tmp_path/name).touch()
    assert [f.name for f in links.export_files(tmp_path,5)]==['Produkt-01.png','Opis.txt','Produkt-02.png']
    assert not links.export_files(tmp_path,9)

def test_reuse_quote():
    old=dict(id='z',client='A',title='Usługa',status=2,deposit='15',paid='10',value='90',history='Kontakt',paths=['a.pdf'])
    q=dict(order_id='z',client='A',title='Usługa',pdf='b.pdf',quote_hash='old')
    def transfer(data=q):
        return links.order_from_quote(dict(orders=[old]),data,Decimal('100'),True,'new','test')
    new=transfer()
    assert new['id']=='z' and new['status']==2 and new['deposit']=='15' and new['paid']=='10'
    assert new['history'].startswith('Kontakt') and new['paths']==['a.pdf']
    assert transfer(dict(q,quote_hash='new'))['paths']==['b.pdf','a.pdf']
    assert old['value']=='90' and old['history']=='Kontakt'
    for other in (dict(q,client='B'),dict(q,order_id='missing')):
        with pytest.raises(ValueError):transfer(other)
    old['status']=4
    with pytest.raises(ValueError):transfer()
    old.update(status=1,paid='95')
    with pytest.raises(ValueError):transfer()

def test_pending():
    assert not links.pending_order({'paths':[],'status':0,'value':'0'})
    assert links.pending_order({'deposit':'15'})
    assert links.pending_order(dict(id='z',client='A',title='',status=1))
    assert not links.pending_order(dict(id='z',client='A',title='B',status=1))
    quote=dict(client='A',title='R',rate='12',order_id='z')
    orders=[dict(id='z',quotation=quote)]
    assert not links.unsaved_quote(quote,orders)
    assert links.unsaved_quote(dict(quote,rate='50'),orders)
    assert links.unsaved_quote({'rate':'12'},orders)

def test_schedule_preserves_alarm():
    db=sqlite3.connect(':memory:');db.row_factory=sqlite3.Row
    db.execute('CREATE TABLE dom_items(id INTEGER PRIMARY KEY,title,kind,path,body,day,cents,created)')
    s=SimpleNamespace(db=db)
    z=dict(id='a',status=1,client='K',title='P',deadline='2030-05-01',contact='private',deposit=20)
    ident=links.schedule(s,1,z)
    planner.put(db,'K · P','Termin',z['deadline'],'11:10',2,ident=ident)
    assert links.schedule(s,1,z)==ident
    z['deadline']='2030-05-03'
    assert links.schedule(s,1,z)==ident
    rows=planner.entries(db)
    assert len(rows)==1 and rows[0]['at_time']=='11:10' and rows[0]['lead']==2
    assert 'private' not in str(rows)
    assert links.schedule(s,2,dict(z,title='Inny'))!=ident
    db.execute('UPDATE home_alarm SET done=1')
    with pytest.raises(ValueError):links.schedule(s,1,dict(z,deadline='2030-05-12'))
    with pytest.raises(ValueError):links.schedule(s,1,dict(z,status=4))
    db.close()

@pytest.mark.parametrize('address',['a@b\nBcc: spam@x','a@b,c@d','a@b;c@d','zły adres','a@b@c'])
def test_bad_email(address):
    with pytest.raises(ValueError):links.eml('a.pdf',b'a',address,'','')

def test_draft():
    raw=links.eml('/private/Żółć.pdf',b'content','','Wycena','Dzień dobry')
    m=BytesParser(policy=policy.default).parsebytes(raw)
    assert b'/private' not in raw and 'To' not in m and m['X-Unsent']=='1'
    f,=m.iter_attachments()
    assert f.get_filename()=='Żółć.pdf' and f.get_payload(decode=True)==b'content'
    with pytest.raises(ValueError):links.eml('a',b'','','A\r\nBcc: a@b','')
    with pytest.raises(ValueError):links.eml('a',bytes(links.LIMIT+1),'','','')

def test_subtitles():
    assert links.script_for('a.srt',b'1\n00:00:00,000 --> 00:00:01,300\n<i>Tekst</i>\n',lambda:False)=='Tekst'
