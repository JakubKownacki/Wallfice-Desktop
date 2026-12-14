"""Local sales and cost workbooks, and repeatable calendar reports."""

from collections import defaultdict
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import re

from wallfice.domain.language import fold
from wallfice.exporters.excel import FIRST, formats, sheet, workbook
from wallfice.office import actions, sales
from wallfice.office.catalog import ACTIVE

SCHEMA = """
CREATE TABLE IF NOT EXISTS auto_mail(sid INTEGER PRIMARY KEY, rev INTEGER NOT NULL, data TEXT);
CREATE TABLE IF NOT EXISTS auto_cost(project INTEGER PRIMARY KEY, enabled INTEGER NOT NULL DEFAULT 1);
CREATE TABLE IF NOT EXISTS auto_output(project INTEGER,kind TEXT,slot TEXT,signature TEXT,file TEXT,digest TEXT,note TEXT,
    PRIMARY KEY(project,kind,slot));
CREATE TABLE IF NOT EXISTS auto_rule(id INTEGER PRIMARY KEY, project INTEGER NOT NULL, name TEXT NOT NULL, kind TEXT NOT NULL,
    cadence TEXT NOT NULL, weekday INTEGER NOT NULL, clock TEXT NOT NULL, next_due TEXT NOT NULL, topic TEXT NOT NULL, enabled INTEGER DEFAULT 1);
CREATE TABLE IF NOT EXISTS roster_settings(project INTEGER PRIMARY KEY, staff TEXT NOT NULL, shifts TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS roster_week(project INTEGER,week TEXT,data TEXT NOT NULL,PRIMARY KEY(project,week));
CREATE TABLE IF NOT EXISTS roster_absence(project INTEGER,person TEXT,day TEXT,PRIMARY KEY(project,person,day));
"""
TITLES = {'cost': 'Koszty', 'sales': 'Sprzedaż'}


def fingerprint(data):
    return sha256(json.dumps(data, ensure_ascii=False, sort_keys=True, default=str).encode()).hexdigest()


def output_dir(store, p):
    dest = store.home / 'wyniki' / str(int(p))
    dest.mkdir(parents=True, exist_ok=True)
    return dest


def publish(store, p, kind, slot, name, data, note, writer):
    """Preserve externally edited files and atomically replace an unchanged generated file."""
    directory = output_dir(store, p)
    signature = fingerprint(data)
    saved = store.db.execute('SELECT * FROM auto_output WHERE project=? AND kind=? AND slot=?', (p, kind, slot)).fetchone()
    path = directory / (Path(saved['file']).name if saved else name + '.xlsx')
    if saved and path.is_file() and (saved['signature'] == signature):
        return path
    if path.exists() and (not saved or sha256(path.read_bytes()).hexdigest() != saved['digest']):
        i = 2
        while (directory / f'{name}-{i}.xlsx').exists():
            i += 1
        path = directory / f'{name}-{i}.xlsx'
    writer(path, data)
    digest = sha256(path.read_bytes()).hexdigest()
    with store.db:
        store.db.execute("INSERT OR REPLACE INTO auto_output VALUES(?,?,?,?,?,?,?)",
                         (p,kind,slot,signature,path.name,digest,note))
    return path


def refresh_sales(store, p, stop):
    db = store.db
    for row in db.execute(f"""SELECT s.id,r.rev FROM sources s JOIN office_docs d ON d.sid=s.id
          JOIN desk_revisions r ON r.sid=s.id LEFT JOIN auto_mail c ON c.sid=s.id
          WHERE d.project=? AND s.ext='.eml' AND {ACTIVE} AND (c.rev IS NULL OR c.rev<>r.rev)""",(p,)).fetchall():
        if stop():
            return
        data = sales.parse(store.source(row['id']))
        with db:
            db.execute("INSERT OR REPLACE INTO auto_mail VALUES(?,?,?)",
                       (row["id"],row["rev"],json.dumps(data,ensure_ascii=False) if data else None))


