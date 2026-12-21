"""Read-only, bounded contiguous carving. Never execute, mount or repair the input."""
import os,re,sys,struct,hashlib,shutil,json,tempfile,io,zlib,zipfile,ctypes
from pathlib import Path
from dataclasses import dataclass
from contextlib import contextmanager
B=1024**2
signatures=re.compile(rb'\x89PNG\r\n\x1a\n|\xff\xd8\xff[\xe0-\xef\xdb\xc0\xc2]|%PDF-[12]\.\d|PK\x03\x04|ftyp(?:isom|mp4[12]|qt  |avc1|M4V |iso[256])|GIF8[79]a|RIFF....(?:WEBP|WAVE)|FILE0\x00|FILE\*\x00',re.S)
def u(s,n,k=4):return int.from_bytes(s[n:n+k],'little')
def get(f,offset,n):
    if offset<0:return b''
    f.seek(offset);return f.read(n)
def check(stop):
    if stop():raise InterruptedError('Zatrzymano. Zakończone kopie są zachowane.')
def quiet(*a):pass
def running():return False

@dataclass(frozen=True)
class Hit:
    at:int
    length:int
    ext:str
    status:str
    name:str=''
    source:str='Sygnatura'
    folder:str=''
    def title(self):
        return self.name or f'plik-{self.at:012x}.{self.ext}'
    def details(self):
        return f'{self.source}   ·   {self.status}   ·   {self.length:,} B   ·   pozycja {self.at}' + (f'   ·   {self.folder}' if self.folder else '')

def check_header(header):
    if header[3:11]==b'-FVE-FS-' or header[:6]==b'LUKS\xba\xbe':
        raise ValueError('Zaszyfrowany wolumin. Użyj prawidłowo odblokowanej kopii. Ratunek nie przyjmuje kluczy.')
    if header[:4] in (b'QFI\xfb',b'vhdx'):raise ValueError('Wymagany jest surowy obraz IMG, DD, RAW lub BIN.')

def filesystem(f,end):
    h=get(f,0,512);check_header(h)
    if h[3:11]==b'NTFS    ':
        cluster=u(h,11,2)*u(h,13,1)
        if cluster and not cluster&(cluster-1) and 512<=cluster<=2**21:return ('NTFS',0,cluster,0)
    if len(h)>=110 and h[3:11]==b'EXFAT   ' and 9<=h[108]<=12 and h[108]+h[109]<=25:
        base=u(h,88)<<h[108];c=1<<(h[108]+h[109]);root=u(h,96)
        return 'exFAT',base,c,base+(root-2)*c
    if h[82:90]==b'FAT32   ':
        size=u(h,11,2);c=size*h[13];base=(u(h,14,2)+h[16]*u(h,36))*size
        if not c&(c-1) and 512<=c<=2**20:return 'FAT32',base,c,base+(u(h,44)-2)*c
    return '',0,0,0

