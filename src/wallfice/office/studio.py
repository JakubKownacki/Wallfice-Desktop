"""Project notes, editable presentation exports and a short-lived LAN scanner."""
from io import BytesIO
from pathlib import Path
import ipaddress, secrets, threading, time, queue
from .local_https import MobileHandler, MobileServer
from PIL import Image,ImageOps
from wallfice.editors.files import DocumentDraft, LIMIT
from . import hub

def notes(store,p,term=""):
    return [dict(x) for x in store.db.execute("""SELECT * FROM hub_note WHERE project=? AND kind='studio'
                 ORDER BY id DESC""",(p,)) if term.casefold() in (x["title"]+"\n"+x["body"]).casefold()]

def minutes(store,p,title,body):
    from wallfice.editors.word import saved
    from docx import Document
    doc=Document()
    doc.add_heading(title,0)
    for line in body.splitlines():
        if line.startswith("#"):doc.add_heading(line.lstrip("# "),1)
        elif line.startswith(("- ","* ")):doc.add_paragraph(line[2:],"List Bullet")
        else:doc.add_paragraph(line)
    return DocumentDraft(store,p,"docx",title,saved(doc)).id

def slides(title,body,style="Bałtyk"):
    from .decks import slides as create_slides
    return create_slides(title,body,style)

MAX=12*1024*1024
def photo(raw,turn=0):
    if len(raw)>MAX:raise ValueError("Maksymalnie 12 MB na zdjęcie.")
    with Image.open(BytesIO(raw),formats=("JPEG","PNG","WEBP")) as img:
        if img.width*img.height>25000000:raise ValueError("Maksymalnie 25 megapikseli.")
        img.thumbnail((2400,2400))
        page=ImageOps.exif_transpose(img).convert("RGB")
        if turn:page=page.rotate(turn,expand=True)
        out=BytesIO()
        page.save(out,"JPEG",quality=89)
        return out.getvalue()

def scanned(store,p,title,pages):
    from pypdf import PdfWriter, PdfReader
    if not 1<=len(pages)<=40:raise ValueError("Wybierz od 1 do 40 zdjęć.")
    writer=PdfWriter()
    for data in pages:
        with Image.open(BytesIO(data)) as img:
            buf=BytesIO()
            img.save(buf,"PDF",resolution=max(img.size)/11.69,quality=90)
            writer.add_page(PdfReader(buf).pages[0])
    output=BytesIO()
    writer.write(output)
    if output.tell()>LIMIT:raise ValueError("Podziel skan na mniejsze części (64 MB).")
    return DocumentDraft(store,p,"pdf",title,output.getvalue()).id

PAGE="""<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width, initial-scale=1">
<style>body{margin:8%;font:18px system-ui;color:#183852}button,input{font:inherit;margin:12px 0;width:100%}button{padding:14px;background:#057367;color:white;border:0;border-radius:10px}</style>
<h2>Wallfice · skaner</h2>Zdjęcie trafi do otwartego okna na komputerze. Do 12 MB.
<input type=file accept="image/jpeg,image/png,image/webp" capture=environment id=pick>
<button id=send>Prześlij stronę</button><p id=msg></p>
<script>const key=location.hash.slice(1);send.onclick=async()=>{if(!pick.files.length)return;
send.disabled=true;msg.textContent='Wysyłanie…';try{let r=await fetch('/page',{method:'POST',headers:{Authorization:'Bearer '+key},body:pick.files[0]});
if(!r.ok)throw Error();msg.textContent='Przesłano do podglądu';pick.value=''}catch(e){msg.textContent='Sprawdź połączenie, rozmiar i ważność kodu.'}finally{send.disabled=false}}</script>"""

class Scanner:
    def __init__(self,address):
        if not ipaddress.IPv4Address(address).is_private:raise ValueError("Wybierz prywatny adres.")
        self.token=secrets.token_urlsafe(27)
        self.pages=queue.Queue(4)
        self.until=time.monotonic()+300
        owner=self
        class Handler(MobileHandler):
            def log_message(self,*a):pass
            def setup(self):
                self.request.settimeout(12)
                super().setup()
            def valid(self):
                return time.monotonic()<owner.until and ipaddress.ip_address(self.client_address[0]).is_private and self.headers.get("Host")==owner.host
            def do_GET(self):
                if self.path!="/" or not self.valid():return self.send_error(403)
                self.send_response(200)
                self.send_header("Content-Type","text/html; charset=utf-8")
                self.send_header("Cache-Control","no-store")
                self.send_header("Referrer-Policy","no-referrer")
                self.end_headers()
                self.wfile.write(PAGE.encode())
            def do_POST(self):
                if not self.valid() or self.path!="/page" or not secrets.compare_digest(
                    self.headers.get("Authorization","").encode(),("Bearer "+owner.token).encode()):
                    return self.send_error(403)
                try:n=int(self.headers.get("Content-Length","0"))
                except ValueError:n=0
                if not 0<n<=MAX:return self.send_error(413)
                if owner.pages.full():return self.send_error(429)
                try:
                    data=self.rfile.read(n)
                    self.received=True
                    if len(data)!=n:raise ValueError()
                    owner.pages.put_nowait(photo(data))
                except Exception:return self.send_error(400)
                self.send_response(204)
                self.end_headers()
        self.server=MobileServer(address,Handler)
        self.host="%s:%d"%self.server.server_address
        self.url="https://"+self.host+"/#"+self.token
        threading.Thread(target=self.server.serve_forever,args=(.1,),daemon=True).start()

    def close(self):
        self.until=0
        self.server.shutdown()
        self.server.server_close()


def monthly_summary(store,p):
    from collections import defaultdict
    from . import automation
    from decimal import Decimal
    from datetime import date,timedelta
    groups=[]
    errors=0
    for group,fetch in (("Sprzedaż",automation.sales_data),("Faktury",automation.costs)):
        rows,issues=fetch(store,p)
        errors+=len(issues)
        buckets=defaultdict(list)
        for x in rows:
            if not x["period"]:
                errors+=1
                continue
            buckets[x["period"],x["unit"],x["basis"]].append(x)
        def amount(items):return sum(Decimal(i["amount"]) for i in items)
        for (period,unit,basis),items in sorted(buckets.items(),reverse=True):
            prev=(date.fromisoformat(period+"-01")-timedelta(days=1)).strftime("%Y-%m")
            prior=buckets.get((prev,unit,basis))
            diff=f"{amount(items)-amount(prior):+.2f}" if prior else "—"
            groups.append(([group,period,unit,basis,f"{amount(items):.2f}",diff,str(len(items))],items))
    return groups, errors
