"""One private CPU process per task. Only the explicit download uses the Internet."""

import errno
import shutil
import hashlib
import http.client
import json
import os
import secrets
import socket
import subprocess
import tempfile
import threading
import time
from pathlib import Path
from .cpu import threads
from urllib.request import Request, urlopen

MODEL = "Qwen3-4B-Instruct-2507-Q4_K_M.gguf"
REV = "1e1094e82febb22ad75c2802fc1cbc94c74f8481"
URL = f"https://huggingface.co/unsloth/Qwen3-4B-Instruct-2507-GGUF/resolve/{REV}/{MODEL}?download=true"
SHA = "3605803b982cb64aead44f6c1b2ae36e3acdb41d8e46c8a94c6533bc4c67e597"
BUILD = "b8075"
CTX = 8192
OUTPUT = 2600
ROOT = Path(__file__).resolve().parents[3]


class OutputLimit(ValueError):
    """The local server stopped at the token budget."""


class Canceled(RuntimeError):
    pass


def check(cancel):
    if cancel.is_set():
        raise Canceled("Anulowano. Tabela pozostała bez zmian.")


def verify(path, cancel, progress):
    if not path.is_file():
        raise ValueError("Wybierz lub pobierz plik GGUF w oknie Lokalne AI.")
    size = path.stat().st_size
    digest = hashlib.sha256()
    last = -1
    with path.open("rb") as src:
        while chunk := src.read(4 << 20):
            check(cancel)
            digest.update(chunk)
            percent = src.tell() * 100 // max(1, size)
            if percent != last:
                progress(f"Sprawdzanie SHA-256 · {percent}%")
                last = percent
    if digest.hexdigest() != SHA:
        raise ValueError(
            "Niezgodny SHA-256. Wskaż właściwy plik Q4_K_M lub pobierz go ponownie."
        )


