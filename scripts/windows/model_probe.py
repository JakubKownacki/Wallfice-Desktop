"""Run only with the interpreter from an isolated Windows test installation."""

from pathlib import Path
import tempfile
import sys
from threading import Event

root = Path(sys.executable).resolve().parents[1]
sys.path.insert(0, str(root / "src"))
from wallfice.ai.engine import MODEL, Server
from wallfice.ui.comparison import model_path
from wallfice.office import guard, project_pack

def check_studio(model):
    """Use a synthetic brief and the installed CPU model, then reopen both files."""
    from io import BytesIO
    from pptx import Presentation
    from pypdf import PdfReader
    from wallfice.office.atelier import presentation,suggest
    from wallfice.ui.cv_print import Book
    stop=Event()
    bio=suggest(model,'Projektantka. Studio Forma w latach 2020-2023. Przygotowałam plakaty i skład katalogów. Znam program InDesign i program Figma.',True,1,stop,print)
    print('CV:',bio,flush=True)
    raw=Book(dict(bio,name='Projekt testowy',role='Projektantka'),'Błękitny profil').pdf()
    assert len(PdfReader(BytesIO(raw)).pages)>=1 and bio.get('bio')
    deck=suggest(model,'Warsztaty dla uczniów: Jak założyć ogród? Zacznij od wyboru słonecznego miejsca. Przygotuj ziemię i posadź zioła. Zakończ omówieniem podlewania.',False,3,stop,print)
    print('PPTX:',deck,flush=True)
    ppt=presentation(deck,'Romantyzm')
    assert len(Presentation(BytesIO(ppt)).slides)==4
    print('OK Qwen CV PDF and PPTX')
    import os
    from wallfice.office import director
    if os.environ.get('SYSTEM_NAME')=='windows-2022':
        prompt='Stwórz profesjonalną prezentację o kosmosie, 15 slajdów, ciemny motyw, ilustracje, ciekawostki i animacje. Zapisz jako PowerPoint.'
        title,files=director.make(model,prompt,[],stop,print)
        with tempfile.TemporaryDirectory() as output:
            result=project_pack.save(output,title,files)
            slides=Presentation(str(result['pptx'])).slides
            assert len(slides)==15 and all(len(s.shapes)>40 and 'animEffect' in s._element.xml for s in slides)
            assert len({s.shapes[2].text for s in slides})==15
            assert all('https://science.nasa.gov/' in s.notes_slide.notes_text_frame.text for s in slides)
            check_dir=Path(os.environ['RUNNER_TEMP'])/'rc7-output'
            check_dir.mkdir(exist_ok=True)
            (check_dir/'Kosmos-Wallfice.pptx').write_bytes(files['pptx'])
            print('OK 15 slides', [s.shapes[2].text for s in slides],flush=True)
            _,other=director.make(model,'AI: przygotuj prezentację o sadzeniu ziół na balkonie, 8 slajdów oraz DOCX',[],stop,print)
            from docx import Document
            assert len(Document(BytesIO(other['docx'])).paragraphs)>=8
            extra=Presentation(BytesIO(other['pptx'])).slides
            assert len(extra)==len({s.shapes[2].text for s in extra})==8
            assert all('animEffect' in s._element.xml for s in extra)
            (check_dir/'Ziolo-Wallfice.pptx').write_bytes(other['pptx'])
            # The program receives only the ordinary command, not a built-in lesson.
            prompt='AI: Prezentacja o literaturze, 6 slajdów, styl literacki i animacje. Materiał: Adam Mickiewicz: „Romantyczność” i spór o to, komu wierzyć. Miej serce i patrzaj w serce!; W biały dzień: W miasteczku Karusia rozmawia ze zmarłym Jasieńkiem. Ludzie widzą dziewczynę, ale kogo widzi ona?; Dwie pory dnia: Dla obserwatora jest jasno, a Karusia mówi do ukochanego, jakby przyszła noc. Które słowa przenoszą nas z ulicy do świata Karusi?; Głosy z tłumu: Zebrani proszą o modlitwę. Starzec ufa własnym oczom i odrzuca opowieść o duchu.; Kto opowiada?: Narrator zaczyna wśród obserwatorów, a potem sam płacze i się modli. W którym momencie staje po stronie Karusi?; Po lekturze: Czy trzeba wierzyć w duchy, żeby uwierzyć w cierpienie Karusi? Wybierz wers, który uzasadnia twoją odpowiedź.'
            _,lesson=director.make(None,prompt,[],stop,print)
            literature=Presentation(BytesIO(lesson['pptx'])).slides
            assert len(literature)==6 and literature[0].shapes[5].text=='Miej serce i patrzaj w serce!'
            assert all('animEffect' in s._element.xml for s in literature)
            (check_dir/'Mickiewicz-Wallfice.pptx').write_bytes(lesson['pptx'])
            print('OK 6 slides from literary notes')
            from wallfice.ui.tool_commands import resolve
            from wallfice.ui.launchpad import ALL
            assert len(ALL)==119 and all(resolve('AI: '+name,ALL)==(k,'') for k,name in ALL.items())
            print('OK 119 AI commands')
            print('OK general deck and DOCX', [s.shapes[2].text for s in extra],flush=True)


