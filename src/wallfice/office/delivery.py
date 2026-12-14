"""Source-backed order lines, approvals, receipts and invoice reconciliation."""
from contextlib import nullcontext
from datetime import datetime
from decimal import Decimal, InvalidOperation
import getpass
import json
import re
from . import cases

SCHEMA = """
CREATE TABLE IF NOT EXISTS dl_line(
 id INTEGER PRIMARY KEY, case_id INTEGER NOT NULL, item TEXT NOT NULL, label TEXT NOT NULL,
 kind TEXT NOT NULL, unit TEXT NOT NULL, qty TEXT NOT NULL, sid INTEGER NOT NULL,
 part INTEGER NOT NULL, quote TEXT NOT NULL, UNIQUE(case_id,item));
CREATE TABLE IF NOT EXISTS dl_event(
 id INTEGER PRIMARY KEY,line INTEGER NOT NULL,kind TEXT NOT NULL,ref TEXT NOT NULL,
 sid INTEGER,part INTEGER NOT NULL,quote TEXT NOT NULL,data TEXT NOT NULL,stamp TEXT NOT NULL,
 UNIQUE(line,kind,ref));
CREATE TABLE IF NOT EXISTS dl_attach(event INTEGER,sid INTEGER,PRIMARY KEY(event,sid));
CREATE TABLE IF NOT EXISTS dl_target(id INTEGER PRIMARY KEY,line INTEGER NOT NULL,kind TEXT,name TEXT,value TEXT,config TEXT);
CREATE TABLE IF NOT EXISTS dl_effect(id INTEGER PRIMARY KEY,event INTEGER,target INTEGER,before TEXT,after TEXT,status TEXT,UNIQUE(event,target));
CREATE TABLE IF NOT EXISTS dl_pending(target INTEGER PRIMARY KEY,event INTEGER,direction TEXT,before TEXT,after TEXT,expected TEXT,backup TEXT);
CREATE TABLE IF NOT EXISTS dl_meta(case_id INTEGER PRIMARY KEY,supplier TEXT,closed TEXT);
CREATE TABLE IF NOT EXISTS dl_note(id INTEGER PRIMARY KEY,case_id INTEGER,author TEXT,stamp TEXT,kind TEXT,text TEXT,reply_sid INTEGER,reply_part INTEGER,reply_quote TEXT);
CREATE TABLE IF NOT EXISTS dl_constraint(id INTEGER PRIMARY KEY,case_id INTEGER,label TEXT,day TEXT,hours TEXT,sid INTEGER,part INTEGER,quote TEXT);
CREATE TABLE IF NOT EXISTS dl_fragment(sid INTEGER,ordinal INTEGER,case_id INTEGER,part INTEGER,quote TEXT,PRIMARY KEY(sid,ordinal));
CREATE TABLE IF NOT EXISTS dl_template(id INTEGER PRIMARY KEY,project INTEGER,name TEXT,steps TEXT,UNIQUE(project,name));
CREATE TABLE IF NOT EXISTS dl_run(case_id INTEGER PRIMARY KEY,name TEXT,steps TEXT);
CREATE TABLE IF NOT EXISTS dl_page(sid INTEGER,part INTEGER,features TEXT,PRIMARY KEY(sid,part));
CREATE TABLE IF NOT EXISTS dl_qr(token TEXT PRIMARY KEY,case_id INTEGER,expires REAL);
CREATE INDEX IF NOT EXISTS dl_event_line ON dl_event(line,id);
"""
KINDS = ('Ustalenie', 'Przyjęcie', 'Faktura', 'Korekta przyjęcia', 'Zwrot', 'Korekta faktury', 'Termin', 'Ilość')
MONEY = re.compile('(?<![\\d.,])(\\d[\\d \\u00a0]*(?:[.,]\\d{1,4})?)\\s*(PLN|zł|EUR|USD|GBP)\\b', re.I)
MONTH = re.compile('\\b(20\\d\\d[-/](?:0[1-9]|1[0-2]))\\b')


