"""The delivery workspace uses the same project, documents and drafts as Today."""
from datetime import date
import json
from pathlib import Path
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QComboBox, QDialog, QFileDialog, QFormLayout, QGridLayout, QHBoxLayout, QLabel, QListWidget, QMessageBox, QPlainTextEdit, QPushButton, QScrollArea, QSplitter, QTabWidget, QVBoxLayout, QWidget
from wallfice.office import cases, delivery as model, delivery_work as work, delivery_files as files, delivery_pages as pages, delivery_mobile as mobile, maildesk, today
from .results import btn, label
from . import delivery_forms as f


class Delivery(QDialog):
    def __init__(self, office, cid=None, sid=None, tab=0):
        super().__init__(office.w)
        self.office = office
        self.store = office.w.store
        self.p = office.w.project
        self.source_hint = sid
        self.setWindowTitle('Dostawy · Wallfice')
        area = self.screen().availableGeometry()
        self.resize(min(1000, area.width() - 16), min(620, area.height() - 36))
        v = QVBoxLayout(self)
        bar = QHBoxLayout()
        v.addLayout(bar)
        self.case = QComboBox()
        self.item = QComboBox()
        for title, w in [('Sprawa', self.case), ('Pozycja', self.item)]:
            bar.addWidget(label(title))
            bar.addWidget(w, 1)
        bar.addWidget(self.button('Nowa sprawa', self.new_case))
        bar.addWidget(self.button('Dodaj pozycję', self.new_line))
        self.tabs = QTabWidget()
        v.addWidget(self.tabs)
        panels=[
            ('Zamówienie',[('Zarejestruj dokument',self.register),('Zatwierdź zmianę',self.approve),('Pokaż skutki zmiany',self.effects),('Powiąż komórkę arkusza',self.bind_excel),('Powiąż zadanie lub szkic',self.bind_work),('Cofnij zmianę',self.undo),('Odbierz przez QR',self.qr),('Przygotuj reklamację',self.claim)]),
            ('Kontakt',[('Za chwilę dzwonię',self.call),('Zapisz rozmowę',self.note),('Potwierdzenie rozmówcy',self.reply_note),('Podziel wiadomość',self.split),('Co, jeśli zmienię termin?',self.simulate),('Dodaj zależność',self.constraint)]),
            ('Dokumenty',[('Znajdź stronę po wyglądzie',self.search),('Porównaj wersje PDF',self.compare),('Dodaj pliki do projektu',self.import_files)]),
            ('Przebieg dostawy',[('Zapisz szablon z tej sprawy',self.learn),('Zastosuj szablon',self.apply_template),('Zakończ krok',self.finish_step),('Wyjątek w tej dostawie',self.exception),('Dostawca i zamknięcie',self.set_supplier),('Poprzednie dostawy',self.stats)])]
        for title, actions in panels:
            w = QWidget()
            g = QGridLayout(w)
            for i, (name, fn) in enumerate(actions):
                g.addWidget(self.button(name, fn), i // 4, i % 4)
            self.tabs.addTab(w, title)
        self.tabs.setMaximumHeight(135)
        self.summary = label('', 'paneTitle')
        v.addWidget(self.summary)
        split = QSplitter()
        self.rows = QListWidget()
        self.rows.setWordWrap(True)
        self.detail = f.longtext()
        self.detail.setReadOnly(True)
        self.detail.setAccessibleName('Szczegóły i dowody')
        split.addWidget(self.rows)
        split.addWidget(self.detail)
        split.setSizes([515, 455])
        v.addWidget(split, 1)
        foot = QHBoxLayout()
        v.addLayout(foot)
        foot.addWidget(self.button('Otwórz źródło', self.open_proof))
        foot.addStretch()
        foot.addWidget(self.button('Odśwież', self.refresh))
        foot.addWidget(btn('Zamknij', self.accept))
        self.case.currentIndexChanged.connect(self.change_case)
        self.item.currentIndexChanged.connect(self.refresh)
        self.rows.currentRowChanged.connect(self.show_detail)
        self.rows.itemDoubleClicked.connect(lambda *_: self.safe(self.open_proof))
        self.tabs.currentChanged.connect(self.refresh)
        self.reload_cases(cid)
        self.tabs.setCurrentIndex(tab)
        if sid and cid:
            target = self.store.db.execute('SELECT l.id FROM dl_event e JOIN dl_line l ON l.id=e.line WHERE e.sid=? AND l.case_id=? ORDER BY e.id DESC LIMIT 1', (sid, cid)).fetchone()
            if target:
                self.item.setCurrentIndex(self.item.findData(target[0]))
                for i, (_, ev) in enumerate(self.data):
                    if ev and ev['sid'] == sid:
                        self.rows.setCurrentRow(i)
                        break

    def button(self, name, fn):
        return btn(name, lambda: self.safe(fn))

    def safe(self, fn):
        try:
            fn()
        except f.Cancelled:
            return
        except Exception as e:
            QMessageBox.warning(self, 'Dostawy', str(e) or 'Nie udało się wykonać operacji.')

    @property
    def c(self):
        cid = self.case.currentData()
        if cid is None:
            raise ValueError('Utwórz lub wybierz sprawę.')
        return cid

    @property
    def l(self):
        return model.line(self.store, self.p, self.c, self.item.currentData())

    def reload_cases(self, initial=None):
        self.case.blockSignals(True)
        self.case.clear()
        for r in cases.list_cases(self.store.db, self.p):
            self.case.addItem(r['title'], r['id'])
        if initial:
            self.case.setCurrentIndex(self.case.findData(initial))
        self.case.blockSignals(False)
        self.change_case()

    def change_case(self, *_):
        self.item.blockSignals(True)
        self.item.clear()
        if self.case.currentData():
            for r in model.lines(self.store, self.p, self.c):
                self.item.addItem(r['item'] + ' · ' + r['label'], r['id'])
        self.item.blockSignals(False)
        self.refresh()

    def add(self, title, detail='', ev=None):
        self.data.append((detail, ev))
        self.rows.addItem(title)

    def refresh(self, *_):
        self.data = []
        self.rows.clear()
        self.detail.clear()
        if not self.case.currentData():
            self.summary.setText('Utwórz sprawę lub otwórz przykład LT-4.')
            return
        tab = self.tabs.currentIndex()
        self.summary.setText(self.case.currentText())
        if tab == 0 and self.item.currentData():
            r = self.l
            files.recover(self.store, r['id'])
            events = model.entries(self.store, r['id'])
            b = model.balance(r, events)
            self.summary.setText('Do dostarczenia · ' + model.fmt(b['remaining']) + ' ' + r['unit'] if r['kind'] == 'Towar' else 'Kontrola rozliczenia · ' + r['label'])
            for k, title, ks in [('ordered', 'Zamówiono', ('Ilość',)), ('received', 'Przyjęto', ('Przyjęcie', 'Zwrot', 'Korekta przyjęcia')), ('billed', 'Zafakturowano', ('Faktura', 'Korekta faktury')), ('remaining', 'Do dostarczenia', ('Ilość', 'Przyjęcie', 'Zwrot', 'Korekta przyjęcia')), ('unreceived', 'Zafakturowano ponad odbiór', ('Przyjęcie', 'Zwrot', 'Korekta przyjęcia', 'Faktura', 'Korekta faktury'))]:
                if r['kind'] == 'Usługa' and k in ('received', 'remaining', 'unreceived'):
                    continue
                bits = [model.proof_text(self.store, self.p, r)] if k in ('ordered', 'remaining') else []
                bits.extend((e['kind'] + ' ' + e['data'].get('qty', '') + ' · ' + model.proof_text(self.store, self.p, e) for e in events if e['kind'] in ks))
                self.add(title + ' · ' + model.fmt(b[k]) + ' ' + r['unit'], '\n\n'.join(bits) or 'Brak dokumentu w tej pozycji.', r if k == 'ordered' else None)
            for e in reversed(events):
                detail = model.proof_text(self.store, self.p, e)
                title = e['kind'] + ' · ' + e['ref']
                if e['kind'] == 'Faktura':
                    _, result, refs = model.reconciliation(r, events, e)
                    title += ' · ' + result
                    detail = result + '\n\n' + '\n\n'.join((x['kind'] + '\n' + model.proof_text(self.store, self.p, x) for x in refs))
                if e['kind'] == 'Przyjęcie':
                    title += ' · ' + model.fmt(e['data']['qty']) + ' ' + r['unit'] + ' · ' + e['data'].get('status', '')
                self.add(title, detail, e)
                for attach in self.store.db.execute('SELECT sid FROM dl_attach WHERE event=? AND sid<>?', (e['id'], e['sid'])):
                    d = self.store.source(attach[0])
                    self.add('Dowód · ' + d['name'], d['name'], dict(sid=d['id'], idx=0, quote=''))
            for v in self.store.db.execute('SELECT t.name,e.* FROM dl_effect e JOIN dl_target t ON t.id=e.target WHERE t.line=? ORDER BY e.id DESC', (r['id'],)):
                self.add(v['status'] + ' · ' + v['name'], v['before'] + ' → ' + v['after'])
            for t in self.store.db.execute('SELECT * FROM dl_target WHERE line=?', (r['id'],)):
                self.add(t['kind'] + ' · ' + t['name'], t['value'])
        elif tab==0:
            self.add('Dodaj pierwszą pozycję zamówienia', 'Kliknij „Dodaj pozycję” i wskaż fragment zamówienia.')
        elif tab==1:
            facts, questions = work.briefing(self.store, self.p, self.c)
            for title, ev in facts + questions:
                self.add(title, ev.get('note') or ev.get('quote', ''), ev if ev.get('sid') else None)
            for r in self.store.db.execute('SELECT f.*,s.name FROM dl_fragment f JOIN sources s ON s.id=f.sid WHERE f.case_id=? ORDER BY f.sid,f.ordinal', (self.c,)):
                self.add('Mail · ' + r['name'], r['quote'], r)
        elif tab==2:
            for d in self.store.sources(self.p):
                self.add(d['name'], d['name'], dict(sid=d['id'], idx=0, quote=''))
        elif tab==3:
            r = self.store.db.execute('SELECT * FROM dl_run WHERE case_id=?', (self.c,)).fetchone()
            observed = {s['end'] for s in work.learned_steps(self.store, self.p, self.c)}
            if r:
                self.summary.setText('Szablon · ' + r['name'])
                previous = True
                for s in json.loads(r['steps']):
                    actual = s['end'] in observed or bool(s.get('done')) or bool(s['exception'])
                    status = s['exception'] or ('Zakończono' if actual else 'W toku' if previous else 'Czeka na wcześniejszy krok')
                    previous = previous and actual
                    self.add(s['name'] + ' · ' + status, 'Start · ' + s['start'] + '\nKoniec · ' + s['end'] + '\n' + status)
            else:
                self.add('Kroki wykonane w tej sprawie', '\n'.join((s['name'] for s in work.learned_steps(self.store, self.p, self.c))) or 'Brak wykonanych kroków.')
        if self.rows.count():
            self.rows.setCurrentRow(0)

    def show_detail(self, index):
        if 0 <= index < len(self.data):
            self.detail.setPlainText(self.data[index][0])

    def open_proof(self):
        i = self.rows.currentRow()
        if i < 0 or not self.data[i][1]:
            return f.message(self, 'Składniki wyniku', self.detail.toPlainText() or 'Brak zapisu.')
        ev = self.data[i][1]
        doc = cases.scoped(self.store, self.p, ev['sid'])
        idx = ev['part'] if 'part' in ev.keys() else ev['idx']
        if not doc['parts']:
            raise ValueError('Brak treści źródła.')
        if doc['ext'] in ('.png', '.jpg', '.jpeg', '.pdf'):
            self.images(doc['name'], [(doc['parts'][idx]['label'], pages.page_image(self.store, self.p, doc['id'], idx))], ev['quote'])
        else:
            from .today import source
            source(self.office, today.entry(cases.evidence(doc, idx, ev['quote'])))

    def proof(self, sid=None, ext=None):
        return f.proof(self, self.store, self.p, sid or self.source_hint, ext)

    def new_case(self):
        name, code = f.form(self, 'Nowa sprawa', [('Nazwa', ''), ('Numer zamówienia', '')])
        with self.store.db:
            cid = cases.create(self.store.db, self.p, name, code)
        self.reload_cases(cid)

    def new_line(self):
        ev = self.proof()
        code,name,kind,unit,qty=f.form(self,'Pozycja zamówienia',[('Kod pozycji',''),('Nazwa',''),('Rodzaj',f.options(['Towar','Usługa'])),('Jednostka','szt.'),('Zamówiona ilość','')],ev['quote'])
        lid = model.add_line(self.store, self.p, self.c, code, name, kind, unit, qty, ev)
        self.change_case()
        self.item.setCurrentIndex(self.item.findData(lid))

    def register(self):
        self.record_event(False)
    def approve(self):
        self.record_event(True)

    def record_event(self, approve):
        r = self.l
        kinds = ['Ustalenie', 'Termin', 'Ilość'] if approve else ['Faktura', 'Przyjęcie', 'Korekta przyjęcia', 'Zwrot', 'Korekta faktury']
        kind = f.choose(self, 'Rodzaj zapisu', kinds)
        suggestions = model.candidates(self.store, self.p, self.c, r['id'], [kind])
        found = None
        if suggestions:
            choices = [(x[1]['name'] + ' · ' + x[1]['quote'], i) for i, x in enumerate(suggestions)]
            choices.append(('Wskaż inny dokument lub zaznacz fragment ręcznie', -1))
            ix = f.choose(self, 'Pozycje odczytane z dokumentów', choices)
            if ix >= 0:
                found = suggestions[ix]
        if found:
            _, ev, ref, suggested_qty, vals = found
        else:
            ev = self.proof()
            vals = model.infer(ev['quote'])
            suggested_qty = ''
            original = self.store.source(ev['sid'])
            text = '\n'.join((part['text'] for part in original['parts']))
            m = model.DOC_NUMBER.search(text)
            ref = m[1] if m else ev['name'] + ' · ' + str(ev['idx'] + 1)
        raw = ev['quote']
        fields = [('Numer dokumentu lub oznaczenie ustalenia', ref)]
        keys = ['ref']
        if kind in ('Faktura', 'Przyjęcie', 'Korekta przyjęcia', 'Zwrot', 'Korekta faktury', 'Ilość'):
            fields.append(('Ilość (korekta ze znakiem)', suggested_qty or ('1' if r['kind'] == 'Usługa' else '')))
            keys.append('qty')
        if kind in ('Faktura', 'Ustalenie'):
            fields.extend([('Cena jednostkowa', vals['price']), ('Waluta', vals['currency']), ('Podstawa', f.options(['', 'netto', 'brutto'], ['', 'netto', 'brutto'].index(vals['tax']))), ('Okres, np. 2026-12', vals['period']), ('Jednostka rozliczenia', r['unit'])])
            keys += ['price', 'currency', 'tax', 'period', 'unit']
        if kind == 'Termin':
            fields.append(('Termin (RRRR-MM-DD)', ''))
            keys.append('day')
        if kind == 'Przyjęcie':
            fields.append(('Stan dostawy', f.options(['Dostawa zakończona', 'Reszta dojedzie', 'Zgłaszam niedobór'])))
            keys.append('status')
        data = dict(zip(keys, f.form(self, kind + ' · ' + r['label'], fields, raw, ok='Zatwierdź')))
        ref = data.pop('ref')
        data.setdefault('unit', r['unit'])
        if kind == 'Ustalenie' and (not data['price']):
            raise ValueError('Podaj uzgodnioną cenę.')
        eid = model.record(self.store, self.p, self.c, r['id'], kind, ref, ev, data)
        self.refresh()
        if approve:
            self.effects(eid)
        elif kind=='Faktura':
            events = model.entries(self.store, r['id'])
            e = next((x for x in events if x['id'] == eid))
            _, result, a = model.check_invoice(r, events, e)
            f.message(self, 'Kontrola faktury', result + '\n\n' + model.proof_text(self.store, self.p, e) + ('\n\n' + model.proof_text(self.store, self.p, a) if a else ''))

    def bind_excel(self):
        r = self.l
        path, _ = QFileDialog.getOpenFileName(self, 'Wskaż skoroszyt', '', 'Arkusz (*.xlsx)')
        if not path:
            return
        from openpyxl import load_workbook
        book = load_workbook(path, read_only=True)
        try:
            names = book.sheetnames
        finally:
            book.close()
        sheet, addr, field = f.form(self, 'Powiąż komórkę', [('Arkusz', f.options(names)), ('Komórka', 'B2'), ('Znaczenie', f.options(['Cena', 'Ilość']))])
        b = files.inspect_cell(path, sheet, addr)
        files.add_target(self.store,self.p,self.c,r['id'],'Excel',Path(path).name+' · '+sheet+'!'+addr,b['value'],dict(field=field,binding=b))
        self.refresh()

    def bind_work(self):
        r = self.l
        kind = f.choose(self, 'Co chcesz powiązać?', ['Kosztorys', 'Zadanie', 'Szkic poczty'])
        cfg = {}
        value = ''
        if kind == 'Szkic poczty':
            ev = self.proof(ext={'.eml'})
            sid = ev['sid']
            ac = work.account(self.store, self.p, sid)
            stored = maildesk.manual_edit(self.store, self.p, sid, ac)
            cfg.update(sid=sid, account=ac)
            value = stored[1] if stored else ''
        name,field,value,match=f.form(self,'Powiązanie z pozycją '+r['item'],[('Nazwa',kind),('Znaczenie',f.options(['Cena','Ilość','Termin'])),('Obecna treść lub wartość',f.longtext(value)),('Fragment do zastąpienia w zadaniu lub szkicu','')])
        if kind != 'Kosztorys' and (not match or value.count(match) != 1):
            raise ValueError('Wskaż jeden dokładny fragment, np. poprzednią cenę.')
        cfg.update(field=field, match=match)
        if kind == 'Szkic poczty':
            maildesk.save_edit(self.store, self.p, sid, ac, value)
        files.add_target(self.store, self.p, self.c, r['id'], kind, name, value, cfg)
        self.refresh()

    def effects(self, eid=None):
        r = self.l
        events = [e for e in model.entries(self.store, r['id']) if e['kind'] in ('Ustalenie', 'Termin', 'Ilość')]
        if eid is None:
            eid = f.choose(self, 'Pokaż skutki ustalenia', [(e['kind'] + ' · ' + e['ref'], e['id']) for e in reversed(events)])
        rows = files.effect_rows(self.store, self.p, self.c, r['id'], eid)
        if not rows:
            return f.message(self, 'Skutki zmiany', 'Brak powiązanych pól dla tego ustalenia. Użyj „Powiąż komórkę arkusza” lub „Powiąż zadanie lub szkic”.')
        items = []
        preview = {}
        for t, cfg, before, after in rows:
            digest = ''
            if t['kind'] == 'Excel':
                b = cfg['binding']
                try:
                    digest = files.inspect_cell(b['path'], b['sheet'], b['address'])['hash']
                except (OSError,ValueError,KeyError):
                    pass
            items.append((t['name'] + ' · ' + cfg['field'] + ' pozycji ' + r['item'] + '\n' + before + ' → ' + (after or 'Sprawdź ręcznie'), t['id']))
            preview[t['id']] = (before, digest)
        ev = next((e for e in events if e['id'] == eid))
        selected = f.checks(self, 'Wybierz zmiany do zastosowania', items, info=model.proof_text(self.store, self.p, ev))
        msg = files.apply_effects(self.store, self.p, self.c, r['id'], eid, set(selected), preview)
        self.refresh()
        f.message(self, 'Wynik zapisu', '\n'.join(msg) or 'Wybrane pola są już zaktualizowane.')

    def undo(self):
        r = self.l
        rows = self.store.db.execute("SELECT e.id,t.name,e.before,e.after FROM dl_effect e JOIN dl_target t ON t.id=e.target WHERE t.line=? AND e.status='Zapisano' ORDER BY e.id DESC", (r['id'],))
        eid = f.choose(self, 'Cofnij zapis', [(f"{x['name']} · {x['after']} → {x['before']}", x['id']) for x in rows], ok='Przywróć')
        files.undo(self.store, self.p, self.c, r['id'], eid)
        self.refresh()

    def import_files(self):
        paths, _ = QFileDialog.getOpenFileNames(self, 'Dodaj dokumenty', '', 'Dokumenty (*.pdf *.eml *.docx *.txt *.png *.jpg *.jpeg)')
        for path in paths:
            self.store.import_path(self.p, Path(path))
        self.reload_cases(self.case.currentData())

    def images(self, title, images, text=''):
        d, v = f.dialog(self, title)
        d.resize(950, 620)
        if text:
            w = f.longtext(text)
            w.setReadOnly(True)
            w.setMaximumHeight(125)
            v.addWidget(w)
        bar = QHBoxLayout()
        v.addLayout(bar, 1)
        for name, img in images:
            pane = QVBoxLayout()
            bar.addLayout(pane)
            pane.addWidget(label(name))
            scroll = QScrollArea()
            scroll.setWidget(f.image_label(img))
            pane.addWidget(scroll)
        v.addWidget(btn('Zamknij', d.accept))
        d.exec()

    def search(self):
        query, = f.form(self, 'Znajdź stronę po wyglądzie', [('Jak wygląda strona?', '')], 'Np. niebieska tabela u góry i odręczna uwaga na dole.', ok='Szukaj')
        found = pages.search(self.store, self.p, query)
        if not found:
            return f.message(self, 'Wyniki', 'Brak wiarygodnego dopasowania opisu do wyglądu stron.')
        from PySide6.QtCore import QSize
        from PySide6.QtGui import QIcon
        from PySide6.QtWidgets import QListWidgetItem
        d, v = f.dialog(self, 'Znalezione strony')
        d.resize(690, 500)
        v.addWidget(label('Ramki wskazują pasujące części strony. Odręczna uwaga jest przybliżeniem na podstawie śladów w obrazie.'))
        w = QListWidget()
        w.setIconSize(QSize(110, 125))
        v.addWidget(w)
        for score, sid, idx, zones in found:
            doc = self.store.source(sid)
            im = pages.highlighted(pages.page_image(self.store, self.p, sid, idx, 140), zones)
            w.addItem(QListWidgetItem(QIcon(f.pix(im)), doc['name'] + ' · ' + doc['parts'][idx]['label']))
        w.setCurrentRow(0)
        w.itemDoubleClicked.connect(lambda *_: d.accept())
        f.buttons(d, v, 'Otwórz stronę')
        f.run(d)
        _, sid, idx, zones = found[w.currentRow()]
        doc = self.store.source(sid)
        self.images(doc['name'], [(doc['parts'][idx]['label'], pages.highlighted(pages.page_image(self.store, self.p, sid, idx), zones))])

    def compare(self):
        docs=[(d['name']+' · #'+str(d['id']),d['id']) for d in self.store.sources(self.p) if d['ext']=='.pdf']
        if len(docs) < 2:
            raise ValueError('Dodaj dwie wersje PDF do tego projektu.')
        left, right = f.form(self, 'Porównaj wersje PDF', [('Starszy dokument', f.options(docs)), ('Nowszy dokument', f.options(docs, 1))], ok='Porównaj')
        if left == right:
            raise ValueError('Wybierz dwa różne dokumenty.')
        found = pages.compare(self.store, self.p, left, right)
        d, v = f.dialog(self, 'Zmiany w załączniku')
        d.resize(950, 650)
        sel=f.options([(f"Strona {i+1 if i is not None else '—'} → {j+1 if j is not None else '—'} · "+msg.splitlines()[0][:80],n) for n,(i,j,rot,msg) in enumerate(found)])
        v.addWidget(sel)
        change = f.longtext()
        change.setReadOnly(True)
        change.setMaximumHeight(170)
        v.addWidget(change)
        bar = QHBoxLayout()
        v.addLayout(bar, 1)
        containers = []
        for title in ('Starsza wersja', 'Nowsza wersja'):
            pane = QVBoxLayout()
            bar.addLayout(pane)
            pane.addWidget(label(title))
            sc = QScrollArea()
            pane.addWidget(sc)
            containers.append(sc)
        def select(n):
            i, j, rot, msg = found[n]
            change.setPlainText(msg)
            for sc, sid, idx, angle in zip(containers, (left, right), (i, j), (0, rot)):
                sc.setWidget(label('Brak strony') if idx is None else f.image_label(pages.page_image(self.store, self.p, sid, idx, 550).rotate(angle, expand=True)))
        sel.currentIndexChanged.connect(select)
        select(0)
        v.addWidget(btn('Zamknij', d.accept))
        d.exec()

    def claim(self):
        r = self.l
        events = model.entries(self.store, r['id'])
        invoices = [e for e in events if e['kind'] == 'Faktura']
        inv = f.choose(self, 'Wybierz sporną fakturę', [(e['ref'], e['id']) for e in invoices])
        invoice = next((e for e in invoices if e['id'] == inv))
        _, report, refs = model.reconciliation(r, events, invoice)
        selected = [(e['sid'], e['part'], e['quote']) for e in refs]
        evidence = list(dict.fromkeys(selected))
        for d in cases.timeline(self.store, self.p, self.c):
            for i, part in enumerate(d['parts']):
                q = part['text'].strip()
                if q and (not any((s == d['id'] and n == i for s, n, _ in evidence))):
                    evidence.append((d['id'], i, q))
        items = []
        for sid, idx, q in evidence:
            doc = self.store.source(sid)
            page = pages.visual_part(doc, idx)
            items.append((doc['name'] + ' · ' + doc['parts'][idx]['label'] + (' · obraz całej strony' if page else ' · wybrany cytat') + '\n' + q[:200], (sid, idx, q)))
        notes = {r['id']: dict(r) for r in self.store.db.execute('SELECT * FROM dl_note WHERE case_id=?', (self.c,))}
        items.extend((('Notatka wewnętrzna · ' + n['author'] + ' · ' + n['text'][:160], nid) for nid, n in notes.items()))
        picked = f.checks(self, 'Dowody do reklamacji', items, range(len(set(selected))), info='Zaznacz dokładnie te strony lub cytaty, które otrzyma odbiorca. Podgląd będzie dostępny przed zapisem.')
        note_ids = [x for x in picked if isinstance(x, int)]
        picked = [x for x in picked if not isinstance(x, int)]
        picked.sort(key=lambda t: (self.store.source(t[0])['meta'].get('date', ''), t[0], t[1]))
        draft, = f.form(self, 'Szkic reklamacji', [('Treść', f.longtext(f"Dzień dobry,\nprosimy o sprawdzenie faktury {invoice['ref']} dotyczącej pozycji {r['label']}. {report}.\nProsimy o wyjaśnienie i korektę rozliczenia."))], ok='Pokaż zawartość')
        d, v = f.dialog(self, 'Podgląd teczki dla odbiorcy')
        d.resize(840, 600)
        choices = f.options([('Treść reklamacji', None)] + [(self.store.source(s)['name'] + ' · ' + self.store.source(s)['parts'][i]['label'], (s, i, q)) for s, i, q in picked])
        for nid in note_ids:
            choices.addItem('Notatka · ' + notes[nid]['author'], nid)
        v.addWidget(choices)
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        v.addWidget(sc)
        def preview(*_):
            ev = choices.currentData()
            if isinstance(ev, int):
                w = f.longtext(notes[ev]['kind'] + ' · ' + notes[ev]['text'])
                w.setReadOnly(True)
                sc.setWidget(w)
                return
            if ev:
                s, i, q = ev
                doc = self.store.source(s)
                if pages.visual_part(doc, i):
                    sc.setWidget(f.image_label(pages.page_image(self.store, self.p, s, i)))
                    return
            w = f.longtext(ev[2] if ev else draft)
            w.setReadOnly(True)
            sc.setWidget(w)
        choices.currentIndexChanged.connect(preview)
        preview()
        f.buttons(d, v, 'Eksportuj ZIP')
        f.run(d)
        path, _ = QFileDialog.getSaveFileName(self, 'Zapisz reklamację', 'Reklamacja.zip', 'Archiwum (*.zip)')
        if path:
            pages.export_claim(self.store, self.p, self.c, path, draft, picked, note_ids)
            f.message(self, 'Zapisano teczkę', path)

    def simulate(self):
        ev = self.proof(ext={'.eml'})
        doc = self.store.source(ev['sid'])
        try:
            day = work.proposed_day(ev['quote'], doc['meta'].get('date'))
        except ValueError:
            val, = f.form(self, 'Data propozycji', [('Pełna data (RRRR-MM-DD)', '')], ev['quote'])
            day = date.fromisoformat(val)
        result = work.simulate(self.store, self.p, self.c, ev, day)
        d, v = f.dialog(self, 'Symulacja terminu')
        d.resize(660, 480)
        w = f.longtext(result)
        w.setReadOnly(True)
        v.addWidget(w)
        f.buttons(d, v, 'Przygotuj odpowiedź', 'Zamknij symulację')
        if d.exec():
            self.draft(ev['sid'], 'Czy możemy uzgodnić dostawę na ' + day.strftime('%d.%m.%Y') + '?')

    def constraint(self):
        ev = self.proof()
        name, day, hours = f.form(self, 'Zależność terminu', [('Co jest zaplanowane?', ''), ('Data (RRRR-MM-DD)', ''), ('Godziny przyjęć lub montażu', '')], ev['quote'])
        work.constraints(self.store, self.p, self.c, name, day, hours, ev)
        self.refresh()

    def draft(self, sid, text):
        ac = work.account(self.store, self.p, sid)
        saved = maildesk.manual_edit(self.store, self.p, sid, ac)
        value = saved[1] + '\n\n' + text if saved and text and (text not in saved[1]) else saved[1] if saved else text
        out, = f.form(self, 'Odpowiedź w wątku', [('Szkic do edycji', f.longtext(value))], ok='Zapisz szkic')
        maildesk.save_edit(self.store, self.p, sid, ac, out)

    def split(self):
        ev = self.proof(ext={'.eml'})
        sid = ev['sid']
        parts = work.split_mail(self.store, self.p, sid)
        d, v = f.dialog(self, 'Fragmenty jednej wiadomości')
        d.resize(770, 535)
        v.addWidget(label('Wybierz sprawę dla każdego cytatu. Możesz edytować granice cytatów, podzielić zaznaczony wiersz lub odłożyć przypisanie.'))
        from PySide6.QtWidgets import QTableWidget, QTableWidgetItem
        grid = QTableWidget(0, 2)
        grid.setHorizontalHeaderLabels(['Cytat', 'Sprawa'])
        grid.setColumnWidth(0, 480)
        v.addWidget(grid)
        choices = [('Odłóż przypisanie', None)] + [(r['title'], r['id']) for r in cases.list_cases(self.store.db, self.p)]
        def insert(i, c, idx, q):
            grid.insertRow(i)
            item = QTableWidgetItem(q)
            item.setData(Qt.UserRole, idx)
            grid.setItem(i, 0, item)
            box = f.options(choices)
            box.setCurrentIndex(max(0, box.findData(c)))
            grid.setCellWidget(i, 1, box)
        for i, (c, idx, q) in enumerate(parts):
            insert(i, c, idx, q)
        def divide():
            i = grid.currentRow()
            if i < 0:
                return
            item = grid.item(i, 0)
            quote = item.text()
            text, = f.form(d, 'Podziel cytat', [('Pierwszy fragment', f.longtext(quote))])
            if not text or not quote.startswith(text) or (not quote[len(text):].strip()):
                raise ValueError('Pozostaw początek cytatu. Reszta utworzy drugi wiersz.')
            item.setText(text)
            insert(i + 1, None, item.data(Qt.UserRole), quote[len(text):].strip())
        v.addWidget(self.button('Podziel zaznaczony wiersz', divide))
        f.buttons(d, v, 'Zapisz podział')
        f.run(d)
        result = [(grid.cellWidget(i, 1).currentData(), grid.item(i, 0).data(Qt.UserRole), grid.item(i, 0).text().strip()) for i in range(grid.rowCount())]
        work.save_split(self.store, self.p, sid, result)
        self.refresh()
        assigned = [(cases.get(self.store.db, self.p, c)['code'], q) for c, _, q in result if c]
        ac = work.account(self.store, self.p, sid)
        text = '' if maildesk.manual_edit(self.store, self.p, sid, ac) else 'Dzień dobry,\n' + '\n'.join((f'{code} · w sprawie ustalenia „{q}” prosimy o potwierdzenie dalszych kroków.' for code, q in assigned))
        self.draft(sid, text)

    def call(self):
        facts, questions = work.briefing(self.store, self.p, self.c)
        d, v = f.dialog(self, 'Za chwilę dzwonię')
        d.resize(650, 520)
        w = QListWidget()
        v.addWidget(w)
        data = []
        for name, group in [('Aktualne ustalenia', facts), ('Pytania do rozmówcy', questions)]:
            w.addItem(name)
            data.append(None)
            for title, ev in group:
                w.addItem('   ' + title)
                data.append(ev)
        txt = f.longtext()
        txt.setReadOnly(True)
        v.addWidget(txt)
        def pick(i):
            ev = data[i] if 0 <= i < len(data) else None
            txt.setPlainText(ev.get('note') or model.proof_text(self.store, self.p, ev) if ev else '')
        w.currentRowChanged.connect(pick)
        w.setCurrentRow(1 if len(data) > 1 else 0)
        f.buttons(d, v, 'Zapisz rozmowę', 'Zamknij')
        if d.exec():
            self.note()

    def note(self):
        import tempfile
        from wallfice.office import delivery_voice as voice
        d, v = f.dialog(self, 'Zapisz ustalenia z telefonu')
        d.resize(640, 475)
        kind = f.options(['Propozycja', 'Potwierdzenie relacjonowane', 'Pytanie otwarte'])
        v.addWidget(kind)
        text = f.longtext()
        v.addWidget(text, 1)
        status = label('Wpisz punkt rozmowy albo włącz mikrofon.')
        v.addWidget(status)
        tmp = tempfile.TemporaryDirectory()
        wav = Path(tmp.name) / 'rozmowa.wav'
        mic = None
        def transcribe(path):
            settings = self.store.db.execute("SELECT value FROM office_prefs WHERE name='local_speech'").fetchone()
            status.setText('Trwa lokalne rozpoznawanie nagrania…')
            QApplication.processEvents()
            value = voice.transcribe(path, *(json.loads(settings[0]) if settings else []))
            text.insertPlainText(value)
            status.setText('Sprawdź transkrypcję i popraw treść przed zapisaniem.')
        def toggle():
            nonlocal mic
            if mic and mic.opened:
                mic.stop(wav)
                rec.setText('Dyktuj')
                status.setText('Zakończono nagrywanie.')
                transcribe(wav)
            else:
                mic = voice.Microphone()
                mic.start()
                rec.setText('Zakończ nagranie')
                status.setText('Mikrofon włączony · nagrywanie')
        def choose_model():
            exe, _ = QFileDialog.getOpenFileName(d, 'Wskaż whisper-cli')
            if not exe:
                return
            modelpath, _ = QFileDialog.getOpenFileName(d, 'Wskaż wielojęzyczny model whisper.cpp', '', 'Modele (*.bin)')
            if modelpath:
                with self.store.db:
                    self.store.db.execute("INSERT OR REPLACE INTO office_prefs VALUES('local_speech',?)", (json.dumps([exe, modelpath]),))
                status.setText('Wybrano lokalny model rozpoznawania mowy.')
        def audio():
            path, _ = QFileDialog.getOpenFileName(d, 'Wczytaj nagranie', '', 'WAV (*.wav)')
            if path:
                transcribe(path)
        row = QHBoxLayout()
        v.addLayout(row)
        rec = self.button('Dyktuj', toggle)
        for w in [rec, self.button('Wczytaj WAV', audio), self.button('Wybierz model', choose_model)]:
            row.addWidget(w)
        f.buttons(d, v, 'Zapisz punkt')
        try:
            accepted = d.exec()
        finally:
            if mic and mic.opened:
                mic.close()
            tmp.cleanup()
        if not accepted:
            return
        work.note(self.store, self.p, self.c, kind.currentData(), text.toPlainText())
        self.refresh()
        d2, v2 = f.dialog(self, 'Potwierdzenie rozmowy')
        msg = 'Dzień dobry,\npo naszej rozmowie proszę o potwierdzenie poniższych punktów.\n'
        notes = self.store.db.execute('SELECT kind,text FROM dl_note WHERE case_id=? AND reply_sid IS NULL ORDER BY id', (self.c,))
        w = f.longtext(msg + '\n'.join(('• ' + k + ' · ' + q for k, q in notes)))
        v2.addWidget(w)
        bar = QHBoxLayout()
        v2.addLayout(bar)
        bar.addWidget(btn('Kopiuj', lambda: QApplication.clipboard().setText(w.toPlainText())))
        bar.addWidget(self.button('Zapisz w wątku', lambda: self.draft(self.proof(ext={'.eml'})['sid'], w.toPlainText())))
        bar.addWidget(btn('Zamknij', d2.accept))
        d2.exec()

    def reply_note(self):
        self.c
        rows = self.store.db.execute('SELECT * FROM dl_note WHERE case_id=? AND reply_sid IS NULL', (self.c,)).fetchall()
        ev = self.proof(ext={'.eml'})
        import re
        words = set(re.findall('\\w{3,}', ev['quote'].casefold()))
        ranked = sorted(rows, key=lambda r: -len(words & set(re.findall('\\w{3,}', r['text'].casefold()))))
        picked = f.checks(self, 'Które punkty potwierdza odpowiedź?', [(r['text'], r['id']) for r in ranked], [i for i, r in enumerate(ranked) if work.likely_confirmation(r['text'], ev['quote'])], info=ev['quote'])
        for nid in picked:
            work.confirm_note(self.store, self.p, self.c, nid, ev)
        self.refresh()

    def qr(self):
        if not any((r['kind'] == 'Towar' for r in model.lines(self.store, self.p, self.c))):
            raise ValueError('Dodaj pozycję towarową.')
        ips = mobile.local_ips()
        addr, = f.form(self, 'Odbiór przez QR', [('Adres IPv4 komputera', ips[0] if ips else '')], 'HTTPS w zaufanej sieci firmowej. Kod działa do 30 minut przy otwartym oknie. Porównaj odcisk certyfikatu przed przekazaniem danych.', ok='Uruchom odbiór')
        server = mobile.Receiver(self.store, self.p, self.c, addr)
        try:
            d, v = f.dialog(self, 'Odbiór zamówienia · ' + self.case.currentText())
            v.addWidget(f.image_label(mobile.qr_image(server.url)))
            mark = server.server.fingerprint
            v.addWidget(label("HTTPS · Porównaj SHA-256 na telefonie. Jeśli nie możesz potwierdzić certyfikatu, przerwij.\n"+mark[:48]+"\n"+mark[48:]))
            v.addWidget(label("Po potwierdzeniu przez magazyniera zamknij okno, aby odświeżyć saldo."))
            v.addWidget(btn('Kopiuj adres', lambda: QApplication.clipboard().setText(server.url)))
            v.addWidget(btn('Zamknij i odwołaj kod', d.accept))
            d.exec()
        finally:
            server.close(self.store)
            self.refresh()

    def learn(self):
        steps = work.learned_steps(self.store, self.p, self.c)
        if not steps:
            raise ValueError('Najpierw zarejestruj pozycję i dokumenty w tej sprawie.')
        text = '\n'.join((' | '.join([s['name'], s['start'], s['end']]) for s in steps))
        name, text = f.form(self, 'Szablon z wykonanych kroków', [('Nazwa', 'Dostawa'), ('Nazwa kroku | start | koniec', f.longtext(text))], 'Edytuj kolejność i warunki. Zmiany szablonu obejmą kolejne dostawy. Rozpoczęte zachowują własną kopię.')
        result = []
        for row in text.splitlines():
            if not row.strip():
                continue
            bits = [x.strip() for x in row.split('|')]
            if len(bits) != 3:
                raise ValueError('Każdy wiersz wymaga trzech pól rozdzielonych znakiem |.')
            result.append(dict(zip(('name', 'start', 'end'), bits), exception=''))
        work.templates(self.store, self.p, self.c, name, result)
        self.refresh()

    def apply_template(self):
        rows = self.store.db.execute('SELECT id,name,steps FROM dl_template WHERE project=? ORDER BY name', (self.p,)).fetchall()
        ix = f.choose(self, 'Użyj szablonu w bieżącej sprawie', [(r['name'], i) for i, r in enumerate(rows)])
        r = rows[ix]
        existing = self.store.db.execute('SELECT 1 FROM dl_run WHERE case_id=?', (self.c,)).fetchone()
        if existing and QMessageBox.question(self, 'Zastąpić kroki?', 'Zastąpić bieżące kroki tej sprawy i jej wyjątki?') != QMessageBox.Yes:
            return
        work.templates(self.store, self.p, self.c, r['name'], json.loads(r['steps']), True)
        self.refresh()

    def finish_step(self):
        r = self.store.db.execute('SELECT * FROM dl_run WHERE case_id=?', (self.c,)).fetchone()
        if not r:
            raise ValueError('Zastosuj szablon do tej sprawy.')
        steps = json.loads(r['steps'])
        i = f.choose(self, 'Potwierdź spełnienie warunku', [(s['name'] + ' · ' + s['end'], i) for i, s in enumerate(steps)])
        ev = self.proof()
        observed = {s['end'] for s in work.learned_steps(self.store, self.p, self.c)}
        if not all((s['end'] in observed or s.get('done') or s['exception'] for s in steps[:i])):
            raise ValueError('Najpierw zakończ poprzedni krok lub zapisz wyjątek.')
        steps[i]['done'] = ev
        work.templates(self.store, self.p, self.c, r['name'], steps, True)
        self.refresh()

    def exception(self):
        r = self.store.db.execute('SELECT * FROM dl_run WHERE case_id=?', (self.c,)).fetchone()
        if not r:
            raise ValueError('Zastosuj szablon do tej sprawy.')
        steps = json.loads(r['steps'])
        ix, note = f.form(self, 'Wyjątek w tej dostawie', [('Krok', f.options([(s['name'], i) for i, s in enumerate(steps)])), ('Powód wyjątku', '')])
        steps[ix]['exception'] = note
        work.templates(self.store, self.p, self.c, r['name'], steps, True)
        self.refresh()

    def set_supplier(self):
        r = self.store.db.execute('SELECT * FROM dl_meta WHERE case_id=?', (self.c,)).fetchone()
        supplier, day = f.form(self, 'Dostawca i zamknięcie sprawy', [('Dokładna nazwa lub NIP dostawcy', r['supplier'] if r else ''), ('Data zakończenia (RRRR-MM-DD)', r['closed'] or '' if r else '')], 'Pozostaw datę pustą, jeśli dostawa nadal trwa.')
        if not supplier:
            raise ValueError('Podaj dostawcę.')
        if day:
            date.fromisoformat(day)
        with self.store.db:
            self.store.db.execute('INSERT OR REPLACE INTO dl_meta VALUES(?,?,?)', (self.c, supplier.strip(), day or None))
        self.refresh()

    def stats(self):
        projects = self.store.projects()
        chosen = f.checks(self, 'Zakres analizy', [(r['name'], r['id']) for r in projects], [i for i, r in enumerate(projects) if r['id'] == self.p])
        suppliers = sorted({r[0] for p in chosen for r in self.store.db.execute('SELECT DISTINCT m.supplier FROM dl_meta m JOIN work_cases c ON c.id=m.case_id WHERE c.project=?', (p,))})
        supplier = f.choose(self, 'Poprzednie dostawy · dostawca', suppliers)
        obs = work.supplier_stats(self.store, chosen, supplier)
        if not obs:
            return f.message(self, supplier, 'Brak zakończonych dostaw z potwierdzonym terminem.')
        changed = [r for r in obs if r[-1]]
        d, v = f.dialog(self, supplier)
        v.addWidget(label(f'W {len(changed)} z {len(obs)} zakończonych dostaw zmienił się potwierdzony termin.'))
        v.addWidget(label('Zakres dat zakończenia · ' + obs[0][0] + ' – ' + obs[-1][0] + '\nKażda porównywalna sprawa liczy się raz. Zmiana oznacza co najmniej dwa różne potwierdzone terminy.'))
        rows = QListWidget()
        v.addWidget(rows)
        for day, p, c, code, yes in obs:
            rows.addItem(code + ' · ' + day + (' · zmiana' if yes else ' · bez zmiany'))
        def pick():
            if rows.currentRow() < 0:
                return
            _, p, c, _, _ = obs[rows.currentRow()]
            self.office.w.project = p
            try:
                Delivery(self.office, c).exec()
            finally:
                self.office.w.project = self.p
        v.addWidget(self.button('Otwórz wybraną sprawę', pick))
        v.addWidget(btn('Zamknij', d.accept))
        d.exec()
