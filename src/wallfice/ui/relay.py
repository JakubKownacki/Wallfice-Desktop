"""Short local sessions. One transfer direction per session. No automatic clipboard reads."""
import ssl,tempfile,threading,ipaddress,secrets,queue,time,datetime
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from urllib.parse import quote,unquote
from pathlib import Path
from PySide6.QtCore import QTimer,Qt
from PySide6.QtWidgets import QDialog,QFileDialog,QInputDialog,QApplication,QVBoxLayout,QPlainTextEdit
from wallfice.office import guard,delivery_mobile,quick
from .dom_widgets import row,label,btn,confirm,pixmap,notice,save

TYPES=quick.PHOTOS|quick.DOCUMENTS|quick.MEDIA|{'.txt','.csv','.epub','.md'}
PAGE="""<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Wallfice</title><style>body{background:#eef6f7;color:#173850;font:17px system-ui;max-width:440px;margin:6vh auto;padding:24px}
button,input,textarea{display:block;width:100%;margin:16px 0;padding:16px;border:0;border-radius:10px;font:inherit;box-sizing:border-box}
button{color:white;background:#087360}textarea{height:160px}#msg{white-space:pre-wrap}</style>
<h1>Wallfice</h1><div id="actions"></div><p id="msg"></p><script>
const token=location.hash.slice(1), mode='MODE', box=document.getElementById('actions'), msg=document.getElementById('msg')
history.replaceState(null,'','/')
function btn(t,fn){let b=document.createElement('button');b.textContent=t;box.append(b);b.onclick=async()=>{b.disabled=true;try{await fn()}catch(e){msg.textContent='Sprawdź połączenie, rozmiar i ważność kodu.'}finally{b.disabled=false}}}
async function call(body,name){const r=await fetch('/task',{method:'POST',headers:{Authorization:'Bearer '+token,'X-Name':encodeURIComponent(name||'')},body:body||''});if(!r.ok)throw Error();return r}
if(mode==='send')btn('Pobierz wybrany plik',async()=>{const r=await call();let a=document.createElement('a');a.href=URL.createObjectURL(await r.blob());a.download=decodeURIComponent(r.headers.get('X-Name'));a.click();msg.textContent='Sprawdź pobrane pliki.'})
if(mode==='receive'){let i=document.createElement('input');i.type='file';box.append(i);btn('Prześlij do komputera',async()=>{let f=i.files[0];if(!f||f.size>32000000)throw Error();await call(f,f.name);i.value='';msg.textContent='Odbierz plik na komputerze.'})}
if(mode==='text'){let t=document.createElement('textarea');t.placeholder='Wpisz lub wklej tekst';box.append(t);btn('Wyślij tekst do komputera',async()=>{await call(t.value);msg.textContent='Odbierz tekst na komputerze.'})}
if(mode==='remote')for(const [v,t] of [['next','Następny slajd'],['back','Poprzedni slajd'],['dark','Wygaszanie']])btn(t,()=>call(v))
</script>"""

def tls(address):
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes,serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    key=ec.generate_private_key(ec.SECP256R1())
    name=x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME,'Wallfice')])
    now=datetime.datetime.now(datetime.timezone.utc)
    cert=(x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
        .serial_number(x509.random_serial_number()).not_valid_before(now-datetime.timedelta(minutes=5))
        .not_valid_after(now+datetime.timedelta(hours=1)).add_extension(x509.SubjectAlternativeName([x509.IPAddress(ipaddress.ip_address(address))]),False).sign(key,hashes.SHA256()))
    ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    with tempfile.TemporaryDirectory() as td:
        file=Path(td)/'keys.pem'
        file.write_bytes(key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.NoEncryption())+cert.public_bytes(serialization.Encoding.PEM))
        ctx.load_cert_chain(str(file))
    return ctx,cert.fingerprint(hashes.SHA256()).hex(':')

