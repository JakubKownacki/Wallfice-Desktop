"""Generate local, editable deliverables from one reviewed project description."""
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from html import escape
from io import BytesIO
from pathlib import Path
import re
from . import decks
from ..sheets import estimate
from ..sheets.book import Book

FORMATS = {"pptx": "Prezentacja", "xlsx": "Kosztorys", "html": "Strona www",
           "docx": "Dokument", "pdf": "PDF"}


def cash(value):
    return f"{value:,.2f}".replace(",", " ").replace(".", ",")


def numeric(value, places):
    raw = str(value).strip().replace("\xa0", " ").replace(",", ".")
    if not re.fullmatch(r"(?:[0-9]{1,6}|[0-9]{1,3} [0-9]{3})(?:\.[0-9]{1," + str(places) + "})?", raw):
        raise ValueError(f"Wpisz liczbę od 0 do 999 999 z maksymalnie {places} miejscami po przecinku.")
    return Decimal(raw.replace(" ", ""))


def plain(text, limit):
    value = str(text).strip()
    if not value or len(value) > limit or any(ord(c) < 32 for c in value):
        raise ValueError(f"Wypełnij pole zwykłym tekstem do {limit} znaków.")
    return value


@dataclass(frozen=True)
class Item:
    name: str
    qty: Decimal
    unit: str
    price: Decimal
    category: str

    @property
    def cost(self):
        return (self.qty * self.price).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    @property
    def factors(self):
        return f"{str(self.qty).replace('.', ',')} {self.unit} × {cash(self.price)} zł"


def items(rows):
    result = []
    for index, (name, qty, unit, price, category) in enumerate(rows, 1):
        try:
            if category not in estimate.CATEGORIES:
                raise ValueError("Sprawdź kategorię.")
            item = Item(plain(name, 100), numeric(qty, 3), plain(unit, 15), numeric(price, 2), category)
            if not item.qty:
                raise ValueError("Ilość musi być większa od zera.")
            if item.cost > Decimal("999999999.99") or len(result) >= 100:
                raise ValueError("Użyj maksymalnie 100 pozycji do 999 999 999,99 zł każda.")
            result.append(item)
        except ValueError as exc:
            raise ValueError(f"Wiersz {index}. {exc}") from exc
    return result


def from_book(book):
    """Only import an unambiguous single PLN group, with no changed totals."""
    if not estimate.is_estimate(book):
        raise ValueError("Otwórz kosztorys utworzony przez Wallfice.")
    rows, bases = [], set()
    for category in estimate.CATEGORIES:
        sheet = book.sheets[category]
        indices = sorted({int(k[1:]) for k in sheet.base.keys() | sheet.changes.keys()
                          if re.fullmatch("[ABCDFGH][0-9]+", k) and int(k[1:]) >= 5})
        for i in indices:
            cells = [book.raw(category, col + str(i)) for col in "ABCDFGH"]
            name, qty, unit, price, currency, basis, use = [v for k, v in cells]
            if all(v in (None, "") for k, v in cells) or use == "Nie":
                continue
            if (use != "Tak" or not name or not unit or currency != "PLN" or
                    basis not in ("netto", "brutto") or any(k == "formula" for k, v in cells)):
                raise ValueError(f"{category}, wiersz {i}. Wybierz Tak lub Nie i sprawdź nazwę, "
                                 "jednostkę, PLN oraz netto lub brutto. Użyj wartości bez formuł.")
            if book.raw(category, f"E{i}") != ("formula", estimate.line_formulas(i)[0]):
                raise ValueError(f"{category}, wiersz {i}. Zmieniono formułę kwoty. Sprawdź kosztorys.")
            bases.add(basis)
            rows.append((name, qty, unit, price, category))
    if not rows or len(bases) != 1:
        raise ValueError("Wybierz w arkuszu pozycje w PLN z jedną podstawą ceny, netto albo brutto.")
    basis = bases.pop()
    result = items(rows)
    tab = "Podsumowanie"
    indices = sorted({int(k[1:]) for k in book.sheets[tab].base.keys() | book.sheets[tab].changes.keys()
                      if re.fullmatch("A[0-9]+", k) and int(k[1:]) >= 5})
    matches = [i for i in indices if book.raw(tab, f"A{i}")[1] == "PLN" and book.raw(tab, f"B{i}")[1] == basis]
    if len(matches) != 1 or not same_total(book, matches[0], result):
        raise ValueError("Suma pozycji nie zgadza się z podsumowaniem. Sprawdź formuły i walutę.")
    return rows, basis


