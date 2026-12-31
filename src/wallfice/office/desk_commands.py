"""Create editable project documents from natural-language requests and indexed evidence."""
from collections import Counter
from dataclasses import dataclass
from datetime import date
from io import BytesIO
from itertools import islice
import json
import re


from wallfice.domain.language import fold
from . import scope
from wallfice.domain.offers import value_of
from wallfice.editors.files import DocumentDraft, LIMIT
from wallfice.office import catalog, maildesk, project_facts
from wallfice.sheets.estimate import make_estimate
from wallfice.sheets.workspace import Draft

COUNT = re.compile(r"(?<![\d.,-])(\d+(?:[ \t]+\d+)*(?:[,.]\d+)?)\s*(palet(?:a|y|e)?|szt(?:uk(?:i|a)?)?\.?|kg|m[²2³3]?|godzin(?:a|y)?|h|l)\b")
SUBJECT_END = re.compile(r"\s+(?:na podstawie|wedlug|korzystajac|na bazie|z (?:folderu|ofert|plikow|projektu)|w (?:naszym |moim )?(?:excelu|exelu|arkuszu|wordzie))\b.*")
STOP_WORDS = set("wez mi dla na w z ze o do i a moim naszym excelu exelu excel arkuszu wordzie plikow plikach pliki projektu projekcie wszystkiego wszystkich calego dokumentow danych folderu folderow plikach dokumentach temat tematow tematykę dostepnych wszystkiego ofert oferty tych prosze oraz porownanie zestawienie tabelke tabele".split())


@dataclass(frozen=True)
class Plan:
    kind: str
    topic: str = ""
    quantity: float = 0
    unit: str = ""
    folder: str = ""
    private: bool = False
    public: bool = False
    recipient: str = ""
    quoted: str = ""


def unit(value):
    text = fold(value).strip(". ")
    if text.startswith("palet"):
        return "paleta"
    if text.startswith("szt"):
        return "szt."
    if text.startswith("godz") or text == "h":
        return "h"
    return text


RATE=re.compile(r'(?<!\w)(?:po|x|×|\*|cena(?: jednostkowa)?\s*[:=]?)\s*(\d{1,6}(?:[.,]\d{1,2})?)\s*(zł|zl|pln)\b(?:\s*(?:/\s*|za )(szt\.?|kg|m[²2³3]?|l|h))?',re.I)
AMOUNT=re.compile(COUNT.pattern,re.I)


def positions(prompt):
    """Parse only literal quantity + unit + description + explicit unit price in PLN."""
    from wallfice.sheets import estimate
    text=prompt.replace('\xa0',' ').strip()
    q=fold(text)
    if not re.search(r'\b(?:kosztorys\w*|wycen\w*|policz|oblicz)\b',q) or re.search(
            r'\b(?:nie|lub|albo|rab[a-z]*|eur|usd|vat|minus|bez|gdyby|cena calkowita|razem|zamiast|wyslij|nadpisz|usun)\b|[-–−]\s*\d|\d\s*(?:do|[-–])\s*\d|[%€$]',q):
        return []
    if 'netto' in q and 'brutto' in q:return []
    matches=list(AMOUNT.finditer(text))
    if not 1<=len(matches)<=100:return []
    prefix=text[:matches[0].start()]
    if re.search(r'\d',prefix):return []
    rows=[]
    # Carry a label only when the previous item has already been fully accounted for.
    lead=re.sub(r'^.*?\b(?:kosztorys\w*|wyce[nń]\w*|policz|oblicz)\b\s*(?:dla\s+)?','',prefix,flags=re.I).strip(' .,:–-')
    for i,m in enumerate(matches):
        if not re.fullmatch(r'(?:\d{1,6}|\d{1,3} \d{3})(?:[,.]\d{1,3})?',m[1]):return []
        qty=m[1].replace(' ','').replace(',','.')
        if float(qty)<=0:return []
        part=text[m.end():matches[i+1].start() if i+1<len(matches) else None].strip(' .,\t\n;:')
        part=re.sub(r'(?:^|\s)(?:i|oraz|plus)$','',part,flags=re.I).strip()
        price=RATE.search(part)
        if not price:return []
        if price[3]:
            # Never multiply a square-metre count by an hourly price.
            def canonical(raw):
                return unit(raw).replace('²','2').replace('³','3')
            if canonical(price[3]) != canonical(m[2]):return []
        after=part[:price.start()].strip(' .,:–-')
        if after and lead and i>0:return []
        name=after or lead
        if not name or len(name)>100 or re.search(r'[=+@*/]|\d\s*(?:zł|zl|PLN)',name,re.I):return []
        tail=re.sub(r'^\s*(?:netto|brutto)\b','',part[price.end():],flags=re.I)
        lead=''
        if tail.strip(' .,;\n'):
            # Both "20 m² paneli po 40 zł" and "panele 20 m² po 40 zł" are valid.
            if i==len(matches)-1:return []
            extra=re.fullmatch(r'(?:\s*[,;\n]\s*(?:(?:i|oraz|plus)\s+)?|\s+(?:i|oraz|plus)\s+)(.+)',tail,re.I)
            if not extra:return []
            lead=extra[1].strip(' .,:–-')
            if not lead or re.search(r'\d|\b(?:od|do|po|cena|koszt|stawka|netto|brutto|zaliczka|dolicz)\b',lead,re.I):return []
        rows.append((name,qty,unit(m[2]),price[1].replace(',','.'),estimate.category(name)))
    return rows


