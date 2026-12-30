"""Read two columns as literal question/answer pairs without evaluating formulas."""
import csv
import io
import zipfile
from collections import Counter
from ..domain.language import fold

HEADERS = {
    ('pytanie','odpowiedz'), ('haslo','definicja'), ('pojecie','definicja'),
    ('slowo','tlumaczenie'), ('slowko','tlumaczenie'), ('przod','tyl'), ('awers','rewers'),
    ('question','answer'), ('term','definition'), ('front','back'), ('q','a')
}


def header(pair):
    return tuple(fold(x.strip()) for x in pair) in HEADERS


def _csv(path):
    raw=path.read_bytes()
    try:
        text=raw.decode('utf-8-sig')
    except UnicodeDecodeError:
        text=raw.decode('cp1250')
    if '\x00' in text:
        raise ValueError('Zapisz tabelę jako CSV w kodowaniu UTF-8.')
    # Count consistent column boundaries outside quotes, preferring two columns.
    def score(delimiter):
        from itertools import islice
        reader=csv.reader(io.StringIO(text[:32768]),delimiter=delimiter)
        counts=Counter(len(row) for row in islice(reader,40) if len(row)>1)
        return (max(counts.values(),default=0),counts[2])
    delimiter='\t' if path.suffix.lower()=='.tsv' else max(('\t',';',','),key=score)
    yield from csv.reader(io.StringIO(text,newline=''),delimiter=delimiter,strict=True)


def _xlsx(path):
    import openpyxl
    with zipfile.ZipFile(path) as book:
        if sum(x.file_size for x in book.infolist())>40_000_000:
            raise ValueError('Podziel arkusz na mniejsze pliki.')
    book=openpyxl.load_workbook(path,data_only=True,read_only=True,keep_links=False)
    try:
        sheet=book.active
        if not hasattr(sheet,'iter_rows'):
            raise ValueError('Wybierz arkusz z danymi i zapisz plik ponownie.')
        sheet.reset_dimensions()
        yield from sheet.iter_rows(max_col=2,values_only=True)
    finally:
        book.close()


def material(path,cancel):
    from .education import MAX_TEXT,MAX_CARDS
    if cancel.is_set():
        raise InterruptedError('Anulowano odczyt.')
    if path.stat().st_size>8_000_000:
        raise ValueError('Wybierz tabelę do 8 MB.')
    rows=(_xlsx if path.suffix.lower()=='.xlsx' else _csv)(path)
    lines=[]
    size=0
    first=True
    try:
        for i,row in enumerate(rows,1):
            if cancel.is_set():
                raise InterruptedError('Anulowano odczyt.')
            if i>20000:
                raise ValueError('Za dużo wierszy. Usuń puste wiersze lub podziel tabelę.')
            pair=[' '.join(str(cell).split()) if cell is not None else '' for cell in row[:2]]
            if not any(pair):
                continue
            if len(pair)!=2 or not all(pair):
                raise ValueError(f'Wiersz {i} wymaga pytania w kolumnie A i odpowiedzi w B.')
            skip=first and header(pair)
            first=False
            if skip:
                continue
            line='\t'.join(pair)
            size+=len(line)+bool(lines)
            if len(lines)>=MAX_CARDS or size>MAX_TEXT:
                raise ValueError('Podziel tabelę na części do 5000 par i 500 000 znaków.')
            lines.append(line)
    except (csv.Error,UnicodeError,zipfile.BadZipFile,KeyError) as exc:
        raise ValueError('Nie można odczytać tabeli. Zapisz ją jako XLSX lub CSV UTF-8.') from exc
    finally:
        rows.close()
    if not lines:
        raise ValueError('Dodaj pytania i odpowiedzi w kolumnach A i B.')
    return '\n'.join(lines)
