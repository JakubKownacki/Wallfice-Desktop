import csv
from io import BytesIO, StringIO
from zipfile import ZipFile
from datetime import date, datetime


def table_rows(ext, data):
    if ext == ".csv":
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = data.decode("cp1250")
        try:
            dialect = csv.Sniffer().sniff(text[:4096], delimiters=";,\t")
        except csv.Error:
            dialect = csv.excel
        yield from read_rows("CSV", csv.reader(StringIO(text, newline=""), dialect))
    else:
        from openpyxl import load_workbook

        with ZipFile(BytesIO(data)) as archive:
            if sum(x.file_size for x in archive.infolist()) > 128 * 1024 * 1024:
                raise ValueError("Arkusz przekracza 128 MB po rozpakowaniu.")
        book = load_workbook(
            BytesIO(data), read_only=True, data_only=True, keep_links=False
        )
        try:
            if len(book.worksheets) > 150:
                raise ValueError("Skoroszyt przekracza limit 150 arkuszy.")
            for sheet in book.worksheets:
                if (sheet.max_column or 0) > 512 or (sheet.max_row or 0) > 50000:
                    raise ValueError("Arkusz przekracza 50 000 wierszy lub 512 kolumn.")
                yield from read_rows(sheet.title, sheet.values)
        finally:
            book.close()


def read_rows(sheet, rows):
    for i, row in enumerate(rows, 1):
        if i > 50000 or len(row) > 512:
            raise ValueError("Arkusz przekracza 50 000 wierszy lub 512 kolumn.")
        values = [
            x.isoformat()
            if isinstance(x, (date, datetime))
            else ""
            if x is None
            else str(x)
            for x in row
        ]
        if any(v.strip() for v in values):
            yield (f"{sheet}, wiersz {i}", " | ".join(values).rstrip(" |"))
