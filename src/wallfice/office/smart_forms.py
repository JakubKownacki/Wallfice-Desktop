"""Private, reviewable field proposals. No text is ever interpreted as an instruction."""
from html import escape
import io
import json
from pathlib import Path
import re
import unicodedata

from wallfice.editors import pdf
from pypdf import PdfWriter

MAX = 120
LIMIT = 40 * 1024**2
TEMPLATES = {
    "Wniosek": ("Imię", "Nazwisko", "Adres", "E-mail", "Data", "Treść wniosku"),
    "Protokół": ("Temat", "Data", "Uczestnicy", "Ustalenia", "Osoba odpowiedzialna", "Termin"),
    "Ankieta": ("Co się udało", "Co warto poprawić", "Uwagi"),
    "Zgłoszenie": ("Nazwa firmy", "Imię", "Nazwisko", "Telefon", "E-mail", "Opis"),
}


def read(path, limit=LIMIT):
    p = Path(path)
    if not p.is_file() or p.is_symlink() or p.stat().st_size > limit:
        raise ValueError("Wybierz zwykły plik o rozmiarze do %d MB." % (limit // 1024**2))
    with p.open('rb') as f:
        data = f.read(limit + 1)
    if len(data) > limit:
        raise ValueError("Plik urósł podczas odczytu. Wczytaj go ponownie.")
    return data


def key(s):
    folded = unicodedata.normalize("NFKD", s.lower().replace("ł", "l"))
    return re.sub("[^a-z0-9]", "", folded)


def validate(values):
    if not isinstance(values, dict) or not 1 <= len(values) <= MAX:
        raise ValueError(f"Wybierz formularz zawierający od 1 do {MAX} pól tekstowych.")
    names = set()
    for name, value in values.items():
        if (not isinstance(name, str) or not name.strip() or len(name) > 160 or '\n' in name
                or not isinstance(value, str) or len(value) > 4000 or "\0" in name + value):
            raise ValueError("Sprawdź nazwy pól i skróć odpowiedzi do 4000 znaków.")
        if name.casefold().strip() in names:
            raise ValueError("Użyj różnych nazw pól.")
        names.add(name.casefold().strip())
    return values


def fields(raw):
    if len(raw) > LIMIT:
        raise ValueError("Maksymalny rozmiar formularza wynosi 40 MB.")
    reader = pdf.reader(raw)
    root = reader.root_object
    form = root.get('/AcroForm')
    if form and '/XFA' in form.get_object():
        raise ValueError('Ten formularz wymaga obsługi XFA. Nie zmieniono pliku.')
    entries = reader.get_fields() or {}
    if any(v.get('/FT') == '/Sig' and v.get('/V') for v in entries.values()):
        raise ValueError('Ten PDF ma podpis. Użyj niepodpisanego oryginału.')
    texts = {n: str(v.get('/V', '')) for n, v in entries.items()
             if v.get('/FT') == '/Tx' and not int(v.get('/Ff', 0)) & (1 | 8192 | 1048576)}
    if not texts:
        raise ValueError("Brak edytowalnych pól tekstowych. Dodaj pole w narzędziach PDF.")
    return validate(texts)


def fill(raw, values):
    old = fields(raw)
    if validate(values).keys() != old.keys():
        raise ValueError("Pola nie pasują do formularza źródłowego.")
    changes = {name: v for name, v in values.items() if old[name] != v}
    if not changes:
        return raw
    writer = PdfWriter(clone_from=pdf.reader(raw))
    writer.update_page_form_field_values(None, changes, auto_regenerate=False)
    result = pdf.saved(writer)
    if fields(result) != values:
        raise ValueError("Kontrola po zapisie wykryła różnicę. Zachowaj szkic.")
    return result


def proposals(current, text):
    # Only independently labelled lines with unambiguous exact matches are accepted.
    seen = {}
    counts = {}
    for name in current:
        k = key(name)
        counts[k] = counts.get(k, 0) + 1
    for i, line in enumerate(text.splitlines(), 1):
        m = re.fullmatch(r"\s*([^:=\n]{1,160}?)\s*[:=]\s*(.{1,4000})", line)
        if not m or not m[2].strip():
            continue
        seen.setdefault(key(m[1]), {}).setdefault(m[2].strip(), i)
    result = {}
    for name, value in current.items():
        k = key(name)
        options = seen.get(k, {})
        if value.strip():
            result[name] = (value, 'Zachowano wpis')
        elif not k or len(options) > 1 or counts[k] > 1:
            result[name] = ('', 'Do decyzji')
        elif options:
            data, line = next(iter(options.items()))
            result[name] = (data, f'Sprawdź wiersz {line}')
        else:
            result[name] = ('', 'Brak danych')
    return result


def draft(title, values):
    return json.dumps({"format":"wallfice.forms/1", "title":str(title)[:150],
                       "values":validate(values)}, ensure_ascii=False, indent=2).encode()


def reopen(data):
    if len(data) > 3*1024**2:
        raise ValueError('Zbyt duży szkic.')
    doc = json.loads(data)
    if (not isinstance(doc, dict) or doc.get("format") != "wallfice.forms/1"
            or not isinstance(doc.get("title"), str) or len(doc["title"]) > 150):
        raise ValueError("Wybierz szkic formularza Wallfice.")
    return doc["title"], validate(doc.get("values"))


def html(title, values):
    heading = escape(title or "Formularz")
    rows = ''.join(f'<label>{escape(k)}<textarea rows="3" maxlength="4000">{escape(v)}</textarea></label>'
                   for k,v in validate(values).items())
    return f"""<!doctype html><html lang="pl"><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; form-action 'none'; base-uri 'none'">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{heading}</title>
<style>body{{margin:3rem auto;max-width:38rem;padding:0 6%;font:17px/1.5 system-ui;color:#172d42;background:#f4f8fa}}
b{{color:#006971}}label{{display:block;font-weight:600;margin:1.2em 0;break-inside:avoid}}
textarea{{display:block;padding:.75em;margin-top:.4em;width:100%;border:1px solid #97aeb9;border-radius:12px;box-sizing:border-box;font:inherit;font-weight:400;field-sizing:content;min-height:4em}}
textarea:focus{{outline:3px solid #007980}}@media print{{body{{margin:0;background:white}} p{{display:none}}}}</style>
<body><b>Wallfice</b><h1>{heading}</h1><p>Odpowiedzi pozostają w tej karcie do jej zamknięcia.
Zapisz je przez Ctrl+P. Sprawdź w podglądzie, czy widać całe odpowiedzi.</p>{rows}</body></html>""".encode()


def extract(path):
    p = Path(path)
    data = read(p, 8*1024**2)
    if p.suffix.lower() == ".pdf":
        reader = pdf.reader(data)
        if len(reader.pages) > 30:
            raise ValueError("Wybierz dokument do 30 stron lub wklej krótszy fragment.")
        text = '\n'.join(page.extract_text() or '' for page in reader.pages)
    elif p.suffix.lower() == ".docx":
        from zipfile import ZipFile
        from docx import Document
        with ZipFile(io.BytesIO(data)) as archive:
            if len(archive.infolist()) > 2000 or sum(i.file_size for i in archive.infolist()) > LIMIT:
                raise ValueError("Wybierz mniejszy dokument.")
        doc = Document(io.BytesIO(data))
        text = '\n'.join([para.text for para in doc.paragraphs] +
                         [f"{row.cells[0].text}: {row.cells[1].text}"
                          for table in doc.tables for row in table.rows if len(row.cells) == 2])
    elif p.suffix.lower() == ".txt":
        text = data.decode('utf-8-sig')
    else:
        raise ValueError('Wybierz TXT, DOCX lub PDF.')
    if not text.strip() or len(text) > 100000:
        raise ValueError("Wklej tekst lub użyj OCR. Limit wynosi 100 000 znaków.")
    return text