def download(home, cancel, progress, *, consent=False, local=None):
    """Pinned model only. QLockFile in run_job serializes writers in this profile."""
    import re
    from contextlib import nullcontext
    from wallfice.office import guard
    folder = Path(home) / "models"
    folder.mkdir(exist_ok=True, parents=True)
    target = folder / MODEL
    if target.is_file():
        try:
            verify(target,cancel,progress)
            return target
        except ValueError:
            pass
    if local is not None:
        local=Path(local)
        verify(local,cancel,progress)
        if shutil.disk_usage(folder).free < local.stat().st_size:
            raise ValueError('Za mało miejsca na lokalną kopię modelu.')
        with tempfile.NamedTemporaryFile(dir=folder,delete=False) as dst:
            tmp=Path(dst.name)
        try:
            with local.open('rb') as src,tmp.open('wb') as out:
                while data:=src.read(4<<20):
                    check(cancel);out.write(data)
                    progress(f'Kopiuję model z nośnika · {out.tell()//1000000} MB')
            verify(tmp,cancel,progress)
            check(cancel);tmp.replace(target)
            return target
        finally:tmp.unlink(missing_ok=True)
    if guard.offline and not consent:raise ValueError("Tryb offline.")
    part=folder/(MODEL+'.part')
    meta=folder/(MODEL+'.json')
    for reserved in (part,meta):
        if reserved.is_symlink() or (reserved.exists() and (not reserved.is_file() or reserved.stat().st_nlink!=1)):
            raise ValueError('Nie można bezpiecznie zapisać modelu. Sprawdź folder models.')
    try:
        try:
            info=json.loads(meta.read_text('utf8'))
            pos=part.stat().st_size
            if info['url']!=URL or not info.get('tag') or pos>int(info['total']):raise ValueError()
            if pos==info['total']:
                verify(part,cancel,progress);check(cancel);part.replace(target);meta.unlink(missing_ok=True)
                return target
        except (ValueError,TypeError,OSError,KeyError):
            pos=0
        with guard.model_transfer() if consent else nullcontext():
            for attempt in range(2):
                check(cancel)
                headers={'User-Agent':'Wallfice/1.0','Accept-Encoding':'identity'}
                if pos:
                    headers.update({'Range':f'bytes={pos}-','If-Range':info['tag']})
                    progress(f'Wznawiam od {pos/1e6:.1f} MB')
                try: response=urlopen(Request(URL,headers=headers),timeout=30)
                except OSError as err:
                    if pos and getattr(err,'code',0)==416:
                        pos=0;progress('Serwer zmienił plik. Pobieram od początku.');continue
                    raise
                with response as src:
                    if hasattr(src,'geturl') and not src.geturl().startswith('https://'):raise ValueError('Wymagany jest bezpieczny adres pobierania.')
                    h=src.headers
                    tag=h.get('ETag','')
                    if tag.startswith('W/') or not tag:tag=h.get('Last-Modified','')
                    size=int(h.get('Content-Length') or 0)
                    status=getattr(src,'status',200)
                    if status==206:
                        m=re.fullmatch(r'bytes (\d+)-(\d+)/(\d+)',h.get('Content-Range',''))
                        if not (pos and m and tag==info['tag'] and int(m[1])==pos and
                                int(m[3])==info['total'] and int(m[2])+1==int(m[3]) and
                                size in (0,int(m[3])-pos)):
                            pos=0;progress('Zmienił się zakres danych. Ponawiam od początku.');continue
                        total=int(m[3])
                    elif status==200:
                        if pos:progress('Serwer zwrócił cały model. Pobieram od początku.')
                        pos=0;total=size
                    else:raise ValueError('Nieprawidłowa odpowiedź serwera modelu.')
                    if total>2_700_000_000:raise ValueError('Nieoczekiwany rozmiar pobrania.')
                    if shutil.disk_usage(folder).free < (total or 2_510_000_000)-pos:
                        raise ValueError('Za mało wolnego miejsca na pobranie modelu.')
                    with part.open('ab' if pos else 'wb') as out:
                        meta.write_text(json.dumps(dict(url=URL,total=total,tag=tag)),encoding='utf8')
                        while chunk:=src.read(1<<20):
                            check(cancel)
                            if out.tell()+len(chunk)>(total or 2_700_000_000):raise ValueError('Serwer wysłał nadmiarowe dane.')
                            out.write(chunk)
                            progress(f'Pobrano {out.tell()/1e6:.1f} MB'+(f' · {out.tell()*100//total}%' if total else ''))
                        if total and out.tell()!=total:raise ConnectionError()
                    break
            else:raise ValueError('Serwer nie potwierdził zakresu. Spróbuj później.')
        try:verify(part,cancel,progress)
        except ValueError:
            part.unlink(missing_ok=True);meta.unlink(missing_ok=True);raise
        check(cancel);part.replace(target);meta.unlink(missing_ok=True)
        return target
    except (OSError,http.client.HTTPException) as exc:
        if getattr(exc,'errno',None)==errno.ENOSPC:raise ValueError('Brak miejsca na model. Zwolnij miejsce i ponów.') from exc
        raise RuntimeError('Pobieranie przerwane. Zachowano część pliku. Ponów pobieranie, aby wznowić, jeśli serwer na to pozwala.') from exc

def probe_answer(engine):
    line='Rachunek z 2030-03-12. Do zapłaty 147,32 zł.'
    keys=['data','kwota','cytat']
    schema={'type':'object','properties':{k:{'type':'string'} for k in keys},'required':keys,'additionalProperties':False}
    result=engine.ask('Przepisz ze zdania datę RRRR-MM-DD, kwotę bez waluty z przecinkiem i dokładny cytat zawierający kwotę. Bez cudzysłowów w cytacie.',{'tekst':line},schema,180)
    quote=result.get('cytat','')
    if result.get('data')!='2030-03-12' or result.get('kwota')!='147,32' or not quote or quote not in line or '147,32' not in quote:
        raise ValueError('Model wystartował, ale błędnie odczytał kwotę, datę lub cytat. Ponów próbę. Edytory są dostępne.')
    return 'AI gotowe  ·  potwierdzono datę, kwotę i cytat offline.'


