"""Run with Playwright and a new output directory. Network is disabled inside the page context."""
from wallfice.office import site_brief as sb,sites_local as sites,webcraft
from pathlib import Path
from playwright.sync_api import sync_playwright
import time,os,sys,zipfile,io,json
d=Path(sys.argv[1]);d.mkdir(parents=True,exist_ok=False)
prompts=[
'Stwórz nowoczesną stronę internetową dla kawiarni w Krakowie w ciepłych brązowych kolorach z galerią zdjęć.',
'Sklep internetowy sprzedający pierniki, z koszykiem i sekcją pytań.',
'Portfolio fotografa ślubnego w Katowicach z galerią.',
'Stwórz stronę dla piekarni „Okruch”, żółte akcenty i godziny otwarcia.',
'Strona dla hydraulika w Poznaniu, zadzwoń pod numer 600 111 222.',
'Strona dla mojej pracowni ceramiki z ofertą kubków i wazonów.',
'Zaprojektuj stronę wizytówkę dla firmy „MiędzynarodowePrzedsiębiorstwoProjektowaniaWnętrz”',
'Strona szkoły językowej dla dorosłych z formularzem zapisu na kurs i FAQ.',
'Stwórz elegancką stronę internetową dla warsztatu samochodowego w Gdańsku z cennikiem.',
'Kalkulator wyceny remontu 50 zł za metr, z formularzem kontaktowym.']
with sync_playwright() as pw:
 browser=pw.chromium.launch(executable_path=os.environ.get('CHROMIUM') or None,headless=True)
 page=browser.new_page();page.context.set_offline(True)
 errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
 for i,prompt in enumerate(prompts):
  t=time.perf_counter();data=sb.compose(prompt)
  f=sites.render(data,'Bałtyk')
  elapsed=round((time.perf_counter()-t)*1000,1)
  with zipfile.ZipFile(io.BytesIO(sites.archive(f))) as z:assert not z.testzip()
  body=sites.standalone(f)
  path=(d/f'{i}.html').resolve()
  path.write_bytes(body if isinstance(body,bytes) else body.encode())
  page.goto(path.as_uri());issues=[]
  for width in [320,390,768,1366]:
   page.set_viewport_size(dict(width=width,height=820))
   page.evaluate("window.scrollTo(0,0)")
   result=page.evaluate("""() => [document.documentElement.scrollWidth-innerWidth,[...document.links].filter(a=>a.hash && !document.getElementById(a.hash.slice(1))).length,[...document.querySelectorAll('h1,h2,.brand,.cta')].filter(e=>e.scrollWidth>e.clientWidth+1&&e.clientWidth).length]""")
   if any(result):issues.append((width,result))
   if width in (390,1366):page.screenshot(path=str(d/f'{i}-{width}.jpg'))
  if i==1:
   page.locator('.add').first.click()
   assert page.locator('dialog').is_visible()
   assert page.locator('#basket b').inner_text()=='1'
   page.locator('#close').click()
  if i==7:
   assert 'Dzieci' not in page.locator('body').inner_text() and page.locator('details').count()
   page.locator('input[name="Kontakt"]').fill('test@example.org')
   page.locator('textarea[name="Treść"]').fill('Chcę uczyć się po pracy.')
   page.locator('#request button[type=submit]').click()
   assert 'Chcę uczyć się po pracy.' in page.locator('#response textarea').input_value()
  if i==9:
   page.locator('input[data-grosze]').first.fill('8')
   assert '400' in page.locator('output').inner_text()
  assert not issues
  print(i,data['brand'],data['line'],data.get('_style'),page.locator('body').get_attribute('class'),issues,webcraft.audit(f),elapsed,flush=True)
 print('js errors',errors);assert not errors
 browser.close()