def specified(prompt):
    from . import project_pack as pack
    rows=positions(prompt)
    if not rows:raise ValueError('Sprawdź każdą ilość i cenę jednostkową.')
    entries=pack.items(rows)
    basis='netto' if 'netto' in prompt.lower() else 'brutto'
    return pack.spreadsheet(entries,basis), f'Z polecenia · {len(entries)} poz. · {pack.cash(sum(x.cost for x in entries))} zł {basis}. Zmień ilość lub stawkę w arkuszu.'


def plan(prompt):
    from dataclasses import replace
    text, folder = scope.split_folder(fold(prompt.strip()).rstrip(" .!?"))
    rows=positions(prompt) if not folder else []
    if rows:
        return Plan("estimate", rows[0][0],float(rows[0][1]),rows[0][2],quoted=prompt)
    result = parse_request(text)
    if folder and result and result.kind in ("report", "compare", "estimate"):
        return replace(result, folder=folder)
    if folder and result and result.kind == "organize":
        return Plan("scope_required")
    return result


def parse_request(prompt):
    text = fold(prompt.strip()).rstrip(" .!?")
    if not text or re.search(r"\b(?:nie|gdyby|gdybys)\b", text) or re.match(r"^(?:gdzie|znajdz|odszukaj|wyszukaj|jak|czy)\b", text):
        return None
    if re.fullmatch(r"(?:(?:wez|mi|prosze|sam)\s+)*(?:poukladaj|uporzadkuj|posortuj|pogrupuj|ukladaj)\s+(?:(?:mi|moje|nasze|te|wszystkie|sam|automatycznie)\s+)*(?:pliki|dokumenty)(?:\s+(?:automatycznie|sam|w folderze))*", text):
        return Plan("organize", "auto" if "automatycznie" in text or text.startswith("ukladaj ") else "")
    if re.fullmatch(r"(?:otworz|pokaz|wyswietl)\s+(?:mi\s+)?(?:kalendarz|terminy)(?:\s+projektu)?", text):
        return Plan("calendar")
    if re.search(r"\b(?:kosztorys\w*|ofert[ea]|wycen\w*|policz|oblicz|ile (?:bedzie )?koszt\w*)\b", text):
        if re.search(r"[-–−]\s*\d+(?:[,.]\d+)?\s*(?:palet\w*|szt\w*|kg|m[²2³3]?|godzin\w*|h|l)\b",text):
            return Plan("ambiguous")
        matches = list(COUNT.finditer(text))
        if matches:
            if len(matches) != 1 or re.search(r"\d\s*(?:-|–|lub|do)\s*\d|-\s*\d", text):
                return Plan("ambiguous")
            m = matches[0]
            if not re.fullmatch(r"(?:\d+|\d{1,3}(?:[ \t]\d{3})+)(?:[,.]\d+)?", m[1]):
                return Plan("ambiguous")
            qty = float("".join(m[1].split()).replace(",", "."))
            if not 0 < qty <= 10**9 or unit(m[2]) == "paleta" and not qty.is_integer():
                return Plan("ambiguous")
            topic = SUBJECT_END.sub("", " "+text[m.end():]).strip()
            return Plan("estimate", topic, qty, unit(m[2]))
    if (m := re.search(r"\b(?:tabel\w*\s+porownawcz\w*|porownanie|zestawienie\s+porownawcz\w*|porownaj)\b", text)):
        return Plan("compare", SUBJECT_END.sub("", " "+text[m.end():]).strip())
    if (m := re.search(r"\b(?:raport|sprawozdanie|podsumowanie)\b", text)):
        if not re.search(r"\b(?:co tydzien|co miesiac|w poniedzial|zawsze|poprzedni tydzien|tygodniow\w*|miesieczn\w*)\b", text):
            return Plan("report", SUBJECT_END.sub("", " "+text[m.end():]).strip())
    return None