def deleted(f,end,fs,stop):
    kind,base,c,root=fs
    if kind not in ('exFAT','FAT32') or not (0<base<=root<end):return
    # Limit directory traversal to actual known cluster addresses, never infer paths.
    def descend(addr,parent,name):
        if len(todo)>=65536 or len(parent)>1024 or not name or name in ('.','..'):return
        clean=re.sub(r'[\x00-\x1f\u202a-\u202e\u2066-\u2069\\/:*?"<>|]','_',name)
        todo.append((addr,parent+clean+'/'))
    todo=[(root,'/')];seen=set()
    while todo and len(seen)<65536:
        check(stop);start,folder=todo.pop()
        if start in seen:continue
        seen.add(start);buf=get(f,start,min(c,1<<20))
        for off in range(0,len(buf)-31,32):
            a=buf[off:off+32]
            if a[0]==0:break
            if kind=='FAT32':
                if a[11]&8 or a[11]&0xc0 or a[0]==46:continue
                addr=base+((u(a,20,2)<<16)+u(a,26,2)-2)*c;size=u(a,28)
                if addr<base or addr>=end:continue
                if a[11]&16:
                    if a[0]!=229:descend(addr,folder,a[:8].decode('cp437').strip()+('.'+a[8:11].decode('cp437').strip() if a[8:11].strip() else ''))
                    continue
                if a[0]!=229:continue
                name='_'+a[1:8].decode('cp437').strip()+'.'+a[8:11].decode('cp437').strip()
            else:
                if a[0] not in (5,133) or not 2<=a[1]<=18:continue
                stream=buf[off+32:off+64]
                if len(stream)!=32 or stream[0]&127!=64:continue
                addr=base+(u(stream,20)-2)*c;size=u(stream,24,8)
                if not base<=addr<end:continue
                items=[buf[j:j+32] for j in range(off+64,off+32*(a[1]+1),32)]
                if any(len(x)!=32 or x[0]&127!=65 for x in items):continue
                name=b''.join(x[2:] for x in items)[:2*stream[3]].decode('utf-16le','replace')
                if u(a,4,2)&16:
                    if a[0]==133:descend(addr,folder,name)
                    continue
                if a[0]!=5:continue
            if name and size and addr+size<=end:yield addr,size,name,folder

def ntfs(f,at,end,cluster,start=0):
    # A deleted FILE record. Resident or one non-compressed, non-sparse run only.
    h=get(f,at,4096)
    if len(h)<64 or u(h,22,2)&3 or u(h,32,8) or u(h,28) not in (1024,2048,4096):return
    bound=min(u(h,24),u(h,28),len(h));pos=u(h,20,2)
    if pos<42:return
    name='';location=None
    while pos+24<=bound:
        a=h[pos:bound];k=u(a,0);n=u(a,4)
        if k==0xffffffff or n<24 or n>len(a):break
        a=a[:n];v=u(a,20,2)
        if k==48 and not a[8] and v+66<=n and v>=24:
            finish=v+66+2*a[v+64]
            if finish<=n and a[v+65]!=2:name=a[v+66:finish].decode('utf-16le','replace')
        if k==128 and a[9]==0 and u(a,12,2)==0:
            if not a[8]:
                size=u(a,16)
                if 24<=v and v+size<=n and (pos+v)//512==(pos+v+size-1)//512 and (pos+v+size-1)%512<510:location=(at+pos+v,size)
            elif n>=65 and u(a,16,8)==0:
                x=u(a,32,2)
                if 64<=x<n:
                    count=a[x]&15;delta=a[x]>>4
                    if 1<=count<=8 and 1<=delta<=8 and x+1+count+delta<n and a[x+1+count+delta]==0:
                        lcn=int.from_bytes(a[x+1+count:x+1+count+delta],'little',signed=True)
                        size=u(a,48,8)
                        if lcn>0 and size<=u(a,x+1,count)*cluster:location=(start+lcn*cluster,size)
        pos+=n
    if name and location and location[1] and sum(location)<=end:return *location,name

def until(f,at,token,end,stop):
    here=at;tail=b''
    while here<end:
        check(stop);data=get(f,here,min(128*1024,end-here))
        if not data:break
        buf=tail+data;j=buf.find(token)
        if j>=0:return here-len(tail)+j+len(token)
        here+=len(data);tail=buf[-len(token):]
    return None

