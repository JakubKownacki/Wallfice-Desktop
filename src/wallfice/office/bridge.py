"""Loopback-only transport. A separately paired browser can review one project's drafts."""

import base64, hashlib, hmac, json, re, secrets, threading
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from . import cases, preflight, maildesk, goals
from wallfice.storage.workspace import Workspace

PORT = 48761
EXTENSION_ID = "pbegcaplapimccbmpgdndeickkacgbjf"


def pair(store, p):
    token = secrets.token_urlsafe(32)
    with store.db:
        store.db.execute(
            "INSERT OR REPLACE INTO desk_bridge VALUES(?,?)",
            (p, hashlib.sha256(token.encode()).hexdigest()),
        )
    return token


def unpair(store, p):
    with store.db:
        store.db.execute("DELETE FROM desk_bridge WHERE project=?", (p,))


def dispatch(store, p, data):
    op = data.get("op")
    if op == "cases":
        title = store.db.execute(
            "SELECT name FROM projects WHERE id=?", (p,)
        ).fetchone()[0]
        return {
            "project": title,
            "cases": [
                {"id": c["id"], "name": c["title"], "code": c["code"]}
                for c in cases.list_cases(store.db, p)
            ],
        }
    if op == "reply":
        thread = str(data.get("thread", ""))
        addr = str(data.get("account", "")).casefold()
        if not re.fullmatch(r"[a-fA-F0-9]{1,32}", thread) or not addr:
            return {"draft": ""}
        for row in maildesk.replies(store, p):
            origin = store.db.execute(
                "SELECT o.thread,i.address,i.kind FROM office_origins o JOIN office_inputs i ON i.id=o.input WHERE o.sid=? AND o.input=? AND o.active",
                (row["sid"], row["account"]),
            ).fetchone()
            if (
                origin
                and origin["address"].casefold() == addr
                and origin["thread"]
                == (str(int(thread, 16)) if origin["kind"] == "gmail" else thread)
            ):
                return {"draft": row["draft"], "question": row["question"]}
        return {"draft": ""}
    if op == "goal_preview":
        r = goals.parse(str(data.get("title", ""))[:300])
        r["due"] = r["due"].isoformat() if r["due"] else ""
        return r
    if op == "goal_create":
        key = goals.create(
            store,
            p,
            int(data["case"]),
            str(data["title"])[:300],
            str(data["sender"])[:300],
            str(data["due"]),
            str(data.get("amount", "")),
            str(data.get("unit", "PLN")),
            str(data.get("document", "")),
        )
        return {"id": key}
    if op != "review":
        raise ValueError("Nieznana operacja.")
    c = int(data["case"])
    cases.get(store.db, p, c)
    files = data.get("files", [])
    unread = data.get("unread", [])
    if not isinstance(files, list) or len(files) > 8 or not isinstance(unread, list):
        raise ValueError("Nieprawidłowa lista plików.")
    items = []
    for f in files:
        name = Path(str(f["name"])).name[:180]
        raw = base64.b64decode(f["data"], validate=True)
        if len(raw) > 8 * 1024 * 1024:
            unread.append(name)
            continue
        items.append((name, raw))
    docs, errors = preflight.inspect_files(items)
    return preflight.review(
        store, p, c, str(data.get("body", ""))[:50000], docs, [*unread[:32], *errors]
    )


class LocalServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = False


class Service:
    def __init__(self, home, port=PORT):
        self.home = Path(home)
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def output(self, status, data):
                raw = json.dumps(data, ensure_ascii=False).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def do_POST(self):
                try:
                    if (
                        self.path not in ("/v1", "/hello")
                        or self.headers.get("Host")
                        != f"127.0.0.1:{outer.http.server_port}"
                        or self.headers.get("Origin", "")
                        not in ("", "chrome-extension://" + EXTENSION_ID)
                    ):
                        return self.output(403, {"error": "Odmowa dostępu."})
                    if self.path == "/hello":
                        n = int(self.headers.get("Content-Length", "0"))
                        if not 0 < n <= 512:
                            return self.output(
                                400, {"error": "Nieprawidłowe wyzwanie."}
                            )
                        self.connection.settimeout(5)
                        msg = json.loads(self.rfile.read(n))
                        nonce = msg.get("nonce", "")
                        if not re.fullmatch(r"[a-f0-9]{64}", nonce):
                            return self.output(
                                400, {"error": "Nieprawidłowe wyzwanie."}
                            )
                        store = Workspace(outer.home)
                        with closing(store.db):
                            for row in store.db.execute(
                                "SELECT digest FROM desk_bridge"
                            ):
                                secret = bytes.fromhex(row[0])
                                if hmac.compare_digest(
                                    hashlib.sha256(secret).hexdigest(),
                                    str(msg.get("id", "")),
                                ):
                                    return self.output(
                                        200,
                                        {
                                            "proof": hmac.new(
                                                secret, nonce.encode(), "sha256"
                                            ).hexdigest()
                                        },
                                    )
                        return self.output(
                            401, {"error": "Sparuj rozszerzenie z tym projektem."}
                        )
                    token = self.headers.get("Authorization", "").removeprefix(
                        "Bearer "
                    )
                    if not re.fullmatch(r"[A-Za-z0-9_-]{43}", token):
                        return self.output(
                            401, {"error": "Sparuj rozszerzenie z projektem Wallfice."}
                        )
                    store = Workspace(outer.home)
                    with closing(store.db):
                        row = store.db.execute(
                            "SELECT project FROM desk_bridge WHERE digest=?",
                            (hashlib.sha256(token.encode()).hexdigest(),),
                        ).fetchone()
                        if not row:
                            return self.output(
                                401, {"error": "Kod wygasł. Sparuj ponownie."}
                            )
                        size = int(self.headers.get("Content-Length", "0"))
                        if not 0 < size <= 24 * 1024 * 1024:
                            return self.output(413, {"error": "Za dużo danych."})
                        self.connection.settimeout(15)
                        data = json.loads(self.rfile.read(size))
                        if not isinstance(data, dict):
                            raise ValueError("Nieprawidłowe dane.")
                        result = dispatch(store, row[0], data)
                        self.output(200, result)
                except (KeyError, TypeError, ValueError, OSError) as exc:
                    self.output(400, {"error": str(exc)[:240]})
                except Exception:
                    self.output(
                        500,
                        {
                            "error": "Odczyt nie powiódł się. Sprawdź dokument w Wallfice."
                        },
                    )

        self.http = LocalServer(("127.0.0.1", port), Handler)
        self.thread = threading.Thread(
            target=self.http.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True
        )
        self.thread.start()

    def close(self):
        self.http.shutdown()
        self.http.server_close()
