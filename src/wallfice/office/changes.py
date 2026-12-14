"""Source-backed changes to delivery cases. A request never replaces an agreement."""

from dataclasses import dataclass
from datetime import datetime
import re

from . import cases
from .catalog import ACTIVE, fold
from .preflight import authored
from wallfice.domain.pdf_analysis import CASH_RE, DATE_RE, number, parse_day

from wallfice.domain.language import modality

WEEKDAY = re.compile(
    r"\b(?:poniedziałek|wtorek|środ[ęa]|czwartek|piątek|sobot[ęa]|niedziel[ęa])\b", re.I
)
COUNT = re.compile(
    r"\b(\d{1,8})\s*(szt(?:uk[aiy]?)?\.?|palet(?:a|y)?|metr(?:y|ów)?|stanowisk(?:a|o)?)\b",
    re.I,
)
STATUS = re.compile(
    r"(?:\bstatus\s*[:–-]\s*([^.!?\n]{2,65})|\b(wysłano|dostarczono|anulowano|wstrzymano|zrealizowano)\b)",
    re.I,
)


def facts(doc):
    for idx, part in enumerate(doc["parts"]):
        text = (
            authored(part["text"])
            if part["label"] == "Treść wiadomości"
            else part["text"]
        )
        for line in text.splitlines():
            line = line.strip()
            t = fold(line)
            if not line or len(line) > 1000:
                continue
            mode = modality(line)
            values = []
            if re.search(
                r"cen[ayęe]|stawk|koszt|pakiet|netto|brutto", t
            ) and not re.search(r"do zaplaty|suma brutto|numer faktury", t):
                matches = list(CASH_RE.finditer(line))
                if len(matches) == 1:
                    m = matches[0]
                    unit = {"pln": "zł", "zl": "zł", "€": "EUR"}.get(
                        fold(m["unit"]), m["unit"].upper()
                    )
                    suffix = re.match(
                        r"\s*(/\s*(?:mb|m²|m2|m|szt\.?)\b)", line[m.end() :], re.I
                    )
                    amount = format(number(m["number"]).normalize(), "f").replace(
                        ".", ","
                    )
                    value = amount + " " + unit + (suffix[1] if suffix else "")
                    for word in ("netto", "brutto", "miesięcznie", "rocznie"):
                        if word in line.casefold():
                            value += " " + word
                    values.append(("Cena", value))
            if re.search(
                r"dostaw|dostarcz|odbior|przesun|nowy termin|termin realizacji", t
            ):
                days = DATE_RE.findall(line)
                if len(days) == 1 and (day := parse_day(days[0])):
                    values.append(("Termin dostawy", day.strftime("%d.%m.%Y")))
                elif not days and (day := WEEKDAY.search(line)):
                    values.append(("Termin dostawy", day[0].lower()))
            if len(qty := list(COUNT.finditer(line))) == 1:
                values.append(("Ilość", qty[0][0]))
            if status := STATUS.search(line):
                if not re.search(
                    r"\bnie\s+(?:wyslano|dostarczono|anulowano|wstrzymano|zrealizowano)",
                    t,
                ):
                    values.append(("Status", (status[1] or status[2]).strip()))
            for field, value in values:
                yield field, value, mode, cases.evidence(doc, idx, line)


@dataclass
class Change:
    case_id: int
    code: str
    field: str
    value: str
    mode: str
    evidence: dict
    previous: dict | None
    day: str
    baseline: str

    @property
    def summary(self):
        old = self.previous["value"] if self.previous else ""
        return f"{old} → {self.value}" if old and old != self.value else self.value


