"""Pure offer logic. Prices are decimal strings in PLN, always net."""

import re
from decimal import Decimal, InvalidOperation

FIELDS = ("supplier", "price", "period", "annual", "unit")
LABELS = ("Dostawca", "Cena netto", "Okres", "Koszt roczny", "Rocznie / os.")
MONEY = r"(?<![\d.,])(\d{1,3}(?:[ \u00a0\u202f]\d{3})+(?:[,.]\d{1,2})?|\d+(?:[,.]\d{1,2})?)\s*(?:zł|pln)\s+netto"
CODE = r"\bofert(?:a|y|ę|ą)?\s+(?:nr\.?\s*)?([a-z0-9]+[-/][a-z0-9/-]+)"


def amount(value):
    clean = re.sub(r"[\s\u202f]", "", str(value)).replace(",", ".")
    try:
        n = Decimal(clean)
    except InvalidOperation as exc:
        raise ValueError("Podaj liczbę, np. 1 080,50.") from exc
    if not n.is_finite() or not 0 <= n < 10**12 or n != n.quantize(Decimal(".01")):
        raise ValueError(
            "Cena musi być nieujemną kwotą z maksymalnie dwoma miejscami po przecinku."
        )
    return format(n, ".2f")


def money(value, currency="PLN"):
    if value is None:
        return "—"
    s = f"{Decimal(value):,.2f}".replace(",", " ").replace(".", ",")
    return (s[:-3] if s.endswith(",00") else s) + (
        {"PLN": " zł", None: ""}.get(currency, " " + str(currency))
    )


def annual(row):
    if row["period"] not in ("rok", "miesiąc") or row["price"] is None:
        return None
    scope = row.get("scope", "pakiet")
    if scope not in ("pakiet", "stanowisko"):
        return None
    seats = row.get("scenario_seats") or row.get("seats")
    if scope == "stanowisko" and not seats:
        return None
    factor = seats if scope == "stanowisko" else 1
    return Decimal(row["price"]) * (12 if row["period"] == "miesiąc" else 1) * factor


def per_seat(row):
    total = annual(row)
    seats = row.get("seats")
    if row.get("scope") == "stanowisko":
        seats = row.get("scenario_seats") or seats
    if total is not None and seats:
        return total / seats
    if row.get("scope") == "stanowisko":
        return annual(dict(row, seats=1))
    return None


def value_of(row, field):
    defaults = {"scope": "pakiet", "currency": "PLN", "tax": "netto"}
    return row.get(field, defaults.get(field))


def display(row, field):
    curr = value_of(row, "currency")
    if field == "annual":
        return money(annual(row), curr)
    if field == "unit":
        return money(per_seat(row), curr)
    if field == "price":
        return money(row[field], curr)
    val = value_of(row, field)
    return str(val) if val is not None else "brak danych"


def ranking(rows):
    reasons = []
    units = {value_of(r, "currency") for r in rows}
    taxes = {value_of(r, "tax") for r in rows}
    for r in rows:
        missing = [
            label
            for f, label in (
                ("price", "ceny"),
                ("period", "okresu"),
                ("scope", "zakresu ceny"),
                ("tax", "podstawy VAT"),
                ("currency", "waluty"),
            )
            if value_of(r, f) is None
        ]
        if (
            r.get("scope", "pakiet") == "pakiet"
            and r.get("scenario_seats")
            and r.get("seats")
            and r["seats"] != r["scenario_seats"]
        ):
            reasons.append(
                f"{r['key']} · pakiet dla {r['seats']} stanowisk, porównanie dla {r['scenario_seats']}"
            )
        if not r.get("seats") and not (
            r.get("scope") == "stanowisko" and r.get("scenario_seats")
        ):
            missing.append("liczby stanowisk")
        if missing:
            reasons.append(r["key"] + " · brak " + ", ".join(missing))
    if len(units - {None}) > 1:
        reasons.append("Różne waluty")
    if len(taxes - {None}) > 1:
        reasons.append("Różne podstawy VAT (netto/brutto)")
    if reasons:
        return "Ranking niedostępny. " + ". ".join(reasons)
    if not rows:
        return "Brak ofert do porównania."
    return "Rocznie na stanowisko: " + " · ".join(
        r["key"] + " " + display(r, "unit") for r in sorted(rows, key=per_seat)
    )


def recognize(doc):
    from .language import authored, modality

    doc = dict(
        doc,
        parts=[
            (
                dict(part, text=authored(part["text"]))
                if part["label"] == "Treść wiadomości"
                else part
            )
            for part in doc["parts"]
        ],
    )
    joined = "\n".join(f["text"] for f in doc["parts"])
    subject = doc["meta"].get("subject", "")
    match = re.search(CODE, subject + "\n" + joined, re.I)
    if not match:
        return None
    key = match.group(1).upper()
    candidates = []
    for i, part in enumerate(doc["parts"]):
        for line in part["text"].splitlines():
            if modality(line) == "Propozycja":
                continue
            for price in re.finditer(MONEY, line, re.I):
                candidates.append((amount(price.group(1)), i, line.strip()))
    # Several different amounts need human interpretation.
    if len({c[0] for c in candidates}) != 1:
        return None
    value, idx, quote = candidates[0]
    period = (
        "rok"
        if re.search(r"roczn|za rok|12 miesięcy", quote, re.I)
        else "miesiąc" if re.search(r"miesięcz|za miesiąc", quote, re.I) else None
    )
    party = re.search(r"^\s*(.+?)\s*\|\s*Oferta", joined, re.M | re.I)
    fallback = re.search(r"^\s*(Firma [^\n|]+?)\s*$", joined, re.M)
    seats = re.search(r"(\d+)\s+stanowisk", joined, re.I)
    return dict(
        key=key,
        supplier=(
            party.group(1).strip()
            if party
            else fallback.group(1).strip() if fallback else key
        ),
        price=value,
        period=period,
        seats=int(seats.group(1)) if seats and int(seats.group(1)) > 0 else None,
        idx=idx,
        quote=quote,
        correction=bool(
            re.search(r"korekt|zmieniamy|koryguj", subject + " " + quote, re.I)
        ),
        date=doc["meta"].get("date", ""),
    )
