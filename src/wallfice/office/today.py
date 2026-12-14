"""Decisions ranked within one project, using the same evidence as the case timeline."""

from dataclasses import dataclass
from datetime import date, timedelta
from . import actions, cases, goals, maildesk, work
from .catalog import fold


@dataclass
class Card(actions.Result):
    rank: int = 5
    cta: str = "Otwórz szkic"
    slot: str = ""
    mail: tuple = ()
    case_id: int = 0

    @property
    def fingerprint(self):
        if self.kind == "waiting":
            return f"waiting:{self.rows[0].sid}:{self.rows[0].quote}"
        if self.kind == "goal":
            return f"goal:{self.slot}:{self.reason}"
        return super().fingerprint


def entry(ev, value=""):
    return actions.Entry(
        ev["sid"], ev["idx"], ev["name"], ev["label"], ev["quote"], [value]
    )


def message_entry(doc, question):
    for i, part in enumerate(doc["parts"]):
        if part["label"] == "Treść wiadomości":
            return entry(cases.evidence(doc, i, question))
    return None


def incoming(store, p):
    by_case, by_id = {}, {}
    accounts = {
        r[0].casefold()
        for r in store.db.execute(
            "SELECT address FROM office_inputs WHERE project=? AND kind IN ('google','gmail')",
            (p,),
        )
    }
    for sid, account in maildesk.inbox(store, p):
        doc = store.source(sid)
        if not doc or doc["meta"].get("sender_address", "").casefold() in accounts:
            continue
        question = maildesk.question_of(doc, [])
        c = maildesk.linked_case(store, p, doc)
        record = doc, account, question
        by_id[sid] = record
        if c and (
            c not in by_case
            or (doc["meta"].get("date", ""), sid)
            > (by_case[c][0]["meta"].get("date", ""), by_case[c][0]["id"])
        ):
            by_case[c] = record
    return by_case, by_id


def source_rows(store, p, record):
    doc, account, question = record
    profile = maildesk.style_profile(
        store,
        p,
        account,
        maildesk.settings(store, p)[1],
        doc["meta"].get("sender_address", ""),
    )
    if not question:
        return [], profile, []
    lines, refs = maildesk.prepare(store, p, doc, question)
    rows = [r for r in [message_entry(doc, question)] if r]
    for ev in refs:
        source = cases.scoped(store, p, ev["sid"])
        idx = next(
            (
                i
                for i, part in enumerate(source["parts"])
                if part["label"] == ev["label"] and ev["quote"] in part["text"]
            ),
            None,
        )
        if idx is not None:
            rows.append(entry(dict(ev, idx=idx)))
    return lines, profile, rows


