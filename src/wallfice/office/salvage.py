"""Read-only Windows recycle metadata and conservative repair of ZIP containers.

Names inside the evidence are only labels. No shell extensions or embedded code
are invoked. An existing ZIP losing entries is never reported as repaired.
"""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path, PureWindowsPath
import ctypes
import os
import re
import struct
import tempfile
import shutil
import zipfile
import zlib
import json
import hashlib
from . import rescue as disk

B = disk.B
_UNSAFE = re.compile(r'[\x00-\x1f\u202a-\u202e\u2066-\u2069]')
_MAIN = {'.docx':'word/document.xml', '.xlsx':'xl/workbook.xml', '.pptx':'ppt/presentation.xml'}


def local_bins():
    """Only enumerate the current user's bin on fixed or removable local drives."""
    if os.name != 'nt':
        return []
    from ctypes import wintypes as w
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    adv = ctypes.WinDLL("advapi32", use_last_error=True)
    # A HANDLE is pointer-sized. On Win64 the current-process pseudo handle
    # will overflow ctypes' default signed 32-bit argument conversion.
    kernel.GetCurrentProcess.argtypes = []
    kernel.GetCurrentProcess.restype = w.HANDLE
    adv.OpenProcessToken.argtypes = [w.HANDLE, w.DWORD, ctypes.POINTER(w.HANDLE)]
    adv.OpenProcessToken.restype = w.BOOL
    adv.GetTokenInformation.argtypes = [w.HANDLE, ctypes.c_int, ctypes.c_void_p,
                                        w.DWORD, ctypes.POINTER(w.DWORD)]
    adv.GetTokenInformation.restype = w.BOOL
    adv.ConvertSidToStringSidW.argtypes = [ctypes.c_void_p, ctypes.POINTER(w.LPWSTR)]
    adv.ConvertSidToStringSidW.restype = w.BOOL
    kernel.LocalFree.argtypes = [ctypes.c_void_p]
    kernel.LocalFree.restype = ctypes.c_void_p
    kernel.CloseHandle.argtypes = [w.HANDLE]
    kernel.CloseHandle.restype = w.BOOL
    kernel.GetLogicalDrives.argtypes = []
    kernel.GetLogicalDrives.restype = w.DWORD
    kernel.GetDriveTypeW.argtypes = [w.LPCWSTR]
    kernel.GetDriveTypeW.restype = w.UINT
    token = w.HANDLE()
    if not adv.OpenProcessToken(kernel.GetCurrentProcess(), 8, ctypes.byref(token)):
        raise OSError("Nie udało się rozpoznać użytkownika.")
    sid = w.LPWSTR()
    try:
        size = w.DWORD()
        adv.GetTokenInformation(token, 1, None, 0, ctypes.byref(size))
        if size.value < ctypes.sizeof(ctypes.c_void_p):
            raise OSError("Nie udało się odczytać danych użytkownika Windows.")
        buf = ctypes.create_string_buffer(size.value)
        if not adv.GetTokenInformation(token, 1, buf, size, ctypes.byref(size)):
            raise OSError("Nie udało się sprawdzić tożsamości użytkownika.")
        pointer = ctypes.c_void_p.from_buffer(buf)
        if not adv.ConvertSidToStringSidW(pointer, ctypes.byref(sid)):
            raise OSError("Nie znaleziono identyfikatora Kosza.")
        owner = sid.value
    finally:
        if sid:
            kernel.LocalFree(sid)
        kernel.CloseHandle(token)
    result=[]
    mask=kernel.GetLogicalDrives()
    for i in range(26):
        if not mask & (1<<i):
            continue
        root=chr(65+i)+':'+chr(92)
        drive_type=kernel.GetDriveTypeW(root)
        if drive_type in (2,3):
            title='Dysk lokalny' if drive_type==3 else 'Nośnik wymienny'
            result.append((root+'   ·   '+title, Path(root)/'$Recycle.Bin'/owner))
    return result


