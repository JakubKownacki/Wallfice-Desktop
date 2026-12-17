"""Check an assembled website with a local server. No publication or external navigation."""
from pathlib import Path
import http.server,threading,functools,zipfile,hashlib,os,urllib.request,sys
from playwright.sync_api import sync_playwright


class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self,*a):
        pass


def check(website,kit,chrome,out):
    h=website/'htdocs'
    with zipfile.ZipFile(website/'Wallfice-htdocs.zip') as z:
        assert not z.testzip()
        for item in z.namelist():
            assert z.read(item)==(website/item).read_bytes()
    # Read the actual binary files without adding multi-GB duplicates to htdocs.
    class Static(Handler):
        def translate_path(self,path):
            mapped=Path(super().translate_path(path))
            if mapped.parent==h/'wallfice' and mapped.name.startswith('Wallfice-'):
                return str(kit/mapped.name)
            return str(mapped)
    server=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Static,directory=str(h)))
    threading.Thread(target=server.serve_forever,daemon=True).start()
    url=f'http://127.0.0.1:{server.server_port}/'
    with sync_playwright() as pw:
        br=pw.chromium.launch(executable_path=str(chrome),headless=True,args=['--disable-dev-shm-usage'])
        print("Chromium",br.version)
        errors=[]
        for width,height in [(360,800),(1440,900)]:
            p=br.new_page(viewport={'width':width,'height':height})
            p.on('pageerror',lambda e: errors.append(str(e)))
            p.goto(url)
            p.evaluate("document.querySelectorAll('img').forEach(x=>x.loading='eager')")
            p.wait_for_function("[...document.images].every(x=>x.naturalWidth>0)")
            p.screenshot(path=out/f'web-{width}.png')
            assert p.evaluate("document.documentElement.scrollWidth")<=width
            assert p.locator('[data-key]').count()==119
            p.locator('input[type="search"]').fill("lektor")
            assert p.locator('li[data-key="captions"]').is_visible()
            p.locator('input[type="search"]').fill("")
            p.locator('a[href="#pobierz"]').first.click()
            p.locator('#manual summary').click()
            assert p.locator('#pieces a').count()==10
            print(width,'links',p.locator('#pieces a').count(), 'picker',p.locator('#get').is_visible())
            assert p.evaluate("document.documentElement.scrollWidth")<=width
            assert p.evaluate("""async()=>{for(const f of window.wallficeFiles){const r=await fetch('wallfice/'+f.name,{method:'HEAD'});if(!r.ok||Number(r.headers.get('Content-Length'))!==f.bytes)return false;}return true}""")
            if width==1440:
                for entry in p.evaluate("window.wallficeFiles"):
                    with urllib.request.urlopen(url+'wallfice/'+entry['name']) as res:
                        digest=hashlib.sha256()
                        while chunk:=res.read(2<<20):
                            digest.update(chunk)
                    print("GET",entry["name"],digest.hexdigest())
                    assert digest.hexdigest()==entry['sha256']
            p.goto(url+'site/pracownia.html')
            assert p.locator('h1').inner_text()=='Dąb i Len'
            assert p.evaluate("document.documentElement.scrollWidth")<=width
            assert p.locator('img').evaluate("x=>x.naturalWidth>0")
            p.close()
        assert not errors,errors
        br.close()
    server.shutdown()
    print("OK")


if __name__=="__main__":
    check(*(Path(x).resolve() for x in sys.argv[1:]))