def identify(f,at,end,stop):
    h=get(f,at,36);size=end-at
    ext='';finish=None;status='Granice formatu'
    if h.startswith(b'\x89PNG'):
        ext='png';p=at+8
        if h[12:16]!=b'IHDR':return
        for _ in range(50000):
            check(stop);block=get(f,p,8)
            if len(block)!=8:break
            n=int.from_bytes(block[:4],'big')
            if n>2**31 or p+12+n>end:break
            p+=n+12
            if block[4:]==b'IEND' and n==0:finish=p;break
    elif h.startswith(b'\xff\xd8'):
        ext='jpg';p=at+2
        # Skip APP blocks including embedded thumbnail end markers.
        for _ in range(512):
            a=get(f,p,4)
            if len(a)!=4 or a[0]!=255:break
            n=int.from_bytes(a[2:4],'big')
            if n<2 or p+n+2>end:break
            p+=2+n
            if a[1]==218:
                finish=until(f,p,b'\xff\xd9',min(end,at+192*B),stop);break
    elif h.startswith(b'RIFF'):
        ext={b'WEBP':'webp',b'WAVE':'wav'}.get(h[8:12])
        if not ext:return
        finish=at+8+u(h,4)
        if ext == 'wav' and finish <= end:
            # An arbitrary RIFF length alone cannot establish trustworthy boundaries.
            chunk = at+12
            fmt = audio = False
            for _ in range(4096):
                check(stop)
                if chunk+8 > finish:break
                part = get(f,chunk,8)
                length = u(part,4)
                if len(part)!=8 or chunk+8+length > finish:break
                if part[:4]==b'fmt ' and length >= 16:fmt = True
                if part[:4]==b'data' and length and fmt:audio = True
                chunk += 8 + length + (length % 2)
            if not audio or chunk!=finish:
                status='Niezweryfikowany · nagłówek WAV'
    elif h.startswith(b'GIF8'):
        ext='gif';finish=until(f,at+13,b'\0;',min(end,at+96*B),stop)
    elif h.startswith(b'%PDF-'):
        ext='pdf'
        p=until(f,at+8,b'%%EOF',min(end,at+512*B),stop)
        if p:
            a=get(f,max(at,p-140),min(p-at,140))
            if b'startxref' in a:
                finish=p
                for c in get(f,p,2):
                    if c not in (10,13):break
                    finish+=1
                status='Granice PDF · sprawdź wersję'
    elif h.startswith(b'PK\x03\x04'):
        ext='zip'
        p=until(f,at+10,b'PK\x05\x06',min(end,at+512*B),stop)
        if p:
            a=get(f,p,18)
            if len(a)!=18 or u(a,12)+u(a,8)+22!=p+18-at:return
            finish=p+18+u(a,16,2)
            cd=get(f,at+u(a,12),min(u(a,8),2*B))
            for folder,main,t in ((b'word/',b'word/document.xml','docx'),(b'xl/',b'xl/workbook.xml','xlsx'),(b'ppt/',b'ppt/presentation.xml','pptx')):
                if folder in cd and b'[Content_Types].xml' in cd:
                    ext=t
                    if main not in cd:status='Niepełny pakiet Office'
                    break
            if b'META-INF/container.xml' in cd:ext='epub'
    elif h[4:8]==b'ftyp':
        ext='mov' if h[8:12]==b'qt  ' else 'mp4';p=at;tags=set()
        for _ in range(20000):
            a=get(f,p,16)
            if a[4:8] not in (b'ftyp',b'mdat',b'free',b'wide',b'skip',b'moov',b'moof',b'mfra',b'sidx',b'uuid') or (a[4:8]==b'ftyp' and p>at):break
            n=int.from_bytes(a[:4],'big')
            if n==1:n=int.from_bytes(a[8:16],'big')
            if n<8 or p+n>end:break
            tags.add(a[4:8]);p+=n
        if b'mdat' in tags:
            finish=p
            if b'moov' not in tags:status='Częściowy · brak indeksu'
    if not ext:return
    if not finish or finish>end:
        return Hit(at,min(size,65536),ext,'Niepełny · tylko początek')
    if finish-at<12:return
    length=finish-at
    if length<=24*B and status=='Granice formatu' and ext in ('png','jpg','gif','webp','zip','docx','xlsx','pptx','epub'):
        try:
            raw=io.BytesIO(get(f,at,length))
            if ext in ('png','jpg','gif','webp'):
                from PIL import Image
                with Image.open(raw,formats=[{'jpg':'JPEG'}.get(ext,ext.upper())]) as im:
                    if im.width*im.height>20000000:raise ValueError()
                    im.verify()
                status='Nagłówek obrazu sprawdzony'
            elif u(a,8)<=2*B and u(a,6,2)<=3000:
                with zipfile.ZipFile(raw) as z:
                    if sum(x.file_size for x in z.infolist())<=48*B and not z.testzip():status='CRC zgodne'
                    else:status='Niezweryfikowany'
        except Exception:status='Niezweryfikowany'
    return Hit(at,length,ext,status)

