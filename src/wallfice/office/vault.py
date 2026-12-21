"""One sealed copy at a time. Never unpack into the workspace or search index."""
import os
from pathlib import Path
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.argon2 import Argon2id

MAGIC = b"WFV\x01"
LIMIT = 64 * 1024**2
HEADER = len(MAGIC) + 16 + 12


def cipher(password, salt):
    if not 12 <= len(password) <= 1024:
        raise ValueError("Użyj hasła o długości od 12 do 1024 znaków.")
    kdf = Argon2id(salt=salt, length=32, iterations=3, lanes=4, memory_cost=65536)
    return AESGCM(kdf.derive(password.encode("utf8")))


def seal(content, password):
    if len(content)>LIMIT:
        raise ValueError("Dokument przekracza 64 MiB.")
    salt, nonce = os.urandom(16), os.urandom(12)
    header = MAGIC + salt + nonce
    return header + cipher(password,salt).encrypt(nonce,content,header)


def unseal(blob, password):
    if not blob.startswith(MAGIC) or not HEADER+16 <= len(blob) <= LIMIT+HEADER+16:
        raise ValueError("Wybierz prawidłowy plik sejfu Wallfice.")
    head = blob[:HEADER]
    try:
        return cipher(password,head[4:20]).decrypt(head[20:],blob[HEADER:],head)
    except InvalidTag:
        raise ValueError("Nie można odszyfrować pliku. Sprawdź hasło i integralność kopii.") from None


def transform(source, destination, password, unlock=False):
    """Decrypt only to the user's explicit new path. No plaintext temporary files."""
    source, destination = Path(source), Path(destination)
    if source.is_symlink() or not source.is_file():
        raise ValueError("Wskaż zwykły plik, bez dowiązania.")
    if not unlock and destination.suffix.lower()!=".wfv":
        raise ValueError("Użyj rozszerzenia .wfv dla zaszyfrowanej kopii.")
    limit = LIMIT + (HEADER+16 if unlock else 0)
    with source.open("rb") as f:
        data = f.read(limit+1)
    if len(data)>limit:
        raise ValueError("Dokument przekracza 64 MiB.")
    output = unseal(data,password) if unlock else seal(data,password)
    if not unlock and unseal(output,password)!=data:
        raise ValueError("Nie udało się potwierdzić szyfrowania.")
    try:
        fd = os.open(destination,os.O_CREAT|os.O_WRONLY|os.O_EXCL|getattr(os,"O_BINARY",0),0o600)
    except FileExistsError:
        raise ValueError("Ta nazwa jest zajęta. Wybierz nową nazwę kopii.") from None
    try:
        with os.fdopen(fd,"wb") as stream:
            stream.write(output)
            stream.flush()
            os.fsync(stream.fileno())
        if destination.read_bytes()!=output:
            raise OSError("Nie udało się potwierdzić kopii.")
    except BaseException:
        destination.unlink(missing_ok=True)
        raise
    return destination
