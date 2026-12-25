"""User-started local receipt form. A capability grants access to one delivery only."""
import base64
import hashlib
from .local_https import MobileHandler, MobileServer
import io
import ipaddress
import json
from pathlib import Path
import re
import secrets
import socket
import threading
import time
from PIL import Image, ImageOps, ImageDraw
from . import cases, delivery
from wallfice.readers.files import read_bytes
from wallfice.storage.workspace import Workspace
from wallfice.vendor.qrencoder import QRCode

PAGE = Path(__file__).resolve().parents[1] / 'resources' / 'odbior.html'
MAX = 5000000


def local_ips():
    ips = {a[4][0] for a in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)}
    return sorted((i for i in ips if ipaddress.ip_address(i).is_private and (not i.startswith('127.'))))


def qr_image(url):
    qr = QRCode(None, 1)
    qr.addData(url)
    qr.make()
    side = len(qr.modules) + 8
    im = Image.new('RGB', (side, side), 'white')
    draw = ImageDraw.Draw(im)
    for y, row in enumerate(qr.modules):
        for x, v in enumerate(row):
            if v:
                draw.point((x + 4, y + 4), fill='black')
    return im.resize((side * 6, side * 6), Image.Resampling.NEAREST)


def ingest_data(store, p, name, raw):
    doc = read_bytes(name, raw, ocr=False)
    store.ingest(p, doc, in_transaction=True)
    return store.db.execute('SELECT id FROM sources WHERE project=? AND hash=?', (p, doc['hash'])).fetchone()[0]


def save_receipt(store, p, c, data, token=None):
    r = delivery.line(store, p, c, int(data['line']))
    qty = delivery.number(data['qty'])
    status = data['status']
    ref = data['ref'].strip().upper()
    if r['kind'] != 'Towar' or not re.fullmatch('[\\w ./-]{1,100}', ref) or qty <= 0 or (status not in ('Dostawa zakończona', 'Reszta dojedzie', 'Zgłaszam niedobór')):
        raise ValueError('Sprawdź numer WZ, ilość i stan dostawy.')
    photo = None
    if data.get('photo'):
        raw = base64.b64decode(data['photo'], validate=True)
        with Image.open(io.BytesIO(raw)) as im:
            if im.format not in ('JPEG', 'PNG', 'WEBP') or im.width * im.height > 24000000:
                raise ValueError('Wybierz zdjęcie WZ do 24 megapikseli.')
            out = io.BytesIO()
            pic = ImageOps.exif_transpose(im).convert('RGB')
            pic.thumbnail((2000, 2000))
            pic.save(out, 'JPEG', quality=86)
        photo = out.getvalue()
    with store.db:
        store.db.execute('BEGIN IMMEDIATE')
        if token and (not store.db.execute('SELECT 1 FROM dl_qr WHERE token=? AND case_id=? AND expires>?', (token, c, time.time())).fetchone()):
            raise ValueError('Kod odbioru wygasł lub został odwołany.')
        case = cases.get(store.db, p, c)
        text = f"Odbiór magazynowy {case['code']}\nWZ {ref}\n{r['item']} · {r['label']} · przyjęto {delivery.fmt(qty)} {r['unit']}\n{status}"
        sid = ingest_data(store, p, 'Odbiór ' + case['code'] + '.txt', text.encode())
        doc = store.source(sid)
        ev = cases.evidence(doc, 0, doc['parts'][0]['text'])
        eid = delivery.record(store, p, c, r['id'], 'Przyjęcie', ref, ev, dict(qty=str(qty), unit=r['unit'], status=status), in_transaction=True)
        if photo:
            photo_id = ingest_data(store, p, 'Zdjęcie WZ.jpg', photo)
            store.db.execute('INSERT OR IGNORE INTO dl_attach VALUES(?,?)', (eid, photo_id))
    return dict(ok=True, message='Zapisano na komputerze · ' + ref + ' · ' + delivery.fmt(qty) + ' ' + r['unit'] + ' · ' + status)


class Receiver:
    def __init__(self, store, p, c, addr, minutes=30):
        cases.get(store.db, p, c)
        if not ipaddress.ip_address(addr).is_private or addr == '0.0.0.0':
            raise ValueError('Wybierz lokalny adres komputera.')
        token = secrets.token_urlsafe(27)
        self.digest = hashlib.sha256(token.encode()).hexdigest()
        home = store.home
        digest = self.digest
        class Handler(MobileHandler):
            def log_message(self, *args):
                pass
            def output(self, status, raw, typ):
                self.send_response(status)
                self.send_header('Content-Type', typ)
                self.send_header('Content-Length', str(len(raw)))
                self.send_header('Cache-Control', 'no-store')
                self.send_header('Referrer-Policy', 'no-referrer')
                self.send_header('X-Content-Type-Options', 'nosniff')
                self.send_header('X-Frame-Options', 'DENY')
                self.end_headers()
                self.wfile.write(raw)
            def do_GET(self):
                if self.path != '/':
                    self.send_error(404)
                    return
                self.output(200, PAGE.read_bytes(), 'text/html; charset=utf-8')
            def do_POST(self):
                if self.path not in ('/stan', '/zapis'):
                    self.send_error(404)
                    return
                auth = self.headers.get('Authorization', '')
                if not secrets.compare_digest(hashlib.sha256(auth.removeprefix('Bearer ').encode()).hexdigest(), digest):
                    self.send_error(403)
                    return
                try:
                    size = int(self.headers.get('Content-Length', '0'))
                except ValueError:
                    return self.send_error(400)
                if size < 0 or size > MAX:
                    self.send_error(413)
                    return
                db = Workspace(home)
                try:
                    valid = db.db.execute('SELECT 1 FROM dl_qr WHERE token=? AND case_id=? AND expires>?', (digest, c, time.time())).fetchone()
                    if not valid:
                        self.send_error(410)
                        return
                    data = json.loads(self.rfile.read(size) or b'{}')
                    if self.path == '/stan':
                        result={'code':cases.get(db.db,p,c)['code'],'lines':[{'id':r['id'],'label':r['label'],'unit':r['unit'],'remaining':delivery.fmt(delivery.balance(r,delivery.entries(db,r['id']))['remaining'])} for r in delivery.lines(db,p,c) if r['kind']=='Towar']}
                    else:
                        result = save_receipt(db, p, c, data, digest)
                    self.output(200, json.dumps(result).encode(), 'application/json')
                except (KeyError,ValueError,TypeError,OSError) as exc:
                    self.output(400, json.dumps({'error': str(exc) or 'Nieprawidłowe dane.'}).encode(), 'application/json')
                finally:
                    db.db.close()
        self.server = MobileServer(addr, Handler)
        try:
            with store.db:
                store.db.execute('DELETE FROM dl_qr WHERE expires<=?', (time.time(),))
                store.db.execute('INSERT INTO dl_qr VALUES(?,?,?)', (self.digest, c, time.time() + minutes * 60))
        except Exception:
            self.server.server_close()
            raise
        self.url=f'https://{addr}:{self.server.server_port}/#{token}'
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self, store):
        try:
            with store.db:
                store.db.execute('DELETE FROM dl_qr WHERE token=?', (self.digest,))
        finally:
            self.server.shutdown()
            self.server.server_close()
