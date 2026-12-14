"""Weekly shift coverage and explicitly approved replacements."""

from datetime import date, timedelta
import json
import re

from wallfice.exporters.excel import FIRST, formats, sheet, workbook
from wallfice.office.automation import publish

DAYS = ('Pn', 'Wt', 'Śr', 'Cz', 'Pt', 'So', 'Nd')
# Employee: name, weekdays, available from/to, weekly cap, role(s), vacation from/to.
# Shift: weekdays, opening/start, closing/end, role, required staff.
EMPLOYEE = ['', '1-5', '08:00', '16:00', '40', '*', '', '']
SHIFT = ['1-5', '08:00', '16:00', '*', '1']


def weekdays(text):
    result = set()
    for part in str(text).replace(' ', '').split(','):
        if not re.fullmatch('[1-7](?:-[1-7])?', part):
            raise ValueError('Dni podaj jako 1-5 lub 1,3,5. Poniedziałek to 1.')
        first, last = (int(part[0]), int(part[-1]))
        if first > last:
            raise ValueError('Sprawdź zakres dni.')
        result.update(range(first - 1, last))
    return result


def minutes(value):
    if not re.fullmatch('(?:[01]\\d|2[0-3]):[0-5]\\d|24:00', value):
        raise ValueError('Godziny podaj jako GG:MM.')
    h, m = map(int, value.split(':'))
    return h * 60 + m


def staff_row(row):
    name, days, begin, end, cap, roles, first, last = (str(x).strip() for x in row)
    cap = float(cap.replace(',', '.'))
    if not name or not 0 < cap <= 168 or minutes(begin) >= minutes(end):
        raise ValueError('Sprawdź nazwisko, dostępne godziny i limit tygodniowy.')
    if bool(first) != bool(last) or (first and date.fromisoformat(first) > date.fromisoformat(last)):
        raise ValueError('Urlop wymaga dat od i do w formacie RRRR-MM-DD.')
    return dict(name=name,days=weekdays(days),begin=minutes(begin),end=minutes(end),cap=round(cap*60),
                roles={v.strip().casefold() for v in (roles or "*").split(",")},first=first,last=last)


def shift_row(row):
    days, begin, end, role, count = (str(x).strip() for x in row)
    if minutes(begin) >= minutes(end) or not re.fullmatch('[1-9]\\d?', count):
        raise ValueError('Każda zmiana potrzebuje godziny końca po początku i obsady 1–99.')
    return (weekdays(days), begin, end, role or '*', int(count))


def configure(store, p, staff, shifts):
    people = [staff_row(r) for r in staff]
    names = [s['name'].casefold() for s in people]
    if len(set(names)) != len(names) or not people or (not shifts):
        raise ValueError('Wpisz pracowników z różnymi nazwami oraz co najmniej jedną zmianę.')
    for row in shifts:
        shift_row(row)
    with store.db:
        store.db.execute("INSERT OR REPLACE INTO roster_settings VALUES(?,?,?)",
                         (p,json.dumps(staff,ensure_ascii=False),json.dumps(shifts,ensure_ascii=False)))


def config(store, p):
    r = store.db.execute('SELECT * FROM roster_settings WHERE project=?', (p,)).fetchone()
    return (json.loads(r['staff']), json.loads(r['shifts'])) if r else ([], [])


def load(store, p, monday):
    if monday.weekday() != 0:
        raise ValueError('Wybierz tydzień od poniedziałku.')
    staff, shifts = config(store, p)
    people = [staff_row(r) for r in staff]
    absent={(r[0],r[1]) for r in store.db.execute("SELECT person,day FROM roster_absence WHERE project=? AND day BETWEEN ? AND ?",
                                      (p,monday.isoformat(),(monday+timedelta(days=6)).isoformat()))}
    saved = store.db.execute('SELECT data FROM roster_week WHERE project=? AND week=?', (p, str(monday))).fetchone()
    assignment = json.loads(saved[0]) if saved else {}
    slots = []
    repeats = {}
    for row in shifts:
        days, begin, end, role, count = shift_row(row)
        for d in sorted(days):
            day = (monday + timedelta(days=d)).isoformat()
            prefix = f'{day}/{begin}/{end}/{role}'
            for _ in range(count):
                n = repeats.get(prefix, 0) + 1
                repeats[prefix] = n
                key = f'{prefix}/{n}'
                slots.append(dict(key=key, date=day, day=d, start=begin, end=end, role=role, person='', stored=assignment.get(key, '')))
    slots.sort(key=lambda s: (s['date'], s['start'], s['role'], s['key']))
    for s in slots:
        if s['stored'] and s['stored'] in candidates(people, absent, slots, s):
            s['person'] = s['stored']
    return (people, absent, slots)


