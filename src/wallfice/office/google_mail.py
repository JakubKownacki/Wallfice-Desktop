"""Google desktop consent, local PKCE callback and read-only Gmail REST synchronization."""

import base64
import hashlib
import json
import secrets
import re
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlsplit, urlencode, quote
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from email import policy
from email.parser import BytesHeaderParser
from .catalog import finish, attach
from wallfice.readers.files import LIMIT, read_bytes

SCOPE = "https://www.googleapis.com/auth/gmail.readonly"
TOKEN = "https://oauth2.googleapis.com/token"
API = "https://gmail.googleapis.com/gmail/v1/users/me/"


def b64(data):
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def client_params(data):
    spec = data.get("installed") if isinstance(data,dict) else None
    if not isinstance(spec,dict):raise ValueError("Brak konfiguracji aplikacji komputerowej Google.")
    cid = spec.get("client_id", "")
    if not isinstance(cid, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,250}\.apps\.googleusercontent\.com",cid) or not isinstance(spec.get("client_secret",""),str):
        raise ValueError("Wybierz plik klienta Google typu Aplikacja komputerowa.")
    return {"client_id": cid, "client_secret": spec.get("client_secret", "")}


def request(url, params=None, bearer=None):
    req = Request(
        url,
        data=urlencode(params).encode() if params is not None else None,
        headers={"Authorization": "Bearer " + bearer} if bearer else {},
    )
    with urlopen(req, timeout=25) as res:
        return json.load(res)