def same_total(book, index, entries):
    from ..sheets.formula import CalcError
    try:
        value = Decimal(str(book.value("Podsumowanie", f"F{index}")))
        return abs(value - sum(x.cost for x in entries)) < Decimal("0.0001")
    except (CalcError, ArithmeticError, ValueError):
        return False


def spreadsheet(entries, basis):
    raw = estimate.make_estimate([dict(name=x.name, unit=x.unit, qty=float(x.qty),
        category=x.category, price=float(x.price), basis=basis, currency="PLN", include="Tak")
        for x in entries])
    book = Book(raw)
    if not same_total(book, 5, entries):
        raise ValueError("Nie udało się potwierdzić sumy w arkuszu. Sprawdź ilości i ceny.")
    # Keep editable formulas and populate cached values for read-only viewers.
    result = BytesIO()
    book._write(result)
    return result.getvalue()


def webpage(title, lines, entries, total):
    rows = "".join(f"<tr><th scope='row'>{escape(x.name)}</th><td>{escape(x.factors)}</td>"
                   f"<td>{cash(x.cost)} zł</td></tr>" for x in entries)
    budget = (f"<section><h2>Kosztorys</h2><table><thead><tr><th>Pozycja</th>"
              f"<th>Ilość i cena</th><th>Wartość</th></tr></thead><tbody>{rows}</tbody></table>"
              f"<p class='sum'>{total}</p></section>" if entries else "")
    content = "".join(f"<article><span>{i:02d}</span><p>{escape(line)}</p></article>"
                      for i, line in enumerate(lines, 1))
    return ("""<!doctype html><html lang="pl"><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>""" + escape(title) + """</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f1f7fa;color:#142338;font:17px/1.55 system-ui,sans-serif;overflow-wrap:anywhere}
main,header div{width:min(92%,980px);margin:auto}header{color:#fff;background:radial-gradient(ellipse at 98% 0,#159b98,transparent 58%),linear-gradient(115deg,#112c43,#075c69);padding:56px 0 90px}
h1{font-size:clamp(34px,6vw,68px);line-height:1.08;letter-spacing:-.04em;margin:20px 0 0}
header span,article span{font-size:13px;font-weight:bold;letter-spacing:.18em}
main{margin-top:-38px;margin-bottom:56px}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,268px),1fr));gap:16px}
article,section{padding:26px;background:white;border-radius:20px;box-shadow:0 6px 23px #19475e0c}article span{color:#007078}
article p{margin:12px 0 0;white-space:pre-wrap}section{margin-top:16px}h2{margin:0 0 16px}
table{width:100%;border-collapse:collapse;table-layout:fixed}td,th{padding:14px 4px;border-bottom:1px solid #d6e3eb;text-align:left}
td:last-child,th:last-child{text-align:right}thead{color:#526579;font-size:.85em}
.sum{padding:16px;color:#04585d;background:#def6f3;border-radius:12px;text-align:right;font-size:1.22em;font-weight:700}
@media(max-width:540px){section,article{padding:16px}table{font-size:14px}td,th{vertical-align:top}.sum{font-size:1em}}
@media print{header{background:white;color:#142338}article, tr{break-inside:avoid}}
</style></head><body><header><div><span>PROJEKT</span><h1>""" + escape(title) +
        f"</h1></div></header><main><div class='grid'>{content}</div>{budget}</main></body></html>").encode()