def candidates(people, absent, slots, target):
    usage = {}
    booked = set()
    for s in slots:
        if s is target or not s['person']:
            continue
        name = s['person']
        usage[name] = usage.get(name, 0) + minutes(s['end']) - minutes(s['start'])
        if s['date'] == target['date'] and s['start'] < target['end'] and (target['start'] < s['end']):
            booked.add(name)
    start, end = (minutes(target['start']), minutes(target['end']))
    choices = []
    for person in people:
        name = person['name']
        if (name in booked or (name,target["date"]) in absent or target["day"] not in person["days"]
                or (person["first"] and person["first"]<=target["date"]<=person["last"])
                or person["begin"]>start or person["end"]<end
                or usage.get(name,0)+end-start>person["cap"]
                or (target["role"]!="*" and "*" not in person["roles"] and target["role"].casefold() not in person["roles"])):
            continue
        choices.append((usage.get(name, 0) / person['cap'], name.casefold(), name))
    return [v[-1] for v in sorted(choices)]


def save_week(store, p, monday, slots):
    assignments = {s['key']: s['person'] for s in slots if s['person']}
    with store.db:
        store.db.execute('INSERT OR REPLACE INTO roster_week VALUES(?,?,?)', (p, str(monday), json.dumps(assignments, ensure_ascii=False)))


def generate(store, p, monday):
    people, absent, slots = load(store, p, monday)
    if not slots:
        raise ValueError('Najpierw zapisz zespół i godziny zmian.')
    # Fill the hardest-to-cover shift first; use relative weekly workload to break ties.
    pending = [s for s in slots if not s['person']]
    while pending:
        options = [(candidates(people, absent, slots, s), s) for s in pending]
        names, target = min(options, key=lambda pair: len(pair[0]))
        if names:
            target['person'] = names[0]
        pending.remove(target)
    save_week(store, p, monday, slots)
    return slots


def set_absence(store, p, name, day, absent=True):
    if name not in {r[0].strip() for r in config(store, p)[0]}:
        raise ValueError('Wybierz osobę z zespołu.')
    with store.db:
        if absent:
            store.db.execute('INSERT OR IGNORE INTO roster_absence VALUES(?,?,?)', (p, name, day.isoformat()))
        else:
            store.db.execute('DELETE FROM roster_absence WHERE project=? AND person=? AND day=?', (p, name, day.isoformat()))


def replace(store, p, monday, key, name):
    people, absent, slots = load(store, p, monday)
    target = next((s for s in slots if s['key'] == key), None)
    if not target or name not in candidates(people, absent, slots, target):
        raise ValueError('Ta osoba nie jest już dostępna w podanym terminie.')
    target['person'] = name
    save_week(store, p, monday, slots)
    return export(store, p, monday)


def export(store, p, monday):
    _, _, slots = load(store, p, monday)
    if not slots:
        raise ValueError('Brak zmian w tym tygodniu.')
    rows=[[s["date"],DAYS[s["day"]],s["start"],s["end"],s["role"],s["person"] or "BRAK OBSADY",
           (minutes(s["end"])-minutes(s["start"]))/60] for s in slots]
    def write(path, data):
        with workbook(path) as book:
            ws=sheet(book,formats(book),"Grafik","Grafik tygodniowy",str(monday),
                     ["Data","Dzień","Od","Do","Rola","Pracownik","Godziny"],[16,13,12,12,22,32,14],len(data))
            for i, row in enumerate(data, FIRST):
                ws.write_row(i, 0, row)
    return publish(store,p,"roster",str(monday),"Grafik-"+str(monday),rows,
                   f"Tydzień {monday}. Luki w obsadzie: {sum(not s['person'] for s in slots)}.",write)