class Server:
    def __init__(self, path, cancel, progress, binary=None):
        self.model = Path(path)
        self.binary = Path(binary) if binary else ROOT / "engine" / "llama-server.exe"
        self.cancel = cancel
        self.progress = progress
        self.key = secrets.token_hex(32)
        self.proc = None
        self.deadline = 0
        self.ctx = CTX
        self.profile = "Zrównoważony"
        self.stopped = threading.Event()

    def __enter__(self):
        if not self.binary.is_file():
            raise ValueError(
                "Brak silnika llama-server. Rozpakuj cały folder programu."
            )
        verify(self.model, self.cancel, self.progress)
        self.deadline = time.monotonic() + 1800
        self.log = tempfile.TemporaryFile()
        self.watcher = threading.Thread(target=self._watch, daemon=True)
        self.watcher.start()
        try:
            for attempt in range(3):
                check(self.cancel)
                with socket.socket() as sock:
                    sock.bind(("127.0.0.1", 0))
                    self.port = sock.getsockname()[1]
                self.progress(f"Ładowanie Qwen · wątki CPU: {threads(self.profile)}")
                args = [
                    str(self.binary),
                    "-m",
                    str(self.model),
                    "--host",
                    "127.0.0.1",
                    "--port",
                    str(self.port),
                    "--api-key",
                    self.key,
                    "-c",
                    str(CTX),
                    "-np",
                    "1",
                    "-ngl",
                    "0",
                    "-t",
                    str(threads(self.profile)),
                    "-b",
                    "256",
                    "-ub",
                    "128",
                    "--cache-ram",
                    "0",
                    "--poll", "0",
                    "--threads-http",
                    "2",
                    "--offline",
                    "--no-webui",
                    "--no-warmup",
                ]
                self.proc = subprocess.Popen(
                    args,
                    cwd=self.binary.parent,
                    stdout=self.log,
                    stderr=subprocess.STDOUT,
                    stdin=subprocess.DEVNULL,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
                until = time.monotonic() + 180
                while self.proc.poll() is None and time.monotonic() < until:
                    check(self.cancel)
                    try:
                        self.request("/v1/models", timeout=2)
                        props = self.request("/props", timeout=3)
                        self.ctx = min(
                            CTX, int(props["default_generation_settings"]["n_ctx"])
                        )
                        return self
                    except (OSError, RuntimeError, http.client.HTTPException):
                        self.cancel.wait(0.25)
                check(self.cancel)
                if self.proc.poll() is None:
                    raise RuntimeError("Przekroczono czas ładowania modelu (180 s).")
                self.log.seek(0)
                msg = self.log.read()[-6000:].lower()
                if b"bind" not in msg or attempt == 2:
                    raise RuntimeError(
                        "Silnik zakończył pracę. Sprawdź wolną pamięć RAM i kompletność folderu engine."
                    )
            raise RuntimeError("Nie udało się otworzyć portu lokalnego.")
        except BaseException:
            self.__exit__(None, None, None)
            raise

    def _stop_process(self):
        proc = self.proc
        if proc and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(1.5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()

    def _watch(self):
        while not self.stopped.wait(0.15):
            if self.cancel.is_set() or time.monotonic() > self.deadline:
                self._stop_process()
                return

    def __exit__(self, *exc):
        self.stopped.set()
        self.watcher.join()
        self._stop_process()
        self.log.close()

    def request(self, route, payload=None, timeout=1800):
        check(self.cancel)
        client = http.client.HTTPConnection("127.0.0.1", self.port, timeout=timeout)
        body = (
            json.dumps(payload, ensure_ascii=False).encode()
            if payload is not None
            else None
        )
        try:
            client.request(
                "POST" if body else "GET",
                route,
                body,
                {
                    "Authorization": "Bearer " + self.key,
                    "Content-Type": "application/json",
                },
            )
            res = client.getresponse()
            if (res.status == 200 and payload and payload.get("stream")
                    and res.getheader("Content-Type", "").startswith("text/event-stream")):
                return self._collect(res)
            raw = res.read(4 << 20)
            check(self.cancel)
            if res.status != 200:
                raise RuntimeError(f"Lokalny silnik zwrócił błąd HTTP {res.status}.")
            return json.loads(raw)
        finally:
            client.close()

    def _collect(self, response):
        """Keep partial text private until the complete schema response is verified."""
        size = characters = 0
        parts = []
        start = shown = time.monotonic()
        while True:
            check(self.cancel)
            raw = response.readline(65537)
            if not raw:
                break
            size += len(raw)
            if size > 16 * 1024**2 or len(raw) > 65536:
                raise ValueError("Przekroczono rozmiar odpowiedzi silnika.")
            if not raw.startswith(b"data:"):
                continue
            chunk = raw[5:].strip()
            if chunk == b"[DONE]":
                break
            message = json.loads(chunk)
            if not message.get("choices"):
                continue
            choice = message["choices"][0]
            text = choice.get("delta", {}).get("content") or ""
            if text:
                now = time.monotonic()
                self.deadline = now + 1800
                parts.append(text)
                characters += len(text)
                if now - shown >= 4:
                    self.progress(f"Pisanie w toku   ·   {int(now-start)} s   ·   Liczba znaków odpowiedzi — {characters}")
                    shown = now
            reason = choice.get("finish_reason")
            if reason:
                check(self.cancel)
                return {"choices": [{"finish_reason": reason, "message": {"content": "".join(parts)}}]}
        raise ValueError("Przerwano pisanie przed końcem odpowiedzi. Zachowano poprzednią wersję.")

    def story(self, instruction, data, schema, budget=OUTPUT):
        # Fiction only. Extraction, calculation and tool choices remain deterministic.
        return self.ask(instruction, data, schema, budget, fiction=True)

    def ask(self, instruction, data, schema, budget=OUTPUT, *, fiction=False):
        messages = [
            {"role": "system", "content": instruction},
            {"role": "user", "content": json.dumps(data, ensure_ascii=False, separators=(",",":"))},
        ]
        try:
            rendered = self.request("/apply-template", {"messages": messages})["prompt"]
            tokens = self.request(
                "/tokenize", {"content": rendered, "parse_special": True}
            )["tokens"]
            if len(tokens) + budget + 8 > self.ctx:
                raise ValueError("Fragment przekracza rzeczywisty kontekst modelu.")
            result = self.request(
                "/v1/chat/completions",
                {
                    "messages": messages,
                    **({"stream": True, "temperature": .52, "top_p": .85, "top_k": 24, "repeat_penalty": 1.06,
                        "repeat_last_n": 256, "seed": int.from_bytes(os.urandom(4),"little") % 2147483647}
                       if fiction else {"temperature": 0, "seed": 17}),
                    "cache_prompt": True,
                    "max_tokens": budget,
                    "response_format": {
                        "type": "json_schema",
                        "json_schema": {"name": "wynik", "schema": schema},
                    },
                },
            )
            choice = result["choices"][0]
            if choice["finish_reason"] == "length":
                # Discard partial JSON. The writer can request one shorter scene.
                self.deadline = time.monotonic() + 1800
                raise OutputLimit("Model nie dokończył odpowiedzi. Skróć fragment lub popraw plan i ponów.")
            if choice["finish_reason"] != "stop":
                raise ValueError("Model nie ukończył odpowiedzi w limicie tokenów.")
            parsed = json.loads(choice["message"]["content"])
            # Bound a stalled session, not a series of successful writing steps.
            self.deadline = time.monotonic() + 1800
            return parsed
        except (OSError, http.client.HTTPException) as exc:
            check(self.cancel)
            if self.proc and self.proc.poll() is not None:
                raise RuntimeError(
                    "Proces modelu zakończył pracę. Sprawdź wolną pamięć RAM i ponów analizę."
                ) from exc
            raise RuntimeError(
                "Przerwano połączenie z lokalnym modelem lub upłynął limit czasu. Sprawdź RAM i ponów."
            ) from exc
        except (KeyError, IndexError, json.JSONDecodeError) as exc:
            raise ValueError("Nieprawidłowa odpowiedź JSON lokalnego silnika.") from exc
