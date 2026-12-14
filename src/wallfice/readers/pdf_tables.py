"""Extract ruled tables without rasterizing pages or interpreting their headers."""

from dataclasses import dataclass


@dataclass(frozen=True)
class PdfTable:
    page: int
    ordinal: int
    rows: list[list[str]]


def read_tables(path, text_pages, on_page=lambda page: None, cancelled=lambda: False):
    import pdfplumber

    tables = []
    errors = {}
    with pdfplumber.open(path) as document:
        for index, page in enumerate(document.pages, 1):
            if cancelled():
                break
            try:
                if index in text_pages:
                    no = 0
                    for raw in page.extract_tables():
                        if (
                            len(raw) < 2
                            or max((len(row) for row in raw), default=0) < 2
                        ):
                            continue
                        cleaned = [
                            [str(cell or "").strip() for cell in row] for row in raw
                        ]
                        if sum(any(row) for row in cleaned) >= 2:
                            no += 1
                            tables.append(PdfTable(index, no, cleaned))
            except Exception as exc:
                errors[index] = str(exc) or type(exc).__name__
            finally:
                page.close()
            on_page(index)
    return tables, errors
