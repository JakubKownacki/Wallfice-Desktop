"""Export and run generated examples offline. Never execute arbitrary user code."""
import json
from pathlib import Path
import sys
import shutil
import zipfile
import io
from playwright.sync_api import sync_playwright
from wallfice.office import sites_local as sites, webcraft, web_projects, site_layouts

def run(root):
    root.mkdir(exist_ok=True,parents=True)
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=sys.argv[2] if len(sys.argv)>2 else shutil.which("chromium"),headless=True)
        for key,prompt in [
            ('menu','Strona restauracji „Piec”'),
            ('portfolio','Portfolio „Oko” z galerią prac'),
            ('schedule','Wydarzenie „Spotkania” 20 grudnia 2026 o 12:00'),
            ('editorial','Strona książki „Ślad”'),
            ('catalog','Katalog „Dąb”, Stół 1250,50 zł, Krzesło 210 zł, Montaż od 100 zł')]:
            data=sites.plan(prompt)
            assert site_layouts.resolve(data)==key,data
            files=sites.render(data,'Terakota' if key=='menu' else 'Atrament','test@example.org')
            assert not webcraft.audit(files),webcraft.audit(files)
            folder=root/key
            folder.mkdir(exist_ok=True)
            with zipfile.ZipFile(io.BytesIO(sites.archive(files))) as z:
                assert set(z.namelist())==set(sites.FILES) and not z.testzip()
                z.extractall(folder)
            pages=web_projects.package(files)
            with zipfile.ZipFile(io.BytesIO(pages)) as z:
                assert not z.testzip()
                for name in z.namelist():
                    if name.endswith('.html'):
                        from lxml import html
                        page=html.fromstring(z.read(name))
                        assert len(page.xpath('//h1'))==1,(key,name)
                        for dest in page.xpath('//@href'):
                            if dest.endswith('.html'):assert dest in z.namelist()
            for width in (360,1440):
                page=browser.new_page(viewport=dict(width=width,height=890),offline=True)
                errors=[]
                page.on("pageerror", lambda e:errors.append(str(e)))
                page.goto((folder/"index.html").resolve().as_uri())
                if width<900:
                    page.locator('#menu').click()
                    assert page.locator('#nav').is_visible()
                assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),(key,width)
                assert page.evaluate("""[...document.links].filter(a=>a.hash).every(a=>document.getElementById(a.hash.slice(1)))""")
                page.locator('#nav a').first.click()
                assert page.url.endswith('#offer')
                page.wait_for_function("""()=>Math.abs(document.querySelector('#offer').getBoundingClientRect().top)<2 || window.scrollY+innerHeight>=document.documentElement.scrollHeight-1""",timeout=6000)
                if key=='catalog':
                    qty=page.locator('.estimate input')
                    assert qty.count()==2
                    qty.nth(0).fill('2')
                    qty.nth(1).fill('3')
                    assert '3131,00' in ''.join(page.locator('output').inner_text().split())
                    qty.nth(0).fill('-1')
                    assert 'Podaj' in page.locator('output').inner_text()
                    page.locator('.estimate button').click()
                    assert '0,00' in page.locator('output').inner_text()
                if key=='portfolio':
                    page.locator('.exhibit summary').first.click()
                    opened=page.locator('.exhibit details').first
                    assert opened.evaluate('''element=>{
                        const p=element.querySelector('p'), rect=p.getBoundingClientRect();
                        return element.open && rect.height>0 && rect.width>0 && p.innerText.trim().length>0
                            && getComputedStyle(p).visibility==='visible';
                    }''')
                    page.locator('.exhibit summary').first.click()
                    assert not opened.evaluate('e=>e.open')
                assert not errors,errors
                page.evaluate('window.scrollTo(0,0)')
                page.screenshot(path=root/f'{key}-{width}.png')
                print(key,width,'OK',browser.version,flush=True)
                page.close()
        browser.close()

if __name__=='__main__':
    run(Path(sys.argv[1]))
