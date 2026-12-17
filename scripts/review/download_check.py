"""Loopback download test. Use browser-private storage instead of the native directory chooser."""
from pathlib import Path
import functools
import http.server
import tempfile
import threading
import sys
import shutil
from playwright.sync_api import sync_playwright


def main(h,kit,chrome,tmp):
    class Local(http.server.SimpleHTTPRequestHandler):
        def log_message(self,*a):
            pass
        def translate_path(self,path):
            mapped=Path(super().translate_path(path))
            if mapped.parent==h/'wallfice' and mapped.name.startswith('Wallfice-'):
                print(mapped.name,flush=True)
                return str(kit/mapped.name)
            return str(mapped)
    server=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Local,directory=str(h)))
    threading.Thread(target=server.serve_forever,daemon=True).start()
    url=f'http://127.0.0.1:{server.server_port}/'
    with tempfile.TemporaryDirectory(dir=tmp) as profile,sync_playwright() as pw:
        browser=pw.chromium.launch_persistent_context(profile,executable_path=str(chrome),headless=True,args=['--disable-dev-shm-usage'])
        page=browser.new_page()
        page.on('pageerror',lambda e: print('Page error',str(e),flush=True))
        page.goto(url)
        assert page.locator('#get').is_visible()
        estimate=page.evaluate("navigator.storage.estimate()")
        print('OPFS',estimate,flush=True)
        if estimate['quota']-estimate['usage'] < 5000000000 or shutil.disk_usage(tmp).free<5900000000:
            raise OSError('Insufficient test space')
        page.evaluate("window.showDirectoryPicker = () => navigator.storage.getDirectory()")
        page.locator('#get').click()
        page.wait_for_function("!document.querySelector('#get').disabled",timeout=480000)
        feedback=page.locator('#source').inner_text()
        print(feedback,flush=True)
        assert feedback.startswith('Sprawdzono 10')
        assert page.evaluate("""async()=>{const d=await (await navigator.storage.getDirectory()).getDirectoryHandle('Wallfice');
           for(const f of window.wallficeFiles) if((await (await d.getFileHandle(f.name)).getFile()).size!==f.bytes) return false;
           return true}""")
        print('All 10 files in private browser storage OK',flush=True)
        browser.close()
    server.shutdown()


if __name__=='__main__':
    main(*(Path(x).resolve() for x in sys.argv[1:]))
