"""Generate all profile sites, execute local UI and verify responsive forms."""
import sys
import io
import zipfile
import hashlib
from pathlib import Path
from playwright.sync_api import sync_playwright
from wallfice.office import sites_local as sites,site_profiles,webcraft


def check(dest,chrome):
    dest.mkdir(exist_ok=True,parents=True)
    digests=set()
    with sync_playwright() as pw:
        browser=pw.chromium.launch(headless=True,executable_path=chrome)
        for i,k in enumerate((*site_profiles.PROFILES,'Noclegi')):
            plan=sites.plan('Strona '+k)
            assert plan['_style']==k,(k,plan['_style'])
            files=sites.render(plan,'Atrament','test@example.org')
            assert not webcraft.audit(files),webcraft.audit(files)
            path=dest/str(i)
            path.mkdir(exist_ok=True)
            with zipfile.ZipFile(io.BytesIO(sites.archive(files))) as z:
                assert not z.testzip()
                for n in z.namelist():
                    assert (path/n).resolve().is_relative_to(path.resolve())
                z.extractall(path)
            source=path/'index.html'
            digest=hashlib.sha256(source.read_bytes()).hexdigest()
            assert digest not in digests
            digests.add(digest)
            for width in (360,1440):
                page=browser.new_page(viewport={'width':width,'height':930},offline=True)
                errors=[]
                page.on('pageerror',lambda e: errors.append(str(e)))
                page.goto(source.resolve().as_uri())
                assert page.evaluate('document.documentElement.scrollWidth')<=width,(k,width)
                assert page.locator('.brief').get_attribute('data-kind')==k
                assert page.locator('h1').count()==1
                for n in page.locator('a[href^="#"]').evaluate_all('(ls)=>ls.map(a=>a.hash.slice(1))'):
                    if n:assert page.evaluate('(n)=>!!document.getElementById(n)',n)
                page.locator('#brief-action').click()
                result=page.locator('#brief-output')
                assert 'Uzupełnij' in result.inner_text()
                for j,element in enumerate(page.locator('.brief input').all()):
                    kind=element.get_attribute('type')
                    element.fill({'date':f'2027-01-0{1+j*2}','number':('12','6')[j],'text':'przykład'}[kind])
                page.locator('#brief-action').click()
                text=result.inner_text()
                assert text and 'Uzupełnij' not in text and not errors,(k,errors,text)
                if k=='Noclegi':assert '2' in text
                if k=='Joga':
                    page.locator('#brief-action').click()
                    assert 'zatrzymany' in result.inner_text()
                if k=='Rowery':assert '120 min' in text
                if k=='Szkoła językowa':assert '72 min' in text
                if k=='Meble':assert '0072' in text
                print(k,width,text[:85],flush=True)
                page.close()
        browser.close()
        print('OK',len(digests),'różnych stron')
if __name__=='__main__':check(Path(sys.argv[1]),sys.argv[2])
