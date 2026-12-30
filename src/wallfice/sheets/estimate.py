"""Build an editable estimate from explicit project evidence, keeping alternatives separate."""

from collections import defaultdict
from io import BytesIO
import json
import re
from pathlib import Path

from wallfice.domain.language import fold
from wallfice.office.catalog import ACTIVE
from wallfice.office.memory import tokens

CATEGORIES = ('Materiały', 'Robocizna', 'Pozostałe')
NUMBER = '(?:\\d{1,3}(?:[ \\u00a0]\\d{3})+|\\d+)(?:[,.]\\d{1,4})?'
UNITS = 'm[²2³3]|szt\\.?|godz\\.?|godzin(?:a|y)?|h|kg|mb|m|l|kpl\\.?'
CURRENCY = 'PLN|zł|EUR|€|USD|GBP'
CASH = re.compile(f'(?<![\\d.,-])({NUMBER})\\s*({CURRENCY})(?!\\w)', re.I)
QTY = re.compile(f'(?<![\\d.,-])({NUMBER})\\s*({UNITS})(?!\\w)', re.I)
SCHEMA="""
CREATE TABLE IF NOT EXISTS sheet_drafts(id INTEGER PRIMARY KEY,project INTEGER NOT NULL,title TEXT NOT NULL,
    original BLOB NOT NULL,state TEXT NOT NULL DEFAULT '{}',revision INTEGER NOT NULL DEFAULT 0);
CREATE INDEX IF NOT EXISTS sheet_project ON sheet_drafts(project,id);
"""


def decimal_value(text):
    if re.fullmatch(NUMBER, text.strip()):
        return float(text.strip().replace(' ', '').replace('\xa0', '').replace(',', '.'))
    return None


def category(text, fallback='Pozostałe'):
    v = fold(text)
    if re.search('robocizn|uslug|malowan|montaz|demontaz|szpachlow|ukladan|instalacja', v):
        return 'Robocizna'
    if re.search('material|farb|grunt|plytk|gips|klej|przewod', v):
        return 'Materiały'
    return fallback


def unit_code(text):
    m = re.search(CURRENCY, text, re.I)
    return {'ZŁ': 'PLN', '€': 'EUR'}.get(m[0].upper(), m[0].upper()) if m else ''


def basis(text):
    m = re.search('\\b(netto|brutto)\\b', text, re.I)
    return m[1].lower() if m else 'nieokreślona'


def headers(fields):
    out = {}
    for i, raw in enumerate(fields):
        h = fold(raw.strip())
        if re.fullmatch('opis(?: pozycji)?|pozycja|nazwa(?: pozycji| materialu| uslugi| produktu)?|asortyment|produkt|usluga|material|subskrypcja|abonament|licencja|model', h):
            out['name'] = i
        elif re.fullmatch(r"ilosc|liczba|quantity",h):
            out['qty'] = i
        elif re.fullmatch(r"jednostka(?: miary)?|j\.?\s*m\.?|unit",h):
            out['unit'] = i
        elif re.match(r"^(?:cena(?:\s|$)|stawka|unit price)",h):
            out['price'] = i
        elif h.startswith(("kategoria","rodzaj pozycji","grupa")):
            out['cat'] = i
        elif h=="waluta":
            out['currency'] = i
        elif h in ("podstawa","netto/brutto","rodzaj ceny"):
            out['basis'] = i
    return out if 'name' in out and ('price' in out or 'qty' in out) else {}