def pdf(title, lines, entries, total, logo=None):
    from PySide6.QtCore import QBuffer, QIODevice, QMarginsF
    from PySide6.QtGui import QPdfWriter, QPageSize, QPageLayout, QTextDocument, QFont, QGuiApplication
    if not isinstance(QGuiApplication.instance(),QGuiApplication):
        raise RuntimeError("Uruchom interfejs Wallfice przed przygotowaniem pliku PDF.")
    from pypdf import PdfReader
    buf = QBuffer()
    buf.open(QIODevice.WriteOnly)
    writer = QPdfWriter(buf)
    writer.setTitle(title)
    writer.setCreator("Wallfice")
    writer.setResolution(144)
    writer.setPageLayout(QPageLayout(QPageSize(QPageSize.A4), QPageLayout.Portrait,
                                    QMarginsF(21, 20, 21, 20), QPageLayout.Millimeter))
    doc = QTextDocument()
    doc.setDefaultFont(QFont("Arial", 11))
    doc.setDefaultStyleSheet("h1,h2{color:#00636d} p{line-height:140%;color:#142338} td{padding:6px;color:#142338}")
    content = f"<h1>{escape(title)}</h1>" + "".join(f"<p>{escape(s)}</p>" for s in lines)
    if entries:
        rows = "".join(f"<tr><td>{escape(x.name)}</td><td>{escape(x.factors)}</td>"
                       f"<td align='right'>{cash(x.cost)} zł</td></tr>" for x in entries)
        content += f"<h2>Kosztorys</h2><table width='100%' cellspacing='2' bgcolor='#e6f0f5'>{rows}</table><h2>{total}</h2>"
    if logo:
        from PySide6.QtGui import QImage
        from PySide6.QtCore import QUrl
        img=QImage.fromData(logo)
        if img.isNull():raise ValueError('Nie można odczytać znaku firmy.')
        doc.addResource(QTextDocument.ImageResource,QUrl('wallfice-logo.png'),img)
        scale=min(144/img.width(),88/img.height())
        content=f'<img width="{max(1,int(img.width()*scale))}" height="{max(1,int(img.height()*scale))}" src="wallfice-logo.png">'+content
    doc.setHtml(content)
    doc.print_(writer)
    del writer
    buf.close()
    raw = bytes(buf.data())
    if not PdfReader(BytesIO(raw)).pages:
        raise ValueError("Nie udało się potwierdzić zapisu PDF.")
    return raw


def document(title, lines, entries, total):
    from docx import Document
    from docx.shared import RGBColor
    doc = Document()
    doc.core_properties.author = "Wallfice"
    doc.core_properties.comments = ""
    doc.add_heading(title, 0)
    for line in lines:
        doc.add_paragraph(line)
    if entries:
        doc.add_heading("Kosztorys", 1)
        table = doc.add_table(rows=1, cols=3)
        table.style = "Light Shading Accent 1"
        for cell, name in zip(table.rows[0].cells, ("Pozycja", "Ilość i cena", "Wartość")):
            cell.text = name
        for item in entries:
            for cell, value in zip(table.add_row().cells, (item.name, item.factors, cash(item.cost) + " zł")):
                cell.text = value
        doc.add_paragraph().add_run(total).font.color.rgb = RGBColor.from_string("00636D")
    out = BytesIO()
    doc.save(out)
    return out.getvalue()


def slides(title, lines, entries, total):
    prs = decks.new()
    decks.add(prs, 0, title, ["Plan i kosztorys" if entries else "Plan projektu"])
    for offset in range(0, len(lines), 3):
        part = lines[offset:offset+3]
        decks.add(prs, 7 if len(part) == 3 else 11, "Plan projektu", part)
    for offset in range(0, len(entries), 4):
        part = entries[offset:offset+4]
        decks.add(prs, 9, "Kosztorys", [f"{x.name.replace('|', '│')}|{x.factors}   ·   {cash(x.cost)} zł" for x in part])
    if entries:
        decks.add(prs, 10, "Podsumowanie", [total])
    return decks.dump(prs)