def case_changes(store, project, case, docs=None):
    if docs is None:
        docs = cases.timeline(store, project, case["id"])
    docs = sorted(docs, key=lambda doc: doc["id"])
    # Files commonly lack a date. Keep their import position, order dated mail by its timestamp.
    dated = iter(
        sorted(
            (d for d in docs if d["meta"].get("date")),
            key=lambda d: (d["meta"]["date"], d["id"]),
        )
    )
    docs = [next(dated) if d["meta"].get("date") else d for d in docs]
    decisions = {}
    for row in store.db.execute(
        "SELECT * FROM work_decisions WHERE case_id=? ORDER BY id", (case["id"],)
    ):
        field = "Cena" if row["field"].startswith("Cena ") else row["field"]
        decisions[field] = row
    tracked = store.db.execute("SELECT COUNT(*) FROM dl_line WHERE case_id=?", (case["id"],)).fetchone()[0]
    events, current, observed = [], {}, {}
    for doc in docs:
        stamp = doc["meta"].get("date", "")
        if stamp:
            day = datetime.fromisoformat(stamp).astimezone().strftime("%d.%m.%Y")
        else:
            imported = store.db.execute(
                "SELECT stamp FROM today_import WHERE sid=?", (doc["id"],)
            ).fetchone()
            day = "Import " + imported[0] if imported else "Bez daty źródła"
        head = next((part["text"].strip().splitlines()[0] for part in doc["parts"] if part["text"].strip()), "")
        fulfillment = doc["ext"] != ".eml" and re.match(r"^(?:faktura|wz\b|korekta\b|odbiór magazynowy|zwrot\b)", head, re.I)
        for field, value, mode, ev in facts(doc):
            if tracked and field in ("Ilość", "Cena") and (fulfillment or tracked > 1):
                continue
            key = field
            if field == "Ilość":
                unit = fold(COUNT.search(value)[2])
                key = (
                    field,
                    next(
                        (
                            u
                            for u in ("szt", "palet", "metr", "stanowisk")
                            if unit.startswith(u)
                        ),
                        unit,
                    ),
                )
            agreement = current.get(key)
            old = (
                agreement
                if mode == "Propozycja" or (agreement and agreement.get("manual"))
                else observed.get(key)
            )
            choice = decisions.get(field)
            selected = (
                choice and choice["sid"] == ev["sid"] and choice["quote"] == ev["quote"]
            )
            if selected:
                mode = "Zatwierdzone w sprawie"
                value = choice["value"]
                if field == "Termin dostawy" and (day_value := parse_day(value)):
                    value = day_value.strftime("%d.%m.%Y")
            if old and old.get("manual") and not selected and mode != "Propozycja":
                cutoff = store.db.execute(
                    "SELECT through_sid FROM today_decision WHERE decision=?",
                    (choice["id"],),
                ).fetchone()
                if cutoff and doc["id"] <= cutoff[0]:
                    mode = "Wcześniejszy zapis"
            if old and old["value"] == value and mode == "Zapis w źródle":
                continue
            conflict = (
                old
                and old["value"] != value
                and (
                    mode == "Zapis w źródle"
                    or (old.get("manual") and mode == "Potwierdzenie")
                )
            )
            label = "Rozbieżność" if conflict else mode
            if mode not in ("Propozycja", "Wcześniejszy zapis"):
                observed[key] = dict(ev, value=value, manual=bool(selected))
            if selected or (
                mode not in ("Propozycja", "Wcześniejszy zapis")
                and not conflict
                and not (agreement and agreement.get("manual"))
            ):
                current[key] = dict(ev, value=value, manual=bool(selected))
            events.append(
                Change(
                    case["id"],
                    case["code"],
                    field,
                    value,
                    label,
                    ev,
                    old,
                    day,
                    current.get(key, {}).get("value", ""),
                )
            )
    return events


def project_changes(store, p):
    return [
        e
        for case in cases.list_cases(store.db, p)
        for e in case_changes(store, p, case)
    ]


def uncertain(store, p):
    from .maildesk import linked_case

    if not cases.list_cases(store.db, p):
        return []
    result = []
    for r in store.db.execute(
        f"""SELECT s.id FROM sources s JOIN office_docs d ON d.sid=s.id
          WHERE d.project=? AND s.ext='.eml' AND {ACTIVE} ORDER BY s.id DESC""",
        (p,),
    ):
        doc = store.source(r[0])
        assigned = store.db.execute("SELECT COUNT(*),COUNT(case_id) FROM dl_fragment WHERE sid=?", (doc["id"],)).fetchone()
        if assigned[0] and assigned[0] == assigned[1]:
            continue
        if not doc["meta"].get("automated") and linked_case(store, p, doc) is None:
            result.append(doc)
    return result


def assign(store, p, sid, case_id):
    cases.scoped(store, p, sid)
    cases.get(store.db, p, case_id)
    with store.db:
        for case in cases.list_cases(store.db, p):
            store.db.execute(
                "INSERT OR REPLACE INTO work_links VALUES(?,?,?)",
                (case["id"], sid, int(case["id"] == case_id)),
            )


def open_project(store, project):
    row = store.db.execute(
        "SELECT watermark FROM today_visits WHERE project=?", (project,)
    ).fetchone()
    latest = store.db.execute(
        "SELECT coalesce(max(id),0) FROM sources WHERE project=?", (project,)
    ).fetchone()[0]
    with store.db:
        store.db.execute(
            "INSERT OR REPLACE INTO today_visits VALUES(?,?)", (project, latest)
        )
    return row[0] if row else 0