def parse_parts(parts, info):
    head = {}
    group = ''
    section = 'Pozostałe'
    for idx, part in parts:
        label = part['label']
        table = label.rsplit(', wiersz ', 1)[0] if 'wiersz ' in label else 'tekst'
        if group != table:
            group, head = (table, {})
        for raw in part['text'].splitlines():
            line = raw.strip()
            if not line:
                continue
            if fold(line).strip(': ') in ('materialy', 'robocizna', 'pozostale'):
                section = category(line)
                continue
            fields = [x.strip() for x in line.split('|')]
            h = headers(fields) if len(fields) > 1 else {}
            if h:
                head, labels = (h, fields)
                continue
            if head and len(fields) > 1:
                def get(key):
                    i = head.get(key, len(fields))
                    return fields[i] if i < len(fields) else ''
                name = get('name')
                if not name or re.match('^(razem|suma|łącznie|total)\\b', name, re.I):
                    continue
                q = decimal_value(get('qty'))
                unit = get('unit')
                price_text = get('price')
                cleaned = re.sub('\\b(netto|brutto)\\b', '', price_text, flags=re.I).strip()
                price = CASH.fullmatch(cleaned)
                unit_price = decimal_value(price[1] if price else price_text)
                price_h = labels[head['price']] if 'price' in head else ''
                units = {unit_code(v) for v in (get('currency'), price_text, price_h) if unit_code(v)}
                currency = units.pop() if len(units) == 1 else ''
                base = basis(get('basis') + ' ' + price_text + ' ' + price_h)
                kind = category(get('cat'), section) if get('cat') else category(name, section)
            else:
                qmatch = QTY.search(line)
                prices = list(CASH.finditer(line))
                if not qmatch and (not prices):
                    continue
                ambiguous = bool(re.search('\\d\\s*[-–—]\\s*\\d', line))
                if re.match('^(?:razem|suma|łącznie|vat|kwota|brutto|netto|do zapłaty)\\b', line, re.I):
                    continue
                first = min([m.start() for m in prices] + ([qmatch.start()] if qmatch else []))
                name = line[:first].strip(' •:-–;|\t')
                if len(name) < 2 or len(name) > 240:
                    continue
                q = decimal_value(qmatch[1]) if qmatch else None
                unit = qmatch[2] if qmatch else ''
                price = prices[0] if len(prices) == 1 else None
                currency = unit_code(price[2]) if price else ''
                base = basis(line)
                unit_price = None
                if ambiguous:
                    q = None
                if price and (not ambiguous):
                    unit_marker = re.search(f'(?:/|za\\s+)\\s*({UNITS})(?!\\w)', line[price.end():], re.I)
                    explicit_rate = bool(unit_marker or re.search('[×x*]\\s*$|cena\\s*(?:jedn\\w*\\.?)?\\s*[:=]?\\s*$', line[:price.start()], re.I))
                    if explicit_rate or (not qmatch and ':' in line[:price.start()]):
                        unit_price = decimal_value(price[1])
                        if unit_marker and (not unit):
                            unit = unit_marker[1]
                        if not qmatch and (not explicit_rate):
                            q, unit = (1, 'kpl.')
                kind = category(name, section) if section == 'Pozostałe' else section
            yield dict(name=name,qty=q,unit=unit,price=unit_price,currency=currency,basis=base,
                       category=kind,idx=idx,label=label,quote=line,file=info["name"],digest=info["hash"])


def topic_words(prompt):
    text = re.sub(r"\bz podsumowaniem(?: wydatkow| kosztow)?\b", "", fold(prompt))
    text = re.split('\\b(?:oddziel|podziel|pobierz|zapisz|uwzglednij|z podzialem)\\b', text)[0]
    ignore={"zrob","zrobisz","wez","daj","mi","kosztorys","kosztory","przygotuj","policz","utworz","stworz",
            "poprosze","wykonaj","wycen","wedlug","ofert","oferty","zalacznik","tych","tego","wszystkich",
            "projekt","projekcie","plikow","pliko","podstaw","tym","moim","excel","excelu","arkusz","material","robocizn","prosze"}
    return [w for w in tokens(text) if w not in ignore and (not any((w.startswith(s) for s in ('kosztory', 'projek', 'dokument', 'zalacz', 'ofert', 'podsta', 'plik', 'arkusz'))))]


