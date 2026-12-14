"""Read sales rows from the CSV/XLSX attachments already indexed in local mail."""

from collections import defaultdict
from datetime import date
from decimal import Decimal
import re

from wallfice.domain.language import fold

MONTH_NAMES = ('stycz', 'lut', 'mar', 'kwie', 'maj', 'czerw', 'lip', 'sierp', 'wrzes', 'pazdz', 'listop', 'grudz')
MONEY = re.compile('[-+]?(?:\\d{1,3}(?:[ .]\\d{3})+(?:,\\d{1,2})?|\\d+(?:[.,]\\d{1,2})?)')
UNIT = re.compile('(?<![a-z])(?:pln|zl|eur|usd|gbp)(?![a-z])|€', re.I)


def iso_day(value):
    value = value.strip()
    if re.fullmatch('\\d{2}[./-]\\d{2}[./-]\\d{4}', value):
        value = value[6:10] + '-' + value[3:5] + '-' + value[:2]
    try:
        return date.fromisoformat(value.split('T')[0].split(' ')[0]).isoformat()
    except ValueError:
        return ''


def month_from(text, sent):
    text = fold(text)
    explicit = re.search('(?<!\\d)(20\\d\\d)[./_-](0?[1-9]|1[0-2])(?!\\d)', text)
    if explicit:
        return f'{explicit[1]}-{int(explicit[2]):02}'
    month = next((i for i, stem in enumerate(MONTH_NAMES, 1) if re.search('\\b' + stem, text)), 0)
    if not month:
        return ''
    year = re.search('\\b(20\\d\\d)\\b', text)
    if not year and (not sent):
        return ''
    return f'{(int(year[1]) if year else int(sent[:4]) - (month > int(sent[5:7]))):04}-{month:02}'


def currency(value):
    match = UNIT.search(fold(value))
    if not match:
        return ''
    return {'zl': 'PLN', '€': 'EUR'}.get(match[0].lower(), match[0].upper())


def amount(value):
    raw = UNIT.sub('', fold(value)).strip().replace('\xa0', ' ').replace('\u202f', ' ')
    if not MONEY.fullmatch(raw):
        raise ValueError('niejednoznaczna kwota')
    if ',' in raw:
        raw = raw.replace('.', '')
    elif re.fullmatch(r"\d{1,3}(?:\.\d{3})+",raw):
        raw = raw.replace('.', '')
    return Decimal(raw.replace(' ', '').replace(',', '.'))


def parse(doc):
    parts, meta = (doc['parts'], doc['meta'])
    title = meta.get('subject', '')
    body = next((p['text'][:1500] for p in parts if p['label'] == 'Treść wiadomości'), '')
    if not re.search('sprzed|sales|obrot', fold(title + ' ' + body + ' ' + ' '.join((p['label'] for p in parts[:50])))):
        return None
    groups = defaultdict(list)
    for idx, part in enumerate(parts):
        m = re.fullmatch('(.+\\.(?:csv|xlsx)) · (.+), wiersz (\\d+)', part['label'], re.I)
        if m and part.get('attachment_hash'):
            groups[part['attachment_hash'], m[1], m[2]].append((idx, m[3], part['text']))
    rows, issues = ([], [])
    for (digest, name, sheet), lines in groups.items():
        headers = None
        for idx, nr, text in lines:
            cells = [v.strip() for v in text.split(' | ')]
            norm = [fold(v) for v in cells]
            sums = [j for j, v in enumerate(norm) if re.search('\\b(?:sprzedaz|wartosc|kwota|obrot|revenue|sales|amount|przychod)\\b', v) and 'data' not in v]
            if sums and (headers is None or headers[1] in sums):
                # Prefer gross if separate gross/net values are both supplied. Keep their basis in every total.
                col = next((j for j in sums if 'brutto' in norm[j]), sums[0])
                headers = (norm, col)
                continue
            if not headers:
                continue
            head, col = headers
            if any((re.match('^(?:razem|suma|total|podsumowanie)\\b', v) for v in norm)):
                continue
            def field(names):
                return next((cells[j] for j, h in enumerate(head) if h in names and j < len(cells)), '')
            try:
                if len(cells) > len(head):
                    raise ValueError('liczba pól przekracza liczbę nagłówków')
                raw = cells[col]
                money = amount(raw)
                supplied_unit = field(('waluta', 'currency'))
                unit = currency(supplied_unit or raw + ' ' + head[col])
                stated = {u for u in (currency(supplied_unit), currency(raw), currency(head[col])) if u}
                if len(stated) > 1:
                    raise ValueError('niespójna waluta')
                if not unit:
                    raise ValueError('brak rozpoznanej waluty')
                value = field(('data', 'data sprzedazy', 'date', 'data transakcji', 'dzien'))
                day = iso_day(value)
                if value and (not day):
                    raise ValueError('nieczytelna data')
                period = (day[:7] or month_from(field(("miesiac","okres","month")),meta.get("date",""))
                          or month_from(name + " " + sheet,meta.get("date",""))
                          or month_from(title + " " + body,meta.get("date","")))
                if not period:
                    raise ValueError('brak okresu sprzedaży')
                basis = 'brutto' if 'brutto' in head[col] else 'netto' if 'netto' in head[col] else 'sprzedaż'
                rows.append(dict(period=period,day=day,amount=str(money),unit=unit,basis=basis,
                                 origin=f"{digest}/{sheet}/{nr}",ref=field(("id transakcji","transaction id","id pozycji","id sprzedazy")),
                                 idx=idx,label=parts[idx]["label"],quote=text))
            except (ValueError,IndexError) as exc:
                issues.append([idx, parts[idx]['label'], str(exc)])
        if not headers:
            issues.append([lines[0][0], name + ' · ' + sheet, 'brak nagłówka wartości sprzedaży'])
    for idx, part in enumerate(parts):
        if 'wymaga ręcznego odczytu' in part['text'] or re.fullmatch('.+\\.(?:pdf|txt|docx) · .+', part['label'], re.I):
            if not any((i[1] == part['label'].split(' · ')[0] for i in issues)):
                issues.append([idx, part['label'].split(' · ')[0], 'załącznik do ręcznej weryfikacji'])
    if not rows and (not issues):
        issues.append([0, title, 'brak tabeli sprzedaży w obsługiwanym załączniku'])
    return {'rows': rows, 'issues': issues}