def terms(topic):
    groups = []
    for phrase in re.split(r"\s+(?:i|oraz|lub)\s+", fold(topic)):
        group = []
        for w in re.findall(r"[a-z0-9]+", phrase):
            if w not in STOP_WORDS and len(w) >= 2:
                group.append(next((s for s in ("palet", "licenc", "subskr", "faktur", "ofert") if w.startswith(s)), w[:6]))
        if group:
            groups.append(group)
    return groups


def matches(groups, text):
    hay = fold(text)
    return not groups or any(all(w in hay for w in group) for group in groups)


def sources(store, p, stop, folder="", *, ids=None):
    from .guard import allows
    selected = ids if ids is not None else scope.members(store.db, p, folder)
    sql = f"""SELECT s.id,s.name,s.hash,s.parts,f.facts,d.signals FROM office_docs d
        JOIN sources s ON s.id=d.sid JOIN project_facts f ON f.sid=d.sid
        WHERE d.project=? AND {catalog.ACTIVE} ORDER BY (s.ext='.eml'),s.id"""
    args = (p,)
    if selected is not None and 0 < len(selected) <= 500:
        marks = ",".join("?" for _ in selected)
        sql = sql.replace("ORDER BY", f"AND s.id IN ({marks}) ORDER BY")
        args = (p,*selected)
    for row in store.db.execute(sql, args):
        if stop():
            raise InterruptedError("Anulowano polecenie.")
        if selected is not None and row["id"] not in selected:
            continue
        if not allows(store,p,row["id"],"document"):continue
        parts = json.loads(row["parts"])
        facts = json.loads(row["facts"])
        for f in facts:
            if "quote" not in f:
                f["quote"] = parts[f["idx"]]["text"]
        yield dict(row, parts=parts, facts=facts, signals=json.loads(row["signals"]))


def estimate_rows(docs, request):
    rows = []
    seen = set()
    words = terms(request.topic)
    for doc in docs:
        for fact in doc["facts"]:
            if fact["kind"] != "price" or unit(fact["unit"]) != request.unit or fact["period"]:
                continue
            if not matches(words, " ".join((fact["name"], fact["quote"], doc["name"]))):
                continue
            identity = (fact["origin"], fact["name"], fact["quote"], fact["price"], fact["currency"])
            if identity in seen:
                continue
            seen.add(identity)
            rows.append(dict(name=fact["name"], qty=request.quantity, unit=request.unit, price=fact["price"],
                             currency=fact["currency"], basis=fact["basis"], category="Materiały",
                             file=doc["name"], label=doc["parts"][fact["idx"]]["label"], quote=fact["quote"],
                             digest=doc["hash"], idx=fact["idx"]))
    if not rows:
        raise ValueError(f"Brak potwierdzonej ceny jednostkowej ({request.unit}) w odczytanych ofertach projektu. "
                         "Dodaj cennik z walutą i jednostką, np. „Cena za paletę: 80 PLN netto”, i ponów polecenie.")
    for row in rows:
        row["include"] = "Tak" if len(rows) == 1 else "Wybierz"
    return rows