class Session:
    def __init__(self,address,mode,share=None):
        if mode not in ('remote','send','receive','text'):raise ValueError("Nieobsługiwany rodzaj sesji.")
        ip=ipaddress.IPv4Address(address)
        if not ip.is_private or ip.is_unspecified or ip.is_multicast or (guard.offline and not ip.is_loopback):
            raise ValueError('Wybierz adres prywatnej sieci Wi-Fi w trybie sieciowym.')
        self.token=secrets.token_urlsafe(27);self.items=queue.Queue(12 if mode=='remote' else 1)
        self.until=time.monotonic()+(1800 if mode=='remote' else 300);self.used=False
        if mode=='send' and (not share or share[0].suffix.lower() not in TYPES or len(share[1])>32000000):raise ValueError('Wybierz obsługiwany dokument do 32 MB.')
        owner=self;mutex=threading.Lock()
        ctx,self.fingerprint=tls(address)
        class Handler(BaseHTTPRequestHandler):
            def log_message(self,*a):pass
            def setup(self):
                self.request.settimeout(8);self.request=ctx.wrap_socket(self.request,server_side=True)
                super().setup()
            def finish(self):
                try:super().finish()
                finally:self.request.close()
            def send_error(self,code,message=None,explain=None):
                if not getattr(self,'consumed',False):
                    try:
                        self.request.settimeout(.18)
                        n=int(self.headers.get('Content-Length',0))
                        if 0<n<=65536:self.rfile.read(n)
                    except (AttributeError,ValueError,OSError):pass
                self.send_response(code)
                self.send_header('Content-Length','0')
                self.send_header('Connection','close')
                self.end_headers()
                self.close_connection=True
                # Allow the peer to receive the error even with POST data already in flight.
                try:
                    self.request.settimeout(.22)
                    self.request.unwrap().close()
                except (ssl.SSLError,OSError,ValueError):pass
            def valid(self):
                return (time.monotonic()<owner.until and self.headers.get("Host")==owner.host
                    and ipaddress.ip_address(self.client_address[0]).is_private and (not guard.offline or ip.is_loopback))
            def reply(self,raw,typ='text/plain',name=None):
                self.send_response(200);self.send_header('Content-Length',str(len(raw)))
                self.send_header('Content-Type',typ);self.send_header('Cache-Control','no-store')
                self.send_header('Content-Security-Policy',"default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'")
                self.send_header('Referrer-Policy','no-referrer')
                if name:self.send_header('X-Name',quote(name))
                self.end_headers();self.wfile.write(raw)
            def do_GET(self):
                if not self.valid() or self.path!='/':return self.send_error(403)
                self.reply(PAGE.replace('MODE',mode).encode(),'text/html; charset=utf-8')
            def do_POST(self):
                if self.path!='/task' or not self.valid() or not secrets.compare_digest(
                    self.headers.get('Authorization','').encode(),('Bearer '+owner.token).encode()):return self.send_error(403)
                try:n=int(self.headers.get('Content-Length','0'))
                except ValueError:return self.send_error(400)
                if n<0 or n>{'text':50000,'remote':12,'send':0,'receive':32000000}[mode]:return self.send_error(413)
                with mutex:
                    if owner.used or not self.valid() or owner.items.full():return self.send_error(409)
                    raw=self.rfile.read(n);self.consumed=True
                    if len(raw)!=n or (not raw and mode!='send'):return self.send_error(400)
                    if mode=='send':
                        owner.used=True;self.reply(share[1],'application/octet-stream',share[0].name);owner.items.put_nowait('ok');return
                    if mode=='receive':
                        name=unquote(self.headers.get('X-Name',''))
                        if Path(name).suffix.lower() not in TYPES:return self.send_error(415)
                        item=(quick.clean(Path(name).stem)+Path(name).suffix.lower(),raw)
                    else:
                        try:item=raw.decode()
                        except UnicodeError:return self.send_error(400)
                        if mode=='remote' and item not in ('next','back','dark'):return self.send_error(400)
                    owner.items.put_nowait(item);owner.used=mode!='remote';self.reply(b'ok')
        class Server(ThreadingHTTPServer):
            def handle_error(self,*_):pass
        self.server=Server((str(ip),0),Handler)
        self.host=f'{ip}:{self.server.server_port}';self.url='https://'+self.host+'/#'+self.token
        self.thread=threading.Thread(target=lambda:self.server.serve_forever(.15),daemon=True);self.thread.start()
    def close(self):
        self.until=0;self.server.shutdown();self.server.server_close();self.thread.join(1)