def authorize(params, stop, progress, opener=webbrowser.open):
    from . import guard
    if guard.offline:raise ValueError("Tryb offline.")
    verifier = secrets.token_urlsafe(55)
    state = secrets.token_urlsafe(32)
    reply = {}

    class Callback(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            path = urlsplit(self.path)
            q = parse_qs(path.query)
            if path.path != "/oauth" or not secrets.compare_digest(
                q.get("state", [""])[0], state
            ):
                self.send_error(400)
                return
            reply.update(q)
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            self.wfile.write("Wróć do okna Wallfice.".encode())

    with HTTPServer(("127.0.0.1", 0), Callback) as srv:
        srv.timeout = 0.4
        redirect = f"http://127.0.0.1:{srv.server_port}/oauth"
        args = dict(
            client_id=params["client_id"],
            redirect_uri=redirect,
            response_type="code",
            scope=SCOPE,
            state=state,
            access_type="offline",
            prompt="consent",
            code_challenge=b64(hashlib.sha256(verifier.encode()).digest()),
            code_challenge_method="S256",
        )
        if not opener(
            "https://accounts.google.com/o/oauth2/v2/auth?" + urlencode(args)
        ):
            raise OSError("Nie udało się otworzyć przeglądarki.")
        progress("Dokończ logowanie w przeglądarce.")
        end = time.monotonic() + 240
        while not reply:
            if stop():
                raise InterruptedError("Anulowano logowanie.")
            if time.monotonic() > end:
                raise ValueError("Upłynął czas logowania.")
            srv.handle_request()
    if "code" not in reply:
        raise ValueError("Google nie udzielił dostępu do odczytu.")
    try:
        token = request(
            TOKEN,
            {
                **params,
                "grant_type": "authorization_code",
                "code": reply["code"][0],
                "redirect_uri": redirect,
                "code_verifier": verifier,
            },
        )
        address = request(API + "profile", bearer=token["access_token"])["emailAddress"]
        return address, token["refresh_token"]
    except (HTTPError, KeyError) as e:
        raise ValueError(
            "Google nie zwrócił dostępu offline. Sprawdź konfigurację aplikacji."
        ) from e


def synchronize(store, src, refresh, stop, progress, fetch=None, limit=24):
    db = store.db
    i = src["id"]
    p = src["project"]
    if fetch is None:
        row = db.execute("SELECT params FROM work_oauth WHERE input=?", (i,)).fetchone()
        if not row or not refresh:
            raise ValueError("Połącz się ponownie z Google.")
        try:
            token = request(
                TOKEN,
                {
                    **json.loads(row[0]),
                    "grant_type": "refresh_token",
                    "refresh_token": refresh,
                },
            )["access_token"]
        except HTTPError as e:
            raise ValueError(
                "Nie udało się odnowić dostępu. Sprawdź połączenie z Google."
            ) from e

        def fetch(endpoint, **args):
            return request(
                API + endpoint + ("?" + urlencode(args) if args else ""), bearer=token
            )

    def queue(ids):
        db.executemany(
            "INSERT OR IGNORE INTO work_api_queue VALUES(?,?)", ((i, k) for k in ids)
        )

    state = db.execute("SELECT * FROM work_api_state WHERE input=?", (i,)).fetchone()
    if not state:
        profile = fetch("profile")
        if profile["emailAddress"].casefold() != src["address"].casefold():
            raise ValueError("Konto Google uległo zmianie.")
        with db:
            db.execute(
                "INSERT INTO work_api_state VALUES(?,?,?,?,1)",
                (i, "full", "", str(profile["historyId"])),
            )
        state = db.execute(
            "SELECT * FROM work_api_state WHERE input=?", (i,)
        ).fetchone()
    cursor = state["cursor"]
    gen = state["generation"]
    more = False
    args = {"pageToken": cursor} if cursor else {}
    if state["stage"] == "full":
        page = fetch("messages", maxResults=100, includeSpamTrash="false", **args)
        ids = [m["id"] for m in page.get("messages", [])]
        with db:
            known = (
                {
                    r[0]
                    for r in db.execute(
                        "SELECT msg FROM work_api_seen WHERE input=? AND generation=? AND msg IN ("
                        + ",".join("?" * len(ids))
                        + ")",
                        (i, gen, *ids),
                    )
                }
                if ids
                else set()
            )
            queue(k for k in ids if k not in known)
            db.executemany(
                "INSERT OR REPLACE INTO work_api_seen VALUES(?,?,?)",
                ((i, k, gen) for k in ids),
            )
            cursor = page.get("nextPageToken", "")
            more = True
            db.execute(
                "UPDATE work_api_state SET stage=?,cursor=? WHERE input=?",
                ("full" if cursor else "delta", cursor, i),
            )
            if not cursor:
                db.execute(
                    """UPDATE office_origins SET active=0 WHERE input=? AND substr(item,instr(item,'/')+1) IN
                       (SELECT msg FROM work_api_seen WHERE input=? AND generation<>?)""",
                    (i, i, gen),
                )
    else:
        try:
            page = fetch(
                "history", startHistoryId=state["history"], maxResults=100, **args
            )
        except HTTPError as e:
            if e.code != 404:
                raise
            baseline = fetch("profile")["historyId"]
            with db:
                db.execute(
                    "UPDATE work_api_state SET stage='full',cursor='',history=?,generation=generation+1 WHERE input=?",
                    (baseline, i),
                )
            return True
        with db:
            for h in page.get("history", []):
                queue(
                    {
                        m["message"]["id"]
                        for key in (
                            "messagesAdded",
                            "messagesDeleted",
                            "labelsAdded",
                            "labelsRemoved",
                        )
                        for m in h.get(key, [])
                    }
                )
            cursor = page.get("nextPageToken", "")
            more = bool(cursor)
            db.execute(
                "UPDATE work_api_state SET cursor=?,history=? WHERE input=?",
                (cursor, state["history"] if cursor else str(page["historyId"]), i),
            )
    pending = [
        r[0]
        for r in db.execute(
            "SELECT msg FROM work_api_queue WHERE input=? ORDER BY rowid LIMIT ?",
            (i, limit),
        )
    ]
    for mid in pending:
        if stop():
            raise InterruptedError("Anulowano odczyt.")
        endpoint = "messages/" + quote(mid, safe="")
        try:
            meta = fetch(
                endpoint,
                format="metadata",
                fields="id,threadId,labelIds,sizeEstimate,internalDate,payload/headers",
            )
        except HTTPError as e:
            if e.code != 404:
                raise
            meta = None
        if not meta or set(meta.get("labelIds", [])) & {"TRASH", "SPAM", "DRAFT"}:
            with db:
                db.execute(
                    "UPDATE office_origins SET active=0 WHERE input=? AND substr(item,instr(item,'/')+1)=?",
                    (i, mid),
                )
        else:
            key = str(meta["internalDate"]) + "/" + mid
            existing = db.execute(
                "SELECT sid,issue FROM office_origins WHERE input=? AND item=?",
                (i, key),
            ).fetchone()
            if existing:
                sid, issue = existing
            else:
                issue = ""
                sid = None
                if meta.get("sizeEstimate", 0) > LIMIT:
                    from email.message import EmailMessage

                    header = EmailMessage()
                    for x in meta.get("payload", {}).get("headers", []):
                        if (
                            x["name"].lower()
                            in {"date", "subject", "from", "to", "message-id"}
                            and x["name"] not in header
                        ):
                            header[x["name"]] = " ".join(x["value"].splitlines())
                    raw = header.as_bytes()
                    issue = "Tylko nagłówek · wiadomość przekracza 25 MB"
                else:
                    wire = fetch(endpoint, format="raw", fields="raw")["raw"]
                    raw = base64.urlsafe_b64decode(wire + "=" * (-len(wire) % 4))
                try:
                    subject = str(
                        BytesHeaderParser(policy=policy.default)
                        .parsebytes(raw)
                        .get("subject", "Wiadomość")
                    )
                    progress(subject[:120])
                    doc = read_bytes(subject[:150] + ".eml", raw, cancel=stop)
                    store.ingest(p, doc, managed=True)
                    sid = db.execute(
                        "SELECT id FROM sources WHERE project=? AND hash=?",
                        (p, doc["hash"]),
                    ).fetchone()[0]
                except (ValueError, TypeError, LookupError) as e:
                    issue = str(e)[:150]
            attach(
                db,
                i,
                key,
                "api",
                sid,
                meta["threadId"],
                "SENT" in meta.get("labelIds", []),
                issue,
            )
        with db:
            if meta:
                db.execute(
                    "INSERT OR REPLACE INTO work_api_seen VALUES(?,?,?)", (i, mid, gen)
                )
            db.execute("DELETE FROM work_api_queue WHERE input=? AND msg=?", (i, mid))
    count = db.execute(
        "SELECT COUNT(*) FROM work_api_queue WHERE input=?", (i,)
    ).fetchone()[0]
    finish(db, i, f"Połączono z Google. W kolejce: {count}.", success=not count and not more)
    return more or bool(count)
