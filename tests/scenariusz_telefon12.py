import os
"""Optional acceptance with a real browser. Requires Playwright and its Chromium."""
from argparse import ArgumentParser
from pathlib import Path
import tempfile
import subprocess
from playwright.sync_api import sync_playwright
from wallfice.storage.workspace import Workspace
from wallfice.office.delivery_demo import demo
from wallfice.office.delivery_mobile import Receiver
from wallfice.office import cases


def run(output):
    with tempfile.TemporaryDirectory() as home:
        store = Workspace(home)
        p, _ = demo(store)
        case = next(c for c in cases.list_cases(store.db, p) if c['code']=='MAG-27')
        receiver = Receiver(store, p, case['id'], '127.0.0.1')
        try:
            # Trust only the session certificate in a temporary Linux Chromium profile.
            profile = Path(home)/"browser"
            nss = profile/".pki"/"nssdb"
            nss.mkdir(parents=True)
            cert = profile/"receiver.pem"
            cert.write_text(receiver.server.public_certificate, encoding="ascii")
            db = "sql:" + str(nss)
            subprocess.run(["certutil", "-N", "-d", db, "--empty-password"], check=True)
            subprocess.run(["certutil", "-A", "-d", db, "-n", "Receiver", "-t", "P,,", "-i", str(cert)], check=True)
            with sync_playwright() as pw:
                browser = pw.chromium.launch(executable_path=os.environ.get('WALLFICE_TEST_CHROMIUM'),
                                             env=dict(os.environ, HOME=str(profile)))
                context = browser.new_context(viewport={'width':390,'height':760}, locale='pl-PL')
                page = context.new_page()
                page.goto(receiver.url)
                page.locator('#item option').first.wait_for(state='attached')
                page.fill('#ref','401')
                page.fill('#qty','40')
                page.select_option('#state','Reszta dojedzie')
                page.screenshot(path=str(output))
                context.set_offline(True)
                page.click('#submitButton')
                page.get_by_text('Brak potwierdzenia z komputera.',exact=False).wait_for()
                context.set_offline(False)
                page.reload()
                assert page.input_value('#ref')=='401'
                page.click('#submitButton')
                page.get_by_text('Zapisano na komputerze',exact=False).wait_for()
                assert store.db.execute("SELECT COUNT(*) FROM dl_event WHERE kind='Przyjęcie'").fetchone()[0]==1
                browser.close()
        finally:
            receiver.close(store)
            store.db.close()


if __name__=='__main__':
    parser=ArgumentParser()
    parser.add_argument('screenshot',type=Path)
    run(parser.parse_args().screenshot)
