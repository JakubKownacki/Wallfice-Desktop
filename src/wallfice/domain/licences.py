"""Confirmed project dates in prose and named rows of subscription registers."""

import re
from datetime import date, datetime

DAY = r"(?P<day>\d{4}-\d{2}-\d{2}|\d{1,2}\.\d{1,2}\.\d{4})"
SEPARATOR = r"\s*(?:[:|–-]\s*)?"
PREFIXES = {
    "Koniec ważności licencji": (
        r"(?:licencja\s+(?:jest\s+)?ważna\s+do|licencja\s+wygasa(?:\s+dnia)?"
        r"|(?:data\s+)?(?:wygaśnięcia|końca\s+ważności)\s+licencji|ważność\s+licencji\s+do)"
    ),
    "Odnowienie licencji": (
        r"(?:(?:data|termin)\s+odnowienia\s+licencji|odnowienie\s+licencji"
        r"|licencja\s+odnowi\s+się(?:\s+automatycznie)?)"
    ),
}
LEGACY_KINDS = frozenset(PREFIXES)
PREFIXES.update({
    "Odnowienie subskrypcji": (
        r"(?:(?:data |termin )?odnowieni[ae] (?:subskrypcji|abonamentu)"
        r"|(?:subskrypcja|abonament) (?:odnowi się|odnawia się)(?: automatycznie)?)"
    ),
    "Koniec subskrypcji": (
        r"(?:(?:subskrypcja|abonament) (?:wygasa|ważn[ay] do)"
        r"|(?:data )?(?:wygaśnięcia|zakończenia) (?:subskrypcji|abonamentu))"
    ),
    "Termin rezygnacji": r"(?:termin rezygnacji z (?:subskrypcji|abonamentu)|rezygnacja z (?:subskrypcji|abonamentu) do)",
})
PROJECT_EVENTS = {
    "Termin dostawy": r"(?:potwierdzony )?termin dostawy",
    "Termin płatności": r"(?:termin płatności|płatność do|zapłacić do)",
    "Termin wypowiedzenia": r"(?:termin wypowiedzenia(?: umowy)?|ostatni dzień na rezygnację|wypowiedzenie do|rezygnacja do)",
    "Odnowienie umowy": r"umowa (?:odnowi się|odnawia się)(?: automatycznie)?",
    "Koniec umowy": r"umowa (?:wygasa|ważna do)",
    "Spotkanie": r"(?:data spotkania|termin spotkania|potwierdzone spotkanie|spotkanie)",
}
RULES = [
    (title, re.compile(prefix + SEPARATOR + DAY + r"(?:\s*r\.?)?[.\s]*$", re.I))
    for title, prefix in PREFIXES.items()
]


def project_dates(parts):
    from .language import authored
    cleaned = [dict(p, text=authored(p["text"])) if p["label"] == "Treść wiadomości" else p for p in parts]
    rules = [(k, re.compile(v + SEPARATOR + DAY + r"(?:\s*r\.?)?[.\s]*$", re.I))
             for k, v in PROJECT_EVENTS.items()]
    yield from explicit_dates(cleaned, RULES + rules)
    yield from registry_dates(cleaned)


def explicit_dates(parts, rules=RULES):
    """Keep the original fragment. Conflicting dates of the same kind require review."""
    candidates = {}
    for part in parts:
        for line in part["text"].splitlines():
            for kind, pattern in rules:
                match = pattern.fullmatch(line.strip())
                if not match:
                    continue
                value = match["day"]
                try:
                    parsed = (
                        date.fromisoformat(value)
                        if "-" in value
                        else datetime.strptime(value, "%d.%m.%Y").date()
                    )
                except ValueError:
                    continue
                candidates.setdefault(kind, {})[parsed] = (part["label"], line.strip())
    for kind, dates in candidates.items():
        if len(dates) == 1:
            day, (label, quote) = next(iter(dates.items()))
            yield kind, day, label, quote

def registry_dates(parts):
    from .language import fold, modality
    patterns = {
        "Odnowienie subskrypcji": {"odnowienie", "data odnowienia", "odnowienie subskrypcji", "nastepne odnowienie"},
        "Koniec subskrypcji": {"koniec subskrypcji", "koniec abonamentu"},
        "Koniec ważności licencji": {"koniec licencji", "wygasniecie licencji", "waznosc licencji do"},
        "Termin rezygnacji": {"termin rezygnacji", "rezygnacja do"},
    }
    names = {"produkt", "usluga", "nazwa", "licencja", "subskrypcja", "abonament", "nazwa uslugi"}
    candidates = {}
    group, columns, name_at = None, {}, None
    for part in parts:
        table, sep, _ = part["label"].rpartition(", wiersz ")
        if not sep:
            continue
        if group != table:
            group, columns, name_at = table, {}, None
        cells = [x.strip() for x in part["text"].split("|")]
        normalized = [fold(x) for x in cells]
        labels = {i: k for i, h in enumerate(normalized) for k, options in patterns.items() if h in options}
        if labels:
            columns = labels
            name_at = next((i for i, h in enumerate(normalized) if h in names), None)
            continue
        if name_at is None or name_at >= len(cells) or not cells[name_at] or modality(part["text"]) == "Propozycja":
            continue
        if re.search(r"\b(?:anulowan\w*|nieaktywn\w*|wypowiedzian\w*|zrezygnowano)\b", fold(part["text"])):
            continue
        for i, kind in columns.items():
            raw = cells[i].removesuffix("T00:00:00") if i < len(cells) else ""
            if not re.fullmatch(DAY, raw):
                continue
            try:
                day = date.fromisoformat(raw) if "-" in raw else datetime.strptime(raw, "%d.%m.%Y").date()
            except ValueError:
                continue
            title = kind + " · " + cells[name_at]
            candidates.setdefault((table,title), {})[day] = (part["label"],part["text"])
    for (_, title), dates in candidates.items():
        if len(dates) == 1:
            day, (label, quote) = next(iter(dates.items()))
            yield title, day, label, quote