def number(v, signed=False):
    try:
        n = Decimal(str(v).replace(' ', '').replace('\xa0', '').replace(',', '.'))
    except (ValueError,InvalidOperation):
        raise ValueError('Wpisz liczbę, np. 12,50.') from None
    if not n.is_finite() or abs(n) > Decimal('1e16') or n.as_tuple().exponent < -8 or (not signed and n < 0):
        raise ValueError('Sprawdź znak, zakres i liczbę miejsc po przecinku.')
    return n


def fmt(n):
    v = format(Decimal(n), 'f')
    return (v.rstrip('0').rstrip('.') if '.' in v else v).replace('.', ',')


def evidence(store, p, sid, part, quote):
    doc = cases.scoped(store, p, sid)
    if not 0 <= part < len(doc['parts']) or not quote.strip() or quote not in doc['parts'][part]['text']:
        raise ValueError('Wskaż fragment istniejącego źródła.')
    return cases.evidence(doc, part, quote)


def lines(store, p, c):
    cases.get(store.db, p, c)
    return list(store.db.execute('SELECT * FROM dl_line WHERE case_id=? ORDER BY id', (c,)))


def line(store, p, c, lid):
    cases.get(store.db, p, c)
    r = store.db.execute('SELECT * FROM dl_line WHERE id=? AND case_id=?', (lid, c)).fetchone()
    if not r:
        raise ValueError('Wybierz pozycję tego zamówienia.')
    return r


def add_line(store, p, c, item, label, kind, unit, qty, ev):
    cases.get(store.db, p, c)
    evidence(store, p, ev['sid'], ev['idx'], ev['quote'])
    if not all((s.strip() for s in (item, label, unit))) or kind not in ('Towar', 'Usługa') or number(qty) <= 0:
        raise ValueError('Podaj kod, nazwę, jednostkę i dodatnią ilość.')
    with store.db:
        cur=store.db.execute('INSERT INTO dl_line(case_id,item,label,kind,unit,qty,sid,part,quote) VALUES(?,?,?,?,?,?,?,?,?)',
            (c,item.strip().upper(),label.strip(),kind,unit.strip(),str(number(qty)),ev['sid'],ev['idx'],ev['quote']))
        return cur.lastrowid


def infer(text):
    m = MONEY.search(text)
    tax = re.search('\\b(netto|brutto)\\b', text, re.I)
    period = MONTH.search(text)
    return dict(price=fmt(number(m[1])) if m else '',currency=('PLN' if m and m[2].lower()=='zł' else m[2].upper()) if m else '',
                tax=tax[0].lower() if tax else '',period=period[1].replace('/','-') if period else '')


def entries(store, lid):
    return [dict(row, data=json.loads(row['data'])) for row in store.db.execute('SELECT * FROM dl_event WHERE line=? ORDER BY id', (lid,))]


