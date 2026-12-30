"""Route explicit local file actions from both Explorer and the dashboard."""
from pathlib import Path
from PySide6.QtWidgets import QDialog, QFileDialog, QInputDialog, QVBoxLayout, QGridLayout
from wallfice.office import quick
from .dom_widgets import label, btn

FLAGS = {"--wf-open":"open", "--wf-pdf":"pdf", "--wf-combine":"combine",
         "--wf-cutout":"cutout", "--wf-captions":"captions", "--wf-summary":"summary"}
TEXT = quick.DOCUMENTS | {".txt",".eml",".csv"}
VIDEO = {".mp4",".mkv",".avi",".webm",".mov",".wmv"}
COMBINE = quick.PHOTOS | {".pdf",".docx"}
TITLES = {"open":"Otwórz w Wallfice","edit":"Edytuj dokument","translate":"Przetłumacz…",
          "summary":"Streść z AI","sign":"Podpisz","word":"Zamień na Word",
          "compress":"Zmniejsz rozmiar", "pdf":"Zamień na PDF", "combine":"Połącz dokumenty",
          "cutout":"Usuń tło zdjęcia","captions":"Dodaj napisy do filmu","retouch":"Edytuj zdjęcie",
          "ocr":"Odczytaj tekst","timeline":"Edytuj film","compare":"Porównaj dokumenty",
          "zip":"Spakuj do ZIP","pages":"Zapisz strony jako obrazy","jpg":"Zmień rozmiar"}


def choices(paths):
    kinds={p.suffix.lower() for p in paths}
    if not kinds:
        return []
    if len(paths)>1:
        if kinds<=COMBINE:
            return ["combine"] + (["compare"] if len(paths)==2 and kinds<={".pdf",".docx"} else []) + ["zip"]
        if kinds<=TEXT:
            return ["summary","translate","zip"]
        return []
    ext=next(iter(kinds))
    if ext==".pdf":
        return ["edit","translate","summary","sign","word","compress","combine","pages"]
    if ext in quick.PHOTOS:
        return ["retouch","cutout","pdf","jpg","ocr","combine"]
    if ext in VIDEO:
        return ["captions","timeline"]
    if ext in TEXT:
        return ["open"]+(["pdf","combine"] if ext==".docx" else [])+["translate","summary","zip"]
    return []


def dispatch(start, paths, key):
    h=start.h
    if not paths or any(str(p).startswith(("\\\\","//")) or not p.is_file() for p in paths):
        raise ValueError("Wybierz istniejące pliki na dysku lokalnym.")
    if key not in choices(paths) and not (key=="open" and len(paths)==1):
        raise ValueError("Wybierz plik pasujący do działania.")
    if key=="combine" and len(paths)==1:
        more,_=QFileDialog.getOpenFileNames(h,"Dodaj dokumenty do wspólnego PDF",str(paths[0].parent),
                                           "Dokumenty i zdjęcia ("+" ".join("*"+e for e in sorted(COMBINE))+")")
        if not more:
            return
        paths=list(dict.fromkeys([*paths,*map(Path,more)]))
        if len(paths)<2 or any(str(p).startswith(("\\\\","//")) or p.suffix.lower() not in COMBINE for p in paths):
            raise ValueError("Wybierz co najmniej dwa różne dokumenty lokalne.")
    start.assign(paths)
    if key=="sign":
        from .context_actions import annotate
        return annotate(start,"pdf_sign")
    if key=="compress":
        return start.run("pdf","zmniejsz do 2 MB")
    if key=="combine":
        return start.run("doc" if any(p.suffix.lower()==".docx" for p in paths) else "pdf")
    if key=="cutout":
        win=start.run("retouch")
        if win.path==paths[0]:
            win.apply(("cut",["auto",win.tolerance.value(),None]))
        return win
    if key in ("summary","translate"):
        from .everyday import read_for
        project=h.w.project
        language=""
        if key=="translate":
            language,ok=QInputDialog.getItem(h,"Tłumaczenie","Język wyniku",
                ["polski","angielski","niemiecki","hiszpański","francuski","ukraiński","włoski","czeski"],1,False)
            if not ok:
                return
        def ready(text):
            if h.w.project!=project or not h.put_text(text):
                return
            if start.paths==paths:
                start.assign([])
            if key=="translate":
                return h.translate_text("na "+language)
            return h.summarize()
        return read_for(start,paths,ready)
    return start.run({"word":"merge","edit":"open"}.get(key,key))


def choose(start,paths):
    from .launchpad import actions
    keys=choices(paths)
    if not keys:
        return start.pick(actions(paths))
    dlg=QDialog(start)
    dlg.setWindowTitle("Co chcesz zrobić?")
    dlg.resize(535,310)
    box=QVBoxLayout(dlg)
    box.addWidget(label(paths[0].name if len(paths)==1 else f"Wybrano {len(paths)} plików","title",True))
    grid=QGridLayout()
    box.addLayout(grid)
    for i,key in enumerate(keys):
        button=btn(TITLES[key],lambda n=i:dlg.done(n+2))
        button.setMinimumHeight(40)
        grid.addWidget(button,i//2,i%2)
    if "word" in keys:
        box.addWidget(label("Word tworzy DOCX z tekstem bez układu PDF. Kompresja proponuje limit 2 MB, który możesz zmienić.","mini",True))
    if "summary" in keys:
        box.addWidget(label("Streszczenie i tłumaczenie korzystają z lokalnego modelu tekstowego.","mini",True))
    box.addWidget(btn("Więcej działań…",dlg.accept))
    box.addWidget(btn("Anuluj",dlg.reject))
    result=dlg.exec()
    dlg.deleteLater()
    if result==1:
        return start.pick(actions(paths))
    if result>=2:
        return dispatch(start,paths,keys[result-2])
