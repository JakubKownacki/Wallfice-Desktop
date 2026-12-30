"""One route from the command field or Ctrl+K to a saved, playable deck."""

from datetime import date, timedelta
from pathlib import Path
import re
from PySide6.QtWidgets import QFileDialog
from ..office import education as ed
from ..office.edu_store import Deck
from ..domain.language import fold

FILTER = "Materiały (*.pdf *.docx *.pptx *.epub *.xlsx *.csv *.tsv *.txt *.md *.png *.jpg *.jpeg *.webp *.bmp *.tif *.tiff)"
ACCEPTED = set(FILTER.split("(")[1][:-1].replace("*", "").split())


def flash_request(command):
    q = " ".join(re.findall(r"[a-z0-9]+", fold(command.partition("|")[0])))
    # Other tools (including the existing AI: Tekst i notatki export) keep their own commands.
    return bool(
        re.match(
            r"^(?:ai )?(?:prosze )?(?:(?:zrob|przygotuj|stworz|uloz|utworz|zbuduj|generuj|wygeneruj|chce|potrzebuje) "
            r"(?:(?:dla mnie|mi|z tego dokumentu|z pliku|z tego pliku|zestaw|nowe|krotkie|do nauki|okolo|po) )?)?"
            r"(?:[0-9]{1,5} )?(?:fiszki|fiszek|fiszke|flashcards)(?: |$)",
            q,
        )
    )


def choose_files(parent):
    return [Path(p) for p in QFileDialog.getOpenFileNames(parent, "Dodaj materiał do nauki", "", FILTER)[0]]


def check_paths(paths):
    if len(paths) > 25:
        raise ValueError("Dodaj maksymalnie 25 plików za jednym razem.")
    for p in paths:
        if p.suffix.lower() not in ACCEPTED or not p.is_file():
            raise ValueError(f"{p.name} · wybierz PDF, DOCX, PPTX, EPUB, XLSX, CSV, TSV, tekst lub obraz.")


def read_material(paths, cancel, progress, extra=""):
    from ..office import personal

    check_paths(paths)
    parts = [extra] if extra else []
    size = len(extra)
    for i, path in enumerate(paths, 1):
        if cancel.is_set():
            raise InterruptedError("Anulowano odczyt.")
        progress(f"Odczyt materiału   {i} / {len(paths)}")
        try:
            if path.suffix.lower() in (".xlsx", ".csv", ".tsv"):
                from ..office.edu_table import material
                part = material(path,cancel)
            elif path.suffix.lower() in (".epub", ".md"):
                from .library_view import pages

                part = "\n".join(body for _, body in pages(path))
            else:
                part = personal.text_from(path, cancel.is_set)
        except ValueError as exc:
            raise ValueError(f"{path.name} · {exc}") from exc
        if not part.strip():
            raise ValueError(f"Brak czytelnej treści w {path.name}. Spróbuj wyraźniejszego zdjęcia.")
        size += len(part) + 2 * bool(parts)
        if size > ed.MAX_TEXT:
            raise ValueError("Podziel materiał na rozdziały.")
        parts.append(part.strip())
    return "\n\n".join(parts)


def prepare(command, raw, source, title):
    q = fold(command.partition("|")[0])
    count = re.search(r"\b(\d{1,5})\s+(?:fiszek|fiszki|fiszke|flashcards)\b", q)
    if count and not 1 <= int(count[1]) <= ed.MAX_CARDS:
        raise ValueError("Podaj liczbę fiszek od 1 do 5000.")
    cards = ed.sample_cards(ed.make_cards(raw), int(count[1]) if count else ed.MAX_CARDS)
    if not cards:
        raise ValueError("Nie znalazłem pytań. Wklej zdania albo pary hasło – definicja.")
    offset, subject = ed.goal_info(command.partition("|")[0] + " " + title)
    day = date.today()
    deadline = day + timedelta(days=7 if offset is None else offset)
    return Deck(
        0,
        subject or "Ogólne",
        "",
        title[:105],
        raw,
        cards,
        deadline,
        min(10, max(1, ed.daily_plan(len(cards), day, deadline))),
        source,
    )


def run_flashcards(start, command, paths=None, material=""):
    from .edu import open_edu

    files = list(start.paths if paths is None else paths)
    extra = material.strip() or command.partition("|")[2].strip()
    if not files and not extra:
        files = choose_files(start)
        if not files:
            return
    check_paths(files)
    edu = open_edu(start)
    if edu.busy:
        raise ValueError("Poczekaj na zakończenie poprzedniego zadania.")
    source = ", ".join(p.name for p in files) or "Wklejony tekst"
    title = files[0].stem if files else extra.splitlines()[0][:55]
    if len(files) > 1:
        title += f" i {len(files) - 1} poz."

    def task(cancel, progress):
        raw = read_material(files, cancel, progress, extra)
        progress("Układanie fiszek z materiału…")
        return prepare(command, raw, source, title)

    def show(deck):
        # Quick creation is independent of the editor. Do not clear an existing draft.
        edu.lib.save(deck)
        edu.deck = deck
        edu.in_review = False
        edu.begin("Fiszki", "Całość")

    if files or len(extra) > 10000:
        edu.job("Tworzenie fiszek", task, show)
    else:
        show(prepare(command, extra, source, title))
    return edu


def bounded_ai(home, cancel, progress, task, fallback=None, seconds=45):
    """Use one end-to-end budget including model verification and startup."""
    from . import comparison
    from time import monotonic
    from ..ai.engine import Canceled

    deadline = monotonic() + seconds

    class Budget:
        def is_set(self):
            return cancel.is_set() or monotonic() >= deadline

        def wait(self, delay):
            return cancel.wait(max(0, min(delay, deadline - monotonic()))) or self.is_set()

    limit = Budget()
    try:
        with comparison.server(home, limit, progress) as engine:
            answer = task(engine, limit, progress)
            if not limit.is_set():
                return answer
            raise Canceled("Przekroczono czas.")
    except (OSError, ValueError, RuntimeError) as exc:
        if cancel.is_set():
            raise
        if limit.is_set():
            reason = "Upłynął czas na odpowiedź AI."
        elif fallback is not None:
            reason = "AI nie ukończyło zadania. " + str(exc)[:180]
        else:
            raise
        if fallback is not None:
            return fallback(reason)
        raise ValueError(reason + " Wróć do klucza lub spróbuj krótszego pytania.") from exc
