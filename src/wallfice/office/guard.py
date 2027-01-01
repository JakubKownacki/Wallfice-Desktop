"""Profile preferences and authenticated copies. Keep keys out of project backups."""
import hashlib,hmac,ipaddress,json,os,secrets,sys,tempfile
from datetime import date
from pathlib import Path
from . import backup

offline=False
_hooked=False
MAGIC=b'WALLFICE\x01'
BLOCKED="""EXISTS(SELECT 1 FROM office_origins a JOIN hub_rights h ON h.input=a.input
     WHERE a.active=1 AND a.sid=d.sid AND h.project=d.project AND h.ai=0)"""

def allows(store,p,sid,purpose="ai"):
    from .catalog import ACTIVE
    if purpose not in ("ai","document"):raise ValueError("Nieznany cel wykorzystania danych.")
    blocked=BLOCKED if purpose=="ai" else BLOCKED.replace("hub_rights","output_rights").replace("h.ai","h.allowed")
    return bool(store.db.execute(f"""SELECT 1 FROM office_docs d JOIN sources s ON d.sid=s.id AND s.project=d.project
        WHERE d.project=? AND d.sid=? AND {ACTIVE} AND NOT {blocked}""",(p,sid)).fetchone())

def link(db,p,kind,draft,sids):
    db.executemany("INSERT OR IGNORE INTO artifact_evidence VALUES(?,?,?,?)",((p,kind,draft,sid) for sid in sids))

def check_draft(store,p,kind,draft):
    for row in store.db.execute("SELECT sid FROM artifact_evidence WHERE project=? AND kind=? AND draft=?",(p,kind,draft)):
        if not allows(store,p,row[0]):
            raise ValueError("Źródło dokumentu wycofano lub wyłączono dla AI. Sprawdź Prywatność.")

from contextvars import ContextVar
from contextlib import contextmanager
_transfer=ContextVar('wallfice_model_transfer',default=False)

@contextmanager
def model_transfer():
    token=_transfer.set(True)
    try:yield
    finally:_transfer.reset(token)

def _audit(event,args):
    if not offline or _transfer.get():return
    if event in ("socket.connect","socket.bind","socket.sendto"):
        address=args[1]
        if not isinstance(address,tuple):return
        host=address[0]
    elif event in ("socket.getaddrinfo","socket.gethostbyname","socket.gethostbyaddr"):host=args[0]
    else:return
    if isinstance(host,bytes):host=host.decode("ascii","replace")
    if host=="localhost":return
    try:
        if ipaddress.ip_address(host).is_loopback:return
    except ValueError:pass
    raise PermissionError("Tryb offline. Zmień ustawienie w sekcji Prywatność.")

def network(root,value=None):
    global offline,_hooked
    path=Path(root)/"offline.flag"
    if value is not None:
        if value:backup.atomic_text(path,"1")
        else:path.unlink(missing_ok=True)
    offline=path.exists()
    if not _hooked:
        sys.addaudithook(_audit)
        _hooked=True

def derive(password,salt):
    from cryptography.hazmat.primitives.kdf.scrypt import Scrypt
    return Scrypt(salt=salt,length=32,n=2**16,r=8,p=1).derive(password.encode("utf-8"))

LOCK_REQUIRED = "start.required"


def remember_lock(root):
    """Keep policy separate from the verifier. Neither file encrypts the profile."""
    flag = Path(root) / LOCK_REQUIRED
    if not flag.is_file():
        backup.atomic_text(flag, "1")


def set_password(root,password):
    path=Path(root)/"start.lock"
    if not password:
        # Keep the working verifier if removing the policy fails.
        (Path(root)/LOCK_REQUIRED).unlink(missing_ok=True)
        return path.unlink(missing_ok=True)
    if len(password)<10:raise ValueError("Użyj minimum 10 znaków.")
    salt=secrets.token_bytes(16)
    backup.atomic_text(path,(salt+derive(password,salt)).hex())
    remember_lock(root)


def startup_record(root):
    """Reject missing or corrupt verifiers when a startup lock was configured."""
    import stat
    path = Path(root) / "start.lock"
    try:
        try:
            entry = path.lstat()
        except FileNotFoundError:
            try:
                (Path(root)/LOCK_REQUIRED).lstat()
            except FileNotFoundError:
                return None
            raise ValueError
        if not stat.S_ISREG(entry.st_mode) or entry.st_size != 96:
            raise ValueError
        with path.open('rb') as stream:
            record = bytes.fromhex(stream.read(97).decode("ascii"))
        if len(record) != 48:
            raise ValueError
        return record
    except (ValueError, OSError) as exc:
        raise ValueError("Nie można odczytać blokady startu. Sprawdź uprawnienia do profilu "
                         "lub przywróć plik start.lock z własnej kopii. Dane pozostają na dysku.") from exc