def sales_data(store, p):
    rows, issues, seen = ([], [], set())
    for source in store.db.execute(f"""SELECT c.data,s.name,s.id FROM auto_mail c JOIN sources s ON s.id=c.sid
            JOIN office_docs d ON d.sid=c.sid WHERE d.project=? AND c.data IS NOT NULL AND {ACTIVE}
            ORDER BY s.id""",(p,)):
        data = json.loads(source['data'])
        for row in data['rows']:
            key = (row['origin'], row['period'])
            if key not in seen:
                seen.add(key)
                rows.append(dict(row, sid=source['id'], file=source['name']))
        issues.extend(([source['name'], label, why] for _, label, why in data['issues']))
    identified = defaultdict(list)
    result = []
    for row in rows:
        if row.get('ref'):
            identified[row['ref']].append(row)
        else:
            result.append(row)
    for ref, group in identified.items():
        values = {(r['period'], r['day'], r['unit'], r['basis'], Decimal(r['amount'])) for r in group}
        if len(values) == 1:
            result.append(group[0])
        else:
            issues.extend(([r['file'], r['label'], 'Sprzeczne dane dla ID transakcji ' + ref] for r in group))
    return (result, issues)


def summary(rows):
    if not rows:
        return ''
    totals = defaultdict(Decimal)
    for row in rows:
        totals[row['period'], row['unit'], row['basis']] += Decimal(row['amount'])
    last = max((key[0] for key in totals))
    prior = (date.fromisoformat(last + '-01') - timedelta(days=1)).strftime('%Y-%m')
    notes = []
    for (month, unit, basis), total in sorted(totals.items()):
        if month == last:
            old = totals.get((prior, unit, basis))
            comp = f'zmiana {total - old:+.2f} {unit} względem {prior}' if old is not None else f'brak danych za {prior}'
            notes.append(f'{last} · {total:.2f} {unit} ({basis}), {comp}')
    return ' / '.join(notes)


def costs(store, p, topic=''):
    items = actions.actions(store, p)
    result = next((x for x in items if x.kind == 'invoice'), None)
    issues = [[r.name, r.label, r.quote] for x in items if x.kind == 'check' for r in x.rows]
    if not result:
        return ([], issues)
    if topic:
        result = actions.invoice_query(store, p, '', result, date.today(), filters=('', topic))
    rows = []
    for r in result.rows:
        ref, value, unit, day, _ = r.values
        rows.append(dict(ref=ref,amount=str(value),unit=unit,basis="brutto / do zapłaty",day=day or "",
                         period=(day or "")[:7],sid=r.sid,file=r.name,idx=r.idx,label=r.label,quote=r.quote))
    by_ref = defaultdict(list)
    for row in rows:
        by_ref[row['ref'].casefold()].append(row)
    confirmed = []
    for group in by_ref.values():
        if len(group) > 1:
            issues.extend(([r['file'], r['label'], 'Powtórzony numer ' + r['ref'] + ' · ' + r['amount'] + ' ' + r['unit']] for r in group))
        else:
            confirmed.extend(group)
    return (confirmed, issues)