def text_status(f,at,size):
    if size>8*B:return None
    try:
        text=get(f,at,size).decode('utf-8-sig')
    except UnicodeError:
        return None
    if text.strip() and not re.search(r'[\x00-\x08\x0b\x0e-\x1f]',text):
        return 'Tekst UTF-8 · sprawdź treść'


def scan(path,stop=running,progress=quiet,*,only_deleted=False):
    from .fat_recovery import Volume, partitions, clean
    path=Path(path)
    if not path.is_file() or path.suffix.lower() not in ('.raw','.bin','.img','.dd','.ima'):
        raise ValueError('Wybierz zapisany obraz nośnika IMG, DD, RAW, IMA lub BIN.')
    with path.open('rb') as f:
        end=os.fstat(f.fileno()).st_size
        if not end:raise ValueError('Obraz jest pusty.')
        fs=filesystem(f,end)
        progress(f'{fs[0] or "Obraz surowy"}  ·  odczyt struktury')
        names={};found={};nt=[]
        def entry(item,kind):
            pos,n,name,*parents=item
            if len(names)>=50000:raise ValueError('Ponad 50 000 śladów. Podziel obraz na woluminy.')
            if pos not in names and get(f,pos,min(n,8192)).strip(b'\0'):
                names[pos]=(n,name,parents[0] if parents else "",kind)
        read=lambda pos,n:get(f,pos,n)
        for start,limit in partitions(read,end):
            check(stop)
            h=read(start,512)
            if len(h)<512:continue
            check_header(h)
            if h[3:11]==b'NTFS    ':
                size=u(h,11,2)*h[13]
                if 512<=size<=2**21 and not size&(size-1):nt.append((start,limit,size))
                continue
            try:
                volume=Volume(read,start,limit)
            except ValueError:
                # A damaged BPB has no authoritative allocation information.
                if not start and not only_deleted and fs[0]:
                    for rec in deleted(f,end,fs,stop):entry(rec,fs[0]+' · brak mapy')
                continue
            for rec in volume.files(lambda:check(stop),progress):
                entry(rec,volume.kind)
        skip=-1
        for p in range(0,end,4*B):
            if only_deleted and not nt:break
            check(stop);buf=get(f,p,4*B+24)
            progress(f'Skanowanie {100*p//end}%  ·  {len(found)+len(names)} trafień')
            for match in signatures.finditer(buf):
                at=p+match.start()
                if at>=p+4*B or at<skip:continue
                check(stop);head=match[0]
                if head.startswith(b'FILE'):
                    for start,limit,cluster in nt:
                        if start<=at<limit and not (at-start)%512:
                            item=ntfs(f,at,limit,cluster,start)
                            if item:entry(item,'NTFS')
                    continue
                if only_deleted:continue
                if head.startswith(b'ftyp'):
                    at-=4
                    if at<0:continue
                hit=identify(f,at,end,stop)
                if not hit:continue
                if len(found)>=50000:raise ValueError('Ponad 50 000 wyników. Użyj wyszukiwania usuniętych wpisów.')
                found[at]=hit
                if hit.status.startswith(('CRC','Nagłówek','Granice')):skip=at+hit.length
        for at,(size,name,folder,kind) in names.items():
            check(stop)
            n=clean(name)
            ext=Path(n).suffix.lower()[1:]
            if ext not in FORMATS:continue
            prior=found.get(at) or identify(f,at,at+size,stop)
            status='Niezweryfikowany · możliwa fragmentacja'
            if prior and prior.length==size and (prior.ext==ext or (prior.ext,ext)==('jpg','jpeg')):
                status=prior.status
            elif ext in ('txt','csv'):
                status=text_status(f,at,size) or status
            elif prior and not only_deleted:continue
            found[at]=Hit(at,size,ext,status,n,kind+' · usunięty wpis',folder)
        return sorted(found.values(),key=lambda x:x.at)


