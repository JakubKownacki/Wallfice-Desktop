"""Case communication, dependencies and reusable delivery checklists."""
from datetime import date, datetime, timedelta
import getpass
import json
import re
from . import cases, changes, delivery, maildesk
from .preflight import body, matching
from .catalog import fold


def split_mail(store, p, sid):
    doc = cases.scoped(store, p, sid)
    stored = store.db.execute('SELECT case_id,part,quote FROM dl_fragment WHERE sid=? ORDER BY ordinal', (sid,)).fetchall()
    if stored:
        return [tuple(x) for x in stored]
    part = next((i for i, t in enumerate(doc['parts']) if t['label'] == 'Treść wiadomości'), None)
    if part is None:
        raise ValueError('Wybierz wiadomość zawierającą treść.')
    parts = re.split('(?:\\n+|(?<=[.!?;])\\s+)', body(doc))
    result = []
    for q in filter(None, (q.strip() for q in parts)):
        found = matching(store.db, p, q)
        result.append((found[0]['id'] if len(found) == 1 else None, part, q))
    return result


def save_split(store, p, sid, fragments):
    if not fragments:
        raise ValueError('Wybierz co najmniej jeden fragment.')
    spans = {}
    for c, idx, q in fragments:
        doc = cases.scoped(store, p, sid)
        if doc['ext'] != '.eml':
            raise ValueError('Wybierz oryginalną wiadomość.')
        delivery.evidence(store, p, sid, idx, q)
        if c:
            cases.get(store.db, p, c)
        start = doc['parts'][idx]['text'].find(q, spans.get(idx, 0))
        if start < 0:
            raise ValueError('Zachowaj kolejność cytatów. Każdy fragment można przypisać tylko raz.')
        spans[idx] = start + len(q)
    with store.db:
        store.db.execute('DELETE FROM dl_fragment WHERE sid=?', (sid,))
        store.db.executemany('INSERT INTO dl_fragment VALUES(?,?,?,?,?)', [(sid, i, c, idx, q) for i, (c, idx, q) in enumerate(fragments)])


def apply_fragments(store, p, c, docs):
    assigned = store.db.execute('SELECT DISTINCT f.sid FROM dl_fragment f JOIN sources s ON s.id=f.sid WHERE f.case_id=? AND s.project=?', (c, p))
    by_id = {d['id']: d for d in docs}
    for r in assigned:
        if r[0] not in by_id:
            by_id[r[0]] = store.source(r[0])
    result = []
    for d in by_id.values():
        if d['ext'] != '.eml':
            result.append(d)
            continue
        fragments = list(store.db.execute('SELECT case_id,part,quote FROM dl_fragment WHERE sid=? ORDER BY ordinal', (d['id'],)))
        if not fragments:
            if maildesk.linked_case(store, p, d) == c:
                result.append(d)
            continue
        parts = [dict(x, text='') for x in d['parts']]
        for target, idx, q in fragments:
            if target == c:
                parts[idx]['text'] = (parts[idx]['text'] + '\n' + q).strip()
        if any((x['text'] for x in parts)):
            result.append(dict(d, parts=parts, split=True))
    return result


def account(store, p, sid):
    r = store.db.execute("SELECT i.id FROM office_origins o JOIN office_inputs i ON i.id=o.input WHERE i.project=? AND o.sid=? AND i.kind IN ('gmail','google') ORDER BY o.active DESC LIMIT 1", (p, sid)).fetchone()
    return r[0] if r else 0


def proposed_day(text, stamp):
    from wallfice.domain.pdf_analysis import parse_day, DATE_RE
    found = DATE_RE.search(text)
    if found and (d := parse_day(found[0])):
        return d
    if not stamp:
        raise ValueError('Brak daty wiadomości. Wskaż pełną datę propozycji.')
    day = datetime.fromisoformat(stamp).date()
    t = fold(text)
    if 'pojutr' in t:
        return day + timedelta(days=2)
    if 'jutr' in t:
        return day + timedelta(days=1)
    if 'dzis' in t:
        return day
    for i, stem in enumerate(('poniedzial', 'wtor', 'srod', 'czwart', 'piat', 'sobot', 'niedziel')):
        if stem in t:
            return day + timedelta(days=(i - day.weekday()) % 7 or 7)
    raise ValueError('Brak jednoznacznego terminu. Wskaż pełną datę.')


