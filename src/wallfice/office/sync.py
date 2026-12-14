"""Incremental folder and Gmail ingestion. Gmail is opened read-only."""

import ctypes
from email.errors import MessageError
import imaplib
import os
import re
import ssl
import time
from ctypes import wintypes
from email import policy
from email.parser import BytesHeaderParser
from wallfice.office.catalog import attach, finish
from wallfice.office.folder_index import folders
from wallfice.readers.files import LIMIT, read_bytes


class Blob(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("data", ctypes.c_void_p)]


def protected(data, decrypt=False):
    """Encrypt or decrypt for this Windows user. No plaintext fallback on disk."""
    if os.name != "nt":
        raise RuntimeError("Trwałe zapamiętanie hasła wymaga Windows.")
    buffer = ctypes.create_string_buffer(data)
    plain = Blob(len(data), ctypes.cast(buffer, ctypes.c_void_p))
    out = Blob()
    api = ctypes.WinDLL("crypt32", use_last_error=True)
    func = api.CryptUnprotectData if decrypt else api.CryptProtectData
    func.argtypes = [
        ctypes.POINTER(Blob),
        ctypes.c_void_p,
        ctypes.c_void_p,
        ctypes.c_void_p,
        ctypes.c_void_p,
        wintypes.DWORD,
        ctypes.POINTER(Blob),
    ]
    if not func(ctypes.byref(plain), None, None, None, None, 1, ctypes.byref(out)):
        raise OSError(
            "Windows nie udostępnił zapisanych danych logowania. Połącz Gmail ponownie."
        )
    try:
        return ctypes.string_at(out.data, out.size)
    finally:
        free = ctypes.WinDLL("kernel32").LocalFree
        free.argtypes = [ctypes.c_void_p]
        free.restype = ctypes.c_void_p
        free(out.data)


def checked(reply):
    status, data = reply
    if status != "OK":
        raise OSError("Gmail nie wykonał odczytu. Próba zostanie ponowiona.")
    return data


def all_mail(client):
    for line in checked(client.list()):
        if not isinstance(line, bytes):
            continue
        m = re.fullmatch(rb'\(([^)]*)\)\s+(?:"[^"]*"|NIL)\s+(.+)', line)
        if m and b"\\all" in m[1].lower().split():
            return m[2]
    raise ValueError(
        "Udostępnij folder Wszystkie w ustawieniach etykiet Gmaila dla IMAP."
    )


def sync_mail_ids(db, client, input_id, epoch, total, stop):
    """Persist the backlog. Huge folders use bounded SEARCH replies and a periodic membership check."""
    state = db.execute(
        "SELECT * FROM office_mail_state WHERE input=?", (input_id,)
    ).fetchone()
    now = time.time()
    reset = not state or state["epoch"] != epoch
    full = (
        reset
        or total < 2000
        or now - state["reconciled"] >= 600
        or total < state["total"]
    )
    prefix = epoch + "/"

    def search(*args):
        reply = checked(client.uid("SEARCH", None, *args))
        return {int(n) for n in (reply[0] or b"").split()}

    if full:
        found = set()
        if total <= 40000:
            found = search("ALL")
        else:
            for start in range(1, total + 1, 40000):
                if stop():
                    raise InterruptedError()
                found.update(search(f"{start}:{min(total, start + 39999)}"))
        high = max(found, default=0)
        known = (
            set()
            if reset
            else {
                int(r[0].split("/")[-1])
                for r in db.execute(
                    "SELECT item FROM office_origins WHERE input=? AND active AND item LIKE ?",
                    (input_id, prefix + "%"),
                )
            }
        )
        with db:
            if reset:
                db.execute(
                    "UPDATE office_origins SET active=0 WHERE input=?", (input_id,)
                )
            else:
                db.executemany(
                    "UPDATE office_origins SET active=0 WHERE input=? AND item=?",
                    ((input_id, prefix + str(n)) for n in known - found),
                )
            db.execute("DELETE FROM office_pending WHERE input=?", (input_id,))
            db.executemany(
                "INSERT INTO office_pending VALUES(?,?)",
                ((input_id, n) for n in found - known),
            )
            db.execute(
                "INSERT OR REPLACE INTO office_mail_state VALUES(?,?,?,?,?)",
                (input_id, epoch, high, now, total),
            )
            db.execute("UPDATE office_inputs SET epoch=? WHERE id=?", (epoch, input_id))
    else:
        high = state["high"]
        found = {n for n in search("UID", f"{high + 1}:*") if n > high}
        reconcile = state["reconciled"] if total - state["total"] == len(found) else 0
        with db:
            db.executemany(
                "INSERT OR IGNORE INTO office_pending VALUES(?,?)",
                ((input_id, n) for n in found),
            )
            db.execute(
                "UPDATE office_mail_state SET high=?,total=?,reconciled=? WHERE input=?",
                (max(found, default=high), total, reconcile, input_id),
            )