def estimates(docs, request):
    rows = estimate_rows(docs, request)
    label = f"{request.quantity:g} {request.unit}"
    if request.unit == "paleta" and request.quantity != 1:
        n = int(request.quantity)
        label = f"{n} " + ("palety" if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14 else "palet")
    note = ("Wpisz Tak w kolumnie Wlicz przy wybranej ofercie. Kwota każdego wariantu jest w kolumnie Wartość."
            if len(rows) > 1 else "Wartość jest iloczynem ilości z polecenia i stawki ze źródła.")
    title = "Kosztorys · " + label + (" · " + request.folder if request.folder else "")
    return title, make_estimate(rows, opening_category="Materiały", title=title, instruction=note)


def style_table(sheet, widths):
    from openpyxl.styles import Font, PatternFill
    from openpyxl.utils import get_column_letter
    sheet.freeze_panes = "B2"
    sheet.auto_filter.ref = sheet.dimensions
    for cell in sheet[1]:
        cell.font = Font(name="Calibri", bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="226448")
    for j, width in enumerate(widths, 1):
        sheet.column_dimensions[get_column_letter(j)].width = width


def append_row(ws, values, *, money_column=None):
    from openpyxl.cell import Cell
    cells = []
    for col, value in enumerate(values, 1):
        cell = Cell(ws, value=value)
        if isinstance(value, str):
            cell.data_type = "s"
        if col == money_column:
            cell.number_format = "#,##0.00"
        cells.append(cell)
    ws.append(cells)


def comparison_sheet(store, p, docs, request):
    from openpyxl import Workbook
    book = Workbook()
    prices = book.active
    prices.title = "Porównanie"
    prices.append(["Pozycja", "Dostawca / dokument", "Cena", "Waluta", "Netto / brutto", "Jednostka",
                   "Okres", "Stanowiska", "Źródło", "Miejsce", "Cytat", "Ręczna korekta"])
    detail = book.create_sheet("Parametry")
    detail.append(["Dokument", "Pozycja", "Parametr", "Wartość", "Miejsce", "Cytat"])
    chosen = {r["sid"]: r for r in store.rows(p)}
    active_codes = {r["key"] for r in chosen.values() if store.db.execute(
        f"SELECT 1 FROM office_docs d WHERE sid=? AND project=? AND {catalog.ACTIVE}", (r["sid"], p)).fetchone()}
    words = terms(request.topic)
    seen = set()
    fields = {}
    for doc in docs:
        name, parts = doc["name"], doc["parts"]
        if not matches(words, name+" "+" ".join(p["text"] for p in parts)):
            continue
        def put_price(values):
            append_row(prices, values, money_column=3)
        def put_field(label, key, value, quote, subject=None):
            append_row(detail, [name, subject, key, value, label, quote])
            fields.setdefault(key.casefold(), [key, {}])[1].setdefault((doc["id"], (subject+" · "+name) if subject else name), []).append(str(value))
        row = chosen.get(doc["id"])
        if row:
            put_price([row["key"], row["supplier"], float(row["price"]) if row.get("price") is not None else None,
                       value_of(row, "currency"), value_of(row, "tax"), value_of(row, "scope"), row["period"],
                       row.get("seats"), name, parts[row["idx"]]["label"], row["quote"], ", ".join(row["locked"])])
        for f in doc["facts"]:
            place = parts[f["idx"]]["label"]
            if f["kind"] == "price":
                if row and f["quote"] == row["quote"]:
                    continue
                # An imported offer with a superseding project record is historical.
                if any(s["kind"] == "offer" and s["quote"] == f["quote"] and
                       s["key"] in active_codes for s in doc["signals"]):
                    continue
                ident = (f["origin"], f["name"], f["quote"])
                if ident not in seen:
                    seen.add(ident)
                    put_price([f["name"], name, f["price"], f["currency"], f["basis"], f["unit"], f["period"],
                               None, name, place, f["quote"]])
            else:
                put_field(place, f["name"], f["value"], f["quote"], f.get("subject"))
        for sig in doc["signals"]:
            if sig["kind"] == "renew":
                put_field(sig["label"], sig["key"], sig["date"], sig["quote"])
        if not doc["facts"] and not row and not doc["signals"]:
            for note in maildesk.notes(store, doc["id"]):
                put_field(parts[note["part"]]["label"], note["kind"].capitalize(), note["quote"], note["quote"])
    if prices.max_row == detail.max_row == 1:
        raise ValueError("Brak pasujących cen lub parametrów. Dodaj do projektu oferty, cennik lub dokumenty z opisanymi parametrami.")
    if detail.max_row > 1:
        style_table(detail, [34, 30, 30, 42, 24, 72])
        # Comparison matrix, with one column per source and full evidence on the adjacent sheet.
        named = list(dict.fromkeys(source for _, mapping in fields.values() for source in mapping))
        if len(named) <= 255:
            matrix = book.create_sheet("Zestawienie cech")
            matrix.append(["Cecha", *[n for _, n in named]])
            for key, mapping in fields.values():
                append_row(matrix, [key, *[" / ".join(dict.fromkeys(mapping.get(s, []))) for s in named]])
            style_table(matrix, [35]+[30]*len(named))
    else:
        book.remove(detail)
    if prices.max_row>2:
        warnings=[]
        for column,message in ((4,"Różne waluty. Podaj kurs i dzień przeliczenia."),(5,"Cena netto i brutto. Uzupełnij stawkę VAT."),
                (6,"Różne jednostki. Ustal liczbę sztuk w opakowaniu."),(7,"Sprawdź, jaki okres obejmuje cena.")):
            if len({prices.cell(i,column).value for i in range(2,prices.max_row+1)})>1:warnings.append(message)
        if warnings:
            issues=book.create_sheet("Sprawdź porównywalność")
            issues.append(["Nie wybrano zwycięzcy"])
            for warning in warnings:issues.append([warning])
            style_table(issues,[78])
    if prices.max_row > 1:
        style_table(prices, [33, 30, 15, 11, 18, 14, 14, 14, 34, 25, 72, 22])
    else:
        book.remove(prices)
        if "Zestawienie cech" in book.sheetnames:
            book.active = book.index(book["Zestawienie cech"])
    data = BytesIO()
    book.save(data)
    return "Tabela porównawcza", data.getvalue()


