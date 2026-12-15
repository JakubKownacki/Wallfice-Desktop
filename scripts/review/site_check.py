"""Generate and reopen a synthetic website. Use an installed local Chromium."""
from pathlib import Path
from io import BytesIO
from zipfile import ZipFile
from tempfile import TemporaryDirectory
import sys
from playwright.sync_api import sync_playwright
from wallfice.office import sites_local as sites, web_projects

def check(out,chrome):
    out.mkdir(exist_ok=True,parents=True)
    spec=sites.plan('Stwórz stronę dla kawiarni Sosna w Łodzi')
    files=sites.render(spec,'Sosna','demo@example.invalid')
    data=web_projects.package(files,True)
    with TemporaryDirectory() as temp,sync_playwright() as pw:
        base=Path(temp)
        with ZipFile(BytesIO(data)) as z:
            assert z.testzip() is None
            for name in z.namelist():
                assert (base/name).resolve().is_relative_to(base)
            z.extractall(base)
        reopened=web_projects.folder(base)
        assert {'index.html','app.js','style.css'}<=reopened.keys()
        (base/'preview.html').write_text(sites.preview(files),encoding='utf8')
        browser=pw.chromium.launch(headless=True,executable_path=chrome)
        page=browser.new_page(offline=True)
        errors=[]
        page.on('pageerror',lambda e: errors.append(str(e)))
        for width,height in [(360,800),(768,1024),(1366,768)]:
            page.set_viewport_size(dict(width=width,height=height))
            for file in sorted(reopened):
                if not file.endswith('.html'):
                    continue
                page.goto((base/file).as_uri())
                page.wait_for_load_state('load')
                assert page.locator('h1').first.is_visible()
                extent=page.evaluate('document.documentElement.scrollWidth')
                print(width,file,extent,flush=True)
                assert extent<=width
                if file=='index.html':
                    page.screenshot(path=str(out/f'site-{width}.png'))
        page.goto((base/'preview.html').as_uri())
        assert page.locator('iframe').get_attribute('sandbox')=='allow-scripts'
        assert page.frame_locator('iframe').locator('h1').first.is_visible()
        assert not errors,errors
        print('OK sandbox + Chromium',browser.version)
        browser.close()

if __name__=='__main__':
    check(Path(sys.argv[1]),sys.argv[2])