def record(store, p, c, lid, kind, ref, ev, data, *, in_transaction=False):
    row = line(store, p, c, lid)
    evidence(store, p, ev['sid'], ev['idx'], ev['quote'])
    ref = ref.strip().upper()
    if kind == 'Przyjęcie':
        ref = re.sub('^WZ[ /:-]+(?:NR\\.?\\s*)?', '', ref)
    if kind not in KINDS or not ref:
        raise ValueError('Podaj numer dokumentu lub oznaczenie ustalenia.')
    data = dict(data)
    if kind in ('Przyjęcie', 'Faktura', 'Korekta przyjęcia', 'Zwrot', 'Korekta faktury', 'Ilość'):
        qty = number(data.get('qty', ''), signed=kind.startswith('Korekta'))
        if not qty or (kind == 'Ilość' and qty < 0):
            raise ValueError('Ilość musi być różna od zera.')
        data['qty'] = str(qty)
    if kind in ('Ustalenie', 'Faktura') and data.get('price', '') != '':
        data['price'] = str(number(data['price']))
        data['currency'] = data.get('currency', '').strip().upper()
        data['tax'] = data.get('tax', '').strip().lower()
    if kind == 'Termin':
        data['day'] = datetime.strptime(data.get('day', ''), '%Y-%m-%d').date().isoformat()
    with nullcontext() if in_transaction else store.db:
        if not in_transaction:
            store.db.execute('BEGIN IMMEDIATE')
        existing = store.db.execute('SELECT * FROM dl_event WHERE line=? AND kind=? AND ref=?', (lid, kind, ref)).fetchone()
        if existing:
            prior = json.loads(existing['data'])
            common = ('qty', 'price', 'unit', 'period', 'tax', 'currency', 'day')
            def different(k):
                a, b = (prior.get(k, ''), data.get(k, ''))
                if k in ('qty', 'price') and a != '' and (b != ''):
                    return number(a, True) != number(b, True)
                return a != b
            if prior.get('status') and data.get('status') and (prior['status'] != data['status']):
                raise ValueError('Ten odbiór ma już inny status. Sprawdź zapis w historii dostawy.')
            if any((different(k) for k in common)):
                raise ValueError('Ten numer ma już inne wartości. Wprowadź osobną korektę.')
            eid = existing['id']
        else:
            eid=store.db.execute('INSERT INTO dl_event(line,kind,ref,sid,part,quote,data,stamp) VALUES(?,?,?,?,?,?,?,?)',
                (lid,kind,ref,ev['sid'],ev['idx'],ev['quote'],json.dumps(data,ensure_ascii=False),cases.stamp())).lastrowid
            if kind in ('Termin', 'Ustalenie', 'Ilość'):
                field = {'Ustalenie': 'Cena', 'Termin': 'Termin dostawy', 'Ilość': 'Ilość'}[kind]
                value = event_value(kind, data)
                store.db.execute('INSERT INTO work_decisions(case_id,field,value,sid,idx,quote,author,stamp) VALUES(?,?,?,?,?,?,?,?)',
                                 (c,field,value,ev['sid'],ev['idx'],ev['quote'],getpass.getuser(),cases.stamp()))
        store.db.execute('INSERT OR IGNORE INTO dl_attach VALUES(?,?)', (eid, ev['sid']))
    return eid


def event_value(kind, data):
    if kind == 'Termin':
        return data['day']
    if kind == 'Ilość':
        return fmt(data['qty'])
    return ' '.join(filter(None, [fmt(data['price']) if data.get('price') else '', data.get('currency'), data.get('tax'), data.get('period')]))


def balance(row, events):
    ordered = Decimal(row['qty'])
    received = billed = Decimal(0)
    for e in events:
        k, d = (e['kind'], e['data'])
        qty = Decimal(d.get('qty') or 0)
        if k == 'Ilość':
            ordered = qty
        if k in ('Przyjęcie', 'Korekta przyjęcia'):
            received += qty
        if k == 'Zwrot':
            received -= qty
        if k in ('Faktura', 'Korekta faktury'):
            billed += qty
    return dict(ordered=ordered, received=received, billed=billed, remaining=max(Decimal(0), ordered - received), unreceived=max(Decimal(0), billed - received))


def check_invoice(row, events, invoice):
    data = invoice['data']
    fields = {'unit': 'jednostkę', 'currency': 'walutę', 'tax': 'netto czy brutto'}
    if row['kind'] == 'Usługa':
        fields['period'] = 'miesiąc rozliczeniowy'
    for key, label in fields.items():
        if not data.get(key):
            return (None, 'Czy możesz potwierdzić ' + label + ' na fakturze?', None)
    agreements = [e for e in events if e['kind'] == 'Ustalenie']
    if data['unit'] != row['unit']:
        return (None, 'Czy podana jednostka odpowiada jednostce zamówienia ' + row['unit'] + '?', None)
    comparable = [e for e in agreements if all((e['data'].get(k) == data.get(k) for k in fields))]
    if not comparable:
        return (None, 'Które uzgodnienie dotyczy tej jednostki, waluty, podstawy i okresu?', None)
    a = comparable[-1]
    if data.get('price', '') == '' or a['data'].get('price', '') == '':
        return (None, 'Jaka była cena jednostkowa na obu dokumentach?', a)
    diff = (number(data['price']) - number(a['data']['price'])) * number(data['qty'])
    return (diff, ('Zgodna cena' if not diff else 'Różnica') + ' · ' + fmt(diff) + ' ' + data['currency'] + ' ' + data['tax'], a)