def constraints(store, p, c, label, day, hours, ev):
    cases.get(store.db, p, c)
    delivery.evidence(store, p, ev['sid'], ev['idx'], ev['quote'])
    date.fromisoformat(day)
    if not label.strip():
        raise ValueError('Podaj nazwę ograniczenia.')
    with store.db:
        store.db.execute('INSERT INTO dl_constraint(case_id,label,day,hours,sid,part,quote) VALUES(?,?,?,?,?,?,?)',
                         (c,label,day,hours,ev['sid'],ev['idx'],ev['quote']))


def simulate(store, p, c, ev, day):
    cases.get(store.db, p, c)
    delivery.evidence(store, p, ev['sid'], ev['idx'], ev['quote'])
    history = changes.case_changes(store, p, cases.get(store.db, p, c))
    baseline = next((e for e in reversed(history) if e.field == 'Termin dostawy' and e.mode not in ('Propozycja', 'Wcześniejszy zapis', 'Rozbieżność')), None)
    result=['Obecny termin · '+(baseline.value+' · '+baseline.evidence['name']+' · '+baseline.evidence['quote'] if baseline else 'brak potwierdzonego terminu'),
            'Propozycja · '+day.strftime('%d.%m.%Y')+' · '+ev['name']+' · '+ev['quote']]
    deps = store.db.execute('SELECT * FROM dl_constraint WHERE case_id=? ORDER BY day', (c,)).fetchall()
    if not deps:
        result.append('Brak zapisanych zależności. Ustal termin montażu lub godziny przyjęcia.')
    for d in deps:
        delta = (date.fromisoformat(d['day']) - day).days
        msg = f'{abs(delta)} dni po terminie' if delta < 0 else f'Zapas {delta} dni' if delta else 'Tego samego dnia'
        result.append(f"{d['label']} · {d['day']} {d['hours']} · {msg}\n" + delivery.proof_text(store, p, d))
    return '\n\n'.join(result)


def note(store, p, c, kind, text):
    cases.get(store.db, p, c)
    if not text.strip():
        raise ValueError('Wpisz treść notatki.')
    with store.db:
        return store.db.execute('INSERT INTO dl_note(case_id,author,stamp,kind,text) VALUES(?,?,?,?,?)',
          (c,getpass.getuser(),cases.stamp(),kind,text.strip())).lastrowid


def likely_confirmation(note_text, reply_text):
    from wallfice.domain.language import modality
    if modality(reply_text) != 'Potwierdzenie':
        return False
    note, reply = (fold(note_text), fold(reply_text))
    numbers = re.findall('(?<!\\w)\\d+(?:[.,]\\d+)?', note)
    if numbers and (not set(numbers) <= set(re.findall('(?<!\\w)\\d+(?:[.,]\\d+)?', reply))):
        return False
    fields = ('termin', 'cen', 'staw', 'dostaw', 'pakiet', 'montaz', 'netto', 'brutto', 'palet', 'szt', 'faktur', 'wz')
    common = [word for word in fields if word in note and word in reply]
    return len(common) >= 2 or (bool(common) and bool(numbers))


def confirm_note(store, p, c, nid, ev):
    cases.get(store.db, p, c)
    doc = cases.scoped(store, p, ev['sid'])
    if doc['ext'] != '.eml':
        raise ValueError('Wskaż fragment odpowiedzi dostawcy.')
    delivery.evidence(store, p, ev['sid'], ev['idx'], ev['quote'])
    with store.db:
        store.db.execute('UPDATE dl_note SET reply_sid=?,reply_part=?,reply_quote=? WHERE id=? AND case_id=?',
                         (ev['sid'],ev['idx'],ev['quote'],nid,c))


