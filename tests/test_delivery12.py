"""End-to-end data checks for the 0.12 case workspace."""
from base64 import b64encode
from datetime import date
from decimal import Decimal
from io import BytesIO
import json
from pathlib import Path
import tempfile
import unittest
from urllib.request import build_opener, ProxyHandler, Request
from urllib.error import HTTPError
from zipfile import ZipFile
from PIL import Image
from docx import Document
from openpyxl import load_workbook
from wallfice.storage.workspace import Workspace
from wallfice.office import cases, delivery as d, delivery_demo, delivery_files as fx, delivery_mobile as m, delivery_pages as pages, delivery_work as w, changes, maildesk, today
from wallfice.readers.files import read_bytes
from wallfice.office.delivery_demo import ROOT

SAMPLES = ROOT / 'Dostawy-0.12'


class DeliveryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.s = Workspace(self.tmp.name)
        self.addCleanup(lambda: self.s.db.close())
        self.p, self.c = delivery_demo.demo(self.s)
        self.cs = {r['code']: r['id'] for r in cases.list_cases(self.s.db, self.p)}
        self.l = d.lines(self.s, self.p, self.c)[0]
        self.g = self.cs['MAG-27']
        self.gl = d.lines(self.s, self.p, self.g)[0]

    def doc(self, name):
        return self.s.source(next((x['id'] for x in self.s.sources(self.p) if x['name'] == name)))

    def event(self, kind, name, c=None, l=None):
        c = c or self.c
        l = l or self.l
        data = next((x for x in d.candidates(self.s, self.p, c, l['id'], [kind]) if x[1]['name'] == name))
        _, ev, ref, qty, vals = data
        result = {**vals, 'qty': qty or '1', 'unit': l['unit']} if kind in ('Ustalenie', 'Faktura') else {'unit': l['unit'], 'qty': qty}
        return d.record(self.s, self.p, c, l['id'], kind, ref, ev, result)

    def test_exact_invoice_and_dashboard(self):
        self.event('Ustalenie', 'Uzgodnienie-LT-4.txt')
        self.event('Faktura', 'FV-pakiet.txt')
        ev = d.entries(self.s, self.l['id'])
        diff, msg, agreement = d.check_invoice(self.l, ev, ev[-1])
        self.assertEqual(diff, Decimal('30'))
        self.assertEqual(agreement['sid'], self.doc('Uzgodnienie-LT-4.txt')['id'])
        cards = today.cards(self.s, self.p, changes.project_changes(self.s, self.p))
        self.assertTrue(any((x.kind == 'delivery' and '30 PLN netto' in x.reason for x in cards)))
        self.assertLessEqual(len(cards), 3)
        self.assertNotIn('03-Faktura.txt', [e[1]['name'] for e in d.candidates(self.s, self.p, self.c, self.l['id'], ['Faktura'])])
        for field, value in [('period', '2027-01'), ('period', ''), ('tax', ''), ('currency', 'EUR'), ('unit', 'stanowisko')]:
            invoice = dict(ev[-1], data=dict(ev[-1]['data'], **{field: value}))
            self.assertIsNone(d.check_invoice(self.l, ev, invoice)[0])

    def test_selected_excel_undo_and_stale_row(self):
        eid = self.event('Ustalenie', 'Uzgodnienie-LT-4.txt')
        effects = fx.effect_rows(self.s, self.p, self.c, self.l['id'], eid)
        t, cfg, before, after = next((x for x in effects if x[0]['kind'] == 'Excel'))
        tid = t['id']
        b = cfg['binding']
        path = Path(b['path'])
        original = path.read_bytes()
        preview = {x[0]['id']: (x[2], b['hash']) for x in effects}
        fx.apply_effects(self.s, self.p, self.c, self.l['id'], eid, {tid}, preview)
        book = load_workbook(path)
        self.assertEqual((book['Koszty']['B2'].value, book['Koszty']['C2'].value, book['Opis']['A1'].value), (110, '=B2*12', 'Pakiet miesięczny'))
        self.assertIn('zł', book['Koszty']['B2'].number_format)
        book.close()
        with ZipFile(BytesIO(original)) as a, ZipFile(path) as bzip:
            self.assertEqual([n for n in a.namelist() if a.read(n) != bzip.read(n)], ['xl/worksheets/sheet1.xml'])
        self.s.db.close()
        self.s = Workspace(self.tmp.name)
        rows = list(self.s.db.execute('SELECT * FROM dl_effect WHERE event=? ORDER BY id', (eid,)))
        self.assertEqual({e['status'] for e in rows}, {'Zapisano', 'Pominięto'})
        fx.undo(self.s, self.p, self.c, self.l['id'], next((e['id'] for e in rows if e['target'] == tid)))
        self.assertEqual(load_workbook(path)['Koszty']['B2'].value, 140)
        original = fx.inspect_cell(path, 'Koszty', 'B2')
        locked = path.with_name('~$' + path.name)
        locked.touch()
        with self.assertRaises(ValueError):
            fx.apply_cell(original, '100', original['hash'])
        locked.unlink()
        with self.assertRaises(ValueError):
            fx.inspect_cell(path, 'Koszty', 'C2')
        book = load_workbook(path)
        book['Koszty'].insert_rows(2)
        book.save(path)
        book.close()
        with self.assertRaises(ValueError):
            fx.apply_cell(original, '100', original['hash'])

    def test_simulation_split_note_and_single_draft(self):
        doc = self.doc('Dwie-sprawy.eml')
        sid = doc['id']
        parts = w.split_mail(self.s, self.p, sid)
        self.assertEqual([x[0] for x in parts], [self.c, self.cs['LT-7'], None])
        w.save_split(self.s, self.p, sid, parts)
        q = parts[1]
        ev = cases.evidence(doc, q[1], q[2])
        self.assertEqual(w.proposed_day(q[2], doc['meta']['date']), date(2026, 12, 11))
        plan = self.doc('Dostawa-LT-7.txt')
        dep = cases.evidence(plan, 0, plan['parts'][0]['text'])
        w.constraints(self.s, self.p, q[0], 'Montaż', '2026-12-14', '11:00', dep)
        out = w.simulate(self.s, self.p, q[0], ev, date(2026, 12, 11))
        self.assertIn('Zapas 3 dni', out)
        self.assertEqual(self.s.db.execute('SELECT COUNT(*) FROM work_decisions').fetchone()[0], 0)
        maildesk.save_edit(self.s, self.p, sid, 0, 'Mój własny tekst.')
        for _ in range(2):
            self.s.import_path(self.p, SAMPLES / 'Dwie-sprawy.eml')
        self.s.db.close()
        self.s = Workspace(self.tmp.name)
        self.assertEqual(w.split_mail(self.s, self.p, sid), parts)
        self.assertEqual(maildesk.manual_edit(self.s, self.p, sid, 0)[1], 'Mój własny tekst.')
        for cid, word, other in [(self.c, '110', 'piątek'), (q[0], 'piątek', '110')]:
            projected = next((x for x in cases.timeline(self.s, self.p, cid) if x['id'] == sid))
            txt = ' '.join((s['text'] for s in projected['parts']))
            self.assertIn(word, txt)
            self.assertNotIn(other, txt)
        note = w.note(self.s, self.p, self.c, 'Pytanie otwarte', 'Czy potwierdzasz stawkę?')
        w.confirm_note(self.s, self.p, self.c, note, cases.evidence(doc, parts[0][1], parts[0][2]))
        facts, qs = w.briefing(self.s, self.p, self.c)
        self.assertTrue(any((e.get('sid') == sid for _, e in facts)))
        self.assertFalse(any(('stawkę' in x for x, e in qs)))
        self.assertTrue(any(('WZ' in x for x, e in qs)))
        self.assertLessEqual(len(qs), 3)

    def test_receipt_retry_wz_invoice_correction(self):
        srv = m.Receiver(self.s, self.p, self.g, '127.0.0.1')
        self.addCleanup(lambda: srv.close(self.s))
        url,token=srv.url.split('#')
        import ssl
        from urllib.request import HTTPSHandler
        self.assertTrue(url.startswith("https://"))
        context = ssl.create_default_context(cadata=srv.server.public_certificate)
        op = build_opener(ProxyHandler({}), HTTPSHandler(context=context))
        def post(path, data, key=token):
            with op.open(Request(url + path, data=json.dumps(data).encode(), headers={'Authorization': 'Bearer ' + key}), timeout=8) as response:
                return json.load(response)
        self.assertEqual(post('stan', {})['code'], 'MAG-27')
        with self.assertRaises(HTTPError):
            post('stan', {}, 'inny')
        photo = BytesIO()
        Image.new('RGB', (90, 100), 'white').save(photo, 'JPEG')
        payload = dict(line=self.gl['id'], qty='40', ref='WZ 401', status='Reszta dojedzie', photo=b64encode(photo.getvalue()).decode())
        self.assertTrue(post('zapis', payload)['ok'])
        self.assertTrue(post('zapis', payload)['ok'])
        self.event('Przyjęcie', 'WZ-401.txt', self.g, self.gl)
        self.event('Przyjęcie', 'WZ-402.txt', self.g, self.gl)
        self.event('Faktura', 'FV-towar.txt', self.g, self.gl)
        values = lambda: d.balance(self.gl, d.entries(self.s, self.gl['id']))
        self.assertEqual((values()['remaining'], values()['unreceived']), (25, 5))
        self.assertEqual(self.s.db.execute('SELECT COUNT(*) FROM dl_attach WHERE event=(SELECT min(id) FROM dl_event)').fetchone()[0], 3)
        self.event('Korekta przyjęcia', 'Korekta-WZ-402.txt', self.g, self.gl)
        self.assertEqual((values()['remaining'], values()['unreceived']), (30, 10))
        with self.assertRaises(HTTPError):
            post('zapis', dict(payload, line=self.l['id']))
        with self.s.db:
            self.s.db.execute('UPDATE dl_qr SET expires=0')
        with self.assertRaises(HTTPError):
            post('stan', {})

    def test_complaint_selected_pages(self):
        path = SAMPLES / 'Pierwotna' / 'Oferta.pdf'
        _, sid = self.s.import_path(self.p, path)
        doc = self.s.source(sid)
        out = Path(self.tmp.name) / 'reklamacja.zip'
        pages.export_claim(self.s, self.p, self.c, out, 'Proszę o korektę.', [(sid, 1, doc['parts'][1]['text'])])
        with ZipFile(out) as z:
            self.assertEqual(set(z.namelist()), {'Reklamacja.docx', 'Dowody/01-strona-2.png'})
            texts = ' '.join((p.text for p in Document(BytesIO(z.read('Reklamacja.docx'))).paragraphs))
            self.assertIn('140', texts)
            self.assertNotIn('ENIGMA', texts)

    def test_visual_layout_compare_rotated(self):
        for path in sorted((SAMPLES / 'Skanowanie').glob('*.pdf')):
            self.s.import_path(self.p, path)
        self.assertEqual(self.doc('A17.pdf')['parts'][0]['text'], self.doc('B04.pdf')['parts'][0]['text'])
        result = pages.search(self.s, self.p, 'niebieska tabela u góry z odręczną uwagą na dole')
        self.assertTrue(result)
        self.assertEqual(result[0][1], self.doc('A17.pdf')['id'])
        self.assertEqual(pages.search(self.s, self.p, 'czerwona tabela u góry'), [])
        left, right = [self.s.import_path(self.p, SAMPLES / k / 'Oferta.pdf')[1] for k in ('Pierwotna', 'Nowa')]
        diffs = pages.compare(self.s, self.p, left, right)
        self.assertTrue(any((r[0] is None for r in diffs)))
        changes = ' '.join((r[3] for r in diffs))
        for t in ('110', '140', '15.12.2026', '18.12.2026', 'obrazu'):
            self.assertIn(t, changes)
        docs = []
        for path in (SAMPLES / 'Obrot').glob('*.pdf'):
            doc = read_bytes(path.name, path.read_bytes(), ocr=False)
            self.s.ingest(self.p, doc)
            docs.append(self.doc(path.name)['id'])
        self.assertIn(pages.compare(self.s, self.p, *docs)[0][2], (90, 270))

    def test_template_snapshots_suppliers_and_project_isolation(self):
        self.event('Przyjęcie', 'WZ-401.txt', self.g, self.gl)
        steps = w.learned_steps(self.s, self.p, self.g)
        self.assertEqual([s['name'] for s in steps], ['Zamówienie', 'Przyjęcie'])
        w.templates(self.s, self.p, self.g, 'Magazyn', steps)
        w.templates(self.s, self.p, self.c, 'Magazyn', steps, True)
        modified = [dict(s, exception='Brak dokumentu') for s in steps]
        w.templates(self.s, self.p, self.g, 'Magazyn', modified)
        self.assertNotIn('Brak dokumentu', self.s.db.execute('SELECT steps FROM dl_run').fetchone()[0])
        doc = self.doc('Dostawa-LT-7.txt')
        ev = cases.evidence(doc, 0, doc['parts'][0]['text'])
        for c, l, supplier, count in [(self.g, self.gl, 'Transport', 2), (self.c, self.l, 'Transport Plus', 1)]:
            with self.s.db:
                self.s.db.execute('INSERT INTO dl_meta VALUES(?,?,?)', (c, supplier, '2026-12-18'))
            for i in range(count):
                d.record(self.s, self.p, c, l['id'], 'Termin', 'D' + str(i), ev, dict(day='2026-12-' + str(10 + i)))
        self.assertEqual([x[-1] for x in w.supplier_stats(self.s, [self.p], 'Transport')], [True])
        self.assertEqual([x[-1] for x in w.supplier_stats(self.s, [self.p], 'Transport Plus')], [False])
        self.assertEqual(w.supplier_stats(self.s, [self.p], 'Inny'), [])
        p2 = self.s.new_project('Inny')
        with self.s.db:
            c2 = cases.create(self.s.db, p2, 'Inne LT-4', 'LT-4')
        with self.assertRaises(ValueError):
            d.line(self.s, p2, c2, self.l['id'])
        self.assertFalse(d.lines(self.s, p2, c2))
        self.assertFalse(w.supplier_stats(self.s, [p2], 'Transport'))

    def test_phone_suggestions_require_matching_terms(self):
        note = 'Cena pakietu 110 PLN netto.'
        self.assertTrue(w.likely_confirmation(note, 'Potwierdzam cenę pakietu 110 PLN netto.'))
        self.assertFalse(w.likely_confirmation(note, 'Czy możemy uzgodnić 110 PLN netto za pakiet?'))
        self.assertFalse(w.likely_confirmation(note, 'Potwierdzam 140 PLN netto za pakiet.'))

    def test_interrupted_xlsx_write_is_recovered(self):
        eid = self.event('Ustalenie', 'Uzgodnienie-LT-4.txt')
        t, cfg, before, after = next((x for x in fx.effect_rows(self.s, self.p, self.c, self.l['id'], eid) if x[0]['kind'] == 'Excel'))
        b = cfg['binding']
        fx.apply_cell(b, after, b['hash'], fx.journal(self.s, t['id'], eid, 'apply', before, after))
        self.s.db.close()
        self.s = Workspace(self.tmp.name)
        fx.recover(self.s, self.l['id'])
        effect = self.s.db.execute('SELECT * FROM dl_effect WHERE target=?', (t['id'],)).fetchone()
        self.assertEqual((effect['before'], effect['after'], effect['status']), ('140', '110', 'Zapisano'))
        self.assertFalse(self.s.db.execute('SELECT 1 FROM dl_pending').fetchone())

    def test_independent_project_and_refund(self):
        p = self.s.new_project('Własna hurtownia')
        texts = ['Zamówienie AX-95\nRW-2 | Przewód | 22 metry', 'WZ 581\nZamówienie AX-95\nRW-2 | 10 metry', 'Faktura FV/431\nZamówienie AX-95\nRW-2 | 8 metry | 7,35 EUR brutto']
        docs = []
        for i, t in enumerate(texts):
            doc = read_bytes(str(i) + '.txt', t.encode())
            self.s.ingest(p, doc)
            docs.append(self.s.source(self.s.sources(p)[-1]['id']))
        c = cases.list_cases(self.s.db, p)[0]['id']
        src = docs[0]
        lid = d.add_line(self.s, p, c, 'RW-2', 'Przewód', 'Towar', 'metry', 22, cases.evidence(src, 0, src['parts'][0]['text']))
        for kind in ('Przyjęcie', 'Faktura'):
            found = d.candidates(self.s, p, c, lid, [kind])
            self.assertEqual(len(found), 1)
            _, ev, ref, qty, vals = found[0]
            d.record(self.s, p, c, lid, kind, ref, ev, dict(vals, qty=qty, unit='metry'))
        ret = 'Zwrot Z/17 · AX-95 · RW-2 · 2 metry'
        doc = read_bytes('Zwrot.txt', ret.encode())
        self.s.ingest(p, doc)
        src = self.s.source(self.s.sources(p)[-1]['id'])
        d.record(self.s, p, c, lid, 'Zwrot', 'Z/17', cases.evidence(src, 0, ret), dict(qty='2', unit='metry'))
        result = d.balance(d.line(self.s, p, c, lid), d.entries(self.s, lid))
        self.assertEqual((result['received'], result['remaining'], result['unreceived']), (8, 14, 0))

if __name__ == '__main__':
    unittest.main()