def has_lock(root):
    try:
        return startup_record(root) is not None
    except ValueError:
        return True


def matches(record, password):
    return hmac.compare_digest(record[16:], derive(password, record[:16]))


def check(root,password):
    record = startup_record(root)
    return record is None or matches(record, password)


def _copy(src,dst,crypt,size):
    while size:
        buf=src.read(min(size,1024*1024))
        if not buf:raise ValueError("Niepełna kopia.")
        dst.write(crypt.update(buf))
        size-=len(buf)
    dst.write(crypt.finalize())

def seal(store,dest,password):
    from cryptography.hazmat.primitives.ciphers import Cipher,algorithms,modes
    if len(password)<10:raise ValueError("Użyj minimum 10 znaków.")
    dest=Path(dest)
    salt,nonce=secrets.token_bytes(16),secrets.token_bytes(12)
    header=MAGIC+salt+nonce
    cipher=Cipher(algorithms.AES(derive(password,salt)),modes.GCM(nonce)).encryptor()
    cipher.authenticate_additional_data(header)
    with tempfile.TemporaryDirectory(dir=store.home) as stage, tempfile.TemporaryDirectory(dir=dest.parent) as output:
        archive=Path(stage)/"copy.zip"
        packed=Path(output)/"copy.wfs"
        backup.create(store,archive)
        with archive.open('rb') as src,packed.open('wb') as dst:
            dst.write(header)
            _copy(src,dst,cipher,archive.stat().st_size)
            dst.write(cipher.tag)
            dst.flush()
            os.fsync(dst.fileno())
        os.replace(packed,dest)

def restore(root,path,password):
    from cryptography.exceptions import InvalidTag
    from cryptography.hazmat.primitives.ciphers import Cipher,algorithms,modes
    with tempfile.TemporaryDirectory(dir=root) as stage:
        archive=Path(stage)/"copy.zip"
        with open(path,'rb') as src,archive.open('wb') as dst:
            header=src.read(len(MAGIC)+28)
            size=src.seek(0,2)-len(header)-16
            if not header.startswith(MAGIC) or size<1:raise ValueError("Nieprawidłowy format kopii.")
            src.seek(-16,2)
            tag=src.read(16)
            src.seek(len(header))
            cipher=Cipher(algorithms.AES(derive(password,header[-28:-12])),modes.GCM(header[-12:],tag)).decryptor()
            cipher.authenticate_additional_data(header)
            try:_copy(src,dst,cipher,size)
            except InvalidTag:raise ValueError("Nieprawidłowe hasło lub zmieniona kopia.") from None
        return backup.restore(root,archive)

def schedule(home,folder=None,password=None):
    from .sync import protected
    config=Path(home)/"daily.settings"
    if not folder:return config.unlink(missing_ok=True)
    if len(password)<10:raise ValueError("Użyj minimum 10 znaków.")
    if str(folder).startswith(("\\\\","//")):raise ValueError("Wybierz folder lokalny.")
    blob=protected(json.dumps([str(folder),password]).encode())
    backup.atomic_text(config,blob.hex())

def daily(store):
    from .sync import protected
    path=store.home/"daily.settings"
    if not path.exists():return
    folder,password=json.loads(protected(bytes.fromhex(path.read_text()),True))
    suffix=hashlib.sha256(str(store.home).encode()).hexdigest()[:10]
    name=Path(folder)/f"Wallfice-{suffix}-{date.today()}.wfs"
    if not name.exists():seal(store,name,password)
    return name

def encrypt_profile(home):
    import ctypes
    if os.name!="nt":raise ValueError("EFS wymaga zgodnej edycji Windows i dysku NTFS.")
    dll=ctypes.WinDLL("advapi32",use_last_error=True)
    def encrypt(path):
        status=ctypes.c_ulong()
        def ready():return dll.FileEncryptionStatusW(str(path),ctypes.byref(status)) and status.value==1
        if not ready() and (not dll.EncryptFileW(str(path)) or not ready()):
            raise OSError("Brak potwierdzenia EFS dla "+str(path)+". Część plików mogła już zostać zaszyfrowana.")
    home=Path(home)
    if home.is_symlink() or home.is_junction():raise ValueError("Profil jest dowiązaniem.")
    encrypt(home)
    for folder,dirs,files in os.walk(home,onerror=lambda e: (_ for _ in ()).throw(e)):
        for name in dirs+files:
            path=Path(folder)/name
            if path.is_symlink() or path.is_junction():raise ValueError("Pominięto dowiązanie. Sprawdź profil.")
            encrypt(path)