def gather(store, project, prompt, *, folder="", stop=lambda:False):
    from wallfice.office import guard, scope
    selected=scope.members(store.db,project,folder) if folder else None
    words = topic_words(prompt)
    result = []
    seen = set()
    docs=store.db.execute(f"""SELECT s.id,s.name,s.hash,s.ext,s.meta,s.parts FROM sources s JOIN office_docs d ON d.sid=s.id
          WHERE d.project=? AND {ACTIVE} ORDER BY (s.ext='.eml'),s.id""",(project,))
    for row in docs:
        if stop():
            raise InterruptedError("Anulowano kosztorys.")
        if selected is not None and row['id'] not in selected:
            continue
        if not guard.allows(store,project,row['id'],'document'):
            continue
        parts = json.loads(row['parts'])
        groups = defaultdict(list)
        for i, p in enumerate(parts):
            groups[p.get('attachment_hash') or row['hash']].append((i, p))
        for digest, group in groups.items():
            if digest in seen:
                continue
            text=fold(row["name"]+" "+json.loads(row["meta"]).get("subject","")+" "+
                      " ".join(p["label"]+" "+p["text"] for _,p in group))
            if words and (not all((w in text for w in words))):
                continue
            if not re.search('ofert|wycen|kosztory|cena jedn|robocizn|materialy|stawka', text):
                continue
            rows = list(parse_parts(group, row))
            if rows:
                seen.add(digest)
                for item in rows:
                    item['sid']=row['id']
                result.extend(rows)
    repeats = defaultdict(int)
    for r in result:
        repeats[fold(r['name']), fold(r['unit'])] += 1
    for r in result:
        r['include'] = 'Wybierz' if repeats[fold(r['name']), fold(r['unit'])] > 1 else 'Tak'
    return result


def literal(ws, row, col, value):
    cell = ws.cell(row, col, value)
    if isinstance(value, str):
        cell.data_type = 's'
    return cell


def line_formulas(row):
    return (f'=IF(COUNT(B{row},D{row})=2,ROUND(B{row}*D{row},2),"")',
            f'=IF(A{row}="","",IF(COUNT(B{row},D{row})<2,"Do uzupełnienia",IF(F{row}="","Podaj walutę",IF(H{row}="Tak","Ujęto","Poza sumą"))))')


def subtotal(category, last, row, unspecified=False):
    def region(col):
        return f"'{category}'!${col}$5:${col}${last}"
    def amount(basis):
        return f'SUMIFS({region("E")},{region("F")},$A{row},{region("G")},{basis},{region("H")},"Tak")'
    if unspecified:
        # Blank and explicitly unspecified prices belong to the same group.
        return "=" + amount('"nieokreślona"') + "+" + amount('""')
    return "=" + amount(f"$B{row}")


def add_position(book, category, name, qty, unit, price, currency, base):
    """Expand the worksheet and every affected subtotal as one undoable edit."""
    if category not in CATEGORIES or not name.strip() or (not re.fullmatch('[A-Z]{3}', currency)):
        raise ValueError('Podaj nazwę pozycji i trzyliterową walutę, np. PLN.')
    for value in (qty, price):
        if value.strip() and decimal_value(value) is None:
            raise ValueError('Ilość i cena muszą być liczbami lub pustymi polami.')
    name = name.strip()
    tab = book.sheets[category]
    row = next((i for i in range(5, tab.last_row + 2) if book.raw(category, 'A' + str(i))[1] in (None, '')))
    edits = {}
    for col, value in (('A', name), ('C', unit), ('F', currency), ('G', base), ('H', 'Tak')):
        edits[category, col + str(row)] = ('text', value)
    for col, value in (('B', qty), ('D', price)):
        numeric = decimal_value(value)
        edits[category, col + str(row)] = ('blank', None) if numeric is None else ('number', numeric)
    amount, status = line_formulas(row)
    edits[category, 'E' + str(row)] = ('formula', amount)
    edits[category, 'I' + str(row)] = ('formula', status)
    return (edits, row)