def write_report(path, data):
    rows = sorted(data['rows'], key=lambda r: (r['period'], r['day'], r['file'], r['idx']))
    sales_report = data['kind'] == 'sales'
    with workbook(path,in_memory=len(rows)<2000 and len(data.get("issues",()))<2000) as book:
        fm = formats(book)
        money = book.add_format({"num_format":"#,##0.00;[Red]-#,##0.00"})
        pc = book.add_format({'num_format': '0.0%'})
        main = book.add_worksheet('Podsumowanie')
        main.hide_gridlines(2)
        main.write_string(0, 0, data['title'], fm['title'])
        main.write_string(1, 0, data['period'] or 'Wszystkie okresy', fm['note'])
        if sales_report and rows:
            main.write_string(2, 0, summary(rows), fm['note'])
        main.freeze_panes(4, 0)
        cols = ['Miesiąc', 'Waluta', 'Rodzaj kwoty', 'Suma', 'Poprzedni miesiąc', 'Zmiana', 'Zmiana %']
        main.write_row(3, 0, cols)
        main.set_column(0, 2, 23)
        main.set_column(3, 6, 20)
        headers = ['Miesiąc', 'Data', 'Numer', 'Kwota', 'Waluta', 'Rodzaj kwoty', 'Plik', 'Fragment', 'Cytat']
        ws = sheet(book,fm,"Dane",data["title"],"Każda pozycja prowadzi do fragmentu źródła.",headers,
                   [16,16,24,17,13,22,32,42,75],len(rows))
        totals = defaultdict(Decimal)
        for i, r in enumerate(rows, FIRST):
            ws.write_row(i,0,[r["period"] or "Brak daty",r["day"],r.get("ref",""),float(r["amount"]),
                              r["unit"],r["basis"],r["file"],r["label"],r["quote"]])
            if r['day']:
                ws.write_datetime(i, 1, datetime.fromisoformat(r['day']), fm['date'])
            totals[r['period'] or 'Brak daty', r['unit'], r['basis']] += Decimal(r['amount'])
        last = max(FIRST + 1, FIRST + len(rows))
        ranges = {c: f'Dane!${c}${FIRST + 1}:${c}${last}' for c in 'ADEF'}
        index = {}
        series = defaultdict(list)
        for i, (key, value) in enumerate(sorted(totals.items()), FIRST):
            period, unit, basis = key
            row = i + 1
            main.write_row(i, 0, key)
            main.write_formula(i, 3, f"=SUMIFS({ranges['D']},{ranges['A']},A{row},{ranges['E']},B{row},{ranges['F']},C{row})", money, float(value))
            if period != 'Brak daty':
                prev = (date.fromisoformat(period + '-01') - timedelta(days=1)).strftime('%Y-%m')
                prior = (prev, unit, basis)
                if prior in index:
                    j = index[prior] + 1
                    prev_value = totals[prior]
                    main.write_formula(i, 4, f'=D{j}', money, float(prev_value))
                    main.write_formula(i, 5, f'=D{row}-E{row}', money, float(value - prev_value))
                    if prev_value:
                        main.write_formula(i, 6, f'=F{row}/E{row}', pc, float((value - prev_value) / prev_value))
                else:
                    main.write_string(i, 4, 'Brak danych')
                series[unit, basis].append((period, i, value))
            index[key] = i
        if totals:
            main.autofilter(3, 0, 3 + len(totals), 6)
        for n, ((unit, basis), values) in enumerate(sorted(series.items())):
            # One chart per currency and basis. Keep each data series contiguous for Excel.
            first_col = 8 + 2 * n
            if first_col + 1 >= 16384:
                break
            for j, (period, i, value) in enumerate(values):
                main.write_string(j, first_col, period)
                main.write_formula(j, first_col + 1, f'=D{i + 1}', money, float(value))
            chart = book.add_chart({'type': 'column'})
            chart.add_series({"name":unit+" · "+basis,
                              "categories":["Podsumowanie",0,first_col,len(values)-1,first_col],
                              "values":["Podsumowanie",0,first_col+1,len(values)-1,first_col+1]})
            chart.set_title({'name': ('Sprzedaż' if sales_report else 'Koszty') + ' · ' + unit + ' · ' + basis})
            chart.set_legend({'none': True})
            main.set_column(first_col, first_col + 1, None, None, {'hidden': True})
            chart.show_hidden_data()
            main.insert_chart(FIRST + len(totals) + 2 + n * 16, 0, chart, {'x_scale': 0.95, 'y_scale': 0.85})
        if not sales_report:
            months = defaultdict(list)
            for record in rows:
                months[record['period'] or 'Brak daty'].append(record)
            for month, entries in sorted(months.items()):
                part = sheet(book,fm,month,"Koszty · "+month,"Wartości oraz źródła ujęte w zestawieniu.",
                             headers,[16,16,24,17,13,22,32,42,75],len(entries))
                for i, r in enumerate(entries, FIRST):
                    part.write_row(i, 0, [month, r['day'], r['ref'], float(r['amount']), r['unit'], r['basis'], r['file'], r['label'], r['quote']])
                    if r['day']:
                        part.write_datetime(i, 1, datetime.fromisoformat(r['day']), fm['date'])
        check = sheet(book,fm,"Do sprawdzenia","Pozycje do sprawdzenia","Pominięte przy wyliczaniu sum.",
                      ["Plik","Fragment","Powód"],[35,45,75],len(data["issues"]))
        for i, issue in enumerate(data['issues'], FIRST):
            check.write_row(i, 0, issue)


def next_due(cadence, weekday, clock, since):
    t = time.fromisoformat(clock)
    day = since.date()
    if cadence in ('week','fortnight'):
        day += timedelta(days=(weekday - day.weekday()) % 7)
    elif cadence=="month":
        day = day.replace(day=1)
    result = datetime.combine(day, t)
    if result < since:
        if cadence == 'month':
            result = datetime.combine((day + timedelta(days=32)).replace(day=1), t)
        else:
            result += timedelta(days=7 if cadence in ('week','fortnight') else 1)
    return result


