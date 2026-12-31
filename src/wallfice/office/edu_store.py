"""Per-project study library. All writes happen on the application thread."""

import json
from datetime import date, timedelta
from dataclasses import asdict, dataclass
from .education import Card, MAX_CARDS, MAX_TEXT, daily_plan
from . import planner


def pack(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


@dataclass
class Deck:
    uid: int
    subject: str
    chapter: str
    title: str
    text: str
    cards: list
    exam: date
    goal: int
    source: str


class Library:
    def __init__(self, db, project):
        from .personal import init

        init(db)
        self.db = db
        self.project = str(project)
        with db:
            db.execute("""CREATE TABLE IF NOT EXISTS edu_sets(
                id INTEGER PRIMARY KEY AUTOINCREMENT, project TEXT NOT NULL, subject TEXT,
                chapter TEXT, title TEXT, material TEXT, cards TEXT, exam TEXT, goal INTEGER,
                source TEXT, touched TEXT DEFAULT CURRENT_TIMESTAMP, draft TEXT DEFAULT '')""")
            db.execute("""CREATE TABLE IF NOT EXISTS edu_results(
                deck INTEGER, card TEXT, level INTEGER, due TEXT, missed INTEGER,
                PRIMARY KEY(deck,card))""")
            db.execute("""CREATE TABLE IF NOT EXISTS edu_log(
                deck INTEGER, card TEXT, day TEXT, correct INTEGER, mode TEXT)""")
            db.execute("CREATE INDEX IF NOT EXISTS edu_days ON edu_log(deck,day)")
            db.execute("CREATE TABLE IF NOT EXISTS edu_links(item INTEGER PRIMARY KEY,deck INTEGER)")
            db.execute(
                "CREATE TRIGGER IF NOT EXISTS edu_unlink AFTER DELETE ON dom_items BEGIN DELETE FROM edu_links WHERE item=old.id; END"
            )
            db.execute("CREATE TABLE IF NOT EXISTS edu_drafts(project TEXT PRIMARY KEY, content TEXT)")
            db.execute("CREATE TABLE IF NOT EXISTS learning(card TEXT PRIMARY KEY,level INTEGER,due TEXT)")

    def list(self):
        return list(
            self.db.execute(
                """SELECT id,subject,chapter,title,exam FROM edu_sets
             WHERE project=? ORDER BY touched DESC,id DESC""",
                (self.project,),
            )
        )

    def load(self, uid):
        row = self.db.execute(
            """SELECT id,subject,chapter,title,material,cards,exam,goal,source
               FROM edu_sets WHERE id=? AND project=?""",
            (uid, self.project),
        ).fetchone()
        if row is None:
            raise ValueError("Otwórz zestaw w projekcie, w którym go zapisano.")
        return Deck(*row[:5], [Card(**d) for d in json.loads(row[5])], date.fromisoformat(row[6]), *row[7:])

    def save(self, d):
        if not d.title.strip() or not d.subject.strip() or not d.cards:
            raise ValueError("Podaj przedmiot, nazwę i co najmniej jedną kartę.")
        if len(d.cards) > MAX_CARDS or len(d.text) > MAX_TEXT:
            raise ValueError("Podziel materiał na rozdziały.")
        if any(not c.q.strip() or not c.main for c in d.cards):
            raise ValueError("Każde pytanie potrzebuje odpowiedzi.")
        if len({c.key for c in d.cards}) != len(d.cards):
            raise ValueError("Zestaw zawiera identyczne pary. Zmień treść lub usuń powtórzenie.")
        values = (
            d.subject,
            d.chapter,
            d.title,
            d.text,
            pack([asdict(c) for c in d.cards]),
            d.exam.isoformat(),
            d.goal,
            d.source,
        )
        with self.db:
            if d.uid:
                self.load(d.uid)
                self.db.execute(
                    """UPDATE edu_sets SET subject=?,chapter=?,title=?,material=?,cards=?,
                         exam=?,goal=?,source=?,touched=CURRENT_TIMESTAMP,draft='' WHERE id=?""",
                    (*values, d.uid),
                )
            else:
                d.uid = self.db.execute(
                    """INSERT INTO edu_sets
                    (subject,chapter,title,material,cards,exam,goal,source,project) VALUES (?,?,?,?,?,?,?,?,?)""",
                    (*values, self.project),
                ).lastrowid
                # Preserve intervals from the earlier, hash-only learning table.
                old = {row[0]: row[1:] for row in self.db.execute("SELECT card,level,due FROM learning")}
                for c in d.cards:
                    if c.key in old:
                        lev, due = old[c.key]
                        self.db.execute(
                            "INSERT INTO edu_results VALUES(?,?,?,?,?)",
                            (d.uid, c.key, lev, due, int(not lev)),
                        )
        return d

    def remove(self, uid):
        self.load(uid)
        with self.db:
            for table in ("edu_log", "edu_results", "edu_links"):
                self.db.execute(f"DELETE FROM {table} WHERE deck=?", (uid,))
            self.db.execute("DELETE FROM edu_sets WHERE id=?", (uid,))

    def draft(self, content=None):
        if content is None:
            raw = self.db.execute(
                "SELECT content FROM edu_drafts WHERE project=?", (self.project,)
            ).fetchone()
            return json.loads(raw[0]) if raw else {}
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO edu_drafts VALUES(?,?)", (self.project, pack(content)))

    def save_session(self, uid, data):
        with self.db:
            self.db.execute(
                "UPDATE edu_sets SET draft=?,touched=CURRENT_TIMESTAMP WHERE id=? AND project=?",
                (pack(data) if data else "", uid, self.project),
            )

    def session(self, uid):
        raw = self.db.execute(
            "SELECT draft FROM edu_sets WHERE id=? AND project=?", (uid, self.project)
        ).fetchone()
        return json.loads(raw[0]) if raw and raw[0] else None

    def order_score(self, uid, card, good, mode):
        with self.db:
            self.db.execute(
                "INSERT INTO edu_log VALUES(?,?,?,?,?)",
                (uid, card.key, date.today().isoformat(), int(good), mode),
            )

    def score(self, uid, card, good, mode, today=None):
        day = today or date.today()
        prev = self.db.execute(
            "SELECT level,due FROM edu_results WHERE deck=? AND card=?", (uid, card.key)
        ).fetchone()
        level = 0 if not good else min(6, (prev[0] if prev else 0) + 1)
        if prev and good and prev[1] > day.isoformat():
            level = prev[0] or 1
        due = day + timedelta(days=(0, 1, 2, 4, 7, 14, 30)[level])
        with self.db:
            self.db.execute(
                "INSERT OR REPLACE INTO edu_results VALUES(?,?,?,?,?)",
                (uid, card.key, level, due.isoformat(), int(not good)),
            )
            self.db.execute(
                "INSERT INTO edu_log VALUES(?,?,?,?,?)", (uid, card.key, day.isoformat(), int(good), mode)
            )
        return due

    def status(self, deck, today=None):
        day = (today or date.today()).isoformat()
        known = {
            r[0]: r[1:]
            for r in self.db.execute(
                "SELECT card,level,due,missed FROM edu_results WHERE deck=?", (deck.uid,)
            )
        }
        return [known.get(c.key, (0, day, 0)) for c in deck.cards]

    def queue(self, deck, scope, today=None):
        today = today or date.today()
        status = self.status(deck, today)
        ids = sorted(range(len(status)), key=lambda i: (-status[i][2], status[i][1], status[i][0]))
        if scope == "Błędy":
            return [i for i in ids if status[i][2]]
        if scope == "Całość":
            return ids
        ids = [i for i in ids if status[i][1] <= today.isoformat()]
        if scope == "Na dziś":
            done = self.finished_today(deck, today)
            total = daily_plan(len(ids) + done, today, deck.exam)
            return ids[: max(max(total, deck.goal) - done, sum(s[2] for s in status))]
        return ids

    def difficult(self, deck):
        questions = {c.key: c.q for c in deck.cards}
        rows = self.db.execute(
            """SELECT card, count(*)-sum(correct) AS misses, count(*) AS tries
            FROM edu_log WHERE deck=? AND mode!='Kolejność'
            GROUP BY card HAVING misses>0 ORDER BY misses DESC, tries ASC, card""",
            (deck.uid,),
        )
        return [(questions[key], misses, tries) for key, misses, tries in rows if key in questions][:5]

    def finished_today(self, deck, today):
        # Exclude repeated drills, retired cards and mistakes still due today.
        completed = {
            r[0]
            for r in self.db.execute(
                """SELECT DISTINCT l.card FROM edu_log l
            JOIN edu_results r ON r.deck=l.deck AND r.card=l.card
            WHERE l.deck=? AND l.day=? AND l.correct=1 AND r.due>? AND l.mode!='Kolejność'""",
                (deck.uid, today.isoformat(), today.isoformat()),
            )
        }
        return sum(c.key in completed for c in deck.cards)

    def attempts(self, deck=None, today=None):
        today = today or date.today()
        rows = self.db.execute(
            """SELECT l.day,count(*),sum(l.correct),count(distinct l.card) FROM edu_log l
            JOIN edu_sets d ON l.deck=d.id WHERE d.project=? AND (? IS NULL OR d.id=?)
            GROUP BY l.day""",
            (self.project, deck, deck),
        )
        history = {r[0]: r[1:] for r in rows}
        day = today if today.isoformat() in history else today - timedelta(days=1)
        streak = 0
        while day.isoformat() in history:
            streak += 1
            day -= timedelta(days=1)
        return history, streak

    def schedule(self, deck, when, amount):
        planner.init(self.db)
        item = planner.put(
            self.db,
            ("Wallfice Edu · " + deck.title)[:120],
            "Termin",
            when.isoformat(),
            "18:00",
            0,
            body=f"{deck.subject} · {deck.chapter}\nLiczba kart w planie: {amount}",
        )
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO edu_links VALUES(?,?)", (item, deck.uid))
        return item