def is_estimate(book):
    summary = "Podsumowanie"
    return (summary in book.sheets and book.raw(summary, "A1")[1] == "Kosztorys projektu"
            and all(name in book.sheets and book.raw(name, "A4")[1] == "Pozycja"
                    and book.raw(name, "H4")[1] == "Wlicz" for name in CATEGORIES))


def summary_updates(book):
    """Add missing groups without replacing notes or user-authored summary formulas."""
    from openpyxl.utils import get_column_letter
    from .book import BLANK
    from .formula import CalcError

    if not is_estimate(book):
        return {}
    name = "Podsumowanie"
    def used_rows(sheet, pattern):
        tab = book.sheets[sheet]
        return {int(addr[1:]) for addr in tab.base.keys() | tab.changes.keys()
                if re.fullmatch(pattern, addr) and int(addr[1:]) >= 5 and book.raw(sheet, addr) != BLANK}

    def label(sheet, address):
        try:
            return str(book.value(sheet, address) or "")
        except CalcError:
            return ""

    desired = {}
    limits = {}
    for category in CATEGORIES:
        rows = used_rows(category, r"A[0-9]+")
        limits[category] = max(5, book.sheets[category].last_row)
        for row in sorted(rows):
            currency = label(category, f"F{row}")
            if currency:
                basis = label(category, f"G{row}") or "nieokreślona"
                desired.setdefault((currency.casefold(), basis.casefold()), (currency.upper(), basis.casefold()))

    edits = {}
    groups = {}
    for row in sorted(used_rows(name, r"A[0-9]+")):
        currency = label(name, f"A{row}")
        if currency:
            basis = label(name, f"B{row}") or "nieokreślona"
            groups[(currency.casefold(), basis.casefold())] = row
    next_row = max(used_rows(name, r"[A-F][0-9]+"), default=4) + 1
    for key, (currency, basis) in desired.items():
        if key in groups:
            continue
        row = next_row
        next_row += 1
        groups[key] = row
        edits[name, f"A{row}"] = ("text", currency)
        if basis:
            edits[name, f"B{row}"] = ("text", basis)
        for col, category in enumerate(CATEGORIES, 3):
            edits[name, get_column_letter(col)+str(row)] = ("formula", subtotal(category, limits[category], row, key[1]=="nieokreślona"))
        edits[name, f"F{row}"] = ("formula", f"=SUM(C{row}:E{row})")

    for (_, basis), row in groups.items():
        for col, category in enumerate(CATEGORIES, 3):
            addr = get_column_letter(col)+str(row)
            kind, formula = book.raw(name, addr)
            if kind != "formula":
                continue
            bound = re.search(r":\$E\$(\d+)", formula)
            if not bound:
                continue
            old = int(bound[1])
            if formula not in (subtotal(category, old, row), subtotal(category, old, row, True)):
                continue
            current = subtotal(category, max(old, limits[category]), row, basis=="nieokreślona")
            if current != formula:
                edits[name, addr] = ("formula", current)
    return edits