def drives(path):
    if sys.platform!='win32':return {os.stat(path).st_dev}
    p=Path(path).resolve(strict=True)
    k=ctypes.WinDLL('kernel32',use_last_error=True)
    mp=ctypes.create_unicode_buffer(32768);guid=ctypes.create_unicode_buffer(128)
    if not k.GetVolumePathNameW(str(p),mp,len(mp)) or not k.GetVolumeNameForVolumeMountPointW(mp,guid,len(guid)):
        raise ValueError('Nie rozpoznano woluminu. Użyj innego dysku lokalnego.')
    with device(guid.value.rstrip('\\'),0) as handle:
        raw=query(handle,0x00560000,16384)
    count=u(raw,0)
    if not count or len(raw)<8+24*count:raise ValueError('Nie ustalono dysku fizycznego.')
    return {u(raw,8+24*i) for i in range(count)}

@contextmanager
def device(name,mode):
    k=ctypes.WinDLL('kernel32',use_last_error=True)
    k.CreateFileW.restype=ctypes.c_void_p
    h=ctypes.c_void_p(k.CreateFileW(name,mode,3,None,3,0,None))
    if h.value in (None,ctypes.c_void_p(-1).value):raise ctypes.WinError(ctypes.get_last_error())
    try:yield h
    finally:k.CloseHandle(h)

def query(h,code,n):
    k=ctypes.WinDLL('kernel32',use_last_error=True)
    buf=ctypes.create_string_buffer(n);length=ctypes.c_ulong()
    if not k.DeviceIoControl(h,code,None,0,buf,n,ctypes.byref(length),None):
        raise ctypes.WinError(ctypes.get_last_error())
    return buf.raw[:length.value]

def separate(src,dst):
    if drives(src)&drives(dst):raise ValueError('Wybierz inny dysk fizyczny. Dwie partycje tego samego urządzenia nie wystarczą.')

def digest(path,stop=running):
    sha=hashlib.sha256()
    with Path(path).open('rb') as f:
        while data:=f.read(4*B):
            check(stop);sha.update(data)
    return sha.hexdigest()

def fingerprint(path):
    st=Path(path).stat()
    return st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns

FORMATS = frozenset("txt csv rtf odt doc xls ppt pdf docx xlsx pptx jpg jpeg png mp4 wav mp3 zip epub mov gif webp".split())


def fragment(hit):
    return not hit.status.startswith(("CRC", "Nagłówek", "Granice", "Tekst UTF-8"))


