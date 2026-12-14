"""Follow the exact indexed source of each cost line, including file replacements."""
from dataclasses import dataclass
from decimal import Decimal
from wallfice.sheets.estimate import CATEGORIES, is_estimate
from .catalog import ACTIVE
from .desk_commands import sources, unit

def lines(book):
    if is_estimate(book):
        for sheet in CATEGORIES:
            for address in book.sheets[sheet].base.keys() | book.sheets[sheet].changes.keys():
                if address.startswith("M") and address[1:].isdigit() and int(address[1:]) >= 5:
                    digest = book.raw(sheet,address)[1]
                    if isinstance(digest,str) and len(digest) == 64:
                        yield sheet,address[1:],digest

def index(db, project, draft, book):
    db.execute("DELETE FROM cost_links WHERE project=? AND draft=?", (project,draft))
    db.executemany("INSERT OR IGNORE INTO cost_links VALUES(?,?,?)",
                   ((project,draft,digest) for _,_,digest in lines(book)))
    db.execute("INSERT OR IGNORE INTO cost_indexed VALUES(?,?)", (project,draft))

def stale_drafts(db, project):
    return db.execute(f"""SELECT DISTINCT t.id,t.title FROM cost_links l
        JOIN sheet_drafts t ON t.id=l.draft AND t.project=l.project
        WHERE l.project=? AND NOT EXISTS (SELECT 1 FROM hub_deal h WHERE h.project=l.project AND h.sheet=t.id AND h.active=0)
        AND NOT EXISTS (SELECT 1 FROM sources s JOIN office_docs d ON d.sid=s.id
          WHERE s.project=l.project AND s.hash=l.source_hash AND {ACTIVE})
        ORDER BY t.id DESC""", (project,)).fetchall()

@dataclass
class Change:
    sheet: str
    row: str
    name: str
    price: object
    quantity: object
    file: str
    quote: str
    replacement: dict | None
    currency: str

    def edits(self):
        item = self.replacement
        if not item:
            raise ValueError("Brak jednoznacznego zamiennika tej pozycji.")
        values = {"D":("number",item["price"]), "J":("text",item["file"]),
                  "K":("text",item["label"]), "L":("text",item["quote"]),
                  "M":("text",item["digest"]), "N":("number",item["idx"])}
        return {(self.sheet,col+self.row): val for col,val in values.items()}

def review(store, project, book, *, included_only=False):
    result = []
    matches = {}
    for sheet,row,digest in lines(book):
        def val(col):
            return book.raw(sheet,col+row)[1]
        if not val("A") or (included_only and str(val("H")).casefold()!="tak"):
            continue
        if digest not in matches:
            current = store.db.execute(f"""SELECT 1 FROM sources s JOIN office_docs d ON d.sid=s.id
                WHERE s.project=? AND s.hash=? AND {ACTIVE}""", (project,digest)).fetchone()
            if current:
                matches[digest] = None
                continue
            ids = {r[0] for r in store.db.execute("""SELECT DISTINCT o.sid FROM old_origins h
                JOIN sources s ON s.id=h.sid AND s.project=h.project
                JOIN office_origins o ON o.input=h.input AND o.item=h.item
                JOIN office_inputs i ON i.id=o.input AND i.project=h.project
                WHERE h.project=? AND s.hash=? AND o.active AND o.sid IS NOT NULL""", (project,digest))}
            matches[digest] = []
            if len(ids)==1:
                for doc in sources(store,project,lambda:False,ids=ids):
                    for fact in doc["facts"]:
                        if fact["kind"]=="price" and not fact.get("period"):
                            matches[digest].append(dict(fact, digest=doc["hash"],file=doc["name"],
                                label=doc["parts"][fact["idx"]]["label"]))
        if matches[digest] is None:
            continue
        candidates = [r for r in matches[digest] if r["name"]==val("A") and r["currency"]==val("F")
                      and unit(r["unit"])==unit(str(val("C") or "")) and r["basis"]==val("G")]
        replacement = candidates[0] if len(candidates)==1 and book.raw(sheet,"D"+row)[0]=="number" else None
        result.append(Change(sheet,row,str(val("A")),val("D"),val("B"),str(val("J")),str(val("L")),
                             replacement,str(val("F") or "")))
    return sorted(result,key=lambda r:(r.sheet,int(r.row)))

def total(quantity,price):
    from decimal import ROUND_HALF_UP
    return (Decimal(str(quantity))*Decimal(str(price))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def backfill(store,project,stop):
    from wallfice.sheets.workspace import Draft
    rows = store.db.execute("""SELECT t.id FROM sheet_drafts t LEFT JOIN cost_indexed i
        ON t.id=i.draft AND t.project=i.project WHERE t.project=? AND i.draft IS NULL LIMIT 4""",
        (project,)).fetchall()
    for row in rows:
        if stop():
            break
        try:
            draft=Draft.open(store,project,row[0])
        except (ValueError, OSError, KeyError):
            with store.db:
                store.db.execute("INSERT OR IGNORE INTO cost_indexed VALUES(?,?)",(project,row[0]))
            continue
        with store.db:
            store.db.execute("BEGIN IMMEDIATE")
            if store.db.execute("SELECT 1 FROM sheet_drafts WHERE id=? AND project=? AND revision=?",
                                (draft.id,project,draft.revision)).fetchone():
                index(store.db,project,draft.id,draft.book)
    return len(rows)==4
