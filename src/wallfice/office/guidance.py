"""Find actionable instructions and source-grounded content in one project."""
import re
from . import cases, maildesk, memory
from wallfice.domain.language import fold

# A case or model number must describe one item before a general document can
# contribute a fact to an email. Free-text similarity alone is not sufficient.
CODE = re.compile(r"\b[a-z]{1,10}[-/]\d[\w/-]*\b", re.I)
FIELDS = (
    (r"cen[ayęe]|koszt|staw[kc]|wycen", r"(?:cena|koszt|stawka)(?: jednostkow[ay])?(?: netto| brutto)?"),
    (r"termin.{0,30}(?:dostaw|realizac)|kiedy.{0,30}dostaw", r"termin (?:dostawy|realizacji)"),
    (r"godzin|otwart", r"godziny (?:pracy|odbioru|otwarcia)"),
    (r"adres|gdzie", r"adres (?:odbioru|dostawy|serwisu)"),
    (r"gwaranc", r"(?:procedura|okres|warunki) gwarancji"),
    (r"reklamac", r"(?:procedura|termin|adres) reklamacji"),
    (r"zwrot", r"(?:procedura|termin|adres) zwrotu"),
    (r"kontakt|telefon", r"(?:telefon|kontakt) (?:do serwisu|biura|serwisu)"),
)
FILLER = {"jak","jaki","jaka","jakie","moge","mogę","mam","gdzie","zrobic","zrob","chcę",
          "chce","prosze","czy","sie","jest","dla","znalezc","szukam","prosba","dotyczy"}


def find_material(store, project, query, limit=6):
    words = [w for w in memory.tokens(query) if w not in FILLER]
    if not words:
        return []
    variants = [query, " ".join(words), " ".join(words[-3:]), *list(reversed(words))[:4]]
    entries = {}
    for variant in dict.fromkeys(variants):
        for hit in memory.search(store.db, project, variant, limit=12):
            if hit.sid in entries:
                continue
            entry = memory.evidence(store, hit, query)
            if entry:
                text = fold(entry.quote + " " + entry.name)
                score = sum(w in text for w in words)
                if score:
                    entries[hit.sid] = (score, entry)
        if len(entries) >= limit:
            break
    return [entry for _, entry in sorted(entries.values(), key=lambda x: -x[0])[:limit]]


def label_matches(label, pattern, question):
    if not re.fullmatch(pattern, label):
        return False
    # Similar labels can identify different addresses, dates or prices.
    for family in (("dostaw","serwis","odbior"), ("netto","brutto"), ("dostaw","realizac")):
        specific = [term for term in family if term in question]
        if specific and any(term in label for term in family) and not any(term in label for term in specific):
            return False
    return True


def documented_field(store, project, doc, question):
    match = next((field for trigger, field in FIELDS if re.search(trigger, fold(question))), None)
    how_to = bool(re.search(r"\bjak\b", fold(question)))
    if not match and not how_to:
        return [], []
    codes = set(CODE.findall(fold(doc["meta"].get("subject", "") + " " + question)))
    if len(codes) > 1:
        return [], []
    code = next(iter(codes), "")
    facts = {}
    terms = [t for t in memory.tokens(CODE.sub(" ", fold(question))) if len(t) >= 4 and t not in FILLER]
    field_word = next((w for w in ("zwrot","reklamac","gwaranc","adres","godzin","telefon","kontakt") if w in fold(question)), "")
    if not code and (not field_word or not match):
        return [], []
    hits = memory.search(store.db, project, code or field_word, limit=61)
    if len(hits) > 60:
        return [], []
    for hit in hits:
        if hit.ext == ".eml":
            continue
        source = store.source(hit.sid)
        # Documents spanning unrelated customers/orders need an explicit case link.
        identifiers = set(CODE.findall(fold(hit.name + "\n" + "\n".join(p["text"] for p in source["parts"]))))
        general = re.match(r"^(?:zasady ogolne|regulamin firmy|procedura ogolna)\b", fold(hit.name).replace("_", " "))
        if (code and identifiers != {code}) or (not code and (identifiers or not general)):
            continue
        for index, part in enumerate(source["parts"]):
            for line in part["text"].splitlines():
                line = line.strip()
                label, sep, value = line.partition(":")
                if match:
                    basis = {v for v in ("brutto","netto") if v in fold(question)}
                    if basis and not all(v in fold(line) for v in basis):
                        continue
                    if not (sep and label_matches(fold(label.strip()), match, fold(question)) and 1 <= len(value.strip()) <= 160):
                        continue
                else:
                    # An extractive answer requires a specific item, a procedural sentence
                    # and two matching subject words. Quoted questions are not instructions.
                    normalized = fold(line)
                    if (not code or len(line) > 250 or "?" in line or len(terms) < 2
                            or not all(t in normalized for t in terms)
                            or not re.match(r"(?:aby |zeby |nalezy |najpierw |instrukcja:|procedura:)", normalized)):
                        continue
                facts.setdefault(fold(line), cases.evidence(source, index, line))
    refs = list(facts.values())
    if len(refs) == 1:
        return [refs[0]["quote"].rstrip(".") + "."], refs
    if refs:
        return ["W dokumentach są różne informacje. Czy mogę prosić o potwierdzenie aktualnych ustaleń?"], refs
    return [], []


