"""Project drafts and local, undoable commands for the spreadsheet editor."""

from pathlib import Path
import re
from wallfice.domain.language import fold
from .book import Book, BLANK, user_value, valid_addr
from .estimate import CATEGORIES, gather, make_estimate


class Draft:
    def __init__(self, db, project, ident, title, book, revision):
        self.db, self.project, self.id = (db, project, ident)
        self.title, self.book, self.revision = (title, book, revision)
        self.saved = book.snapshot()
        self.saved_data = book.data

    @classmethod
    def create(cls, store, p, title, data, *, book=None):
        if book is None:book = Book(data)
        with store.db:
            ident=store.db.execute("INSERT INTO sheet_drafts(project,title,original) VALUES(?,?,?)",
                                   (p,title,data)).lastrowid
            from wallfice.office.prices import index
            index(store.db,p,ident,book)
        return cls(store.db, p, ident, title, book, 0)

    @classmethod
    def open(cls, store, p, ident):
        r = store.db.execute('SELECT * FROM sheet_drafts WHERE project=? AND id=?', (p, ident)).fetchone()
        if not r:
            raise ValueError('Brak arkusza w bieżącym projekcie.')
        book = Book(r['original'], pending_state=True)
        book.restore(r['state'])
        return cls(store.db, p, r['id'], r['title'], book, r['revision'])

    def save(self):
        state = self.book.snapshot()
        if state == self.saved and self.book.data is self.saved_data:
            return
        with self.db:
            cur=self.db.execute("""UPDATE sheet_drafts SET original=coalesce(?,original),state=?,revision=revision+1
                    WHERE id=? AND project=? AND revision=?""",(None if self.book.data is self.saved_data else self.book.data,
                    state,self.id,self.project,self.revision))
            if cur.rowcount != 1:
                self.title = self.title + ' · kopia zmian'
                cur=self.db.execute("INSERT INTO sheet_drafts(project,title,original,state) VALUES(?,?,?,?)",
                                    (self.project,self.title,self.book.data,state))
                self.id, self.revision = (cur.lastrowid, 0)
            else:
                from wallfice.office.versions import remember
                remember(self.db,self.project,"xlsx",self.id,self.revision,self.saved_data,self.saved)
                self.revision += 1
            from wallfice.office.prices import index
            index(self.db,self.project,self.id,self.book)
        self.saved = state
        self.saved_data = self.book.data


def estimate_draft(store, p, prompt, *, require_rows=False, folder="", stop=lambda:False):
    from wallfice.office import guard
    from wallfice.office.desk_commands import positions, specified
    if not folder and not require_rows and positions(prompt):
        data,note=specified(prompt)
        if stop():raise InterruptedError('Anulowano kosztorys.')
        return Draft.create(store,p,'Kosztorys',data),note
    rows = gather(store, p, prompt, folder=folder, stop=stop)
    if require_rows and not rows:
        raise ValueError("W odczytanych dokumentach brak pozycji do kosztorysu. Wybierz folder z ofertą zawierającą nazwy, ilości i ceny albo wypróbuj przykład remontu.")
    data = make_estimate(rows)
    sids = {r['sid'] for r in rows}
    if stop():
        raise InterruptedError('Anulowano kosztorys.')
    if any(not guard.allows(store,p,sid,'document') for sid in sids):
        raise ValueError('Zmieniono uprawnienia źródeł. Ponów polecenie.')
    draft = Draft.create(store, p, 'Kosztorys', data)
    with store.db:
        guard.link(store.db,p,'xlsx',draft.id,sids)
    pending = sum((r['qty'] is None or r['price'] is None or (not r['currency']) for r in rows))
    msg=(f"Pozycje ze źródeł: {len(rows)}. Do uzupełnienia: {pending}." if rows else
         "Brak pasujących pozycji w ofertach projektu. Możesz wypełnić pusty kosztorys lub zaimportować ofertę.")
    return (draft, msg)


def edit_command(book, sheet, text):
    text = text.strip().rstrip('.')
    pattern = '(?:ustaw|zmień|zmien|wpisz)\\s+(?:komórkę\\s+|komorke\\s+)?([A-Za-z]{1,3}[1-9]\\d*)\\s+(?:na\\s+|=\\s*)(.+)'
    match = re.fullmatch(pattern, text, re.I)
    if match:
        addr = match[1].upper()
        valid_addr(addr)
        return {(sheet, addr): user_value(match[2])}
    match = re.fullmatch('wpisz\\s+(.+?)\\s+(?:w|do)\\s+([A-Za-z]{1,3}[1-9]\\d*)', text, re.I)
    if match:
        addr = match[2].upper()
        valid_addr(addr)
        return {(sheet, addr): user_value(match[1])}
    match = re.fullmatch('(?:zmien|ustaw|popraw)\\s+(ilosc|cene|stawke)\\s+(.+?)\\s+na\\s+(\\d+(?:[,.]\\d+)?)(?:\\s*(m2|m3|szt\\.?|m|h|kg|l|godz\\.?|pln|zl|eur|usd|gbp))?', fold(text))
    if not match:
        raise ValueError('Przykłady: „ustaw B5 na 50” lub „zmień ilość malowania na 50”.')
    field, phrase, value, unit = match.groups()
    words = [w[:4] for w in re.findall('[a-z0-9]+', phrase.split(' z ')[0]) if w not in ('dla', 'pozycji', 'pozycje')]
    if not words:
        raise ValueError('Podaj nazwę pozycji albo adres komórki.')
    hits = []
    for name in CATEGORIES:
        if name not in book.sheets:
            continue
        tab = book.sheets[name]
        for addr in tab.base.keys() | tab.changes.keys():
            if not re.fullmatch('A[1-9]\\d*', addr) or int(addr[1:]) < 5:
                continue
            desc = fold(str(book.raw(name, addr)[1] or ''))
            if all((w in desc for w in words)):
                hits.append((name, ('B' if field == 'ilosc' else 'D') + addr[1:]))
    if len(hits) != 1:
        raise ValueError('Znaleziono kilka pasujących pozycji lub żadnej. Wskaż adres komórki w wybranej zakładce.')
    name, addr = hits[0]
    if unit:
        existing = fold(str(book.raw(name, ('C' if field == 'ilosc' else 'F') + addr[1:])[1] or ''))
        canon = {'zl': 'pln', 'szt.': 'szt', 'godz.': 'h', 'godz': 'h'}
        if canon.get(existing, existing) != canon.get(unit, unit):
            raise ValueError('Jednostka polecenia różni się od jednostki pozycji. Sprawdź ją w arkuszu.')
    return {hits[0]: user_value(value)}
