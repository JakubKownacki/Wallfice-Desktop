"""Buyer quantities remain separate from the supplier's quoted scope and seats."""

import re
from wallfice.ai.analysis import WORDS


def requested_seats(command):
    word = r"(?:[1-9]\d{0,5}|" + "|".join(WORDS) + ")"
    values = []
    for val in re.findall(
        r"\b(" + word + r")\s+(?:stanowisk\w*|osób|osoby|użytkownik\w*)\b",
        command.casefold(),
    ):
        values.append(int(val) if val.isdigit() else WORDS[val])
    return values[0] if values and len(set(values)) == 1 else None


def view_rows(rows, options):
    n = options.get("scenario_seats")
    origin = "Polecenie porównania"
    if not n:
        req = [f for f in options.get("requirements", []) if f["field"] == "seats"]
        nums = {f["value"] for f in req}
        if len(nums) == 1:
            n = nums.pop()
            origin = "Wymagania kupującego"
    if n:
        return [dict(row, scenario_seats=n, scenario_origin=origin) for row in rows]
    return rows
