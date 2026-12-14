"""Page-bound evidence from the indexed text. Does not interpret dates as deadlines."""

import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

DATE_TOKEN = r"(?:\d{4}-\d{2}-\d{2}|\d{1,2}[./]\d{1,2}[./]\d{4})"
DATE_RE = re.compile(r"(?<!\w)" + DATE_TOKEN + r"(?!\w)")
NUMBER = r"[+−-]?(?:\d{1,3}(?:[ \xa0\u202f]\d{3})+|\d+)(?:[,.]\d{1,2})?"
CASH_RE = re.compile(
    r"(?<![\w.,])(?P<number>"
    + NUMBER
    + r")[ \xa0\u202f]*(?P<unit>PLN|zł|EUR|€|USD)(?!\w)",
    re.I,
)


@dataclass(frozen=True)
class Finding:
    page: int
    kind: str
    value: date | Decimal
    unit: str
    literal: str
    quote: str


def parse_day(text):
    try:
        if "-" in text:
            return date.fromisoformat(text)
        day, month, year = map(int, re.split(r"[./]", text))
        return date(year, month, day)
    except ValueError:
        return None


def number(text):
    return Decimal(re.sub(r"[\s\u202f]", "", text).replace("−", "-").replace(",", "."))


def findings(parts):
    found = []
    for page, part in enumerate(parts, 1):
        for raw in part["text"].splitlines():
            line = raw.strip()
            for match in CASH_RE.finditer(line):
                unit = match["unit"].upper()
                unit = {"ZŁ": "PLN", "€": "EUR"}.get(unit, unit)
                found.append(
                    Finding(
                        page, "Kwota", number(match["number"]), unit, match[0], line
                    )
                )
            for match in DATE_RE.finditer(line):
                day = parse_day(match[0])
                if day:
                    found.append(Finding(page, "Data", day, "", match[0], line))
    return found