def pair(parent,mode,share=None):
    if guard.offline:raise ValueError("Tryb offline jest włączony. Włącz połączenia w ustawieniach prywatności, aby sparować telefon.")
    ips=delivery_mobile.local_ips()
    if not ips:raise ValueError('Podłącz urządzenia do tej samej zaufanej sieci Wi-Fi.')
    addr,ok=QInputDialog.getItem(parent,'Telefon','Prywatny adres komputera w zaufanej sieci Wi-Fi',ips,0,False)
    if not ok:return
    server=Session(addr,mode,share);dlg=QDialog(parent);dlg.setWindowTitle("Połącz telefon");dlg.resize(525,585)
    box=QVBoxLayout(dlg);code=label('');box.addWidget(code,0,Qt.AlignCenter)
    code.setPixmap(pixmap(delivery_mobile.qr_image(server.url)))
    tip=label('','title',True);box.addWidget(tip)
    box.addWidget(label("Kod daje dostęp do wybranej czynności. Nie udostępniaj go innym. Certyfikat HTTPS jest tymczasowy i samopodpisany. Jeśli telefon nie pozwala potwierdzić jego zgodności, przerwij połączenie.","mini",True))
    box.addWidget(label("SHA-256   "+server.fingerprint[:48]+"\n"+server.fingerprint[48:],"mini",True))
    box.addLayout(row(btn('Anuluj',dlg.reject),None,btn('Uruchom pilot',dlg.accept,'Check','go') if mode=='remote' else label('')))
    result=[]
    def tick():
        n=int(server.until-time.monotonic());tip.setText(f"Zeskanuj QR   ·   {n} s   ·   {server.host}")
        if n<=0:dlg.reject()
        if mode!='remote' and not server.items.empty():result.append(server.items.get_nowait());dlg.accept()
    timer=QTimer(dlg);timer.timeout.connect(tick);timer.start(250);tick()
    try:
        if dlg.exec() and mode=='remote':return server
        return result[0] if result else None
    finally:
        timer.stop()
        if mode!='remote' or not dlg.result():server.close()
        dlg.deleteLater()

def phone(h):
    if guard.offline:
        if not confirm(h,"Połączenie z telefonem wymaga sieci lokalnej. Otworzyć ustawienia prywatności?"):return
        from .guard import settings
        return settings(h,h.w.office)
    options=['Odbierz jeden plik do 32 MB','Wyślij wybrany plik do 32 MB','Odbierz tekst','Wyślij wpisany tekst','Jak sterować pokazem?']
    choice,ok=QInputDialog.getItem(h,'Telefon','Co chcesz zrobić?',options,0,False)
    if not ok:return
    i=options.index(choice)
    if i==4:return notice(h,'W prezentacji wybierz Pokaz i plik → Prelegent → Pilot z telefonu.')
    if i==0:
        item=pair(h,'receive')
        if item:save(h,Path(item[0]).stem,Path(item[0]).suffix,item[1])
    elif i==2:
        text=pair(h,'text')
        if text:h.put_text(text)
    else:
        if i==1:
            path=QFileDialog.getOpenFileName(h,"Udostępnij jeden dokument")[0]
            if not path:return
            p=Path(path)
            if p.stat().st_size>32000000:raise ValueError('Do 32 MB.')
            item=(p,p.read_bytes())
        else:
            text,ok=QInputDialog.getMultiLineText(h,"Tekst dla telefonu","Wklej tekst do wysłania")
            if not ok or not text:return
            item=(Path('Wallfice.txt'),text.encode('utf8'))
        if confirm(h,'Udostępnić osobie z kodem QR jednorazowe pobranie pliku „'+item[0].name+'”?') and pair(h,'send',item):
            h.status.setText('Przekazano wybrany plik przez sieć lokalną.')

def remote(show,button):
    if getattr(show,'remote',None):
        show.pilot.stop();show.remote.close();show.remote=None;button.setText("Pilot z telefonu");return
    server=pair(show,'remote')
    if not server:return
    show.remote=server;button.setText('Odłącz telefon');show.pilot=QTimer(show)
    def tick():
        if time.monotonic()>=server.until:remote(show,button);return
        try:key=server.items.get_nowait()
        except queue.Empty:return
        if key=='dark':show.dark()
        else:show.step(1 if key=='next' else -1)
    show.pilot.timeout.connect(tick);show.pilot.start(120)

