"""Exercise the stand-alone checksum screen against the exact release files."""
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright
from tempfile import TemporaryDirectory
html,usb,chromium,out=(Path(p).resolve() for p in sys.argv[1:])
files=sorted(usb.glob("Wallfice-*"))
assert len(files)==10
with sync_playwright() as pw,TemporaryDirectory() as tmp:
    browser=pw.chromium.launch(executable_path=str(chromium),headless=True)
    page=browser.new_page(viewport={'width':360,'height':860},offline=True)
    errors=[]
    page.on('pageerror',lambda e: errors.append(str(e)))
    page.goto(html.as_uri())
    assert page.evaluate('document.documentElement.scrollWidth')<=360
    broken=Path(tmp)/files[0].name
    broken.write_bytes(b'bad')
    page.locator('#picker').set_input_files([broken])
    page.wait_for_selector('#out[data-status="error"]')
    assert page.locator('#items span[data-status=error]').count()==10
    print('Wrong size and missing parts rejected')
    page.set_viewport_size({'width':1100,'height':1100})
    page.locator('#picker').set_input_files(files,timeout=120000)
    page.wait_for_selector('#out[data-status=good], #out[data-status=error]',timeout=300000)
    print(page.locator('#out').inner_text())
    assert page.locator('#items span[data-status=good]').count()==10,errors
    assert not errors
    page.screenshot(path=str(out/'pendrive.png'),full_page=True)
    browser.close()