def regular(path):
    return not path.is_symlink() and not path.is_junction() and path.is_file()


def local_folder(path):
    if str(path).startswith(('\\\\','//')) or any(x.is_symlink() or x.is_junction() for x in (path,*path.parents)):
        raise ValueError("Wybierz folder lokalny bez dowiązań.")
    if not path.is_dir():
        raise ValueError("Brak dostępnego Kosza w tym miejscu. Wybierz inny nośnik lub obraz dysku.")


@dataclass(frozen=True)
class Recycled:
    original: PureWindowsPath
    date: str
    file: Path
    stamp: tuple
    meta: Path
    header: bytes

    @property
    def length(self):
        return self.stamp[2]

    def title(self):
        return self.original.name

    def details(self):
        return f'{self.original}   ·   {self.date}   ·   {self.length:,} B'


def pair(meta, *, directory=False):
    if not regular(meta) or not re.fullmatch(r'\$I[^:<>"/\\|?*\x00-\x1f]+',meta.name,re.I):
        return
    with meta.open('rb') as src:
        head=src.read(65565)
    if not 28<=len(head)<=65564:
        return
    version,size,ticks=struct.unpack_from('<QQQ',head)
    if version==1:
        raw=head[24:544]
    elif version==2:
        n=struct.unpack_from('<I',head,24)[0]
        if not 1<=n<=32768 or len(head)!=28+2*n:
            return
        raw=head[28:]
    else:
        return
    name=raw.decode('utf-16le').split(chr(0),1)[0]
    original=PureWindowsPath(name)
    if not re.match(r'^[A-Za-z]:\\',name) or ':' in name[2:] or _UNSAFE.search(name) or '..' in original.parts or not original.name:
        return
    file=meta.with_name('$R'+meta.name[2:])
    if directory:
        if file.is_symlink() or file.is_junction() or not file.is_dir():return
    elif not regular(file):
        return
    stamp=disk.fingerprint(file)
    if not directory and (stamp[2]!=size or file.stat().st_nlink!=1):
        return
    when=datetime(1601,1,1,tzinfo=timezone.utc)+timedelta(microseconds=ticks//10)
    return Recycled(original,when.astimezone().strftime('%Y-%m-%d %H:%M'),file,stamp,meta,head)


@dataclass(frozen=True)
class LocalCopy:
    file: Path
    original: object
    date: str
    stamp: tuple
    parent: Recycled | None = None

    @property
    def length(self):
        return self.stamp[2]

    def title(self):
        return self.original.name

    def details(self):
        return f'{origin(self)}   ·   {self.original}   ·   {self.date}   ·   {self.length:,} B'


def origin(item):
    if isinstance(item, Recycled):return 'Kosz'
    return 'Usunięty folder' if item.parent else 'Kopia zapasowa'


def current_copy(item):
    local_folder(item.file.parent)
    if isinstance(item, Recycled):return pair(item.meta)==item
    if item.parent and (not item.file.is_relative_to(item.parent.file)
                        or pair(item.parent.meta,directory=True)!=item.parent):
        return False
    return (regular(item.file) and item.file.stat().st_nlink==1
            and disk.fingerprint(item.file)==item.stamp)


def _tree(root, stop, progress, skipped, budget):
    pending=[root]
    while pending:
        disk.check(stop)
        directory=pending.pop()
        try:
            local_folder(directory)
            with os.scandir(directory) as entries:
                for entry in entries:
                    disk.check(stop)
                    budget[0]+=1
                    if budget[0]>500000:
                        raise ValueError('Ponad 500 000 wpisów. Wybierz mniejszy folder.')
                    if budget[0]%500==0:progress(f'Sprawdzono {budget[0]:,} pozycji…')
                    if entry.name.casefold() in {'$recycle.bin','system volume information','.git'}:continue
                    try:
                        path=Path(entry.path)
                        if entry.is_symlink() or path.is_junction():continue
                        if entry.is_dir(follow_symlinks=False):
                            pending.append(path)
                        elif entry.is_file(follow_symlinks=False):
                            yield path
                    except OSError:skipped[0]+=1
        except OSError:skipped[0]+=1


def scan_folder(folder,stop=disk.running,progress=disk.quiet,*,bins=None,scope=None):
    """Match original path components in the owner's bin. Never scan live file contents."""
    root=Path(folder).absolute()
    local_folder(root)
    target=PureWindowsPath(scope or str(root))
    results=[]
    skipped=[0]
    budget=[0]
    def collect(hit):
        if len(results)>=50000:raise ValueError('Zbyt wiele wyników. Wybierz węższy zakres.')
        results.append(hit)
    progress('Sprawdzam wpisy Kosza dotyczące tego folderu…')
    if bins is None:
        try:bins=[path for _,path in local_bins() if path.drive.lower()==root.drive.lower()]
        except OSError:bins=[];skipped[0]+=1
    for trash in bins:
        disk.check(stop)
        if not trash.is_dir():continue
        try:
            local_folder(trash)
            for i,meta in enumerate(trash.iterdir()):
                disk.check(stop)
                if i>=100000:raise ValueError('Ponad 100 000 wpisów w Koszu.')
                if not meta.name.upper().startswith('$I'):continue
                try:
                    hit=pair(meta)
                    if hit:
                        if hit.original.is_relative_to(target):collect(hit)
                        continue
                    group=pair(meta,directory=True)
                    if not group:continue
                    if not (group.original.is_relative_to(target) or target.is_relative_to(group.original)):continue
                    for src in _tree(group.file,stop,progress,skipped,budget):
                        name=group.original.joinpath(*src.relative_to(group.file).parts)
                        if not name.is_relative_to(target) or _UNSAFE.search(str(name)):continue
                        if src.stat().st_nlink==1:
                            collect(LocalCopy(src,name,group.date,disk.fingerprint(src),group))
                except (OSError,UnicodeError,OverflowError):skipped[0]+=1
        except OSError:skipped[0]+=1
    progress('Szukam kopii zapasowych i zapisów awaryjnych w podfolderach…')
    for src in _tree(root,stop,progress,skipped,budget):
        lower=src.name.casefold()
        if lower.startswith('~$') or _UNSAFE.search(lower):continue
        if not lower.endswith(('.bak','.wbk','.asd','.autosave','.wallbackup','.old','.backup','~')):continue
        try:
            st=src.stat()
            if not st.st_size or st.st_nlink!=1:continue
            # Keep the backup suffix. Never promote arbitrary data to an executable.
            collect(LocalCopy(src,src,datetime.fromtimestamp(st.st_mtime).strftime('%Y-%m-%d %H:%M'),disk.fingerprint(src)))
        except (OSError,OverflowError):skipped[0]+=1
    disk.check(stop)
    return sorted(results,key=lambda x:x.date,reverse=True),skipped[0]


def scan_bin(folder, stop=disk.running, progress=disk.quiet):
    folder=Path(folder)
    local_folder(folder)
    items=[]
    for i,path in enumerate(folder.iterdir()):
        disk.check(stop)
        if i>=100000:
            raise ValueError("Ponad 100 000 wpisów. Pracuj na mniejszych kopiach par plików Kosza.")
        if i%100==0:
            progress(f"Sprawdzam Kosz · {i} wpisów")
        if not path.name.upper().startswith('$I'):
            continue
        try:
            hit=pair(path)
            if hit:
                items.append(hit)
        except (ValueError,OSError,OverflowError):
            continue
    return sorted(items,key=lambda h:h.date,reverse=True)


def backup_suffix(item):
    if not isinstance(item,LocalCopy) or item.parent:return ''
    name=item.file.name
    base=name[:-1] if name.endswith('~') else item.file.stem
    return Path(base).suffix.lower().lstrip('.')


def restored_name(item,tmp,stop):
    # Only give a backup a usable suffix after validating its actual contents.
    ext=backup_suffix(item)
    if ext not in disk.FORMATS or item.length>24*B:return ''
    with tmp.open('rb') as f:
        if ext in ('txt','csv','md','json') and disk.text_status(f,0,item.length):return ext
        if ext in ('jpg','jpeg','png','bmp','webp','gif','docx','xlsx','pptx','odt','ods','odp','zip','epub'):
            hit=disk.identify(f,0,item.length,stop)
            if hit and hit.ext==('jpg' if ext=='jpeg' else ext) and hit.length==item.length and hit.status.startswith(('CRC','Nagłówek')):
                return ext
    return ''


def restore_bin(items, folder, stop=disk.running, progress=disk.quiet):
    folder=Path(folder)
    local_folder(folder)
    if not items:
        raise ValueError("Zaznacz plik z Kosza.")
    for source in {x.file.parent for x in items}:
        disk.check(stop)
        local_folder(source)
        disk.separate(source,folder)
    if sum(h.length for h in items)>shutil.disk_usage(folder).free:
        raise ValueError("Brak miejsca na zaznaczone kopie.")
    out=Path(tempfile.mkdtemp(prefix='Wallfice-Kosz-',dir=folder))
    with (out/'Wyniki.jsonl').open('x',encoding='utf8') as report:
        for i,item in enumerate(items,1):
            disk.check(stop)
            if not current_copy(item):
                raise ValueError("Kosz zmienił się. Przeskanuj go ponownie.")
            label=re.sub(r'[^\w .()-]','_',item.title())[:130].strip(' .') or 'plik'
            dest=out/(f'{i:04d}-'+label)
            if dest.suffix.lower()[1:] not in disk.FORMATS:
                dest=dest.with_name(dest.name+'.fragment')
            progress(f"Kopiuję {i} z {len(items)} · {item.title()}")
            tmp=out/f'{i}.partial'
            sha=hashlib.sha256()
            try:
                with item.file.open('rb') as f,tmp.open('xb') as g:
                    st=os.fstat(f.fileno())
                    if (st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns)!=item.stamp:
                        raise ValueError("Dane zmieniły się podczas odczytu.")
                    while chunk:=f.read(2*B):
                        disk.check(stop)
                        g.write(chunk)
                        sha.update(chunk)
                    g.flush()
                    os.fsync(g.fileno())
                if not current_copy(item) or tmp.stat().st_size!=item.length or disk.digest(tmp,stop)!=sha.hexdigest():
                    raise ValueError("Nie potwierdzono poprawności kopii.")
                suffix=restored_name(item,tmp,stop)
                if suffix:
                    dest=out/(f'{i:04d}-'+label+'.'+suffix)
                tmp.replace(dest)
            finally:
                tmp.unlink(missing_ok=True)
            report.write(json.dumps(dict(kopia=dest.name,oryginal=str(item.original),zrodlo=origin(item),usunieto=item.date if origin(item)!='Kopia zapasowa' else None,sha256=sha.hexdigest()),ensure_ascii=False)+'\n')
            report.flush()
    return out


def _members(f, stop):
    """Read consecutive local records. Never guess a boundary after corruption."""
    total=0
    names=set()
    while True:
        disk.check(stop)
        head=f.read(30)
        if not head or head[:4] in (b'PK\x01\x02',b'PK\x05\x06'):
            return
        if len(head)!=30 or head[:4]!=b'PK\x03\x04' or len(names)>=2048:
            raise ValueError("Niekompletny nagłówek pliku lub zbyt wiele elementów.")
        flags,method,_,_,crc,packed,size,n,extra=struct.unpack_from('<HHHHIIIHH',head,6)
        total+=size
        if flags&~0x806 or method not in (0,8) or n>1000 or max(size,packed)>32*B or total>128*B:
            raise ValueError("Nieobsługiwane szyfrowanie, sposób zapisu lub rozmiar danych.")
        name=f.read(n).decode('utf8' if flags&2048 else 'cp437')
        if not name or _UNSAFE.search(name) or '\\' in name or ':' in name or name.startswith('/') or any(x in ('.','..','') for x in name.rstrip('/').split('/')) or name.casefold() in names:
            raise ValueError("Niebezpieczna lub powtórzona nazwa w archiwum.")
        names.add(name.casefold())
        if len(f.read(extra))!=extra:
            raise ValueError("Uszkodzony nagłówek elementu.")
        block=f.read(packed)
        if len(block)!=packed:
            raise ValueError("Brakuje końca danych. Spróbuj odzyskać sam tekst.")
        if method==8:
            dec=zlib.decompressobj(-15)
            block=dec.decompress(block,size+1)
            if not dec.eof or dec.unused_data or dec.unconsumed_tail:
                raise ValueError("Niepełna kompresja pliku.")
        if len(block)!=size or zlib.crc32(block)!=crc:
            raise ValueError("Błąd sumy kontrolnej. Dane są niepełne.")
        yield name,block


def repair(path, folder, stop=disk.running, progress=disk.quiet):
    from lxml import etree
    path,folder=Path(path),Path(folder)
    ext=path.suffix.lower()
    local_folder(path.parent)
    local_folder(folder)
    if ext not in (*_MAIN,'.zip') or not regular(path) or not 0<path.stat().st_size<=128*B:
        raise ValueError("Wybierz lokalny DOCX, XLSX, PPTX lub ZIP do 128 MB.")
    stamp=disk.fingerprint(path)
    if zipfile.is_zipfile(path):
        raise ValueError("Katalog ZIP jest czytelny. Ta metoda naprawia utracony katalog. Jeśli dokument się nie otwiera, spróbuj odzyskać tekst lub wersję z kopii.")
    progress("Odtwarzam katalog i sprawdzam sumy elementów…")
    with tempfile.TemporaryDirectory(dir=folder) as temp:
        tmp=Path(temp)/('Odbudowany'+ext)
        names=set()
        try:
            with path.open('rb') as f,zipfile.ZipFile(tmp,'x',zipfile.ZIP_DEFLATED) as z:
                for name,block in _members(f,stop):
                    if ext in _MAIN:
                        printer=re.fullmatch(r'(?:ppt|xl|word)/printerSettings/printerSettings[0-9]+\.bin',name)
                        if (not printer and name.lower().endswith(('.bin','.exe','.js','.vbs'))) or '/embeddings/' in name.lower():
                            raise ValueError("Osadzone obiekty wymagają osobnej kontroli.")
                        if name.endswith(('.xml','.rels')):
                            node=etree.fromstring(block,etree.XMLParser(load_dtd=False,no_network=True,resolve_entities=False))
                            if node.getroottree().docinfo.doctype or any(v.get('TargetMode','').lower()=='external' for v in node.iter()):
                                raise ValueError("Dokument ma zewnętrzne odwołania. Wypróbuj odzyskanie samego tekstu.")
                    z.writestr(name,block)
                    names.add(name)
        except (UnicodeError,etree.XMLSyntaxError,zlib.error) as error:
            raise ValueError("Uszkodzona treść dokumentu. Spróbuj odzyskać sam tekst.") from error
        if not names or (ext in _MAIN and not {_MAIN[ext],'[Content_Types].xml','_rels/.rels'}<=names):
            raise ValueError("Brakuje wymaganych części dokumentu. Spróbuj odzyskać tekst.")
        with zipfile.ZipFile(tmp) as z:
            if z.testzip() or set(z.namelist())!=names:
                raise ValueError("Błąd weryfikacji odbudowanej kopii.")
        disk.check(stop)
        if disk.fingerprint(path)!=stamp:
            raise ValueError("Plik źródłowy uległ zmianie.")
        out=Path(tempfile.mkdtemp(prefix='Wallfice-Naprawa-',dir=folder))
        tmp.replace(out/tmp.name)
    return out