def cards(store, p, events, today=None):
    today = today or date.today()
    hidden = {
        r[0]
        for r in store.db.execute(
            """SELECT fingerprint FROM office_dismiss WHERE project=?
              UNION SELECT fingerprint FROM work_states WHERE project=? AND (action<>'later' OR until_day>?)""",
            (p, p, today.isoformat()),
        )
    }
    by_case, by_id = incoming(store, p)
    latest = {}
    for ev in events:
        if ev.mode != "Wcześniejszy zapis":
            latest[ev.case_id, ev.field] = ev
    output = []
    included = set()
    for (cid, field), ev in latest.items():
        if ev.mode not in ("Rozbieżność", "Propozycja"):
            continue
        code = ev.code
        title = {
            "Cena": f"Potwierdź cenę dostawy {code}",
            "Termin dostawy": f"Ustal termin dostawy {code}",
            "Ilość": f"Uzgodnij ilość dla {code}",
            "Status": f"Sprawdź status {code}",
        }[field]
        rows = [entry(ev.evidence, ev.value)]
        if ev.previous:
            rows.append(entry(ev.previous, ev.previous["value"]))
        if ev.mode == "Propozycja":
            reason = f"Zaproponowano zmianę na {ev.value}" + (
                f", a dotychczasowy zapis to {ev.baseline}." if ev.baseline else "."
            )
        else:
            filename = fold(ev.previous["name"])
            origin = (
                "W ofercie"
                if "ofert" in filename
                else (
                    "W zamówieniu"
                    if "zamowien" in filename
                    else "We wcześniejszym dokumencie"
                )
            )
            update = (
                "w mailu"
                if ev.evidence["name"].lower().endswith(".eml")
                else "w kolejnym dokumencie"
            )
            reason = f'{origin} widnieje {ev.previous["value"]}, a {update} {ev.value}.'
        record = by_id.get(ev.evidence["sid"]) or by_case.get(cid)
        lines, profile, proofs = (
            source_rows(store, p, record)
            if record
            else ([], maildesk.style_profile(store, p, 0, False), [])
        )
        question = {
            "Cena": "Którą cenę mamy przyjąć",
            "Termin dostawy": "Który termin dostawy mamy przyjąć",
            "Ilość": "Jaką ilość mamy przyjąć",
            "Status": "Jaki jest aktualny status",
        }[field]
        if ev.previous and ev.mode != "Propozycja":
            ask = question + f' dla {code}: {ev.previous["value"]} czy {ev.value}?'
        else:
            ask = f"Czy zmiana w sprawie {code} na {ev.value} jest już uzgodniona?"
        if field == "Termin dostawy":
            lines = [
                line
                for line in lines
                if "termin" not in line.casefold() and not line.startswith("Która data")
            ]
        if field == "Cena" and lines and ev.previous and ev.mode != "Propozycja":
            ask = f'Proszę też o potwierdzenie ceny po korekcie. W ofercie widnieje {ev.previous["value"]}, a w nowszym źródle {ev.value}.'
        draft = maildesk.compose(profile, [*lines, ask])
        mail = (record[0]["id"], record[1]) if record else ()
        if mail and record[2]:
            included.add(mail)
        for proof in proofs:
            if all(
                (r.sid, r.idx, r.quote) != (proof.sid, proof.idx, proof.quote)
                for r in rows
            ):
                rows.append(proof)
        output.append(
            Card(
                "decision",
                title,
                reason,
                [],
                rows,
                draft,
                rank=1 if ev.mode == "Propozycja" or field == "Cena" else 2,
                slot=f"case:{cid}:{field}",
                mail=mail,
                case_id=cid,
            )
        )
    reply_count = 0
    for sid in sorted(by_id, reverse=True):
        record = by_id[sid]
        doc, account, question = record
        if not question or (sid, account) in included:
            continue
        lines, profile, rows = source_rows(store, p, record)
        title = "Odpowiedz na pytanie · " + (doc["meta"].get("subject") or doc["name"])
        output.append(
            Card(
                "decision",
                title,
                question,
                [],
                rows,
                maildesk.compose(profile, lines),
                rank=3,
                slot=f"reply:{sid}",
                mail=(sid, account),
            )
        )
        if output[-1].fingerprint not in hidden and work.key(output[-1]) not in hidden:
            reply_count += 1
            if reply_count == 3:
                break
    for a in actions.actions(store, p, today):
        if a.kind not in ("dates", "check"):
            continue
        for row in a.rows:
            if a.kind == "dates":
                if any(
                    (e.case_id, e.field) in latest
                    and e.field == "Termin dostawy"
                    and e.evidence["sid"] == row.sid
                    and e.evidence["quote"] == row.quote
                    and (
                        latest[e.case_id, e.field].mode in ("Rozbieżność", "Propozycja")
                        or latest[e.case_id, e.field].value != e.value
                    )
                    for e in events
                ):
                    continue
                title = (
                    "Sprawdź płatność " + row.values[2]
                    if row.values[1] == "Sprawdź płatność"
                    else row.values[1].capitalize() + " · " + row.name
                )
                reason = (
                    "Termin w źródle przypada na "
                    + work.day_text(row.values[0], today).split(", ")[-1]
                    + "."
                )
                priority = (
                    0 if row.values[0] <= (today + timedelta(days=2)).isoformat() else 4
                )
            else:
                title, reason, priority = (
                    "Sprawdź odczyt · " + row.name,
                    row.values[1],
                    5,
                )
            output.append(
                Card(
                    a.kind,
                    title,
                    reason,
                    a.columns,
                    [row],
                    rank=priority,
                    cta="Sprawdź źródło",
                )
            )
    for row in work.waiting(store, p, today):
        draft = f"Dzień dobry,\n\nwracam do pytania w sprawie „{row.values[0]}”. {row.quote}\n\nPozdrawiam"
        output.append(
            Card(
                "waiting",
                "Przypomnij się w sprawie · " + row.values[0],
                f"Od wysłania pytania minęło {row.values[2]} dni.",
                [],
                [row],
                draft,
                rank=3,
                cta="Otwórz ponaglenie",
                slot=f"waiting:{row.sid}",
            )
        )

    for goal in store.db.execute(
        "SELECT * FROM follow_goals WHERE project=? AND archived=0 AND due<=? ORDER BY due,id",
        (p, (today + timedelta(days=1)).isoformat()),
    ):
        state = goals.evaluate(store, p, goal)
        if state["complete"]:
            continue
        output.append(
            Card(
                "goal",
                "Dopilnuj · " + goal["title"],
                f"Termin {goal['due']}. Brakuje: " + ", ".join(state["missing"]) + ".",
                [],
                [],
                rank=0,
                cta="Otwórz warunki",
                case_id=goal["case_id"],
                slot=str(goal["id"]),
            )
        )
    from . import delivery
    for case in cases.list_cases(store.db, p):
        for row in delivery.lines(store, p, case["id"]):
            ledger = delivery.entries(store, row["id"])
            for invoice in (e for e in ledger if e["kind"] == "Faktura"):
                issue, message, refs = delivery.reconciliation(row, ledger, invoice)
                if not issue:
                    continue
                proofs = [entry(cases.evidence(store.source(e["sid"]), e["part"], e["quote"])) for e in refs]
                output.append(Card("delivery", "Sprawdź fakturę · " + case["code"], row["label"] + " · " + message, [], proofs, rank=1, cta="Sprawdź rozliczenie", case_id=case["id"]))
    return sorted(
        (
            a
            for a in output
            if a.fingerprint not in hidden and work.key(a) not in hidden
        ),
        key=lambda a: (a.rank, -(a.rows[0].sid if a.rows else 0)),
    )[:3]