def briefing(store, p, c):
    info = cases.details(store, p, c)
    facts = []
    questions = []
    for x in info['choices'].values():
        facts.append((x['field'] + ' · ' + x['value'], cases.evidence(store.source(x['sid']), x['idx'], x['quote'])))
    latest = {}
    for ev in changes.case_changes(store, p, info['case']):
        if ev.mode != 'Wcześniejszy zapis':
            latest[ev.field] = ev
    for field, e in latest.items():
        if e.mode in ('Rozbieżność', 'Propozycja'):
            questions.append(('Czy potwierdzasz ' + field.lower() + ' · ' + e.value + '?', e.evidence))
        elif field not in info['choices']:
            facts.append((field + ' · ' + e.value, e.evidence))
    for n in store.db.execute('SELECT * FROM dl_note WHERE case_id=? ORDER BY id DESC', (c,)):
        if n['reply_sid']:
            facts.append((n['text'], cases.evidence(store.source(n['reply_sid']), n['reply_part'], n['reply_quote'])))
        elif n['kind']=='Pytanie otwarte':
            questions.append((n['text'], {'note': n['author'] + ' · ' + n['stamp'] + '\n' + n['text']}))
        else:
            facts.append((n['kind'] + ' · ' + n['text'], {'note': n['author'] + ' · ' + n['stamp'] + '\n' + n['text']}))
    for typ in info['missing']:
        if typ == 'WZ' and any((e['kind'] == 'Przyjęcie' for r in delivery.lines(store, p, c) for e in delivery.entries(store, r['id']))):
            continue
        questions.append(('Kiedy otrzymamy dokument ' + typ + '?', {'note': info['case']['title'] + ' · wymagane dokumenty: ' + ', '.join(json.loads(info['case']['requirements']))}))
    return (facts, questions[:3])


def learned_steps(store, p, c):
    rows = delivery.lines(store, p, c)
    kinds = []
    if rows:
        kinds.append('Zamówienie')
    for r in sorted((e for line in rows for e in delivery.entries(store, line['id'])), key=lambda e: e['id']):
        if r['kind'] not in kinds:
            kinds.append(r['kind'])
    return [dict(name=k, start='Po poprzednim kroku' if i else 'Po rozpoczęciu dostawy', end=k, exception='') for i, k in enumerate(kinds)]


def templates(store, p, c, name, steps, apply=False):
    cases.get(store.db, p, c)
    if not name.strip() or not steps or any((not s['name'].strip() or not s['end'].strip() or (not s['start'].strip()) for s in steps)):
        raise ValueError('Każdy krok wymaga nazwy i obu warunków.')
    data = json.dumps(steps, ensure_ascii=False)
    with store.db:
        if apply:
            store.db.execute('INSERT INTO dl_run VALUES(?,?,?) ON CONFLICT(case_id) DO UPDATE SET name=excluded.name,steps=excluded.steps', (c, name, data))
        else:
            store.db.execute('INSERT INTO dl_template(project,name,steps) VALUES(?,?,?) ON CONFLICT(project,name) DO UPDATE SET steps=excluded.steps', (p, name, data))


def supplier_stats(store, projects, supplier):
    allowed = {r['id'] for r in store.projects()}
    if not projects or not set(projects) <= allowed:
        raise ValueError('Wybierz dostępne projekty.')
    completed = []
    for p in set(projects):
        for r in store.db.execute('SELECT c.*,m.closed FROM dl_meta m JOIN work_cases c ON c.id=m.case_id WHERE c.project=? AND m.supplier=? COLLATE NOCASE AND m.closed IS NOT NULL', (p, supplier.strip())):
            history = changes.case_changes(store, p, r)
            days = [e for e in history if e.field == 'Termin dostawy' and e.mode in ('Potwierdzenie', 'Zatwierdzone w sprawie')]
            recorded = [e for l in delivery.lines(store, p, r['id']) for e in delivery.entries(store, l['id']) if e['kind'] == 'Termin']
            dates = [e['data']['day'] for e in sorted(recorded, key=lambda e: e['id'])] or [e.value for e in days]
            if dates:
                completed.append((r['closed'], p, r['id'], r['code'], len(set(dates)) > 1))
    return sorted(completed)