def export(path,stamp,hits,folder,stop=running,progress=quiet):
    path=Path(path).resolve(strict=True);folder=Path(folder).resolve(strict=True)
    manifest=Path(str(path)+'.map')
    if manifest.exists():
        if manifest.is_symlink() or not manifest.is_file() or manifest.stat().st_size>32768:
            raise ValueError('Nieprawidłowa mapa kopii.')
        meta=json.loads(manifest.read_text('utf8'))
        source=meta.get('source') if isinstance(meta,dict) else None
        if not (isinstance(source,list) and len(source)==2 and re.fullmatch('[A-Z]:',str(source[0])) and type(source[1]) is int and source[1]>=0):
            raise ValueError('Nie rozpoznano źródła obrazu.')
        if source[1] in drives(folder) or str(folder.drive).upper()==source[0]:
            raise ValueError('Cel pokrywa się z dyskiem pierwotnego woluminu. Użyj innego dysku.')
        if drives(path)&drives(folder):
            # Only use the known, separate copy disk. Require the exact image verified during capture.
            if source[1] in drives(path) or meta.get('size')!=stamp[2] or not meta.get('sha256'):
                raise ValueError('Brak potwierdzenia kopii. Wybierz inny dysk niż obraz.')
            progress('Potwierdzam zgodność obrazu z zapisaną sumą SHA-256…')
            if meta['sha256']!=digest(path,stop):
                raise ValueError('Zmieniony obraz. Anulowano zapis.')
    else:
        separate(path,folder)
    if not hits or stamp!=fingerprint(path):raise ValueError('Wybierz pliki lub przeskanuj ponownie zmieniony obraz.')
    check(stop)
    for x in hits:
        if x.ext not in FORMATS or x.at<0 or x.length<=0 or x.at+x.length>stamp[2]:
            raise ValueError('Nieprawidłowy format lub zakres. Przeskanuj obraz ponownie.')
    need=sum(x.length for x in hits)
    if shutil.disk_usage(folder).free<need:raise ValueError(f'Za mało miejsca. Potrzeba {need:,} bajtów.')
    out=Path(tempfile.mkdtemp(prefix='Wallfice-Ratunek-',dir=folder))
    log=out/'Wyniki.jsonl';known={}
    with path.open('rb') as src,log.open('x',encoding='utf8') as report:
        st=os.fstat(src.fileno())
        if (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns)!=stamp:
            raise ValueError('Obraz uległ zmianie. Przeskanuj go ponownie.')
        for i,x in enumerate(hits,1):
            check(stop)
            src.seek(x.at);remaining=x.length;sha=hashlib.sha256()
            base=re.sub(r'[^a-zA-Z0-9ąćęłóśżźńĄĆĘŁŃÓŚŹŻ _-]','_',Path(x.title()).stem)[:55]
            ext=x.ext+'.fragment' if fragment(x) else x.ext
            name=f'{i:05d}-{base}.{ext}'
            piece=out/(name+'.part');progress(f'Kopiuję {i} z {len(hits)} · {name}')
            with piece.open('xb') as f:
                while remaining:
                    check(stop);data=src.read(min(remaining,4*B))
                    if not data:raise IOError('Przerwano odczyt. Kopia pozostanie oznaczona jako .part')
                    remaining-=len(data);f.write(data);sha.update(data)
                f.flush();os.fsync(f.fileno())
            key=sha.hexdigest()
            if key!=digest(piece,stop) or fingerprint(path)!=stamp:raise IOError('Nie udało się potwierdzić zapisu. Sprawdź obraz i nośnik.')
            piece.rename(out/name)
            report.write(json.dumps(dict(kopia=name,pozycja=x.at,rozmiar=x.length,nazwa=x.name,folder=x.folder,stan=x.status,sha256=key,duplikat=known.get(key)),ensure_ascii=False)+'\n')
            report.flush();known.setdefault(key,name)
    return out