def gmail(store, source, password, stop, progress, limit=24, connect=None):
    if not password:
        raise ValueError("Połącz Gmail ponownie, aby podać hasło aplikacji.")
    if connect is None:
        connect = lambda: imaplib.IMAP4_SSL(
            "imap.gmail.com", 993, ssl_context=ssl.create_default_context(), timeout=20
        )
    client = connect()
    db = store.db
    i = source["id"]
    p = source["project"]
    try:
        try:
            checked(client.login(source["address"], password))
        except imaplib.IMAP4.error as exc:
            raise ValueError(
                "Gmail odrzucił logowanie. Sprawdź adres, hasło aplikacji i dostęp IMAP."
            ) from exc
        folder = all_mail(client)
        total = int(checked(client.select(folder, readonly=True))[0])
        validity = client.response("UIDVALIDITY")[1]
        if not validity or not validity[0]:
            raise OSError("Gmail nie zwrócił identyfikatora folderu.")
        epoch = validity[0].decode("ascii")
        if not epoch.isdigit():
            raise OSError("Nieprawidłowy identyfikator folderu Gmail.")
        sync_mail_ids(db, client, i, epoch, total, stop)
        prefix = epoch + "/"
        pending = [
            r[0]
            for r in db.execute(
                "SELECT uid FROM office_pending WHERE input=? ORDER BY uid DESC LIMIT ?",
                (i, limit),
            )
        ]

        def complete(uid):
            with db:
                db.execute(
                    "DELETE FROM office_pending WHERE input=? AND uid=?", (i, uid)
                )

        for uid in pending:
            if stop():
                raise InterruptedError()
            uid = str(uid)
            key = prefix + uid
            data = checked(
                client.uid("FETCH", uid, "(RFC822.SIZE X-GM-THRID X-GM-LABELS)")
            )
            header = b" ".join(v for v in data if isinstance(v, bytes))
            size = re.search(rb"RFC822\.SIZE (\d+)", header, re.I)
            thread = re.search(rb"X-GM-THRID (\d+)", header, re.I)
            if not header:
                complete(uid)
                continue  # message was removed between SEARCH and FETCH
            if not size or not thread:
                raise OSError("Niepełne metadane Gmaila.")
            labels = re.search(rb"X-GM-LABELS \((.*?)\)", header, re.I)
            flags = labels[1].lower() if labels else b""
            if b"\\draft" in flags:
                attach(db, i, key, epoch, None)
                complete(uid)
                continue
            large = int(size[1]) > LIMIT
            selector = (
                "(BODY.PEEK[HEADER.FIELDS (SUBJECT FROM TO DATE MESSAGE-ID)])"
                if large
                else "(BODY.PEEK[])"
            )
            fetched = checked(client.uid("FETCH", uid, selector))
            raw = next(
                (
                    v[1]
                    for v in fetched
                    if isinstance(v, tuple) and isinstance(v[1], bytes)
                ),
                None,
            )
            if raw is None:
                complete(uid)
                continue
            subject = str(
                BytesHeaderParser(policy=policy.default)
                .parsebytes(raw, headersonly=True)
                .get("subject", "")
            )[:160]
            name = (
                re.sub(r'[\x00-\x1f<>:"/\\|?*]', " ", subject).strip() or "Wiadomość"
            ) + ".eml"
            progress(name)
            if stop():
                raise InterruptedError()
            try:
                doc = read_bytes(name, raw, cancel=stop)
            except (
                ValueError,
                TypeError,
                LookupError,
                MessageError,
                RecursionError,
            ) as exc:
                attach(db, i, key, epoch, None, issue=str(exc)[:250])
                complete(uid)
                continue
            if stop():
                raise InterruptedError()
            store.ingest(p, doc, managed=True)
            sid = db.execute(
                "SELECT id FROM sources WHERE project=? AND hash=?", (p, doc["hash"])
            ).fetchone()[0]
            sent = (
                b"\\sent" in flags
                or doc["meta"].get("sender_address", "").lower()
                == source["address"].lower()
            )
            attach(
                db,
                i,
                key,
                epoch,
                sid,
                thread[1].decode(),
                sent,
                "Tylko nagłówek · wiadomość przekracza 25 MB" if large else "",
            )
            complete(uid)
        remaining = db.execute(
            "SELECT COUNT(*) FROM office_pending WHERE input=?", (i,)
        ).fetchone()[0]
        finish(
            db,
            i,
            f"Wiadomości w folderze Wszystkie: {total}. Pozostało do odczytu: {remaining}.",
            success=not remaining,
        )
        return remaining > 0
    finally:
        try:
            client.logout()
        except (OSError, imaplib.IMAP4.error):
            pass