def report(store, p, docs, request, project_name):
    from docx import Document
    from docx.shared import Pt
    doc = Document()
    doc.styles["Normal"].font.size = Pt(11)
    doc.add_heading("Raport projektu", 0)
    if request.folder:
        doc.add_paragraph("Zakres · " + request.folder)
    doc.add_paragraph(f"{project_name}  ·  {date.today():%d.%m.%Y}", style="Subtitle")
    summary = doc.add_paragraph()
    next_event = doc.add_paragraph()
    highlights = []
    count = 0
    amounts = Counter()
    cited = set()
    words = terms(request.topic)
    reminders = store.reminders(p)
    amended = {r["sid"]: r for r in store.rows(p) if r.get("locked")}
    for src in docs:
        parts = src["parts"]
        if not matches(words, src["name"]+" "+" ".join(part["text"] for part in parts)):
            continue
        count += 1
        cited.add(src["id"])
        if count == 1:
            doc.add_heading("Ustalenia według dokumentów", 1)
        doc.add_heading(src["name"], 2)
        quotes = {}
        row = amended.get(src["id"])
        if row:
            from wallfice.domain.offers import LABELS, FIELDS, display
            labels = dict(zip(FIELDS, LABELS))
            correction = ", ".join(f"{labels.get(field,field)}: {display(row,field)}" for field in row["locked"])
            doc.add_paragraph("Ręczna korekta w tabeli projektu · " + correction)
        for note in maildesk.notes(store, src["id"]):
            quotes.setdefault((note["part"], note["quote"]), note["kind"].capitalize())
        for sig in src["signals"]:
            quotes.setdefault((sig["idx"], sig["quote"]), sig["key"])
        for f in src["facts"]:
            quotes.setdefault((f["idx"], f["quote"]), f["name"])
            if f["kind"] == "price":
                amounts[f["currency"]] += 1
        key_point = next((s for s in src["signals"] if s["kind"] in ("invoice", "offer", "renew")), None)
        if key_point is None:
            key_point = next((f for f in src["facts"] if f["kind"] == "price"), None)
        if key_point and len(highlights) < 6:
            i = key_point["idx"]
            highlights.append((key_point["quote"], src["name"], parts[i]["label"]))
        if not quotes:
            for i, part in enumerate(parts):
                excerpt = next((line.strip()[:360] for line in part["text"].splitlines() if line.strip()), "")
                if excerpt:
                    quotes[i, excerpt] = "Fragment"
                if len(quotes) == 3:
                    break
        for (i, q), k in islice(quotes.items(), 12):
            par = doc.add_paragraph()
            par.add_run(k+" · ").bold = True
            par.add_run(q)
            par.add_run("  ["+parts[i]["label"]+"]").italic = True
        if len(quotes) > 12:
            doc.add_paragraph(f"Pokazano 12 z {len(quotes)} odczytanych zapisów tego dokumentu.")
        if not quotes:
            doc.add_paragraph("Brak odczytanego tekstu.")
    if not count:
        raise ValueError("Brak pasujących dokumentów w projekcie. Dodaj folder i poczekaj na odczyt źródeł.")
    deadlines = [r for r in reminders if r["source"] in cited or (not request.folder and not words and r["source"] is None)]
    summary.add_run(f"Dokumenty objęte raportem: {count}. Wpisy w kalendarzu: {len(deadlines)}.").bold = True
    upcoming = [r for r in deadlines if r["day"] >= date.today().isoformat()]
    if upcoming:
        next_event.add_run("Najbliższy termin: ").bold = True
        next_event.add_run(upcoming[0]["day"] + " · " + upcoming[0]["title"])
    if highlights:
        heading = doc.add_heading("W skrócie", 1)
        next_event._p.addnext(heading._p)
        previous = heading._p
        for quote, name, place in highlights:
            point = doc.add_paragraph()
            point.add_run(quote)
            point.add_run(f"  [{name} · {place}]").italic = True
            previous.addnext(point._p)
            previous = point._p
    if amounts:
        summary.add_run(" Odczytane stawki według waluty: "+", ".join(f"{c} ({n})" for c,n in sorted(amounts.items()))+".")
    if deadlines:
        doc.add_heading("Kalendarz", 1)
        for r in deadlines:
            par = doc.add_paragraph()
            par.add_run(r["day"]+"  ").bold = True
            par.add_run(r["title"])
            if r["part"]:
                par.add_run(f"  [{r['part']}]").italic = True
    out = BytesIO()
    doc.save(out)
    return "Raport · "+project_name, out.getvalue()