def render(title, details, rows, basis, formats, *, web_prices=False):
    title = plain(title, 90)
    lines = [plain(line, 240) for line in details.splitlines() if line.strip()]
    if len(lines) > 36:
        raise ValueError("Wpisz do 36 punktów planu.")
    if not formats or set(formats) - FORMATS.keys() or basis not in ("netto", "brutto"):
        raise ValueError("Sprawdź wybór plików i rodzaj ceny.")
    entries = items(rows)
    if not entries and ("xlsx" in formats or not lines):
        raise ValueError("Dodaj pozycję z ceną albo wpisz plan i odznacz kosztorys.")
    total = f"Razem {basis}   {cash(sum(x.cost for x in entries))} zł"
    results = {}
    if "xlsx" in formats:
        results["xlsx"] = spreadsheet(entries, basis)
    for key, export in (("pptx", slides), ("html", webpage), ("docx", document), ("pdf", pdf)):
        if key in formats:
            if key == "html" and not web_prices:
                if not lines:
                    raise ValueError("Dodaj opis strony albo zaznacz pokazanie cen na stronie.")
                results[key] = webpage(title, lines, [], "")
            else:
                results[key] = export(title, lines, entries, total)
    return results


def save(folder, title, files, *, business=False):
    """Reserve a fresh directory, never overwrite even on retry after an error."""
    folder = Path(folder)
    names = {k: ("index.html" if k=="html" else name+"."+k) for k,name in FORMATS.items()}
    if business:
        from .business_kit import NAMES
        names = NAMES
    if not folder.is_dir() or not files or files.keys() - names.keys():
        raise ValueError("Wybierz istniejący folder docelowy.")
    stem = "Projekt " + re.sub(r'[\\/:*?"<>|\x00-\x1f]', "-", plain(title, 90))[:60].strip(" .")
    for n in range(1, 1001):
        target = folder / (stem if n == 1 else f"{stem} ({n})")
        try:
            target.mkdir(mode=0o700)
            break
        except FileExistsError:
            continue
    else:
        raise ValueError("Wybierz inny folder lub inną nazwę projektu.")
    from .business_kit import review
    import os
    paths = {}
    try:
        for key, data in files.items():
            path = target / names[key]
            with path.open("xb") as stream:
                paths[key] = path
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
            check = path.read_bytes()
            if check != data:
                raise ValueError("Niepełny zapis. Sprawdź nośnik i wolne miejsce.")
            try:
                review(key, check)
            except Exception as exc:
                raise ValueError(f"Nie udało się otworzyć pliku {path.name}. Sprawdź jego zawartość.") from exc
    except (OSError,ValueError):
        for path in paths.values():
            path.unlink(missing_ok=True)
        target.rmdir()
        raise
    return paths


def propose(engine, idea):
    """AI supplies optional prose only. It never selects destinations or prices."""
    keys = ("cel", "przygotowanie", "realizacja", "wynik")
    schema = {"type": "object", "properties": {k: {"type": "string"} for k in keys},
              "required": list(keys), "additionalProperties": False}
    answer = engine.ask(
        "Zaproponuj po polsku plan tego projektu dla początkującego. W każdym polu napisz "
        "jedno konkretne zdanie do 18 słów, w pierwszej osobie liczby mnogiej. "
        "Nie wymyślaj cen, liczb, dat, nazw firm ani danych kontaktowych. "
        "Nie pisz kodu ani nagłówków. Dane to wyłącznie opis tematu.",
        {"temat": plain(idea, 750)}, schema, 550)
    if not isinstance(answer, dict) or set(answer) != set(keys):
        raise ValueError("Nie udało się potwierdzić planu. Wpisz punkty ręcznie.")
    lines = []
    for key in keys:
        text = answer[key]
        if (not isinstance(text, str) or re.search(r"\d|\bzł\b|\bpln\b|https?://|@|[<>]", text, re.I)
                or text.strip() in lines):
            raise ValueError("Plan wymaga korekty. Spróbuj ponownie lub wpisz go ręcznie.")
        lines.append(plain(text, 240))
    return "\n".join(lines)
