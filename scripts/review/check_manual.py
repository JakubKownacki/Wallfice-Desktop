from pathlib import Path
import sys
from playwright.sync_api import sync_playwright
target,chromium,out=(Path(p).resolve() for p in sys.argv[1:])
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=str(chromium),headless=True)
    page=browser.new_page(viewport={'width':1440,'height':1000},offline=True)
    errors=[]
    page.on('pageerror',lambda e: errors.append(str(e)))
    page.goto(target.as_uri())
    assert page.locator('#results button').count()==119
    assert page.locator('#title').inner_text().startswith('Fala')
    page.screenshot(path=str(out/'manual.png'))
    print(page.evaluate("""async()=>{
      let images=0, entries=0;
      for(const b of document.querySelectorAll('#results button')){
        b.click();
        if(!b.innerText.startsWith(document.getElementById('title').textContent))throw Error(b.innerText);
        for(const m of document.querySelectorAll('#modes button')){
          m.click();
          const img=document.getElementById('thumb');
          await img.decode();
          if(!img.naturalWidth || !img.naturalHeight)throw Error(b.innerText);
          images++;
        }
        entries++;
      }
      return {images,entries};
    }"""))
    for width in (360,1366):
        page.set_viewport_size(dict(width=width,height=820))
        page.locator('#search').fill('odzyskaj')
        page.locator('#results button[data-key=rescue]').click()
        page.locator('#modes button').get_by_text('Przykład').click()
        page.locator('#shot').click()
        assert page.locator('dialog').is_visible()
        page.keyboard.press('Escape')
        assert page.evaluate('document.documentElement.scrollWidth')<=width
        page.locator('#search').fill('nieobecnytekst')
        assert page.locator('#reset').is_visible()
        page.locator('#reset').click()
        assert page.locator('#results button').count()==119
        print(width,'search, zoom, reset OK')
    assert not errors,errors
    browser.close()