def copy_sectors(reader,total,token,out,stop=running,progress=quiet):
    """Resume only a matching, sector-aligned image. Re-read all completed bytes."""
    out=Path(out)
    if out.exists():raise ValueError('Użyj nowej nazwy. Gotowego obrazu nie nadpisujemy.')
    part=Path(str(out)+'.part');meta=Path(str(out)+'.map')
    if part.is_symlink() or meta.is_symlink():raise ValueError('Wybierz nowy cel.')
    ident={'source':token,'size':total,'samples':[hashlib.sha256(reader(x,min(B,total-x))).hexdigest() for x in (0,(total//8192)*4096,max(0,total-B))]}
    old=0
    if part.exists():
        if not meta.is_file() or meta.stat().st_size>32768 or {k:v for k,v in json.loads(meta.read_text('utf8')).items() if k!='sha256'}!=ident:raise ValueError('Inne źródło lub zmieniona zawartość. Wybierz nowy obraz.')
        old=part.stat().st_size
        if old>total or part.stat().st_nlink!=1:raise ValueError('Niespójna kopia. Wybierz nowy obraz.')
        if old!=total:old-=old%(4*B)
    elif meta.exists():raise ValueError('Nazwa jest już zajęta.')
    if shutil.disk_usage(out.parent).free<total-old+65536:raise ValueError('Za mało miejsca na obraz.')
    if not meta.exists():
        with meta.open('x',encoding='utf8') as m:json.dump(ident,m)
    sha=hashlib.sha256()
    with part.open('r+b' if part.exists() else 'xb') as dst:
        for pos in range(0,total,4*B):
            check(stop);n=min(total-pos,4*B);data=reader(pos,n)
            if len(data)!=n:raise IOError('Niepełny odczyt. Zatrzymano obrazowanie.')
            if pos<old:
                if dst.read(n)!=data:raise ValueError('Zmienione sektory. Wybierz nowy obraz.')
            else:dst.write(data)
            sha.update(data)
            progress(('Sprawdzam' if pos<old else 'Kopiuję')+f'  ·  {(pos+n)*100//total}%')
        dst.flush();os.fsync(dst.fileno())
    progress('Porównuję sumy SHA-256…')
    if sha.hexdigest()!=digest(part,stop):raise IOError('Kopia nie przeszła weryfikacji.')
    if out.exists():raise ValueError('Nazwa zajęta.')
    with tempfile.NamedTemporaryFile(mode='w',encoding='utf8',dir=out.parent,delete=False) as fresh:
        json.dump({**ident,'sha256':sha.hexdigest()},fresh)
        fresh.flush();os.fsync(fresh.fileno())
    os.replace(fresh.name,meta)
    part.rename(out)
    return out

def image_volume(letter,out,stop=running,progress=quiet):
    if sys.platform!='win32' or not re.fullmatch('[A-Z]:',letter):raise ValueError('Wybierz wolumin Windows.')
    root=letter+'\\';out=Path(out);parent=out.parent.resolve(strict=True)
    if out.suffix.lower()!='.img' or ':' in out.name:raise ValueError('Wymagany plik .img.')
    if Path(root).resolve()!=Path(root):raise ValueError('Nie można użyć dowiązania jako woluminu.')
    for dest in [parent,Path(sys.executable),Path(os.environ['SystemRoot']),Path.home()]:separate(root,dest)
    if len(drives(root))!=1:raise ValueError('Wybierz pojedynczy wolumin.')
    with device('\\\\.\\'+letter,0x80000000) as h:
        if u(query(h,0x002d1080,12),0) not in drives(root):
            raise ValueError('Nośnik zmienił się. Wybierz go ponownie.')
        total=u(query(h,0x0007405c,8),0,8)
        if total<4096 or total%512:raise ValueError('Nieprawidłowa długość woluminu.')
        k=ctypes.WinDLL('kernel32',use_last_error=True)
        def read(pos,n):
            storage=ctypes.create_string_buffer(n+65535)
            buf=ctypes.c_void_p((ctypes.addressof(storage)+65535)&~65535)
            count=ctypes.c_ulong()
            if not k.SetFilePointerEx(h,ctypes.c_longlong(pos),None,0) or not k.ReadFile(h,buf,n,ctypes.byref(count),None) or count.value!=n:
                raise IOError('Odczyt przerwany. Nie ponawiaj przy objawach uszkodzenia nośnika.')
            return ctypes.string_at(buf,n)
        check_header(read(0,4096))
        return copy_sectors(read,total,[letter,*sorted(drives(root))],parent/out.name,stop,progress)