def proof_text(store, p, obj):
    doc = cases.scoped(store, p, obj['sid'])
    idx = obj['part'] if 'part' in obj.keys() else obj['idx']
    return doc['name'] + ' · ' + doc['parts'][idx]['label'] + '\n' + obj['quote']

DOC_NUMBER = re.compile('^\\s*(?:faktura(?:\\s+VAT)?|WZ|korekta)\\s+(?:nr\\.?\\s+)?([\\w/-]*\\d[\\w/-]*)', re.I)


def candidates(store, p, c, lid, kinds):
    """Offer source rows for human approval only when the item and case are identifiable."""
    row = line(store, p, c, lid)
    docs = cases.timeline(store, p, c)
    case_lines = lines(store, p, c)
    result = []
    for doc in docs:
        all_text = '\n'.join((x['text'] for x in doc['parts']))
        match_ref = DOC_NUMBER.search(all_text)
        header = all_text.splitlines()[0].casefold() if all_text.strip() else ''
        for i, part in enumerate(doc['parts']):
            for q in part['text'].splitlines():
                q = q.strip()
                if not q:
                    continue
                if header.startswith('korekta') and 'wz' in header:
                    kind = 'Korekta przyjęcia'
                elif header.startswith('korekta') and 'faktur' in header:
                    kind = 'Korekta faktury'
                elif header.startswith('faktura'):
                    kind = 'Faktura'
                elif header.startswith('wz '):
                    kind = 'Przyjęcie'
                else:
                    kind = 'Ustalenie'
                if kind not in kinds:
                    continue
                identifiers = [x for x in case_lines if re.search('(?<![\\w/-])' + re.escape(x['item']) + '(?![\\w/-])', q, re.I)]
                # For a single unnumbered package clearly quoted in an email, still require confirmation.
                package = not identifiers and len(case_lines) == 1 and (row['unit'].casefold() == 'pakiet') and ('pakiet' in q.casefold()) and (doc['ext'] == '.eml')
                if not package and (len(identifiers) != 1 or identifiers[0]['id'] != lid):
                    continue
                facts = infer(q)
                if kind in ('Ustalenie', 'Faktura') and (not facts['price']):
                    continue
                qty = re.search('(?<![\\w.,])([+\\-]?\\d+(?:[.,]\\d+)?)\\s*' + re.escape(row['unit'].rstrip('.')) + '(?=\\W|$)', q, re.I)
                if kind != 'Ustalenie' and (not qty):
                    continue
                result.append((kind, cases.evidence(doc, i, q), match_ref[1] if match_ref else doc['name'], qty[1] if qty else '', facts))
    return result

def reconciliation(row, events, invoice):
    diff, reason, agreement = check_invoice(row, events, invoice)
    refs = [invoice] + ([agreement] if agreement else [])
    if row['kind'] == 'Towar':
        totals = balance(row, events)
        receipts = [e for e in events if e['kind'] in ('Przyjęcie', 'Korekta przyjęcia', 'Zwrot')]
        refs += receipts
        if totals['unreceived']:
            reason += ' · ' + fmt(totals['unreceived']) + ' ' + row['unit'] + ' zafakturowano ponad łączny odbiór'
            return (True, reason, refs)
    return (diff != 0, reason, refs)