def reply_suggestion(store, project, sid):
    doc = store.source(sid)
    if not doc or doc["project"] != project or doc["ext"] != ".eml":
        raise ValueError("Wiadomość nie należy do tego projektu.")
    question = maildesk.question_of(doc, maildesk.notes(store, sid))
    if not question:
        return "", [], "Ta wiadomość nie zawiera rozpoznanej prośby. Możesz napisać odpowiedź poniżej."
    sentences, refs = maildesk.prepare(store, project, doc, question)
    edits = store.db.execute("SELECT DISTINCT draft FROM desk_replies WHERE project=? AND sid=? AND edited AND visible LIMIT 2", (project,sid)).fetchall()
    if len(edits) == 1:
        return edits[0][0], refs, "Otworzono treść poprawioną w Asystencie poczty."
    account = store.db.execute("SELECT i.id FROM office_origins o JOIN office_inputs i ON o.input=i.id WHERE o.sid=? AND i.project=? AND o.active AND i.kind IN ('google','gmail') ORDER BY i.id LIMIT 1", (sid, project)).fetchone()
    profile = maildesk.style_profile(store, project, account[0] if account else 0, maildesk.settings(store, project)[1], doc["meta"].get("sender_address", ""))
    hint = "Sprawdź szkic i przytoczone źródła." if refs else "Brak potwierdzenia w dokumentach. Sprawdź propozycję odpowiedzi."
    return maildesk.compose(profile, sentences), refs, hint


TASKS = (
    (r"kosztorys|wycen", "Zrób kosztorys", "Dodaj folder z ofertami. Po odczycie utwórz arkusz, sprawdź pozycje i wybierz „Pobierz XLSX”.", "estimate"),
    (r"grafik|dyzur", "Ułóż grafik pracy", "Otwórz grafik, dodaj pracowników i określ zmiany. Sprawdź wynik przed zapisem arkusza.", "schedule"),
    (r"pocz[tć]|mail|odpowie", "Przygotuj odpowiedź na maila", "Otwórz wiadomość i wybierz „Przygotuj odpowiedź”. Sprawdź źródło oraz treść przed zapisaniem szkicu.", "mail"),
    (r"uporzad|posort|sortow|porzad", "Uporządkuj dokumenty", "Wybierz folder, przejrzyj proponowane miejsca i zatwierdź przenoszenie.", "sort"),
    (r"\bpdf\b", "Napisz PDF", "Wpisz tekst, a następnie otwórz podgląd i zapisz gotowy PDF.", "pdf"),
    (r"arkusz|excel|xlsx|tabel", "Utwórz arkusz", "Wpisz dane do komórek. Wybierz „Pobierz XLSX”, aby zapisać plik na komputerze.", "xlsx"),
    (r"word|docx|pismo|dokument tekstowy", "Napisz dokument", "Wpisz treść, ustaw wygląd tekstu i zapisz plik DOCX.", "docx"),
)


def task_for(query):
    return next((row[1:] for row in TASKS if re.search(row[0], fold(query))), None)