def check_manuscript(engine, home):
    """Test the installed inference engine with a synthetic, non-personal brief."""
    from io import BytesIO
    import sqlite3
    from docx import Document
    from pypdf import PdfReader
    from wallfice.office import books
    from wallfice.ui.design.manuscript import writing_idea

    idea = writing_idea("Napisz kryminał o zegarmistrzu i zaginionym liście w edytorze dokumentów.")
    if "edytor" in idea or "zegarmistrzu" not in idea:
        raise ValueError("Invalid story brief")
    draft = books.new(idea, n=3)
    draft["words"] = 160
    book = books.outline(draft, engine, lambda _: None)
    # Exercise the real GGUF with an intentionally impossible first budget.
    # This independent scene does not become part of the end-to-end manuscript.
    events = []
    example = books.write_scene(engine, "Napisz jedną scenę.", {
        "cel_slow": 120, "numer": 1, "liczba": 3,
        "kanon": "Zegarmistrz szuka listu.", "zdarzenia": "Na dworcu znajduje puste pudełko."
    }, 1, events.append)
    if len(events) != 1 or len(example["tekst"].split()) < 40 or not example["fakty"]:
        raise ValueError("Incomplete retry after truncation")
    print("OK real model recovered from a one-token limit in one retry", flush=True)
    database = home / "story.sqlite"
    for i in range(3):
        books.generate(book, i, engine, lambda _: None)
        db = sqlite3.connect(database)
        try:
            books.init(db)
            books.save(db, book)
        finally:
            db.close()
        db = sqlite3.connect(database)
        try:
            book = books.load(db, book["id"])
        finally:
            db.close()
    chapters = [" ".join(c["body"].split()) for c in book["chapters"]]
    if len(set(chapters)) != 3 or min(len(t.split()) for t in chapters) < 40:
        raise ValueError("Incomplete manuscript")
    doc = Document(BytesIO(books.export(book, "DOCX")))
    prose = " ".join(" ".join(p.text for p in doc.paragraphs).split())
    if not all(t in prose for t in chapters):
        raise ValueError("Missing chapter after DOCX export")
    pdf = PdfReader(BytesIO(books.export(book, "PDF")))
    if len(pdf.pages) < 3 or not any(p.extract_text().strip() for p in pdf.pages):
        raise ValueError("Missing PDF content")
    print("OK local manuscript, chapters reloaded, DOCX and PDF reopened",
          [len(t.split()) for t in chapters], "words,", len(pdf.pages), "pages", flush=True)


with tempfile.TemporaryDirectory() as folder:
    home = Path(folder)
    guard.network(home, True)
    path = model_path(home)
    if path != root / "models" / MODEL or not path.is_file():
        raise ValueError("Missing installation model")
    schema = {
        "type": "object",
        "properties": {"result": {"type": "integer"}},
        "additionalProperties": False,
        "required": ["result"],
    }
    from PySide6.QtWidgets import QApplication
    app = QApplication([])
    with Server(path, Event(), lambda _: None) as server:
        answer = server.ask(
            "Policz sumę dwóch podanych liczb. Zwróć liczbę całkowitą w polu result.",
            [12, 25],
            schema,
            64,
        )
        if answer != {"result": 37}:
            raise ValueError("Unexpected local inference result")
        plan = project_pack.propose(server, "Warsztaty malowania krajobrazu nad jeziorem")
        if len(plan.splitlines()) != 4:
            raise ValueError("Incomplete project plan")
        if "--book" not in sys.argv:
            check_studio(server)
        if "--book" in sys.argv:
            check_manuscript(server, home)
    files = project_pack.render("Warsztaty malowania", plan,
        [("Papier", "12", "ark.", "4,90", "Materiały")], "netto", project_pack.FORMATS)
    if set(files) != set(project_pack.FORMATS) or b"58,80" in files["html"]:
        raise ValueError("Project outputs or web privacy setting incorrect")
    print("OK local project plan and five outputs, web prices excluded")
    print("OK Qwen GGUF verified, loaded and tested on CPU")