def make_estimate(rows, *, opening_category=None, title=None, instruction=None):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter
    book = Workbook()
    summary = book.active
    summary.title = 'Podsumowanie'
    headings = ['Pozycja', 'Ilość', 'J.m.', 'Cena jedn.', 'Wartość', 'Waluta', 'Podstawa', 'Wlicz', 'Stan', 'Dokument', 'Fragment', 'Cytat', 'Id źródła', 'Nr fragmentu']
    limits = {}
    for name in CATEGORIES:
        ws = book.create_sheet(name)
        ws['A1'] = name + ' · kosztorys'
        ws['A2'] = 'Uzupełnij ilość i cenę. W kolumnie Wlicz wpisz Tak lub Nie.'
        ws.append([])
        for j, h in enumerate(headings, 1):
            ws.cell(4, j, h)
        items = [r for r in rows if r['category'] == name]
        for i, r in enumerate(items, 5):
            for j, key in ((1, 'name'), (2, 'qty'), (3, 'unit'), (4, 'price'), (6, 'currency'), (7, 'basis'), (8, 'include'), (10, 'file'), (11, 'label'), (12, 'quote'), (13, 'digest'), (14, 'idx')):
                literal(ws, i, j, r.get(key))
        limits[name] = max(24, len(items) + 14)
        for i in range(5, limits[name] + 1):
            amount, status = line_formulas(i)
            ws.cell(i, 5, amount)
            ws.cell(i, 9, status)
            for j in (4, 5):
                ws.cell(i,j).number_format='#,##0.00'
        for j, w in enumerate((34, 12, 10, 15, 16, 12, 18, 14, 24, 32, 28, 58, 14, 10), 1):
            ws.column_dimensions[get_column_letter(j)].width = w
        ws.column_dimensions['M'].hidden = True
        ws.column_dimensions['N'].hidden = True
        ws.freeze_panes = 'B5'
        ws.auto_filter.ref = f'A4:L{limits[name]}'
    summary['A1'] = 'Kosztorys projektu'
    summary['A2'] = 'Sumy obejmują kompletne pozycje z Wlicz = Tak. Każda waluta i podstawa mają osobny wynik.'
    summary['A3'] = 'Warianty i brakujące dane sprawdź w zakładkach pozycji. Podsumowanie uwzględnia zmiany waluty i rodzaju ceny.'
    summary.append(['Waluta', 'Podstawa', *CATEGORIES, 'Razem'])
    groups = sorted({(r['currency'].upper(), (r.get('basis') or 'nieokreślona').casefold())
                     for r in rows if r['currency']} or {('PLN', 'nieokreślona')})
    for i, (currency, base) in enumerate(groups, 5):
        summary.cell(i, 1, currency)
        summary.cell(i, 2, base)
        for j, name in enumerate(CATEGORIES, 3):
            summary.cell(i,j,subtotal(name,limits[name],i,base.casefold()=='nieokreślona')).number_format='#,##0.00'
        summary.cell(i,6,f"=SUM(C{i}:E{i})").number_format='#,##0.00'
    for j, w in enumerate((18, 23, 21, 21, 20, 19), 1):
        summary.column_dimensions[get_column_letter(j)].width = w
    for ws in book:
        ws.sheet_view.showGridLines = True
        ws['A1'].font = Font(name='Calibri', size=16, bold=True, color='164E63')
        for c in ws[4]:
            c.font = Font(name='Calibri', bold=True, color='FFFFFF')
            c.fill = PatternFill('solid', fgColor='155E75')
    if opening_category:
        ws = book[opening_category]
        book.active = book.index(ws)
        ws["A1"] = title or ws["A1"].value
        ws["A2"] = instruction or ws["A2"].value
    for sheet in book:
        # Keep each line with its price and source. Long estimates may use
        # more rows of paper, but never split a single line across sheets.
        sheet.sheet_properties.pageSetUpPr.fitToPage = True
        sheet.page_setup.orientation = sheet.ORIENTATION_LANDSCAPE
        sheet.page_setup.paperSize = sheet.PAPERSIZE_A4 if sheet is summary else sheet.PAPERSIZE_A3
        sheet.page_setup.fitToWidth = 1
        sheet.page_setup.fitToHeight = 0
        sheet.page_margins.left = sheet.page_margins.right = 0.32
        sheet.print_title_rows = '1:4'
        if sheet is not summary:
            for row in sheet.iter_rows(min_row=5, max_col=12):
                if row[0].value:
                    sheet.row_dimensions[row[0].row].height = 42
                    for col in (0,8,9,10,11):
                        row[col].alignment = Alignment(wrap_text=True, vertical="center")
        sheet.merge_cells("A1:F1")
        sheet.merge_cells("A2:F2")
        sheet.row_dimensions[1].height = 25
        sheet.row_dimensions[2].height = 34
        sheet["A2"].alignment = Alignment(wrap_text=True, vertical="center")
    out = BytesIO()
    book.save(out)
    return out.getvalue()
