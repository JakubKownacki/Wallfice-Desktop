"""Transactional acceptance with optimistic concurrency and project-scoped evidence."""

import json
from collections import defaultdict
from wallfice.ai.analysis import FIELDS, NAMES, parse_fact
from wallfice.domain.offers import value_of


def snapshot(store, project):
    return {r["key"]: r for r in store.rows(project)}


def checked_proof(store, project, fact, permitted):
    sid = fact["sid"]
    if sid not in permitted:
        raise ValueError("Źródło poza wybranymi plikami projektu.")
    source = store.source(sid)
    if not source or source["project"] != project:
        raise ValueError("Źródło nie należy do projektu.")
    idx, pos = fact["idx"], fact["offset"]
    if (
        type(idx) != int
        or not 0 <= idx < len(source["parts"])
        or type(pos) != int
        or pos < 0
    ):
        raise ValueError("Nieznany fragment.")
    pid = f"{sid}.{idx}.{pos}"
    clean = parse_fact(
        {k: fact[k] for k in ("field", "value", "unit", "part", "quote")},
        {pid: {"idx": idx, "offset": pos, "text": source["parts"][idx]["text"][pos:]}},
        source,
    )
    if not clean:
        raise ValueError("Brak wartości.")
    return clean


def apply_review(
    store,
    project,
    selected,
    columns,
    baseline,
    allowed,
    overrides=(),
    requests=(),
    dates=(),
    reports=(),
    command="",
):
    if not columns or any(k not in NAMES for k in columns):
        raise ValueError("Niepoprawne kolumny.")
    records = defaultdict(dict)
    for f in selected:
        k, field = f["key"], f["field"]
        if field not in FIELDS:
            raise ValueError("Nieznane pole oferty.")
        previous = records[k].get(field)
        if previous and previous["value"] != f["value"]:
            raise ValueError(
                "Wybierz jedną wartość dla spornego pola: " + k + " · " + NAMES[field]
            )
        records[k][field] = f
    changed = 0
    with store.db:
        store.db.execute("BEGIN IMMEDIATE")
        for key, fields in records.items():
            current = store.row(project, key)
            if current != baseline.get(key):
                raise ValueError(
                    "Wiersz "
                    + key
                    + " zmieniono po rozpoczęciu analizy. Ponów porównanie."
                )
            if not current and "key" not in fields:
                raise ValueError("Zaznacz oznaczenie nowej oferty " + key + ".")
            row = dict(current) if current else {f: None for f in FIELDS}
            if not current:
                row.update(
                    key=key,
                    locked=[],
                    correction=False,
                    date="",
                    idx=0,
                    quote="",
                    sid=None,
                )
            row["proofs"] = legacy_proofs(store, project, current) if current else {}
            for field, fact in fields.items():
                proof = checked_proof(store, project, fact, allowed)
                identity = fact.get("identity")
                if (
                    not identity
                    or identity["sid"] != fact["sid"]
                    or checked_proof(store, project, identity, allowed)["value"] != key
                ):
                    raise ValueError("Brak dowodu powiązania z oznaczeniem oferty.")
                val = proof["value"]
                if field == "key" and val != key:
                    raise ValueError("Niezgodne oznaczenie oferty.")
                if (
                    field in row["locked"]
                    and val != row[field]
                    and (key, field) not in overrides
                ):
                    raise ValueError(
                        "Pole zablokowane po ręcznej edycji: " + NAMES[field]
                    )
                if field in row["locked"] and val == row[field]:
                    continue
                if (
                    current
                    and value_of(current, field) == val
                    and row["proofs"].get(field)
                ):
                    continue
                if (key, field) in overrides:
                    row["locked"] = [x for x in row["locked"] if x != field]
                row[field] = val
                row["proofs"][field] = proof
                if field == "price" or row.get("sid") is None:
                    row.update(sid=proof["sid"], idx=proof["idx"], quote=proof["quote"])
            if "price" in fields and row.get("currency") not in (
                None,
                fields["price"]["unit"],
            ):
                raise ValueError(
                    "Waluta wybranej ceny jest inna. Sprawdź również pole Waluta."
                )
            if (
                row.get("currency")
                and "price" in row["proofs"]
                and row["proofs"]["price"]["unit"] != row["currency"]
            ):
                raise ValueError("Waluta nie odpowiada zaakceptowanej cenie.")
            row["ai"] = True
            if row != current:
                store.change(project, key, row, "Zastosowano porównanie")
                changed += 1
        verified_requests = [
            checked_proof(store, project, f, allowed) for f in requests
        ]
        prev = store.comparison_options(project)
        if reports:
            from wallfice.domain.scenario import requested_seats

            prev.update(
                reports=list(reports),
                scenario_seats=requested_seats(command),
                command=command,
            )
        if requests and any(f["field"] not in ("seats", "months") for f in requests):
            raise ValueError("Niepoprawne pole wymagań.")
        if verified_requests:
            prev["requirements"] = verified_requests
        prev.update(columns=list(columns), review_import=True)
        for f in dates:
            proof = checked_proof(store, project, f, allowed)
            if proof["field"] != "decision":
                raise ValueError("Niepoprawny termin.")
            sid, day = proof["sid"], proof["value"]
            exists = store.db.execute(
                """SELECT 1 FROM reminders r JOIN reminder_sources s ON s.reminder=r.id
                WHERE r.project=? AND r.day=? AND (s.source=? OR s.quote=?)""",
                (project, day, sid, proof["quote"]),
            ).fetchone()
            if not exists:
                src = store.source(sid)
                rid = store.db.execute(
                    "INSERT INTO reminders(project,title,day) VALUES(?,?,?)",
                    (project, "Decyzja o licencji · " + src["name"], day),
                ).lastrowid
                store.db.execute(
                    "INSERT INTO reminder_sources VALUES(?,?,?,?)",
                    (rid, sid, src["parts"][proof["idx"]]["label"], proof["quote"]),
                )
        store.put_options(project, prev)
    return changed


def legacy_proofs(store, project, row):
    """Locate evidence for older 0.2 rows without changing their JSON or undo log."""
    if row.get("ai"):
        return dict(row.get("proofs", {}))
    ids = [row["sid"]]
    for h in store.db.execute(
        "SELECT after FROM history WHERE project=? AND code=? ORDER BY id DESC",
        (project, row["key"]),
    ):
        old = json.loads(h[0])
        if old and old.get("sid") not in ids:
            ids.append(old["sid"])
    found = {}
    for sid in ids:
        src = store.source(sid)
        if not src or src["project"] != project:
            continue
        for idx, part in enumerate(src["parts"]):
            pid = f"{sid}.{idx}.0"
            pieces = {pid: dict(part, idx=idx, offset=0)}
            for q in part["text"].splitlines():
                for field in (
                    "price",
                    "currency",
                    "tax",
                    "scope",
                    "period",
                    "seats",
                    "supplier",
                    "key",
                ):
                    if field in found or field in row["locked"]:
                        continue
                    v = value_of(row, field)
                    if v is None:
                        continue
                    if field in ("price", "period", "tax", "currency") and (
                        sid != row["sid"] or q.strip() != row["quote"].strip()
                    ):
                        continue
                    try:
                        fact = parse_fact(
                            dict(
                                field=field,
                                value=v,
                                unit="PLN" if field == "price" else "",
                                part=pid,
                                quote=q.strip(),
                            ),
                            pieces,
                            src,
                        )
                    except (ValueError, TypeError, ArithmeticError):
                        continue
                    if fact:
                        found[field] = fact
    return found