def add_rule(store, p, name, kind, cadence, weekday, clock, topic='', now=None):
    if kind not in TITLES or cadence not in {'week','fortnight', 'month', 'day'} or weekday not in range(7):
        raise ValueError('Sprawdź rodzaj raportu i częstotliwość.')
    if not name.strip():
        raise ValueError('Podaj nazwę raportu.')
    due = next_due(cadence, weekday, clock, now or datetime.now())
    with store.db:
        store.db.execute("BEGIN IMMEDIATE")
        if store.db.execute("""SELECT 1 FROM auto_rule WHERE project=? AND kind=? AND cadence=? AND weekday=?
                             AND clock=? AND topic=? AND enabled=1""",(p,kind,cadence,weekday,clock,topic.strip())).fetchone():
            raise ValueError("Harmonogram o tych samych parametrach jest już aktywny.")
        return store.db.execute("""INSERT INTO auto_rule(project,name,kind,cadence,weekday,clock,next_due,topic)
              VALUES(?,?,?,?,?,?,?,?)""",(p,name.strip(),kind,cadence,weekday,clock,due.isoformat(),topic.strip())).lastrowid


def bounds(cadence, day):
    if cadence == 'day':
        return (day - timedelta(days=1), day)
    if cadence in ('week','fortnight'):
        end = day - timedelta(days=day.weekday())
        return (end - timedelta(days=14 if cadence=='fortnight' else 7), end)
    end = day.replace(day=1)
    return ((end - timedelta(days=1)).replace(day=1), end)


def cost_command(prompt):
    s = fold(prompt)
    return bool(re.search('arkusz|excel|wykres', s) and re.search('koszt|faktur|wydatk', s))


def enable_cost(store, p):
    with store.db:
        store.db.execute('INSERT OR REPLACE INTO auto_cost VALUES(?,1)', (p,))


def run(store, p, now=None, stop=lambda: False, scheduled=True):
    now = now or datetime.now()
    refresh_sales(store, p, stop)
    if stop():
        return
    sales_rows, issues = sales_data(store, p)
    previous = store.db.execute("SELECT 1 FROM auto_output WHERE project=? AND kind='sales' AND slot='live'", (p,)).fetchone()
    if sales_rows or issues or previous:
        note = f'Pozycje sprzedaży: {len(sales_rows)}. Do sprawdzenia: {len(issues)}.'
        if sales_rows:
            note += ' ' + summary(sales_rows)
        data = dict(rows=sales_rows, issues=issues, title='Sprzedaż miesiąc po miesiącu', period='', kind='sales')
        publish(store, p, 'sales', 'live', 'Sprzedaz', data, note, write_report)
    if stop():
        return
    if store.db.execute('SELECT 1 FROM auto_cost WHERE project=? AND enabled', (p,)).fetchone():
        rows, check = costs(store, p)
        data = dict(rows=rows, issues=check, title='Arkusz kosztów faktur', period='', kind='cost')
        publish(store, p, 'cost', 'live', 'Koszty', data, f'Faktury: {len(rows)}. Do sprawdzenia: {len(check)}.', write_report)
    if not scheduled:
        return
    for rule in store.db.execute('SELECT * FROM auto_rule WHERE project=? AND enabled ORDER BY id', (p,)).fetchall():
        due = datetime.fromisoformat(rule['next_due'])
        for _ in range(12):
            if due > now or stop():
                break
            start, end = bounds(rule['cadence'], due.date())
            all_rows, check = (sales_rows, list(issues)) if rule['kind'] == 'sales' else costs(store, p, rule['topic'])
            rows = []
            for row in all_rows:
                if row['day']:
                    if start.isoformat() <= row['day'] < end.isoformat():
                        rows.append(row)
                elif rule["cadence"]=="month" and row["period"]==start.strftime("%Y-%m"):
                    rows.append(row)
                elif not row["period"] or start.strftime("%Y-%m")<=row["period"]<=(end-timedelta(days=1)).strftime("%Y-%m"):
                    check.append([row['file'], row['label'], 'Brak dokładnej daty dla wybranego okresu'])
            for failed in store.db.execute("SELECT address,status FROM office_inputs WHERE project=? AND paused=0 AND status LIKE 'Wymaga uwagi%'", (p,)):
                check.append([failed['address'], 'Stan źródła', failed['status']])
            period = f'{start} – {end - timedelta(days=1)}'
            data = dict(rows=rows, issues=check, title=rule['name'], period=period, kind=rule['kind'])
            slot = f"{rule['id']}-{start}"
            publish(store, p, 'rule', slot, 'Raport-' + slot, data, rule['name'] + ' · ' + period, write_report)
            due = due + timedelta(days=14) if rule['cadence']=='fortnight' else next_due(rule['cadence'], rule['weekday'], rule['clock'], due + timedelta(seconds=1))
            with store.db:
                store.db.execute('UPDATE auto_rule SET next_due=? WHERE id=? AND project=?', (due.isoformat(), rule['id'], p))
