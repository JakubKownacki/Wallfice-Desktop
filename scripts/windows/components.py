"""Install a fixed list of verified vendor components into a new Wallfice stage."""
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import build_opener, HTTPRedirectHandler, Request
from urllib.parse import urlsplit
from zipfile import ZipFile
from contextlib import nullcontext
import hashlib, json, os, shutil, sys, time

class TLSOnly(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if urlsplit(newurl).scheme != "https":
            raise ValueError("Przekierowanie poza HTTPS")
        return super().redirect_request(req, fp, code, msg, headers, newurl)

def check(path, size, wanted):
    if path.stat().st_size != size:
        raise ValueError("Bledny rozmiar: " + path.name)
    with path.open('rb') as f:
        if hashlib.file_digest(f, 'sha256').hexdigest() != wanted:
            raise ValueError("Niezgodne SHA-256: " + path.name)

def download(meta, dest):
    url = meta['url']
    host = urlsplit(url)
    if host.scheme != 'https' or host.hostname not in {
        'files.pythonhosted.org','github.com','huggingface.co','argos-net.com'
    }:
        raise ValueError("Nieznany dostawca")
    for attempt in range(3):
        try:
            request = Request(url, headers={'User-Agent':'Wallfice-Setup/1.2.1'})
            with build_opener(TLSOnly).open(request, timeout=120) as response, dest.open('wb') as out:
                size = 0
                next_mark = 32 << 20
                while chunk := response.read(1024*1024):
                    size += len(chunk)
                    if size > meta['size']:
                        raise ValueError('Przekroczono rozmiar pakietu')
                    out.write(chunk)
                    if size >= next_mark:
                        print('  %d / %d MB' % (size//1000000,meta['size']//1000000),flush=True)
                        next_mark += 32 << 20
                if size != meta['size']:
                    raise OSError('Niepelne pobranie')
            return
        except OSError:
            if attempt == 2:
                raise
            time.sleep(2**attempt)

def target(root, rel):
    if rel.split('/')[0] not in ('engine','runtime','speech') or '\\' in rel or ':' in rel:
        raise ValueError('Nieprawidlowa lokalizacja')
    if any(x in ('.','..','') or x.rstrip('. ') != x for x in rel.split('/')):
        raise ValueError('Nieprawidlowa sciezka')
    path = root / rel
    if not path.resolve().is_relative_to(root.resolve()) or path.exists():
        raise ValueError('Docelowy plik musi byc nowy: ' + rel)
    return path

def assemble(root, cache=None):
    """No executable is launched by this function. cache is for the offline build test."""
    sources=json.loads((root/'components.json').read_text('utf8'))
    need = sum(f[2] for item in sources.values() for f in item['files'])
    if shutil.disk_usage(root).free < need+max(m['size'] for m in sources.values())+(64<<20):
        raise OSError('Brak miejsca na skladniki. Zwolnij co najmniej 1,5 GB.')
    with TemporaryDirectory(dir=root) as tmp:
        for i,(name,meta) in enumerate(sources.items(),1):
            print(f'[{i}/{len(sources)}] {meta["project"]}',flush=True)
            data = Path(tmp)/'source'
            if cache is None:
                download(meta,data)
            else:
                data = cache/name
            check(data,meta['size'],meta['sha256'])
            with (ZipFile(data) if name!='ggml.bin' else nullcontext()) as archive:
                for dest,member,size,digest in meta['files']:
                    out = target(root,dest)
                    out.parent.mkdir(parents=True,exist_ok=True)
                    with (archive.open(member) if archive else data.open('rb')) as src, out.open('xb') as f:
                        shutil.copyfileobj(src,f,1024*1024)
                    check(out,size,digest)
            if cache is None:
                data.unlink()
    print('Zweryfikowano wszystkie skladniki.',flush=True)

if __name__ == '__main__':
    try:
        assemble(Path(__file__).resolve().parent)
    except Exception as exc:
        # Keep network addresses, redirect tokens and user paths out of public test logs.
        print('Blad instalacji:',type(exc).__name__,flush=True)
        if isinstance(exc,ValueError) or type(exc) is OSError:
            print(str(exc)[:160],flush=True)
        sys.exit(1)