def restricted(docs,request):
    # Rebuild from typed fields only. Never copy free text, metadata or source names.
    data=list(docs)
    if not data:raise ValueError("Brak dostępnych dokumentów w wybranym zakresie.")
    if request.public and not (request.recipient or request.folder) and len(data)>1:
        raise ValueError("Podaj nazwę klienta lub wskaż jeden folder. Wstrzymano przygotowanie kopii z wielu źródeł.")
    rows=[f"Przejrzane dokumenty · {len(data)}"]
    dates=set()
    for doc in data:
        for part in doc["parts"]:
            for d,m,y in re.findall(r"(?<!\d)(\d{1,2})[./](\d{1,2})[./](20\d\d)(?!\d)",part["text"]):
                try:dates.add(date(int(y),int(m),int(d)))
                except ValueError:pass
    rows.extend(f"Data do potwierdzenia · {day:%d.%m.%Y}" for day in sorted(dates))
    rows.append("Przed realizacją potwierdź zakres i terminy z odbiorcą.")
    return rows

def create(store, project, request, stop=lambda: False):
    if request.quoted:
        if stop():raise InterruptedError('Zatrzymano kosztorys.')
        data,_=specified(request.quoted)
        return "xlsx",Draft.create(store,project,'Kosztorys',data).id
    if request.kind == "project_estimate":
        from wallfice.sheets.workspace import estimate_draft
        draft,_=estimate_draft(store,project,request.topic,require_rows=True,folder=request.folder,stop=stop)
        return "xlsx",draft.id
    if request.kind == "scope_required":
        raise ValueError("Wybierz folder w oknie „Uporządkuj pliki”.")
    if request.kind == "ambiguous":
        raise ValueError("Podaj jedną dodatnią ilość oraz jednostkę, np. „wyceń 10 palet”.")
    while project_facts.backfill(store, project, stop):
        pass
    with store.db:
        store.db.execute("BEGIN")
        used=set()
        ids=None
        if request.recipient:
            contacts=[r["code"] for r in store.db.execute("SELECT code,name FROM hub_contact WHERE project=?",(project,)) if fold(r["name"])==fold(request.recipient)]
            if len(contacts)>1:raise ValueError("Kilka firm ma taką nazwę. Wskaż konkretny folder zamiast nazwy.")
            if contacts:
                ids={r[0] for r in store.db.execute("SELECT sid FROM hub_binding WHERE project=? AND code=?",(project,contacts[0]))}
            if not ids:ids=scope.members(store.db,project,request.recipient)
            if request.folder:ids &= scope.members(store.db,project,request.folder)
            if not ids:raise ValueError("Folder nie odpowiada odbiorcy. Sprawdź źródła klienta.")
        def tracked():
            for doc in sources(store, project, stop, request.folder,ids=ids):
                used.add(doc["id"])
                yield doc
        docs=tracked()
        if request.kind == "estimate":
            title, data = estimates(docs, request)
        elif request.kind == "compare":
            title, data = comparison_sheet(store, project, docs, request)
        elif request.kind in ("report","presentation") and (request.private or request.public):
            title="Podsumowanie ustaleń"
            lines=restricted(docs,request)
            if request.kind=="presentation":
                from .studio import slides
                data=slides(title,"# Zakres i terminy\n"+"\n".join(lines))
            else:
                from docx import Document
                doc=Document()
                doc.add_heading(title,0)
                for line in lines:doc.add_paragraph(line)
                out=BytesIO()
                doc.save(out)
                data=out.getvalue()
        elif request.kind == "presentation":
            from .decks import from_sources
            title="Przegląd projektu"
            data=from_sources(title,docs)
        elif request.kind == "report":
            name = store.db.execute("SELECT name FROM projects WHERE id=?", (project,)).fetchone()[0]
            title, data = report(store, project, docs, request, name)
        else:
            raise ValueError("Nieznany typ dokumentu.")
    if stop():
        raise InterruptedError("Anulowano polecenie.")
    if len(data) > LIMIT:
        raise ValueError("Wynik przekracza 64 MB. Zawęź temat polecenia.")
    from . import guard
    if any(not guard.allows(store,project,sid,"document") for sid in used):
        raise ValueError("Dostęp do źródeł zmieniono. Wykonaj polecenie ponownie.")
    kind={"presentation":"pptx","report":"docx"}.get(request.kind,"xlsx")
    if kind=="xlsx":draft=Draft.create(store,project,title,data)
    else:draft=DocumentDraft(store,project,kind,title,data)
    with store.db:guard.link(store.db,project,kind,draft.id,used)
    return kind,draft.id


def interpret(prompt, model):
    """The model may select a document template. Only the user's text supplies the scope."""
    schema = {"type": "object", "properties": {
        "kind": {"type": "string", "enum": ["compare", "report", "other"]},
        "topic": {"type": "string"}}, "required": ["kind", "topic"], "additionalProperties": False}
    answer = model.ask(
        "Rozpoznaj polecenie użytkownika. Jeśli chce utworzyć tabelę porównawczą, wybierz compare. "
        "Jeśli chce otrzymać dokument z raportem, wybierz report. Dla pytań, wyszukiwania, kosztorysów, "
        "zmian w plikach i innych czynności wybierz other. Topic to krótki dosłowny fragment polecenia "
        "określający temat, pusty dla całego projektu. Nie dopisuj faktów.",
        {"polecenie": prompt[:3000]}, schema, 100)
    kind, topic = answer.get("kind"), answer.get("topic")
    if kind in ("report", "compare") and isinstance(topic, str) and len(topic) <= 120 and fold(topic) in fold(prompt):
        _, folder = scope.split_folder(fold(prompt))
        return Plan(kind, fold(topic) if not folder else "", folder=folder)
